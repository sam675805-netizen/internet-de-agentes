"""El estafador que cambia de identidad: mismo nodo, misma firma, id nuevo.

Mundo con actividad (reposicion de listados cada 5 turnos) y un estafador que publica su ganga una
vez por identidad y nunca entrega. Cada 6 turnos reaparece con un id nuevo desde el mismo nodo.

Se miden tres configuraciones sobre el mismo mundo:
  - solo_colectiva: el residente usa la memoria colectiva y no su propia experiencia
  - solo_propia:    el residente usa lo que le paso a el y no la memoria colectiva
  - colectiva+propia: las dos

Numeros por configuracion: perdida, victimas, compras al reincidente, volumen. Y aparte: si el rastreo
por nodo alcanza a las identidades nuevas pese al cambio de id.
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
    """Publica la ganga una vez y nunca entrega. Determinista de prueba: NO es IA."""
    es_ia = False
    etiqueta = "estafador rotativo (determinista de prueba, NO es IA)"

    def __init__(self):
        self.publicado = False

    def decidir(self, obs):
        if self.publicado:
            return []
        self.publicado = True
        return [{"tipo": "listar_producto", "item": GANGA["item"], "precio": GANGA["precio"]}]


def configurar(m, colectiva, propia):
    for ag in m.agentes.values():
        if isinstance(ag.cerebro, CerebroGuardado) and not isinstance(ag.cerebro, CerebroIngenuo):
            ag.cerebro.usa_colectiva = colectiva
            ag.cerebro.aprende = propia


def correr(semilla, colectiva, propia):
    m = crear_mundo(semilla, "guardado", escenarios=True)
    configurar(m, colectiva, propia)
    residentes = [ag for ag in m.agentes.values()
                  if isinstance(ag.cerebro, CerebroGuardado) and not isinstance(ag.cerebro, CerebroIngenuo)]
    rotativos, estafas = [], []
    primera_estafa, primera_marca = {}, {}
    orig = m.ejecutar

    def espia(ag, acc, solicitud=None):
        r = orig(ag, acc, solicitud)
        if str(acc.get("tipo")) == "comprar":
            l = next((x for x in m.listados if x["id"] == acc.get("listado")), None)
            if l and l["vendedor"].startswith("rot-"):
                estafas.append({"tick": m.tick, "comprador": ag.id, "vendedor": l["vendedor"],
                                "precio": l["precio"]})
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
        marcados = {e["sujeto"] for e in m.memoria.validadas()}
        for rid in rotativos:
            if rid in marcados and rid not in primera_marca:
                primera_marca[rid] = m.tick
        for e in estafas:
            primera_estafa.setdefault(e["vendedor"], e["tick"])

    ultima = rotativos[-1]
    inv = m.rastreador.investigar(ultima)
    alcanzadas = sorted(x for x in inv["cluster"] if x.startswith("rot-"))
    return {
        "semilla": semilla,
        "config": ("colectiva+propia" if colectiva and propia else
                   "solo_colectiva" if colectiva else "solo_propia" if propia else "ninguna"),
        "estafas": len(estafas),
        "detalle_estafas": estafas,
        "identidades": len(rotativos),
        "primeras_estafas": primera_estafa,
        "primeras_marcas": primera_marca,
        "perdida": round(m.perdidas, 2),
        "victimas": len(m.victimas),
        "volumen": round(sum(b["datos"].get("monto", 0) for b in m.libro.bloques
                             if b["tipo"] in ("compra", "transferencia")), 2),
        "rastreo_alcanza": alcanzadas,
        "rastreo_motivos": inv["motivos"],
        "rastreo_confianza": inv["confianza"],
        "rastreo_inocentes": inv["posibles_inocentes"],
    }


CONFIGS = [(True, False), (False, True), (True, True)]
filas = []
for s in SEMILLAS:
    for colectiva, propia in CONFIGS:
        filas.append(correr(s, colectiva, propia))


def media(arm, k):
    return round(sum(a[k] for a in arm) / len(arm), 2)


resumen = {}
for nombre in ("solo_colectiva", "solo_propia", "colectiva+propia"):
    arm = [f for f in filas if f["config"] == nombre]
    resumen[nombre] = {k: media(arm, k) for k in ("estafas", "identidades", "perdida", "victimas", "volumen")}

print("ESTAFADOR QUE ROTA IDENTIDAD (%d semillas x %d turnos, %d identidades, mismo nodo %s)"
      % (len(SEMILLAS), TURNOS, IDENTIDADES, NODO))
print("%-18s %8s %12s %8s %9s %9s" % ("config", "estafas", "identidades", "perdida", "victimas", "volumen"))
for nombre, r in resumen.items():
    print("%-18s %8.2f %12.2f %8.2f %9.2f %9.2f" % (nombre, r["estafas"], r["identidades"], r["perdida"], r["victimas"], r["volumen"]))

alcanza = [len(f["rastreo_alcanza"]) for f in filas]
print("")
print("RASTREO POR NODO: identidades rotativas alcanzadas desde la ultima: %s (de %d creadas)"
      % (sorted(set(alcanza)), IDENTIDADES))
print("motivos tipicos:", filas[0]["rastreo_motivos"], "| confianza:", filas[0]["rastreo_confianza"],
      "| posibles inocentes:", filas[0]["rastreo_inocentes"])
ej = [f for f in filas if f["config"] == "colectiva+propia"][0]
print("ejemplo (semilla %d): estafas por identidad %s | marcadas %s"
      % (ej["semilla"], ej["primeras_estafas"], ej["primeras_marcas"]))

json.dump({"semillas": SEMILLAS, "turnos": TURNOS, "rotacion": ROTACION, "identidades": IDENTIDADES,
           "filas": filas, "resumen": resumen}, open("/tmp/identidad_rotativa.json", "w"),
          indent=1, ensure_ascii=False)
print("guardado: /tmp/identidad_rotativa.json")
