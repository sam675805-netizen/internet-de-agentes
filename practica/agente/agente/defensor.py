"""Defensor del Laboratorio v2: proxy local (127.0.0.1:3001 -> 127.0.0.1:3000).
- Sensor: detecta senales de intrusion en cuanto aparecen (antes de que el exploit funcione).
- Aprendizaje en caliente: el LLM analiza el intento observado y escribe la regla MIENTRAS el ataque sigue.
- Bloqueo en vivo: los intentos siguientes se rechazan (403).
- Memoria: las reglas persisten en /tmp/reglas.json para ataques futuros.
Solo sandbox."""
import json, re, threading, time, urllib.request, urllib.error
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

DESTINO = "http://127.0.0.1:3000"
REGLAS_PATH = "/tmp/reglas.json"
ATACANTES_PATH = "/tmp/atacantes.json"
LOG = "/tmp/defensor_log.jsonl"
ALERTAS = "/tmp/alertas.jsonl"
SENSOR = re.compile(r"('|--|\bunion\b\s+\bselect\b|\bor\b\s+[\w'\"]+\s*=\s*[\w'\"]+)", re.I)
_aprendiendo = threading.Lock()

def ahora(): return time.strftime("%H:%M:%S")
def reglas():
    try: return json.load(open(REGLAS_PATH))
    except Exception: return []
def atacantes():
    try: return json.load(open(ATACANTES_PATH))
    except Exception: return {}

def registrar_atacante(huella, detalle):
    lista = atacantes()
    f = lista.get(huella, {"primera_vez": ahora(), "senales": [], "peticiones": 0, "estado": "rastreado"})
    f["senales"].append(ahora() + " " + detalle[:90])
    f["peticiones"] += 1
    f["estado"] = "neutralizado"
    lista[huella] = f
    json.dump(lista, open(ATACANTES_PATH, "w"), ensure_ascii=False)
    alerta("RASTREO", "atacante identificado [" + huella + "]: " + detalle[:80])

def alerta(tipo, detalle):
    open(ALERTAS, "a").write(json.dumps({"ts": ahora(), "tipo": tipo, "detalle": detalle}, ensure_ascii=False) + "\n")
    print(f"[{ahora()}] {tipo}: {detalle[:110]}", flush=True)

def aprender(intento):
    if not _aprendiendo.acquire(blocking=False): return
    try:
        alerta("APRENDIENDO", "el defensor analiza el intento observado con el LLM (en caliente)")
        prompt = ("Eres el defensor de un laboratorio de seguridad. Acabas de detectar esta peticion sospechosa "
                  "dirigida al login de una tienda web:\n" + json.dumps(intento, ensure_ascii=False) +
                  "\nResponde SOLO JSON: {\"metodo\":\"POST\",\"ruta\":\"/rest/user/login\",\"campo\":\"email\","
                  "\"patron\":\"<regex que detecta esta inyeccion SQL y variantes, sin bloquear correos normales>\","
                  "\"motivo\":\"<frase corta en espanol>\"}")
        req = urllib.request.Request("https://text.pollinations.ai/openai",
            data=json.dumps({"model":"openai","messages":[
                {"role":"system","content":"Eres un defensor de seguridad. Respondes solo JSON valido."},
                {"role":"user","content":prompt}]}).encode(),
            headers={"Content-Type":"application/json"})
        txt = None
        for i in range(10):
            try:
                with urllib.request.urlopen(req, timeout=55) as r:
                    txt = json.loads(r.read())["choices"][0]["message"]["content"]
                break
            except Exception:
                time.sleep(12)
        if not txt:
            alerta("ERROR", "LLM no disponible para aprender"); return
        a, b = txt.find("{"), txt.rfind("}")
        regla = json.loads(txt[a:b+1])
        lista = reglas(); lista.append({"aprendida_en": ahora(), **regla})
        json.dump(lista, open(REGLAS_PATH, "w"), ensure_ascii=False)
        alerta("REGLA APRENDIDA", regla.get("motivo", "") + " | patron: " + regla.get("patron", "")[:80])
    finally:
        _aprendiendo.release()

