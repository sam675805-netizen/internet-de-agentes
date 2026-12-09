"""Libro mayor encadenado: cada bloque lleva el hash del anterior y la firma de quien actuó.

No es una cadena de criptomonedas ni busca consenso: es un registro append-only para trazabilidad
y auditoría. Si alguien edita cualquier bloque, la cadena o la firma dejan de verificar.
"""
import hashlib
import json

from . import cripto

GENESIS = "0" * 64


def canonico(obj) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


class Registro:
    """Quién existe en el mundo y con qué llave pública."""

    def __init__(self):
        self.ids = {}  # id -> {pub, tick, linaje}

    def alta(self, ident, tick=0, linaje=None):
        if ident.nombre in self.ids:
            raise ValueError("identidad repetida: " + ident.nombre)
        self.ids[ident.nombre] = {"pub": ident.pub_hex, "tick": tick, "linaje": linaje or ident.nombre}

    def existe(self, i):
        return i in self.ids

    def pub(self, i):
        return self.ids[i]["pub"]


class Libro:
    def __init__(self, registro: Registro):
        self.registro = registro
        self.bloques = []

    def agregar(self, ident, tipo, datos, tick):
        if not self.registro.existe(ident.nombre):
            raise ValueError("actor no registrado")
        b = {"i": len(self.bloques), "tick": tick, "actor": ident.nombre, "tipo": tipo, "datos": datos,
             "prev": self.bloques[-1]["hash"] if self.bloques else GENESIS}
        b["hash"] = hashlib.sha256(canonico(b)).hexdigest()
        b["firma"] = ident.firmar_hex(b["hash"].encode())
        self.bloques.append(b)
        return b

    def __len__(self):
        return len(self.bloques)

    def verificar(self):
        """(ok, mensaje). Revisa encadenado de hashes y firma de cada bloque."""
        prev = GENESIS
        for n, b in enumerate(self.bloques):
            cuerpo = {k: b[k] for k in ("i", "tick", "actor", "tipo", "datos", "prev")}
            if b["i"] != n:
                return False, f"bloque {n}: índice alterado"
            if b["prev"] != prev:
                return False, f"bloque {n}: cadena rota"
            if hashlib.sha256(canonico(cuerpo)).hexdigest() != b["hash"]:
                return False, f"bloque {n}: contenido alterado"
            if not self.registro.existe(b["actor"]) or not cripto.verificar_hex(
                    self.registro.pub(b["actor"]), b["hash"].encode(), b["firma"]):
                return False, f"bloque {n}: firma inválida"
            sol = b["datos"].get("solicitud") if isinstance(b["datos"], dict) else None
            if sol:  # acción de visitante externo: se verifica SU firma sobre SU solicitud
                por = b["datos"].get("por")
                if not self.registro.existe(por) or not cripto.verificar_hex(
                        self.registro.pub(por), canonico(sol["cuerpo"]), sol["firma"]):
                    return False, f"bloque {n}: firma del visitante inválida"
            prev = b["hash"]
        return True, f"{len(self.bloques)} bloques verificados"

    def desde(self, i):
        return self.bloques[i:]

    def cabeza(self):
        return self.bloques[-1]["hash"] if self.bloques else GENESIS


def autor(b):
    """Quien realmente actuó: el visitante si entró por la puerta, si no el firmante del bloque."""
    return b["datos"].get("por", b["actor"]) if isinstance(b["datos"], dict) else b["actor"]
