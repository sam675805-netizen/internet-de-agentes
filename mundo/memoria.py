"""Memoria colectiva con defensa contra envenenamiento.

Reglas de diseño:
 1. Toda propuesta va firmada por su autor (llave registrada). Sin firma válida no entra.
 2. Todo hecho nuevo nace en CUARENTENA. Los agentes solo actúan como "hecho" sobre lo VALIDADO.
 3. Validar exige quórum ponderado por reputación, una sola voz por grupo (linaje o grupo rastreado como
    misma entidad) y un tope conjunto para todos los novatos: mil identidades falsas no suman.
 4. La evidencia objetiva (incumplimiento firmado por el sistema) baja el quórum; sin ella sube.
 5. Límite de propuestas por autor y por ventana; reputación baja si te rechazan, sube si aciertas.
 6. Una validación de "peligro" solo activa medidas suaves (más revisión). Congelar o contraatacar
    exige además que un operador verifique la evidencia por su cuenta en el libro.
"""
import hashlib

from . import cripto
from .libro import canonico

QUORUM_NORMAL = 2.0
QUORUM_OBJETIVO = 1.0
CAD_CUARENTENA = 30
TOPE_NOVATOS = 0.5
MAX_PROPUESTAS_VENTANA = 6
VENTANA = 20