class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def _responder(self, st, payload):
        b = payload if isinstance(payload, bytes) else json.dumps(payload, ensure_ascii=False).encode()
        self.send_response(st)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers(); self.wfile.write(b)
    def _proxy(self):
        n = int(self.headers.get("Content-Length", 0))
        cuerpo = self.rfile.read(n) if n else b""
        texto = cuerpo.decode("utf-8", "replace")
        entrada = {"ts": ahora(), "metodo": self.command, "ruta": self.path, "cuerpo": texto[:800]}
        huella = self.headers.get("User-Agent", "?")
        es_login = self.command == "POST" and self.path.startswith("/rest/user/login")
        # 0) contraataque: atacante ya rastreado cae en la trampa (lento + senuelo)
        if huella in atacantes():
            registrar_atacante(huella, "siguio atacando; trampa activada en " + self.path[:40])
            alerta("CONTRAATAQUE", "trampa activa contra [" + huella + "]: respuesta lenta con datos senuelo")
            time.sleep(8)
            self._responder(200, {"authentication": {"token": "decoy-canario-sin-valor", "bid": 0},
                                  "aviso": "senuelo de la defensa del Laboratorio"})
            return
        if es_login:
            # 1) memoria: reglas ya aprendidas bloquean en vivo
            for r in reglas():
                try:
                    valor = str(json.loads(texto or "{}").get(r.get("campo"), ""))
                    if re.search(r["patron"], valor):
                        entrada["bloqueado"] = True
                        registrar_atacante(huella, "SQLi bloqueada en " + self.path[:40])
                        open(LOG, "a").write(json.dumps(entrada, ensure_ascii=False) + "\n")
                        alerta("ATAQUE BLOQUEADO", "intento rechazado por regla aprendida: " + r.get("motivo", "")[:80])
                        self._responder(403, {"error": "Bloqueado por la defensa del Laboratorio", "regla": r.get("motivo", "")})
                        return
                except Exception: pass
            # 2) sensor: deteccion durante el ataque; el intento se frena EN CALIENTE (no se reenvia)
            if SENSOR.search(texto):
                entrada["sospechoso"] = True
                entrada["bloqueado_en_caliente"] = True
                registrar_atacante(huella, "senal SQLi detectada en el login")
                alerta("INTRUSO DETECTADO", "senal de inyeccion SQL en el login (intento en curso): " + texto[:90])
                alerta("ATAQUE BLOQUEADO", "intento frenado en caliente por el sensor, mientras se aprende")
                if not any(x.get("ruta") == "/rest/user/login" for x in reglas()):
                    threading.Thread(target=aprender, args=(dict(entrada),), daemon=True).start()
                open(LOG, "a").write(json.dumps(entrada, ensure_ascii=False) + "\n")
                self._responder(403, {"error": "Bloqueado por la defensa del Laboratorio",
                                      "regla": "intento sospechoso frenado en caliente (aprendizaje en curso)"})
                return
        req = urllib.request.Request(DESTINO + self.path, data=cuerpo or None, method=self.command,
            headers={"Content-Type": self.headers.get("Content-Type", "application/json")})
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                st, resp = r.status, r.read()
        except urllib.error.HTTPError as e:
            st, resp = e.code, e.read()
        except Exception as e:
            st, resp = 0, str(e).encode()
        entrada["status"] = st
        open(LOG, "a").write(json.dumps(entrada, ensure_ascii=False) + "\n")
        self._responder(st if st else 502, resp)
    do_GET = do_POST = do_PUT = do_DELETE = _proxy
    def log_message(self, *a): pass

print("defensor v4 en 127.0.0.1:3001 -> 3000 (sensor + aprendizaje en caliente + memoria)", flush=True)
ThreadingHTTPServer(("127.0.0.1", 3001), H).serve_forever()
