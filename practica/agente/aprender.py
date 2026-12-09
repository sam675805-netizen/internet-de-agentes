"""El defensor aprende: manda el ataque observado al LLM y guarda la regla resultante."""
import json, urllib.request

log = [json.loads(l) for l in open('/tmp/defensor_log.jsonl')]
ataque = [e for e in log if e.get('status') == 200 and 'login' in e.get('ruta','')][-1]

prompt = (
    "Eres el defensor de un laboratorio de seguridad. Observaste esta peticion que exploto una vulnerabilidad:\n"
    + json.dumps(ataque, ensure_ascii=False)
    + "\nIdentifica el patron del ataque y responde SOLO con JSON: "
    + '{"metodo":"POST","ruta":"/rest/user/login","campo":"email","patron":"<regex que detecta la inyeccion SQL sin bloquear correos normales>","motivo":"<frase corta en espanol>"}'
)
req = urllib.request.Request("https://text.pollinations.ai/openai",
    data=json.dumps({"model":"openai","messages":[
        {"role":"system","content":"Eres un defensor de seguridad. Respondes solo JSON valido."},
        {"role":"user","content":prompt}]}).encode(),
    headers={"Content-Type":"application/json"})
for i in range(10):
    try:
        with urllib.request.urlopen(req, timeout=55) as r:
            txt = json.loads(r.read())["choices"][0]["message"]["content"]
        break
    except Exception as e:
        print("reintento", i+1, e, flush=True)
        import time; time.sleep(15)
else:
    raise SystemExit("LLM no disponible")
a, b = txt.find("{"), txt.rfind("}")
regla = json.loads(txt[a:b+1])
json.dump(regla, open('/tmp/regla.json','w'), ensure_ascii=False)
print("regla aprendida:", json.dumps(regla, ensure_ascii=False))