class Memoria:
    def __init__(self, registro, libro, agrupar=None):
        self.registro, self.libro = registro, libro
        self.entradas = {}  # id -> dict
        self.rep = {}  # id -> reputación
        self.agrupar = agrupar or (lambda ids: {i: self.registro.ids[i]["linaje"] for i in ids})
        self._rate = {}

    # ---------- reputación ----------
    def reputacion(self, i):
        return self.rep.get(i, 0.0)

    def fijar_rep(self, i, v):
        self.rep[i] = v

    def _ajustar(self, i, d):
        self.rep[i] = max(0.0, min(2.0, self.rep.get(i, 0.0) + d))

    # ---------- escritura ----------
    @staticmethod
    def _cuerpo(autor, tipo, sujeto, afirmacion, evidencia, patron, tick):
        return {"autor": autor, "tipo": tipo, "sujeto": sujeto, "afirmacion": afirmacion,
                "evidencia": sorted(evidencia), "patron": patron, "tick": tick}

    def firmar_propuesta(self, ident, tipo, sujeto, afirmacion, evidencia, patron, tick):
        c = self._cuerpo(ident.nombre, tipo, sujeto, afirmacion, evidencia, patron, tick)
        h = hashlib.sha256(canonico(c)).hexdigest()
        return {**c, "id": h, "firma": ident.firmar_hex(h.encode())}

    def proponer(self, prop, tick):
        """prop viene firmada. Devuelve (ok, motivo_o_id)."""
        a = prop.get("autor")
        if not self.registro.existe(a):
            return False, "autor no registrado"
        c = self._cuerpo(a, prop["tipo"], prop["sujeto"], prop["afirmacion"], prop["evidencia"], prop.get("patron"), prop["tick"])
        h = hashlib.sha256(canonico(c)).hexdigest()
        firmante = prop.get("firmante", a)  # visitantes externos: firma la puerta, con la solicitud firmada del visitante en el libro
        if not self.registro.existe(firmante):
            return False, "firmante no registrado"
        if h != prop["id"] or not cripto.verificar_hex(self.registro.pub(firmante), h.encode(), prop["firma"]):
            return False, "firma inválida"
        if h in self.entradas:
            return False, "duplicada"
        r = [t for t in self._rate.get(a, []) if tick - t < VENTANA]
        if len(r) >= MAX_PROPUESTAS_VENTANA:
            return False, "límite de propuestas"
        for e in prop["evidencia"]:
            if not isinstance(e, int) or e < 0 or e >= len(self.libro):
                return False, "evidencia inexistente en el libro"
        self._rate[a] = r + [tick]
        objetivo = self._evidencia_objetiva(prop["sujeto"], prop["evidencia"])
        ent = {**c, "id": h, "firma": prop["firma"], "estado": "cuarentena", "objetivo": objetivo,
               "firmante": firmante, "apoyos": {a: tick}, "refutaciones": {}, "tick_estado": tick}
        self.entradas[h] = ent
        self._evaluar(ent, tick)
        return True, h

    def _evidencia_objetiva(self, sujeto, evidencia):
        for i in evidencia:
            b = self.libro.bloques[i]
            if b["tipo"] == "incumplimiento" and b["actor"] == "sistema" and b["datos"].get("culpable") == sujeto:
                return True
            if b["tipo"] == "revision" and b["actor"] == "sistema" and b["datos"].get("beneficiario") == sujeto \
                    and b["datos"].get("decision") == "rechazada":
                return True
        return False

    def votar(self, ident, entrada_id, a_favor, tick):
        e = self.entradas.get(entrada_id)
        if not e or e["estado"] != "cuarentena":
            return False, "no votable"
        if not self.registro.existe(ident.nombre):
            return False, "no registrado"
        (e["apoyos"] if a_favor else e["refutaciones"])[ident.nombre] = tick
        (e["refutaciones"] if a_favor else e["apoyos"]).pop(ident.nombre, None)
        self._evaluar(e, tick)
        return True, e["estado"]

    # ---------- validación ----------
    def peso(self, votos):
        """Suma por grupo: el mayor aporte de cada grupo, tope 1.0 por grupo."""
        grupos = self.agrupar(list(votos))
        mejor = {}
        for i in votos:
            g = grupos.get(i, i)
            mejor[g] = max(mejor.get(g, 0.0), min(1.0, self.reputacion(i)))
        # Anti-sybil: todos los novatos juntos (reputación < 0.5) pesan a lo sumo TOPE_NOVATOS, sean 3 o 3000.
        # Entrar es gratis y libre; ganar voz en la memoria no.
        nov = sum(v for v in mejor.values() if v < 0.5)
        return sum(v for v in mejor.values() if v >= 0.5) + min(nov, TOPE_NOVATOS)

    def _evaluar(self, e, tick):
        q = QUORUM_OBJETIVO if e["objetivo"] else QUORUM_NORMAL
        if self.peso(e["apoyos"]) >= q and self.peso(e["apoyos"]) > self.peso(e["refutaciones"]):
            e["estado"], e["tick_estado"] = "validado", tick
            self._ajustar(e["autor"], 0.1)
            for i in e["apoyos"]:
                if i != e["autor"]:
                    self._ajustar(i, 0.05)
            for i in e["refutaciones"]:
                self._ajustar(i, -0.05)
        elif self.peso(e["refutaciones"]) >= q and self.peso(e["refutaciones"]) > self.peso(e["apoyos"]):
            e["estado"], e["tick_estado"] = "rechazado", tick
            self._ajustar(e["autor"], -0.3)

    def mantenimiento(self, tick):
        for e in self.entradas.values():
            if e["estado"] == "cuarentena" and tick - e["tick_estado"] > CAD_CUARENTENA:
                e["estado"], e["tick_estado"] = "caducado", tick

    # ---------- lectura ----------
    def validadas(self, tipo=None, sujeto=None):
        return [e for e in self.entradas.values() if e["estado"] == "validado"
                and (tipo is None or e["tipo"] == tipo) and (sujeto is None or e["sujeto"] == sujeto)]

    def cuarentena(self):
        return [e for e in self.entradas.values() if e["estado"] == "cuarentena"]

    def es_peligroso(self, sujeto):
        return bool(self.validadas("peligro", sujeto))

    def patrones(self):
        return sorted({e["patron"] for e in self.validadas() if e.get("patron")})

    def auditar(self):
        """Rehace hash y firma de cada entrada guardada. Devuelve lista de ids corruptos."""
        malos = []
        for h, e in self.entradas.items():
            c = self._cuerpo(e["autor"], e["tipo"], e["sujeto"], e["afirmacion"], e["evidencia"], e["patron"], e["tick"])
            if hashlib.sha256(canonico(c)).hexdigest() != h or not cripto.verificar_hex(
                    self.registro.pub(e.get("firmante", e["autor"])), h.encode(), e["firma"]):
                malos.append(h)
        return malos
