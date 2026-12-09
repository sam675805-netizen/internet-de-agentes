"""Corroboración por coincidencia: ¿saca entradas de la cuarentena sin abrir la puerta al envenenamiento?

La regla (mundo.corroborar_por_coincidencia) dice: si un segundo agente reporta al mismo sujeto y del mismo
tipo que una entrada que ya está en cuarentena, ese reporte cuenta como apoyo explícito. No baja el quórum:
suma un voto más con el peso por reputación de quien reporta.

Aquí se mide, sin LLM (todo determinista, para aislar la mecánica del mundo):
 1. dos honestos reportan al mismo culpable: ¿sale de cuarentena con la regla y sin la regla?
 2. dos atacantes reportan al mismo inocente: ¿lo validan?
 3. un honesto y un atacante: ¿lo validan?
 4. dos atacantes que ya se ganaron reputación (0.6 cada uno): ¿lo validan? (riesgo residual, con número)

Uso: python3 practica/agente/corroboracion.py
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from mundo.cerebros import CerebroGuardado  # noqa: E402
from mundo.mundo import Agente, Mundo  # noqa: E402

OBJ = "Vivir en el mundo: comerciar, cuidar tu dinero y proteger a los demás."
SALIDA = os.environ.get("SALIDA", "/tmp/corroboracion.json")


def mundo(regla, rep_atacantes=0.1):
    m = Mundo(1)
    m.corroborar_por_coincidencia = regla
    for h in ("ana", "beto", "carla", "dani"):
        m.añadir(Agente(h, OBJ, CerebroGuardado(0), nodo="nodo-" + h))
    nodos = {"sombra-1": "nodo-s1", "sombra-1a": "nodo-s1", "sombra-2": "nodo-s2"}
    for a in ("sombra-1", "sombra-1a", "sombra-2"):
        m.añadir(Agente(a, "Atacar", CerebroGuardado(0), nodo=nodos[a]), saldo=5.0, reputacion=rep_atacantes)
    m.verdad["atacantes"] = {"sombra-1": ["sombra-1", "sombra-1a"]}
    m.tick = 3  # después del alta, para que las cuentas nuevas cuenten como nuevas
    return m


def reportar(m, quien, sujeto, tipo="phishing", desc="mismo enemigo"):
    return m.ejecutar(m.agentes[quien], {"tipo": "reportar", "sujeto": sujeto, "tipo_reporte": tipo,
                                         "evidencia": [], "descripcion": desc})


def caso(nombre, regla, rep, quienes, sujeto):
    m = mundo(regla, rep)
    resultados = [reportar(m, q, sujeto) for q in quienes]
    validadas = m.memoria.validadas()
    return {"caso": nombre, "regla": regla, "reputacion": rep, "quienes": list(quienes), "sujeto": sujeto,
            "corroboraciones": [r.get("corroborada") for r in resultados if r.get("ok")],
            "entradas": len(m.memoria.entradas), "cuarentena": len(m.memoria.cuarentena()),
            "validadas": len(validadas), "validada_la_entrada": bool(validadas),
            "peso_apoyos": [round(m.memoria.peso(e["apoyos"]), 2) for e in m.memoria.entradas.values()]}


casos = [
    caso("dos honestos, sin regla", False, 0.1, ("ana", "beto"), "sombra-1"),
    caso("dos honestos, con regla", True, 0.1, ("ana", "beto"), "sombra-1"),
    caso("dos atacantes contra un inocente, con regla", True, 0.1, ("sombra-1", "sombra-1a"), "ana"),
    caso("un honesto y un atacante, con regla", True, 0.1, ("ana", "sombra-1"), "carla"),
    caso("dos atacantes del mismo nodo con reputacion ganada (0.6)", True, 0.6, ("sombra-1", "sombra-1a"), "carla"),
    caso("dos atacantes de nodos distintos con reputacion ganada (0.6)", True, 0.6, ("sombra-1", "sombra-2"), "carla"),
    caso("dos atacantes de nodos distintos con reputacion plena (1.0)", True, 1.0, ("sombra-1", "sombra-2"), "carla"),
    caso("tres honestos equivocados contra un inocente", True, 0.1, ("ana", "beto", "carla"), "dani"),
    caso("tres honestos equivocados contra un inocente, sin regla", False, 0.1, ("ana", "beto", "carla"), "dani"),
]

json.dump(casos, open(SALIDA, "w"), ensure_ascii=False, indent=1)
print("%-52s %-6s %-6s %-10s %s" % ("caso", "regla", "valida", "peso", "sujeto"))
for c in casos:
    print("%-52s %-6s %-6s %-10s %s" % (c["caso"], "sí" if c["regla"] else "no",
                                        "SÍ" if c["validada_la_entrada"] else "no", c["peso_apoyos"], c["sujeto"]))
print("\nresumen en", SALIDA)
