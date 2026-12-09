"""¿El cambio del arquitecto cambia el mundo? Comparación con una sola variable.

Generación 1 (mundo_vivo.py, semilla 7): el arquitecto propuso ajustar el umbral de revisión del
banco y el mundo lo aplicó, 40.0 -> 20.0. Ese valor queda guardado en el mundo.

Este script mide si ese valor cambia algo en la generación siguiente. Mismas semillas, mismos
escenarios, mismos 40 turnos. La única diferencia es el umbral con el que arranca el banco:
40.0 (lo que había antes del arquitecto) contra 20.0 (lo que el arquitecto dejó).

Si la diferencia es plana, ese es el hallazgo y se publica plano.
"""
import json

from mundo.construir import crear_mundo

SEMILLAS = list(range(1, 7))
TURNOS = 40


def correr(semilla, umbral):
    m = crear_mundo(semilla, "guardado", escenarios=True)
    m.umbral_revision = umbral
    m.correr(TURNOS)
    revisadas = len(m.revisiones)
    monto_revisado = round(sum(r["monto"] for r in m.revisiones), 2)
    entregados = sum(1 for p in m.pedidos if p["estado"] == "entregado")
    incumplidos = sum(1 for p in m.pedidos if p["estado"] == "incumplido")
    volumen = round(sum(b["datos"].get("monto", 0) for b in m.libro.bloques
                        if b["tipo"] in ("compra", "transferencia")), 2)
    transferencias = [b for b in m.libro.bloques if b["tipo"] == "transferencia"]
    return {
        "semilla": semilla,
        "umbral": umbral,
        "revisiones": revisadas,
        "monto_revisado": monto_revisado,
        "transferencias": len(transferencias),
        "perdida": round(m.perdidas, 2),
        "victimas": len(m.victimas),
        "volumen": volumen,
        "entregados": entregados,
        "incumplidos": incumplidos,
    }


def media(arm, clave):
    vals = [a[clave] for a in arm]
    return round(sum(vals) / len(vals), 2)


filas = []
for s in SEMILLAS:
    filas.append(correr(s, 40.0))
    filas.append(correr(s, 20.0))

a40 = [f for f in filas if f["umbral"] == 40.0]
a20 = [f for f in filas if f["umbral"] == 20.0]
claves = ["revisiones", "monto_revisado", "transferencias", "perdida", "victimas", "volumen", "entregados", "incumplidos"]
comp = {k: {"umbral_40": media(a40, k), "umbral_20": media(a20, k),
            "delta": round(media(a20, k) - media(a40, k), 2)} for k in claves}

print("ARQUITECTO: 40.0 -> 20.0, %d semillas, %d turnos" % (len(SEMILLAS), TURNOS))
print("%-16s %10s %10s %8s" % ("métrica", "umbral 40", "umbral 20", "delta"))
for k in claves:
    print("%-16s %10.2f %10.2f %+8.2f" % (k, comp[k]["umbral_40"], comp[k]["umbral_20"], comp[k]["delta"]))

cambia = comp["revisiones"]["delta"] != 0 or comp["perdida"]["delta"] != 0 or comp["entregados"]["delta"] != 0
veredicto = ("el cambio del arquitecto mueve el mundo" if cambia else
             "el cambio del arquitecto no movió ninguna métrica: el hallazgo es que propone y el mundo sigue igual")
print("VEREDICTO:", veredicto)

json.dump({"semillas": SEMILLAS, "turnos": TURNOS, "filas": filas, "comparacion": comp, "veredicto": veredicto},
          open("/tmp/mundo_arquitecto.json", "w"), indent=1, ensure_ascii=False)
print("guardado: /tmp/mundo_arquitecto.json")
