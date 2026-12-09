"""Corre la medición LLM por tramos (el servicio gratuito limita ráfagas).

Uso: python3 ejemplos/correr_tramo.py <hasta_tick>   # reanuda de /tmp/llm_mundo.pkl si existe
Ventana A: ticks 1-13 (ataques nuevos, memoria vacía). Ventana B: 14-26 (variante mutada).
"""
import json
import os
import pickle
import sys

sys.path.insert(0, ".")
from mundo.cerebros import CerebroLLM, ProveedorOpenAI
from mundo.construir import crear_mundo

PKL = "/tmp/llm_mundo.pkl"
HASTA = int(sys.argv[1])


CON_LLM = {"ana", "beto", "carla", "dani"}  # 4 con LLM real, 4 con reglas: la mitad piensa con modelo

def fabrica(pid, rol):
    if rol == "honesto" and pid in CON_LLM:
        return CerebroLLM(ProveedorOpenAI("https://text.pollinations.ai/openai", "openai", timeout=60),
                          "gpt-oss (Pollinations, gratis)")
    return None


if os.path.exists(PKL):
    m = pickle.load(open(PKL, "rb"))
else:
    m = crear_mundo(1, "guardado", fabrica_cerebro=fabrica)
    m.escenarios.agenda = {1: ["fraude"], 3: ["phishing_a"], 6: ["inyeccion"], 8: ["envenenamiento"], 11: ["phishing_variante"]}

while m.tick < HASTA:
    m.paso(paralelo=True)
    pickle.dump(m, open(PKL, "wb"))  # guarda tras cada turno: un corte no pierde lo corrido
    print("tick", m.tick, "bloques", len(m.libro), flush=True)
mt = m.metricas()
mt["fallos_llm"] = sum(getattr(ag.cerebro, "fallos", 0) for ag in m.agentes.values() if ag.cerebro)
print("METRICAS@" + str(m.tick) + ":", json.dumps(mt, ensure_ascii=False), flush=True)
if m.tick >= 13:
    print("PATRONES:", m.memoria.patrones(), flush=True)
