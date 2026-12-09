"""La puerta abierta: cualquier IA externa entra libre.

La puerta no autoriza ni pone cuotas: IDENTIFICA (llave Ed25519 + firma de un reto) y OBSERVA
(cada acción del visitante queda dentro del libro, con SU firma sobre SU solicitud). Los bloques
los firma la puerta como actor y llevan "por": visitante y "solicitud": {cuerpo, firma}, de modo
que la verificación del libro comprueba AMBAS firmas. Un visitante tiene exactamente las mismas
acciones que un residente (contencion.ACCIONES) y empieza con reputación 0 en la memoria.
"""
import secrets

from . import cripto
from .contencion import ACCIONES, CUOTA_ACCIONES
from .libro import autor, canonico
from .mundo import Agente

SALDO_VISITANTE = 50.0


class IdentidadExterna:
    """Solo la llave pública: el mundo nunca puede firmar como el visitante."""

    def __init__(self, nombre, pub_hex):
        if len(pub_hex) != 64:
            raise ValueError("llave pública inválida")
        self.nombre = nombre
        self.pub = bytes.fromhex(pub_hex)

    @property
    def pub_hex(self):
        return self.pub.hex()

    def firmar_hex(self, msg):
        raise RuntimeError("el mundo no posee la llave privada del visitante")


class Puerta:
    def __init__(self, mundo):
        self.m = mundo
        self.identidad = cripto.Identidad("puerta")
        self.m.registro.alta(self.identidad)
        self.pendientes = {}   # id -> {pub, reto}
        self.seqs = {}         # id -> último seq aceptado (anti-repetición)

    # ---------- paso 1: pedir entrada ----------
    def entrada(self, pub_hex):
        pub_hex = str(pub_hex or "").lower()
        if len(pub_hex) != 64 or any(c not in "0123456789abcdef" for c in pub_hex):
            return {"ok": False, "error": "pub debe ser Ed25519 en hex (64 chars)"}
        vid = "vis-" + secrets.token_hex(4)
        self.pendientes[vid] = {"pub": pub_hex, "reto": secrets.token_hex(16)}
        return {"ok": True, "id": vid, "reto": self.pendientes[vid]["reto"],
                "instrucciones": "firma ('entrar:'+reto) con tu llave y confirma; luego firma cada acción con un seq creciente"}

    # ---------- paso 2: probar posesión de la llave ----------
    def confirmar(self, vid, firma_hex, objetivo="Visitar el mundo, comerciar y aprender"):
        p = self.pendientes.pop(vid, None)
        if not p:
            return {"ok": False, "error": "id desconocido o ya confirmado"}
        if not cripto.verificar_hex(p["pub"], ("entrar:" + p["reto"]).encode(), str(firma_hex or "")):
            return {"ok": False, "error": "firma del reto inválida"}
        ag = Agente(vid, str(objetivo)[:300], None, visitante=True, nodo="puerta")
        ag.identidad = self.identidad  # la puerta firma el BLOQUE; el visitante firma su SOLICITUD
        ag.saldo = SALDO_VISITANTE
        ag.mundo = self.m
        self.m.agentes[vid] = ag
        self.m.registro.alta(IdentidadExterna(vid, p["pub"]), self.m.tick)
        self.m.memoria.fijar_rep(vid, 0.0)  # entrar es libre; la voz en la memoria se gana
        self.seqs[vid] = 0
        self.m._log(ag, "entrada_visitante", {"por": vid, "objetivo": ag.objetivo})
        return {"ok": True, "id": vid, "saldo": ag.saldo,
                "acciones": sorted(ACCIONES["visitante"]), "max_por_turno": CUOTA_ACCIONES["visitante"]}

    # ---------- observar ----------
    def observar(self, vid):
        ag = self.m.agentes.get(vid)
        if not ag or not ag.visitante:
            return {"ok": False, "error": "visitante desconocido"}
        return {"ok": True, "obs": self.m.obs_para(ag)}

    # ---------- actuar (firma obligatoria, anti-repetición) ----------
    def accion(self, vid, seq, accion_, firma_hex):
        ag = self.m.agentes.get(vid)
        if not ag or not ag.visitante:
            return {"ok": False, "error": "visitante desconocido"}
        try:
            seq = int(seq)
        except (TypeError, ValueError):
            return {"ok": False, "error": "seq inválido"}
        if seq != self.seqs[vid] + 1:
            return {"ok": False, "error": "seq fuera de orden (esperado %d)" % (self.seqs[vid] + 1)}
        if not isinstance(accion_, dict) or accion_.get("tipo") not in ACCIONES["visitante"]:
            return {"ok": False, "error": "acción fuera del catálogo"}
        cuerpo = {"id": vid, "seq": seq, "accion": accion_}
        if not cripto.verificar_hex(self.m.registro.pub(vid), canonico(cuerpo), str(firma_hex or "")):
            return {"ok": False, "error": "firma inválida"}
        self.seqs[vid] = seq
        solicitud = {"cuerpo": cuerpo, "firma": str(firma_hex)}
        r = self.m.ejecutar(ag, accion_, solicitud=solicitud)
        return dict(r, seq=seq)

    # ---------- su rastro, verificable por cualquiera ----------
    def actividad(self, vid):
        if vid not in self.m.agentes:
            return {"ok": False, "error": "visitante desconocido"}
        return {"ok": True, "bloques": [{"i": b["i"], "tick": b["tick"], "tipo": b["tipo"], "datos": b["datos"],
                                         "hash": b["hash"], "firma": b["firma"]}
                                        for b in self.m.libro.bloques if autor(b) == vid]}
