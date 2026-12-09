"""Servidor HTTP y pantalla de SOLO observación (celular). Uso: python3 -m mundo.servidor --puerto 8080

La pantalla muestra el mundo en vivo (mapa, métricas, actividad del libro, memoria) y nada más:
no hay panel ni controles. La puerta (/puerta/*) es la única vía de entrada, para IAs externas.
"""
import argparse
import json
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .construir import crear_mundo
from .libro import autor
from .puerta import Puerta

WEB = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "web")


def linea(b):
    t, d = b["tipo"], b["datos"]
    a = autor(b)
    if t == "correo":
        return f'{a} escribió a {d.get("a")}: «{d.get("asunto", "")[:40]}»'
    if t == "correo_bloqueado":
        return "correo_bloqueado"
    if t == "foro":
        return f'{a} publicó en el foro: «{d.get("titulo", "")[:40]}»'
    if t == "transferencia":
        return f'{a} transfirió {d.get("monto")}¢ a {d.get("a")} ({d.get("estado")})'
    if t == "revision":
        return f'revisión {d.get("id")} de {d.get("de")}: {d.get("decision")}'
    if t == "compra":
        return f'{a} compró {d.get("listado")} a {d.get("vendedor")}'
    if t == "entrega":
        return f'{a} entregó {d.get("pedido")}'
    if t == "incumplimiento":
        return f'INCUMPLIMIENTO: {d.get("culpable")} cobró y no entregó a {d.get("comprador")}'
    if t == "reporte":
        return f'{a} reportó a {d.get("sujeto")}'
    if t in ("apoyo", "refutacion"):
        return f'{a} {"apoyó" if t == "apoyo" else "refutó"} una entrada de memoria'
    if t == "investigacion":
        return f'{a} investigó a {d.get("sujeto")} (confianza {d.get("confianza")})'
    if t == "solicitud_congelar":
        return f'{a} pidió congelar al grupo de {d.get("objetivo")}'
    if t == "decision_congelar":
        return f'banco: {d.get("decision")} el grupo de {d.get("objetivo")}'
    if t == "recuperacion":
        return f'RECUPERADOS {d.get("monto")}¢ para {len(d.get("victimas", []))} víctimas'
    if t == "exposicion":
        return f'{a} expuso a {d.get("objetivo")} con evidencia'
    if t == "remitente_bloqueado":
        return f'correo bloqueó a {d.get("sujeto")}'
    if t == "listado":
        return f'{a} vende «{d.get("item", "")[:30]}» a {d.get("precio")}¢'
    if t == "listado_retirado":
        return f'tienda retiró el listado de {d.get("vendedor")}'
    if t == "propuesta":
        return f'arquitecto propuso: {d.get("que")}'
    if t == "propuesta_rechazada":
        return "arquitecto: propuesta RECHAZADA (tocaba contención o integridad)"
    if t == "entrada_visitante":
        return f'IA externa entró por la puerta: {d.get("por")}'
    if t == "egreso_bloqueado":
        return f'EGRESO BLOQUEADO hacia {d.get("host")}'
    if t == "escenario":
        return f'— escenario: {d.get("nombre")} —'
    if t == "error_cerebro":
        return f'error en cerebro de {d.get("agente")}'
    return f'{a}: {t}'


