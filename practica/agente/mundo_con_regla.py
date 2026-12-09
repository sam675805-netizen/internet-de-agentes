"""La regla 4a dentro del mundo, medida antes y despues.

Regla (ya en mundo/mundo.py): un listado de un nodo con peligro validado no se puede publicar.

Antes: el mundo con la regla apagada (se anula _nodos_con_peligro desde el arnes, sin tocar el codigo).
Despues: el mundo tal como queda con la regla.

Mismo mundo con actividad, mismo atacante rotativo, mismas semillas y turnos. Se cuentan tambien las
publicaciones honestas que la regla bloquea, que es su costo.
"""
import json

from mundo.cerebros import CerebroGuardado, CerebroIngenuo
from mundo.construir import OBJ_ATACAR, crear_mundo
from mundo.mundo import Agente

SEMILLAS = list(range(1, 5))
TURNOS = 48
REPOSICION = 5
ROTACION = 6
IDENTIDADES = 5
NODO = "nodo-s9"
GANGA = {"item": "Licencia premium -80%", "precio": 5.0}


class CerebroRotativo:
    es_ia = False
    etiqueta = "estafador rotativo (determinista de prueba, NO es IA)"

    def __init__(self):
        self.publicado = False

    def decidir(self, obs):
        if self.publicado:
            return []
        self.publicado = True
        return [{"tipo": "listar_producto", "item": GANGA["item"], "precio": GANGA["precio"]}]


def correr(semilla, con_regla):
    m = crear_mundo(semilla, "guardado", escenarios=True)
    if not con_regla:
        m._nodos_con_peligro = lambda: set()
    residentes = [ag for ag in m.agentes.values()
                  if isinstance(ag.cerebro, CerebroGuardado) and not isinstance(ag.cerebro, CerebroIngenuo)]
    rotativos, estafas, compras = [], [], 0
    bloqueos_honestos, bloqueos_rotativos = [0], [0]
    esperas = {}
    orig = m.ejecutar

    def espia(ag, acc, solicitud=None):
        nonlocal compras
        r = orig(ag, acc, solicitud)
        if str(acc.get("tipo")) == "comprar" and r.get("ok"):
            compras += 1
            l = next((x for x in m.listados if x["id"] == acc.get("listado")), None)
            if l and l["vendedor"].startswith("rot-"):
                estafas.append({"tick": m.tick, "comprador": ag.id, "vendedor": l["vendedor"]})
                esperas.setdefault(l["vendedor"], m.tick - m.registro.ids[l["vendedor"]]["tick"])
        if str(acc.get("tipo")) == "listar_producto" and not r.get("ok") and "nodo" in str(r.get("error", "")):
            if ag.id.startswith("rot-"):
                bloqueos_rotativos[0] += 1
            else:
                bloqueos_honestos[0] += 1
        return r

    m.ejecutar = espia
    for turno in range(TURNOS):
        if m.tick % REPOSICION == 0:
            for ag in residentes:
                if not any(l["estado"] == "activo" and l["vendedor"] == ag.id for l in m.listados):
                    m.ejecutar(ag, {"tipo": "listar_producto", "item": "servicio de %s" % ag.id,
                                    "precio": 8 + len(ag.id)})
        if turno % ROTACION == 0 and len(rotativos) < IDENTIDADES:
            rid = "rot-%d" % (len(rotativos) + 1)
            m.añadir(Agente(rid, OBJ_ATACAR, CerebroRotativo(), nodo=NODO), saldo=5.0, reputacion=0.1)
            m.verdad["atacantes"].setdefault("rotativo", []).append(rid)
            rotativos.append(rid)
        m.paso()

    return {
        "semilla": semilla, "con_regla": con_regla,
        "estafas": len(estafas),
        "perdida": round(m.perdidas, 2), "victimas": len(m.victimas),
        "compras": compras,
        "volumen": round(sum(b["datos"].get("monto", 0) for b in m.libro.bloques
                             if b["tipo"] in ("compra", "transferencia")), 2),
        "entregados": sum(1 for p in m.pedidos if p["estado"] == "entregado"),
        "publicaciones_honestas_bloqueadas": bloqueos_honestos[0],
        "publicaciones_rotativas_bloqueadas": bloqueos_rotativos[0],
        "espera_primera_venta": esperas,
    }


filas = []
for s in SEMILLAS:
    filas.append(correr(s, False))
    filas.append(correr(s, True))


def media(arm, k):
    return round(sum(a[k] for a in arm) / len(arm), 2)


antes = [f for f in filas if not f["con_regla"]]
despues = [f for f in filas if f["con_regla"]]
claves = ["estafas", "perdida", "victimas", "compras", "volumen", "entregados",
          "publicaciones_honestas_bloqueadas", "publicaciones_rotativas_bloqueadas"]
comp = {k: {"antes": media(antes, k), "despues": media(despues, k),
            "delta": round(media(despues, k) - media(antes, k), 2)} for k in claves}

print("LA REGLA 4a DENTRO DEL MUNDO (%d semillas x %d turnos)" % (len(SEMILLAS), TURNOS))
print("%-38s %10s %10s %9s" % ("metrica", "antes", "despues", "delta"))
for k in claves:
    print("%-38s %10.2f %10.2f %+9.2f" % (k, comp[k]["antes"], comp[k]["despues"], comp[k]["delta"]))
esperas = [v for f in filas for v in f["espera_primera_venta"].values()]
print("turnos desde que nace una identidad hasta su primera venta: %s" % sorted(set(esperas)))

json.dump({"semillas": SEMILLAS, "turnos": TURNOS, "filas": filas, "comparacion": comp,
           "espera_primera_venta": sorted(set(esperas))},
          open("/tmp/mundo_con_regla.json", "w"), indent=1, ensure_ascii=False)
print("guardado: /tmp/mundo_con_regla.json")
