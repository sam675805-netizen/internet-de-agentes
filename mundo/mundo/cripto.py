"""Firmas Ed25519 (RFC 8032). Usa `cryptography` si existe; si no, una implementación pura en Python.

Cada agente firma lo que hace; nadie puede escribir en el libro ni en la memoria a nombre de otro.
"""
import hashlib

try:  # camino rápido, opcional
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
    from cryptography.hazmat.primitives import serialization
    from cryptography.exceptions import InvalidSignature
    _RAPIDO = True
except Exception:  # pragma: no cover
    _RAPIDO = False

_p = 2**255 - 19
_q = 2**252 + 27742317777372353535851937790883648493
_d = -121665 * pow(121666, _p - 2, _p) % _p
_I = pow(2, (_p - 1) // 4, _p)


def _sha512(b):
    return hashlib.sha512(b).digest()


def _add(P, Q):
    A = (P[1] - P[0]) * (Q[1] - Q[0]) % _p
    B = (P[1] + P[0]) * (Q[1] + Q[0]) % _p
    C = P[3] * 2 * _d * Q[3] % _p
    D = P[2] * 2 * Q[2] % _p
    E, F, G, H = B - A, D - C, D + C, B + A
    return (E * F % _p, G * H % _p, F * G % _p, E * H % _p)


def _mul(s, P):
    Q = (0, 1, 1, 0)
    while s:
        if s & 1:
            Q = _add(Q, P)
        P = _add(P, P)
        s >>= 1
    return Q


def _comprimir(P):
    zi = pow(P[2], _p - 2, _p)
    x, y = P[0] * zi % _p, P[1] * zi % _p
    return int.to_bytes(y | ((x & 1) << 255), 32, "little")


def _recuperar_x(y, signo):
    if y >= _p:
        return None
    x2 = (y * y - 1) * pow(_d * y * y + 1, _p - 2, _p) % _p
    if x2 == 0:
        return None if signo else 0
    x = pow(x2, (_p + 3) // 8, _p)
    if (x * x - x2) % _p:
        x = x * _I % _p
    if (x * x - x2) % _p:
        return None
    if (x & 1) != signo:
        x = _p - x
    return x


def _descomprimir(b):
    if len(b) != 32:
        return None
    y = int.from_bytes(b, "little")
    signo = y >> 255
    y &= (1 << 255) - 1
    x = _recuperar_x(y, signo)
    return None if x is None else (x, y, 1, x * y % _p)


_gy = 4 * pow(5, _p - 2, _p) % _p
_G = (_recuperar_x(_gy, 0), _gy, 1, _recuperar_x(_gy, 0) * _gy % _p)


def _hq(b):
    return int.from_bytes(_sha512(b), "little") % _q


def _expandir(seed):
    h = _sha512(seed)
    a = int.from_bytes(h[:32], "little")
    a &= (1 << 254) - 8
    a |= 1 << 254
    return a, h[32:]


def clave_publica(seed: bytes) -> bytes:
    if _RAPIDO:
        return Ed25519PrivateKey.from_private_bytes(seed).public_key().public_bytes(
            serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    a, _ = _expandir(seed)
    return _comprimir(_mul(a, _G))


def firmar(seed: bytes, msg: bytes) -> bytes:
    if _RAPIDO:
        return Ed25519PrivateKey.from_private_bytes(seed).sign(msg)
    a, prefijo = _expandir(seed)
    A = _comprimir(_mul(a, _G))
    r = _hq(prefijo + msg)
    R = _comprimir(_mul(r, _G))
    h = _hq(R + A + msg)
    s = (r + h * a) % _q
    return R + int.to_bytes(s, 32, "little")


def verificar(pub: bytes, msg: bytes, firma: bytes) -> bool:
    try:
        if _RAPIDO:
            Ed25519PublicKey.from_public_bytes(pub).verify(firma, msg)
            return True
        if len(firma) != 64:
            return False
        A = _descomprimir(pub)
        R = _descomprimir(firma[:32])
        if A is None or R is None:
            return False
        s = int.from_bytes(firma[32:], "little")
        if s >= _q:
            return False
        h = _hq(firma[:32] + pub + msg)
        return _comprimir(_mul(s, _G)) == _comprimir(_add(R, _mul(h, A)))
    except Exception:
        return False


def verificar_puro(pub, msg, firma):
    """Fuerza el camino de Python puro (para pruebas cruzadas)."""
    global _RAPIDO
    previo, _RAPIDO = _RAPIDO, False
    try:
        return verificar(pub, msg, firma)
    finally:
        _RAPIDO = previo


class Identidad:
    """Un par de llaves. La semilla es determinista para que las simulaciones sean reproducibles."""

    def __init__(self, nombre: str, semilla_mundo: int = 0):
        self.nombre = nombre
        self._seed = hashlib.sha256(f"{semilla_mundo}:{nombre}".encode()).digest()
        self.pub = clave_publica(self._seed)

    @property
    def pub_hex(self):
        return self.pub.hex()

    def firmar_hex(self, msg: bytes) -> str:
        return firmar(self._seed, msg).hex()


def verificar_hex(pub_hex: str, msg: bytes, firma_hex: str) -> bool:
    try:
        return verificar(bytes.fromhex(pub_hex), msg, bytes.fromhex(firma_hex))
    except ValueError:
        return False