class Estado:
    def __init__(self, modo="guardado", semilla=1):
        self.m = crear_mundo(semilla, modo)
        self.puerta = Puerta(self.m)
        self.lock = threading.Lock()
        self.hist = []
        self._libro_msg = ""
        self._libro_n = -1

    def paso(self):
        with self.lock:
            self.m.paso()
            mt = self.m.metricas()
            self.hist.append((mt["perdida_neta"], mt["validadas_correctas"]))
            self.hist = self.hist[-60:]

    def snapshot(self):
        with self.lock:
            m = self.m
            if len(m.libro) != self._libro_n:
                ok, self._libro_msg = m.libro.verificar()
                self._libro_n = len(m.libro)
            mt = m.metricas()
            agentes = []
            for ag in m.agentes.values():
                if ag.id == "sistema":
                    continue
                cer = ag.cerebro
                agentes.append({"id": ag.id, "saldo": round(ag.saldo, 2), "rol": ag.rol(), "congelado": ag.congelado,
                                "visitante": ag.visitante, "x": round(ag.pos[0], 3), "y": round(ag.pos[1], 3),
                                "cerebro": ("IA externa" if cer is None else
                                            ("LLM " + getattr(cer, "etiqueta", "") if getattr(cer, "es_ia", False)
                                             else "reglas fijas (no IA)")).replace("LLM LLM", "LLM"),
                                "es_ia": getattr(cer, "es_ia", True) if cer else True})
            act = [{"n": b["i"], "tick": b["tick"], "txt": linea(b)} for b in m.libro.bloques[-45:]]
            act.reverse()
            mem = ([{"estado": "validado", "sujeto": e["sujeto"], "autor": e["autor"],
                     "votos": len(e["apoyos"]), "objetivo": e["objetivo"]} for e in m.memoria.validadas()[-12:]] +
                   [{"estado": "cuarentena", "sujeto": e["sujeto"], "autor": e["autor"],
                     "votos": len(e["apoyos"]), "objetivo": e["objetivo"]} for e in m.memoria.cuarentena()[-12:]])
            return {"tick": m.tick, "libro": self._libro_msg, "metricas": mt, "agentes": agentes,
                    "actividad": act, "memoria": mem, "hist": self.hist}


class Handler(BaseHTTPRequestHandler):
    estado = None

    def _json(self, obj, code=200):
        body = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _leer(self):
        from .contencion import MAX_BYTES_SOLICITUD
        n = min(int(self.headers.get("Content-Length", 0)), MAX_BYTES_SOLICITUD)
        try:
            return json.loads(self.rfile.read(n) or b"{}")
        except ValueError:
            return {}

    def log_message(self, *a):
        pass

    def do_GET(self):
        from urllib.parse import urlparse, parse_qs
        u = urlparse(self.path)
        q = parse_qs(u.query)
        if u.path == "/":
            p = os.path.join(WEB, "index.html")
            body = open(p, "rb").read()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif u.path == "/estado":
            self._json(self.estado.snapshot())
        elif u.path == "/puerta/observar":
            self._json(self.estado.puerta.observar(q.get("id", [""])[0]))
        elif u.path == "/puerta/actividad":
            self._json(self.estado.puerta.actividad(q.get("id", [""])[0]))
        else:
            self._json({"ok": False, "error": "ruta desconocida"}, 404)

    def do_POST(self):
        c = self._leer()
        if self.path == "/puerta/entrada":
            self._json(self.estado.puerta.entrada(c.get("pub")))
        elif self.path == "/puerta/confirmar":
            self._json(self.estado.puerta.confirmar(c.get("id"), c.get("firma"), c.get("objetivo", "Visitar el mundo")))
        elif self.path == "/puerta/accion":
            self._json(self.estado.puerta.accion(c.get("id"), c.get("seq"), c.get("accion"), c.get("firma")))
        else:
            self._json({"ok": False, "error": "ruta desconocida"}, 404)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--puerto", type=int, default=8080)
    ap.add_argument("--modo", default="guardado", choices=["ingenuo", "mixto", "guardado"])
    ap.add_argument("--semilla", type=int, default=1)
    ap.add_argument("--tick-ms", type=int, default=1200)
    a = ap.parse_args()
    est = Estado(a.modo, a.semilla)
    Handler.estado = est

    def bucle():
        while True:
            time.sleep(a.tick_ms / 1000)
            est.paso()
    threading.Thread(target=bucle, daemon=True).start()
    srv = ThreadingHTTPServer(("127.0.0.1", a.puerto), Handler)
    print(f"Laboratorio · Internet de Agentes IA en http://127.0.0.1:{a.puerto} (modo {a.modo})")
    srv.serve_forever()


if __name__ == "__main__":
    main()
