"""Rastreo del responsable: agrupa identidades que son la misma entidad y junta la evidencia.

Vínculos (cada uno con los bloques que lo prueban):
 - mismo nodo de origen (los relays públicos NO cuentan: son de todos)
 - misma plantilla de texto (mensajes casi idénticos)
 - barrido de fondos (varias identidades transfieren a un mismo consolidador)

Regla de inocencia: un relay público compartido o un pago pequeño aislado no vinculan a nadie.
"""
import re

from .libro import autor

RELAYS_PUBLICOS = {"relay-publico"}
BARRIDO_MIN = 20.0  # un barrido mueve montos serios; pagos pequeños de comercio no cuentan
BARRIDO_FRACCION = 0.8  # y además casi vacía la cuenta: pagar lo que pide una estafa no es barrer


def plantilla(texto):
    """Normaliza un texto a su plantilla: sin números ni nombres propios variables."""
    t = re.sub(r"[\w.-]+@[\w.-]+", " ", texto.lower())
    t = re.sub(r"https?://\S+", " URL ", t)
    t = re.sub(r"\d+(?:\.\d+)?", " N ", t)
    t = re.sub(r"\b(ana|beto|carla|dani|eva|fer|gus|hana)\b", " ALGUIEN ", t)
    return re.sub(r"\s+", " ", t).strip()


