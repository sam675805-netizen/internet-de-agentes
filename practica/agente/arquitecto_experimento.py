"""El arquitecto propone con metrica y esperado declarados; el mundo mide y revierte.

Tres propuestas sobre el mundo con actividad y el atacante rotativo. Misma semilla, mismos escenarios,
mismos turnos: un brazo sin el cambio y otro con el cambio. El delta medido se compara con el esperado
declarado ANTES de correr. Si no alcanza, el mundo vuelve al valor anterior y lo deja escrito.

  A restringir_compra_nuevos a 2 turnos, metrica perdida, esperado -5.0  (se espera confirmar)
  B ajustar_umbral_revision a 20,      metrica perdida, esperado -1.0  (se espera revertir)
  C restringir_compra_nuevos a 2 turnos, metrica perdida, esperado -10.0 (mejora pero no llega)
"""
import json

from mundo.cerebros import CerebroGuardado, CerebroIngenuo
from mundo.construir import OBJ_ATACAR, crear_mundo
from mundo.mundo import Agente, Mundo

SEMILLAS = list(range(1, 7))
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


def correr(semilla, cambio):
    m = crear_mundo(semilla, "guardado", escenarios=True)
    if cambio:
        m.turnos_min_compra = cambio.get("turnos_min_compra", 0)
        m.umbral_revision = cambio.get("umbral", m.umbral_revision)
    residentes = [ag for ag in m.agentes.values()
                  if isinstance(ag.cerebro, CerebroGuardado) and not isinstance(ag.cerebro, CerebroIngenuo)]
    rotativos = []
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
    return {"semilla": semilla,
            "perdida": round(m.perdidas, 2), "victimas": len(m.victimas),
            "volumen": round(sum(b["datos"].get("monto", 0) for b in m.libro.bloques
                                 if b["tipo"] in ("compra", "transferencia")), 2),
            "entregados": sum(1 for p in m.pedidos if p["estado"] == "entregado"),
            "compras": sum(1 for b in m.libro.bloques if b["tipo"] == "compra")}


PROPUESTAS = [
    {"nombre": "A", "que": "restringir_compra_nuevos", "valor": 2, "metrica": "perdida", "esperado": -5.0,
     "cambio": {"turnos_min_compra": 2}},
    {"nombre": "B", "que": "ajustar_umbral_revision", "valor": 20, "metrica": "perdida", "esperado": -1.0,
     "cambio": {"umbral": 20.0}},
    {"nombre": "C", "que": "restringir_compra_nuevos", "valor": 2, "metrica": "perdida", "esperado": -10.0,
     "cambio": {"turnos_min_compra": 2}},
]


def media(arm, k):
    return round(sum(a[k] for a in arm) / len(arm), 2)


base = [correr(s, None) for s in SEMILLAS]
print("BASE (sin cambio):", {k: media(base, k) for k in ("perdida", "victimas", "volumen", "entregados", "compras")})
print("")
resultados = []
for p in PROPUESTAS:
    arm = [correr(s, p["cambio"]) for s in SEMILLAS]
    medido = round(media(arm, p["metrica"]) - media(base, p["metrica"]), 2)
    decision = Mundo.evaluar_propuesta(p["esperado"], medido)
    fila = {"propuesta": p["nombre"], "que": p["que"], "valor": p["valor"], "metrica": p["metrica"],
            "esperado": p["esperado"], "medido": medido, "decision": decision,
            "base": media(base, p["metrica"]), "con_cambio": media(arm, p["metrica"]),
            "victimas": media(arm, "victimas"), "volumen": media(arm, "volumen"),
            "entregados": media(arm, "entregados"), "compras": media(arm, "compras")}
    resultados.append(fila)
    print("%s %-28s metrica=%-9s esperado=%+.2f medido=%+.2f -> %s" % (
        p["nombre"], p["que"], p["metrica"], p["esperado"], medido, decision.upper()))

json.dump({"semillas": SEMILLAS, "turnos": TURNOS, "base": {k: media(base, k) for k in base[0] if k != "semilla"},
           "propuestas": resultados}, open("/tmp/arquitecto_experimento.json", "w"), indent=1, ensure_ascii=False)
print("guardado: /tmp/arquitecto_experimento.json")
