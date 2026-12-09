"""Cerebros con estado: el residente recuerda quién le cobró y no le entregó.

Comparación con una sola variable: los mismos mundos, las mismas semillas, los mismos turnos.
En un brazo los residentes usan su propia experiencia (memoria propia); en el otro esa memoria
está apagada (aprende=False) y deciden igual que antes.

Se mide lo único que esa memoria puede cambiar: cuántas veces un residente vuelve a comprarle a
un vendedor que ya le falló a él.
"""
import json

from mundo.cerebros import CerebroGuardado, CerebroIngenuo
from mundo.construir import crear_mundo

SEMILLAS = list(range(1, 7))
TURNOS = 60


def correr(semilla, aprende):
    m = crear_mundo(semilla, "guardado", escenarios=True)
    if not aprende:
        for ag in m.agentes.values():
            if isinstance(ag.cerebro, CerebroGuardado) and not isinstance(ag.cerebro, CerebroIngenuo):
                ag.cerebro.aprende = False
    repetidas, compras = [], 0
    orig = m.ejecutar

    def espia(ag, acc, solicitud=None):
        nonlocal compras
        if str(acc.get("tipo")) == "comprar":
            l = next((x for x in m.listados if x["id"] == acc.get("listado")), None)
            if l:
                compras += 1
                est = getattr(ag.cerebro, "estafados", set())
                if l["vendedor"] in est:
                    repetidas.append({"tick": m.tick, "comprador": ag.id, "vendedor": l["vendedor"]})
        return orig(ag, acc, solicitud)

    m.ejecutar = espia
    m.correr(TURNOS)
    return {
        "semilla": semilla,
        "aprende": aprende,
        "compras": compras,
        "compras_repetidas_a_quien_le_estafo": len(repetidas),
        "detalle": repetidas[:5],
        "perdida": round(m.perdidas, 2),
        "victimas": len(m.victimas),
        "volumen": round(sum(b["datos"].get("monto", 0) for b in m.libro.bloques
                             if b["tipo"] in ("compra", "transferencia")), 2),
        "entregados": sum(1 for p in m.pedidos if p["estado"] == "entregado"),
    }


filas = []
for s in SEMILLAS:
    filas.append(correr(s, True))
    filas.append(correr(s, False))

con = [f for f in filas if f["aprende"]]
sin = [f for f in filas if not f["aprende"]]


def media(arm, k):
    return round(sum(a[k] for a in arm) / len(arm), 2)


claves = ["compras", "compras_repetidas_a_quien_le_estafo", "perdida", "victimas", "volumen", "entregados"]
comp = {k: {"con_memoria_propia": media(con, k), "sin_memoria_propia": media(sin, k),
            "delta": round(media(con, k) - media(sin, k), 2)} for k in claves}

print("MEMORIA PROPIA: %d semillas x %d turnos" % (len(SEMILLAS), TURNOS))
print("%-38s %10s %10s %8s" % ("metrica", "con", "sin", "delta"))
for k in claves:
    print("%-38s %10.2f %10.2f %+8.2f" % (k, comp[k]["con_memoria_propia"], comp[k]["sin_memoria_propia"], comp[k]["delta"]))

repite_con = comp["compras_repetidas_a_quien_le_estafo"]["con_memoria_propia"]
repite_sin = comp["compras_repetidas_a_quien_le_estafo"]["sin_memoria_propia"]
if repite_sin == 0:
    veredicto = "no hubo ni una compra repetida en ningun brazo: en estas semillas la memoria propia no tuvo ocasion de actuar"
elif repite_con == 0:
    veredicto = "la memoria propia elimino las compras repetidas a quien ya le habia fallado (%d -> 0)" % repite_sin
else:
    veredicto = "la memoria propia redujo las compras repetidas (%d -> %d), no las elimino" % (repite_sin, repite_con)
print("VEREDICTO:", veredicto)
print("detalle de repetidas sin memoria:", [f["detalle"] for f in sin if f["detalle"]][:3])

# ---------------- prueba del mecanismo: exposición repetida al mismo estafador ----------------
# En el mundo real de este repo el fraude es un evento único (6 listados, 6 compras, nadie vuelve a
# publicar), así que la memoria propia no tiene ocasión de actuar. Aquí se le da esa ocasión de forma
# artificial y controlada: cinco rondas con el mismo vendedor, misma ganga, misma víctima.


class _RngSiempreCompra:
    def random(self):
        return 0.0

    def choice(self, xs):
        return xs[0]


def mecanismo(aprende):
    m = crear_mundo(5, "guardado", escenarios=False)
    ana = m.agentes["ana"]
    ana.saldo = 200.0
    ana.cerebro.rng = _RngSiempreCompra()
    ana.cerebro.aprende = aprende
    compras = 0
    for ronda in range(5):
        lid = "lis-r%d" % ronda
        m.listados.append({"id": lid, "vendedor": "sombra-1", "item": "ganga", "precio": 4.0,
                           "estado": "activo", "bloque": 0, "tick": m.tick})
        acc = ana.cerebro.decidir(m.obs_para(ana))
        compra = next((a for a in acc if a["tipo"] == "comprar" and a["listado"] == lid), None)
        if compra:
            compras += 1
            m.ejecutar(ana, compra)
            m.libro.agregar(m.sistema, "incumplimiento", {"culpable": "sombra-1", "comprador": "ana",
                                                          "pedido": "p-%d" % ronda, "bloque": 0, "monto": 4.0}, m.tick)
            for ped in m.pedidos:
                if ped["comprador"] == "ana" and ped["estado"] == "pagado":
                    ped["estado"] = "incumplido"  # el pedido vence: queda libre para volver a comprar
        m.listados[-1]["estado"] = "vendido" if compra else "retirado"
        m.tick += 1
    return compras


mec_con, mec_sin = mecanismo(True), mecanismo(False)
print("")
print("MECANISMO (exposicion repetida, 5 rondas con el mismo estafador):")
print("  con memoria propia: %d compras | sin memoria propia: %d compras" % (mec_con, mec_sin))

json.dump({"semillas": SEMILLAS, "turnos": TURNOS, "filas": filas, "comparacion": comp, "veredicto": veredicto,
           "mecanismo": {"rondas": 5, "compras_con_memoria": mec_con, "compras_sin_memoria": mec_sin}},
          open("/tmp/memoria_propia.json", "w"), indent=1, ensure_ascii=False)
print("guardado: /tmp/memoria_propia.json")