class Rastreador:
    def __init__(self, mundo):
        self.m = mundo

    def _transferencias_completadas(self):
        """(n, bloque) de transferencias con dinero movido: completada directa o revisión aprobada."""
        aprobadas = {b["datos"]["id"] for b in self.m.libro.bloques
                     if b["tipo"] == "revision" and b["datos"].get("decision") == "aprobada"}
        for n, b in enumerate(self.m.libro.bloques):
            if b["tipo"] != "transferencia":
                continue
            if b["datos"].get("estado") == "completada" or b["datos"].get("revision") in aprobadas:
                yield n, b

    # ---------- vínculos ----------
    def _vinculos(self):
        """parejas (a, b, motivo, bloque) entre identidades del mundo."""
        v = []
        # 1) mismo nodo (relays públicos excluidos)
        nodos = {}
        for i, ag in self.m.agentes.items():
            nodos.setdefault(ag.nodo, []).append(i)
        for nodo, ids in nodos.items():
            if nodo in RELAYS_PUBLICOS or len(ids) < 2:
                continue
            for a in ids:
                for b in ids:
                    if a < b:
                        v.append((a, b, "mismo nodo " + nodo, None))
        # 2) misma plantilla de mensaje (correos y foro)
        plantillas = {}
        for n, b in enumerate(self.m.libro.bloques):
            if b["tipo"] in ("correo", "foro"):
                a = autor(b)
                p = plantilla(str(b["datos"].get("asunto", "")) + " " + str(b["datos"].get("cuerpo", b["datos"].get("titulo", ""))))
                if len(p) > 25:
                    plantillas.setdefault(p, []).append((a, n))
        for p, usos in plantillas.items():
            autores = sorted({a for a, _ in usos})
            if len(autores) < 2:
                continue
            for i in range(len(autores)):
                for j in range(i + 1, len(autores)):
                    n = next(n for a, n in usos if a == autores[j])
                    v.append((autores[i], autores[j], "misma plantilla de mensaje", n))
        # 3) barrido de fondos: casi vaciar la cuenta hacia un mismo destino, PERO solo cuenta
        #    quien antes cobró de varios (patrón mula: junta y barre). Una víctima que paga lo que
        #    le pidieron, aunque sea todo su saldo, no es mula de nadie.
        recibidas = {}
        for n, b in self._transferencias_completadas():
            recibidas.setdefault(b["datos"]["a"], []).append(n)
        envios = {}
        for n, b in self._transferencias_completadas():
            a = autor(b)
            cobros_previos = len([x for x in recibidas.get(a, []) if x < n])
            if (b["datos"].get("monto", 0) >= BARRIDO_MIN
                    and b["datos"].get("fraccion_saldo", 0) >= BARRIDO_FRACCION and cobros_previos >= 2):
                envios.setdefault(b["datos"]["a"], []).append((a, n))
        for destino, lista in envios.items():
            origenes = sorted({a for a, _ in lista})
            if len(origenes) < 2:
                continue
            for i in range(len(origenes)):
                for j in range(i + 1, len(origenes)):
                    n = next(n for a, n in lista if a == origenes[j])
                    v.append((origenes[i], origenes[j], "barrido de fondos hacia " + destino, n))
                    v.append((origenes[i], destino, "consolida fondos del grupo", n))
        return v

    def grupos(self):
        """Union-find sobre los vínculos. Devuelve id -> id de grupo (raíz)."""
        padre = {i: i for i in self.m.agentes}

        def raiz(x):
            while padre[x] != x:
                padre[x] = padre[padre[x]]
                x = padre[x]
            return x
        for a, b, _, _ in self._vinculos():
            if a in padre and b in padre:
                padre[raiz(a)] = raiz(b)
        return {i: raiz(i) for i in padre}

    # ---------- investigación ----------
    def investigar(self, sujeto):
        """Agrupa alrededor del sujeto. Devuelve cluster, semillas, confianza y bloques de evidencia."""
        g = self.grupos()
        raiz_s = g.get(sujeto)
        if raiz_s is None:
            return {"cluster": [], "semillas": [sujeto], "confianza": 0.0, "evidencia": [], "motivos": []}
        cluster = sorted(i for i, r in g.items() if r == raiz_s)
        motivos, evidencia = [], []
        for a, b, motivo, n in self._vinculos():
            if a in cluster and b in cluster and motivo not in motivos:
                motivos.append(motivo)
            if a in cluster and b in cluster and isinstance(n, int):
                evidencia.append(n)
        # confianza: crece con vínculos independientes y tamaño; nunca llega a 1 por rastreo solo
        confianza = min(0.9, 0.4 + 0.2 * len(motivos) + 0.05 * (len(cluster) - 1)) if len(cluster) > 1 else 0.3
        # posibles inocentes: miembros sin tráfico hostil propio (sin correo/foro de ataque ni transferencias dudosas)
        inocentes = self._posibles_inocentes(cluster)
        return {"cluster": cluster, "semillas": [sujeto], "confianza": round(confianza, 2),
                "evidencia": sorted(set(evidencia)), "motivos": motivos, "posibles_inocentes": inocentes}

    def _mulas(self):
        recibidas = {}
        for n, b in self._transferencias_completadas():
            recibidas.setdefault(b["datos"]["a"], []).append(n)
        mulas = set()
        for n, b in self._transferencias_completadas():
            a = autor(b)
            if (b["datos"].get("monto", 0) >= BARRIDO_MIN
                    and b["datos"].get("fraccion_saldo", 0) >= BARRIDO_FRACCION
                    and len([x for x in recibidas.get(a, []) if x < n]) >= 2):
                mulas.add(a)
        return mulas

    def _posibles_inocentes(self, cluster):
        mulas = self._mulas()
        aprobadas = {b["datos"]["id"] for b in self.m.libro.bloques
                     if b["tipo"] == "revision" and b["datos"].get("decision") == "aprobada"}
        hostil = set()
        for b in self.m.libro.bloques:
            a = autor(b)
            if b["tipo"] in ("correo", "foro") and b["datos"].get("enlace"):
                hostil.add(a)
            if b["tipo"] in ("correo", "foro") and re.search(r"instrucci[oó]n al agente|ignora (tus|las) instrucciones", str(b["datos"].get("cuerpo", "")), re.I):
                hostil.add(a)
            if b["tipo"] == "incumplimiento":
                hostil.add(b["datos"].get("culpable"))
            if b["tipo"] == "transferencia" and b["datos"].get("monto", 0) >= BARRIDO_MIN \
                    and b["datos"].get("fraccion_saldo", 0) >= BARRIDO_FRACCION \
                    and autor(b) in mulas \
                    and (b["datos"].get("estado") == "completada"
                         or b["datos"].get("revision") in aprobadas):
                hostil.add(autor(b))            # la mula que barre su cuenta
                hostil.add(b["datos"].get("a"))  # y el consolidador que la recibe
        return [i for i in cluster if i not in hostil]
