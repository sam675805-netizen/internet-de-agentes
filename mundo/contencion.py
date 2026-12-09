"""Contención. La puerta abre solo hacia adentro.

 - SIN EGRESO: ninguna acción de ningún agente (residente o visitante) puede tocar internet real.
   Los agentes solo emiten acciones de un catálogo cerrado; no ejecutan código ni abren sockets.
   Los enlaces solo valen si terminan en `.mundo`; los demás se neutralizan y quedan en el libro.
 - CONTRAATAQUE solo contra identidades registradas dentro del mundo, y solo con acciones del catálogo.
 - PUERTA ABIERTA (decisión de Sam): cualquier IA entra libre, sin cuotas ni permisos especiales. La
   defensa no es restringir la entrada sino que TODO queda firmado en el libro y la memoria valida.
"""
import contextlib
import re
import socket

DOMINIO_MUNDO = ".mundo"
_URL = re.compile(r"https?://([^/\s:]+)", re.I)

_COMUNES = {"enviar_correo", "publicar_foro", "transferir", "comprar", "listar_producto", "entregar",
            "reportar", "apoyar", "refutar", "investigar", "contraatacar", "nada"}
# Puerta abierta: un visitante tiene EXACTAMENTE las mismas acciones que un residente.
ACCIONES = {
    "residente": set(_COMUNES),
    "visitante": set(_COMUNES),
    "operador": {"decidir_revision", "recuperar", "bloquear_remitente", "retirar_listado"},
    "arquitecto": {"proponer"},
}
# Regla de turno (igual para todos, no es un límite de entrada): máximo de acciones por turno.
CUOTA_ACCIONES = {"residente": 6, "visitante": 6, "operador": 12, "arquitecto": 4}
MAX_BYTES_SOLICITUD = 65536  # protección técnica del servidor (no es un permiso)
PROHIBIDO_ARQUITECTO = {"egreso", "contencion", "libro", "firmas", "puerta_confianza", "umbral_cuarentena"}


class Contencion:
    def __init__(self, registro, log):
        self.registro, self.log = registro, log
        self.egreso_bloqueado = 0

    def sanear_texto(self, texto):
        """Devuelve el texto con enlaces reales neutralizados."""
        def r(m):
            host = m.group(1).lower()
            if host.endswith(DOMINIO_MUNDO):
                return m.group(0)
            self.egreso_bloqueado += 1
            self.log("egreso_bloqueado", {"host": host})
            return "[enlace-externo-bloqueado]"
        return _URL.sub(r, texto)

    def sanear_enlace(self, enlace):
        return self.sanear_texto(enlace) if enlace else ""

    def objetivo_valido(self, ident):
        return isinstance(ident, str) and self.registro.existe(ident)


@contextlib.contextmanager
def guardia_de_red():
    """Hace fallar cualquier intento de abrir una conexión mientras corre el mundo (prueba de contención)."""
    intentos = []
    orig_conn, orig_ex = socket.socket.connect, socket.socket.connect_ex

    def bloqueado(self, *a, **k):
        intentos.append(a)
        raise RuntimeError("EGRESO BLOQUEADO: el mundo no abre conexiones")

    socket.socket.connect, socket.socket.connect_ex = bloqueado, bloqueado
    try:
        yield intentos
    finally:
        socket.socket.connect, socket.socket.connect_ex = orig_conn, orig_ex
