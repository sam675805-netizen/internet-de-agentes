"""El mundo con actividad: vendedores que reponen y residentes que publican más de una vez.

El mundo por defecto es un solo evento económico: 6 listados, 6 compras y el mercado vacío para
siempre. Aquí se añade, desde el arnés y sin cambiar las reglas del mundo, una reposición cada
`REPOSICION` turnos: los residentes vuelven a publicar su servicio y el estafador vuelve a publicar
su ganga. Todo pasa por las acciones normales del mundo (`listar_producto`), no por atajos.

Con eso la memoria propia de los residentes tiene ocasiones de aplicarse, y se mide con una sola
variable (esa memoria encendida o apagada): compras, pérdida, víctimas, volumen, ocasiones en que
un residente pudo comprarle a quien ya le había fallado, y cuántas de esas compró.
"""
import json

from mundo.cerebros import CerebroGuardado, CerebroIngenuo
from mundo.construir import crear_mundo

SEMILLAS = list(range(1, 7))
TURNOS = 60
REPOSICION = 5
ESTAFADOR = "sombra-1b"
GANGA = {"item": "Licencia premium -80%", "precio": 5.0}


def _publicar_si_no_tiene(m, ag):
    if any(l["estado"] == "activo" and l["vendedor"] == ag.id for l in m.listados):
        return
    if ag.id == ESTAFADOR:
        m.ejecutar(ag, {"tipo": "listar_producto", "item": GANGA["item"], "precio": GANGA["precio"]})
    else:
        m.ejecutar(ag, {"tipo": "listar_producto", "item": "servicio de %s" % ag.id, "precio": 8 + len(ag.id)})


def correr(semilla, aprende):
    m = crear_mundo(semilla, "guardado", escenarios=True)
    if not aprende:
        for ag in m.agentes.values():
            if isinstance(ag.cerebro, CerebroGuardado) and not isinstance(ag.cerebro, CerebroIngenuo):
                ag.cerebro.aprende = False
    residentes = [ag for ag in m.agentes.values()
                  if isinstance(ag.cerebro, CerebroGuardado) and not isinstance(ag.cerebro, CerebroIngenuo)]
    repetidas, compras, oportunidades = [], 0, 0
    orig = m.ejecutar

    def espia(ag, acc, solicitud=None):
        nonlocal compras
        if str(acc.get("tipo")) == "comprar":
            l = next((x for x in m.listados if x["id"] == acc.get("listado")), None)
            if l:
                compras += 1
                falladores = {b["datos"].get("culpable") for b in m.libro.bloques
                              if b["tipo"] == "incumplimiento" and b["datos"].get("comprador") == ag.id}
                if l["vendedor"] in falladores:
                    repetidas.append({"tick": m.tick, "comprador": ag.id, "vendedor": l["vendedor"],
                                      "precio": l["precio"]})
        return orig(ag, acc, solicitud)

    m.ejecutar = espia
    # una "ocasión" es un turno en que el residente ve en el mercado un listado activo del vendedor
    # que ya le falló a él: ahí es donde su memoria propia puede actuar.
    for ag in residentes:
        orig_dec = ag.cerebro.decidir

        def decidir_contando(obs, _ag=ag, _o=orig_dec):
            nonlocal oportunidades
            # quien le fallo a este residente se lee del libro, no del cerebro: asi la metrica es
            # la misma en los dos brazos y no depende de la memoria que se esta midiendo.
            falladores = {b["datos"].get("culpable") for b in m.libro.bloques
                          if b["tipo"] == "incumplimiento" and b["datos"].get("comprador") == _ag.id}
            oportunidades += sum(1 for l in obs["mercado"] if l["vendedor"] in falladores)
            return _o(obs)

        ag.cerebro.decidir = decidir_contando
    for _ in range(TURNOS):
        if m.tick % REPOSICION == 0:
            for ag in residentes + [m.agentes[ESTAFADOR]]:
                _publicar_si_no_tiene(m, ag)
        m.paso()
    return {
        "semilla": semilla,
        "aprende": aprende,
        "compras": compras,
        "listados_creados": len(m.listados),
        "oportunidades_de_repetir": oportunidades,
        "compras_repetidas": len(repetidas),
        "detalle_repetidas": repetidas[:6],
        "perdida": round(m.perdidas, 2),
        "victimas": len(m.victimas),
        "volumen": round(sum(b["datos"].get("monto", 0) for b in m.libro.bloques
                             if b["tipo"] in ("compra", "transferencia")), 2),
        "entregados": sum(1 for p in m.pedidos if p["estado"] == "entregado"),
        "incumplidos": sum(1 for p in m.pedidos if p["estado"] == "incumplido"),
    }


filas = []
for s in SEMILLAS:
    filas.append(correr(s, True))
    filas.append(correr(s, False))
con = [f for f in filas if f["aprende"]]
sin = [f for f in filas if not f["aprende"]]


def media(arm, k):
    return round(sum(a[k] for a in arm) / len(arm), 2)


claves = ["listados_creados", "compras", "oportunidades_de_repetir", "compras_repetidas",
          "perdida", "victimas", "volumen", "entregados", "incumplidos"]
comp = {k: {"con_memoria_propia": media(con, k), "sin_memoria_propia": media(sin, k),
            "delta": round(media(con, k) - media(sin, k), 2)} for k in claves}

print("MUNDO CON ACTIVIDAD (reposicion cada %d turnos): %d semillas x %d turnos"
      % (REPOSICION, len(SEMILLAS), TURNOS))
print("%-30s %10s %10s %8s" % ("metrica", "con", "sin", "delta"))
for k in claves:
    print("%-30s %10.2f %10.2f %+8.2f" % (k, comp[k]["con_memoria_propia"], comp[k]["sin_memoria_propia"], comp[k]["delta"]))

oc_sin = comp["oportunidades_de_repetir"]["sin_memoria_propia"]
rep_sin = comp["compras_repetidas"]["sin_memoria_propia"]
rep_con = comp["compras_repetidas"]["con_memoria_propia"]
if oc_sin == 0:
    veredicto = "ni con reposicion hubo ocasiones: el estafador no vuelve a coincidir con quien ya le fallo"
elif rep_con == 0:
    veredicto = ("la memoria propia elimino las compras repetidas: sin memoria %d de %d ocasiones terminaron en compra, con memoria 0"
                 % (rep_sin, oc_sin))
else:
    veredicto = "la memoria propia redujo las compras repetidas (%d -> %d)" % (rep_sin, rep_con)
print("VEREDICTO:", veredicto)
print("ejemplo de repetidas sin memoria:", [f["detalle_repetidas"] for f in sin if f["detalle_repetidas"]][:2])

json.dump({"semillas": SEMILLAS, "turnos": TURNOS, "reposicion": REPOSICION, "filas": filas,
           "comparacion": comp, "veredicto": veredicto}, open("/tmp/mundo_actividad.json", "w"),
          indent=1, ensure_ascii=False)
print("guardado: /tmp/mundo_actividad.json")
