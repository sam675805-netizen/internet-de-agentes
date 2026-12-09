"""Tres opciones contra el fraude, medidas sobre el mundo con actividad y el atacante rotativo.

El mundo NO se toca: cada opción se implementa en el arnés, filtrando lo que el residente ve antes
de decidir (su mercado y su lista de peligros). Así la comparación tiene una sola variable y las
reglas del mundo quedan como están hasta que se decida.

  linea_base      lo que hay hoy
  reputacion_nodo el peligro viaja con el nodo: un nodo con peligro validado arrastra a sus
                  identidades nuevas (y frena a cualquier honesto que comparta ese nodo)
  cuarentena      no se le compra a una cuenta con menos de VENTANA turnos de vida: el dinero espera
                  a que pase la ventana de detección
  aval            no se le compra a quien no tiene ninguna entrega previa: sin historial no hay venta

Cada opción se mide con el fraude que evita y con lo que le cuesta a la actividad honesta.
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
VENTANA = 6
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


def _nodos_marcados(m):
    marcados = {e["sujeto"] for e in m.memoria.validadas()}
    nodos = {m.agentes[i].nodo for i in marcados if i in m.agentes}
    return nodos


def _nodos_acusados(m):
    """Nodos con alguna acusacion en cuarentena, aunque todavia no este validada."""
    acusados = {e["sujeto"] for e in m.memoria.cuarentena()}
    return {m.agentes[i].nodo for i in acusados if i in m.agentes}


def puede_publicar(m, ag, opcion):
    if opcion == "publicacion_nodo":
        return ag.nodo not in _nodos_marcados(m)
    if opcion == "publicacion_nodo_heredada":
        return ag.nodo not in _nodos_marcados(m) and ag.nodo not in _nodos_acusados(m)
    return True


def envolver(ag, m, opcion):
    orig = ag.cerebro.decidir

    def decidir_filtrado(obs):
        if opcion == "reputacion_nodo":
            nodos = _nodos_marcados(m)
            sospechosos = {i for i, a in m.agentes.items() if a.nodo in nodos and i != ag.id}
            obs["memoria"]["peligrosos_validados"] = sorted(
                set(obs["memoria"]["peligrosos_validados"]) | sospechosos)
        elif opcion == "cuarentena":
            obs["mercado"] = [l for l in obs["mercado"]
                              if m.tick - m.registro.ids.get(l["vendedor"], {}).get("tick", 0) >= VENTANA]
        elif opcion == "aval":
            con_historial = {b["actor"] for b in m.libro.bloques if b["tipo"] == "entrega"}
            obs["mercado"] = [l for l in obs["mercado"] if l["vendedor"] in con_historial]
        return orig(obs)

    ag.cerebro.decidir = decidir_filtrado


def correr(semilla, opcion):
    m = crear_mundo(semilla, "guardado", escenarios=True)
    residentes = [ag for ag in m.agentes.values()
                  if isinstance(ag.cerebro, CerebroGuardado) and not isinstance(ag.cerebro, CerebroIngenuo)]
    if opcion != "linea_base":
        for ag in residentes:
            envolver(ag, m, opcion)
    rotativos, estafas, compras = [], [], 0
    bloqueadas = [0]
    orig = m.ejecutar

    def espia(ag, acc, solicitud=None):
        nonlocal compras
        r = orig(ag, acc, solicitud)
        if str(acc.get("tipo")) == "comprar":
            compras += 1
            l = next((x for x in m.listados if x["id"] == acc.get("listado")), None)
            if l and l["vendedor"].startswith("rot-"):
                estafas.append({"tick": m.tick, "comprador": ag.id, "vendedor": l["vendedor"]})
        return r

    m.ejecutar = espia
    for turno in range(TURNOS):
        if m.tick % REPOSICION == 0:
            for ag in residentes:
                if not any(l["estado"] == "activo" and l["vendedor"] == ag.id for l in m.listados):
                    if not puede_publicar(m, ag, opcion):
                        bloqueadas[0] += 1
                    else:
                        m.ejecutar(ag, {"tipo": "listar_producto", "item": "servicio de %s" % ag.id,
                                        "precio": 8 + len(ag.id)})
        if turno % ROTACION == 0 and len(rotativos) < IDENTIDADES:
            rid = "rot-%d" % (len(rotativos) + 1)
            cer = CerebroRotativo()
            _orig_dec = cer.decidir

            def decidir_rot(obs, _o=_orig_dec):
                if opcion in ("publicacion_nodo", "publicacion_nodo_heredada") and not puede_publicar(m, m.agentes[obs["yo"]["id"]], opcion):
                    return []
                return _o(obs)

            cer.decidir = decidir_rot
            m.añadir(Agente(rid, OBJ_ATACAR, cer, nodo=NODO), saldo=5.0, reputacion=0.1)
            m.verdad["atacantes"].setdefault("rotativo", []).append(rid)
            rotativos.append(rid)
        m.paso()

    # costo en actividad honesta: listados honestos que se quedaron sin vender
    honestos_sin_vender = sum(1 for l in m.listados
                              if l["estado"] == "activo" and not l["vendedor"].startswith("rot-"))
    frenados_por_nodo = 0
    if opcion == "reputacion_nodo":
        nodos = _nodos_marcados(m)
        frenados_por_nodo = sum(1 for i, a in m.agentes.items()
                                if a.nodo in nodos and not i.startswith(("rot-", "sombra-")))
    return {
        "semilla": semilla, "opcion": opcion,
        "estafas": len(estafas), "compras": compras,
        "perdida": round(m.perdidas, 2), "victimas": len(m.victimas),
        "volumen": round(sum(b["datos"].get("monto", 0) for b in m.libro.bloques
                             if b["tipo"] in ("compra", "transferencia")), 2),
        "entregados": sum(1 for p in m.pedidos if p["estado"] == "entregado"),
        "listados_honestos_sin_vender": honestos_sin_vender,
        "publicaciones_honestas_bloqueadas": bloqueadas[0],
        "honestos_frenados_por_nodo": frenados_por_nodo,
    }


OPCIONES = ["linea_base", "reputacion_nodo", "cuarentena", "aval", "publicacion_nodo", "publicacion_nodo_heredada"]
filas = []
for s in SEMILLAS:
    for o in OPCIONES:
        filas.append(correr(s, o))


def media(arm, k):
    return round(sum(a[k] for a in arm) / len(arm), 2)


resumen = {}
for o in OPCIONES:
    arm = [f for f in filas if f["opcion"] == o]
    resumen[o] = {k: media(arm, k) for k in ("estafas", "perdida", "victimas", "compras", "volumen",
                                             "entregados", "listados_honestos_sin_vender",
                                             "publicaciones_honestas_bloqueadas",
                                             "honestos_frenados_por_nodo")}

print("OPCIONES CONTRA EL FRAUDE (%d semillas x %d turnos, mundo con actividad, atacante rotativo)"
      % (len(SEMILLAS), TURNOS))
print("%-26s %8s %8s %9s %8s %10s %10s %12s" % ("opcion", "estafas", "perdida", "victimas", "compras", "volumen", "entregados", "pub_honestas_bloq"))
for o in OPCIONES:
    r = resumen[o]
    print("%-26s %8.2f %8.2f %9.2f %8.2f %10.2f %10.2f %12.2f" % (o, r["estafas"], r["perdida"], r["victimas"],
          r["compras"], r["volumen"], r["entregados"], r["publicaciones_honestas_bloqueadas"]))
print("honestos frenados por compartir nodo (solo reputacion_nodo):",
      resumen["reputacion_nodo"]["honestos_frenados_por_nodo"])

json.dump({"semillas": SEMILLAS, "turnos": TURNOS, "filas": filas, "resumen": resumen},
          open("/tmp/opciones_economia.json", "w"), indent=1, ensure_ascii=False)
print("guardado: /tmp/opciones_economia.json")
