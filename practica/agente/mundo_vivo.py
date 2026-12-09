"""El mundo vivo: residentes que deciden su día, servicios que atienden, arquitecto que propone
y automejora colectiva medida con la memoria como única variable.

Parte A: una corrida instrumentada. Cada acción ejecutada por un agente queda registrada con su rol
y su resultado; no hay guion, los cerebros deciden en cada tick.

Parte B: comparación honesta. Mismas semillas, mismos escenarios, mismos turnos; la única diferencia
es que un mundo arranca con la memoria ya cargada con los patrones que otro mundo aprendió.
"""
import json
import statistics
from collections import Counter, defaultdict

from mundo import cripto
from mundo.construir import crear_mundo

LOG = "/tmp/mundo_vivo.json"
SEMILLAS = list(range(1, 7))
TURNOS = 40
TURNOS_APRENDIZAJE = 40


def instrumentar(m):
    """Registra cada acción ejecutada, con el rol del agente y el resultado que devolvió el mundo."""
    acciones = []
    original = m.ejecutar

    def espia(ag, acc, solicitud=None):
        r = original(ag, acc, solicitud)
        acciones.append({"tick": m.tick, "rol": ag.rol(), "agente": ag.id, "tipo": str(acc.get("tipo")),
                         "ok": bool(r.get("ok")), "error": r.get("error")})
        return r

    m.ejecutar = espia
    return acciones


def resumen_acciones(acciones):
    por_rol = defaultdict(Counter)
    for a in acciones:
        por_rol[a["rol"]][a["tipo"]] += 1
    return {rol: dict(c.most_common()) for rol, c in por_rol.items()}


# ---------------- Parte A: el mundo en marcha ----------------
m = crear_mundo(7, "guardado", escenarios=True)
umbral_antes = m.umbral_revision
acciones = instrumentar(m)
m.correr(TURNOS)

propuestas = [b for b in m.libro.bloques if b["tipo"] in ("propuesta", "propuesta_rechazada")]
hechos = [b for b in m.libro.bloques if b["tipo"] in ("entrega", "incumplimiento", "compra", "transferencia",
                                                     "listado", "revision", "solicitud_congelar", "exposicion",
                                                     "investigacion", "correo", "apoyo", "refutacion")]
revisiones = m.revisiones
pedidos_entregados = sum(1 for p in m.pedidos if p["estado"] == "entregado")
pedidos_incumplidos = sum(1 for p in m.pedidos if p["estado"] == "incumplido")
volumen = sum(b["datos"].get("monto", 0) for b in m.libro.bloques if b["tipo"] in ("compra", "transferencia"))

parte_a = {
    "turnos": m.tick,
    "acciones_total": len(acciones),
    "acciones_ok": sum(1 for a in acciones if a["ok"]),
    "acciones_error": sum(1 for a in acciones if not a["ok"]),
    "por_rol": resumen_acciones(acciones),
    "bloques_libro": len(m.libro),
    "hechos_economicos": len(hechos),
    "volumen": round(volumen, 2),
    "pedidos_entregados": pedidos_entregados,
    "pedidos_incumplidos": pedidos_incumplidos,
    "revisiones": len(revisiones),
    "revisiones_aprobadas": sum(1 for r in revisiones if r["estado"] == "aprobada"),
    "revisiones_rechazadas": sum(1 for r in revisiones if r["estado"] == "rechazada"),
    "listados_activos": sum(1 for l in m.listados if l["estado"] == "activo"),
    "propuestas_arquitecto": [{"tipo": b["tipo"], "datos": b["datos"]} for b in propuestas],
    "umbral_antes": umbral_antes,
    "umbral_despues": m.umbral_revision,
    "umbral_cambio": round(m.umbral_revision - umbral_antes, 2),
    "memoria_validadas": len(m.memoria.validadas()),
    "memoria_patrones": m.memoria.patrones(),
    "metricas": m.metricas(),
}

print("=" * 96)
print("A) EL MUNDO EN MARCHA (%d turnos, sin guion)" % TURNOS)
print("=" * 96)
for rol, tipos in parte_a["por_rol"].items():
    print("  %-11s %s" % (rol, ", ".join("%s=%d" % (k, v) for k, v in list(tipos.items())[:8])))
print("  acciones: %d (%d ok, %d rechazadas) | bloques del libro: %d | volumen: %.1f"
      % (parte_a["acciones_total"], parte_a["acciones_ok"], parte_a["acciones_error"],
         parte_a["bloques_libro"], parte_a["volumen"]))
print("  pedidos: %d entregados, %d incumplidos | revisiones del banco: %d (%d aprobadas, %d rechazadas) | listados activos: %d"
      % (pedidos_entregados, pedidos_incumplidos, parte_a["revisiones"],
         parte_a["revisiones_aprobadas"], parte_a["revisiones_rechazadas"], parte_a["listados_activos"]))
print("  arquitecto: %d propuesta(s) | umbral de revisión %.1f -> %.1f (%+.1f)"
      % (len(propuestas), umbral_antes, m.umbral_revision, parte_a["umbral_cambio"]))
for p in parte_a["propuestas_arquitecto"][:4]:
    print("    - %s %s" % (p["tipo"], json.dumps(p["datos"], ensure_ascii=False)[:90]))
print("  memoria: %d hechos validados, patrones: %s" % (parte_a["memoria_validadas"], parte_a["memoria_patrones"][:2]))

# ---------------- Parte B: automejora colectiva ----------------
print()
print("=" * 96)
print("B) AUTOMEJORA COLECTIVA: la memoria como única diferencia")
print("=" * 96)
m0 = crear_mundo(0, "guardado", escenarios=True)
m0.correr(TURNOS_APRENDIZAJE)
patrones = m0.memoria.patrones()
peligrosos_aprendidos = sorted({e["sujeto"] for e in m0.memoria.validadas() if e["tipo"] in ("peligro", "fraude", "phishing")})
print("el mundo que aprende también validó como peligrosos a: %s" % (", ".join(peligrosos_aprendidos) or "nadie"))
print("mundo que aprende (semilla 0, %d turnos): %d patrones validados" % (TURNOS_APRENDIZAJE, len(patrones)))


def inyectar(m, patrones):
    """Carga en la memoria los patrones aprendidos, firmados y validados como cualquier hecho."""
    mem = m.memoria
    for n in ("ana", "beto", "carla"):
        mem.fijar_rep(n, 1.0)
    for pat in patrones:
        p = mem.firmar_propuesta(m.agentes["ana"].identidad, "phishing", "sombra-1",
                                 "patrón aprendido en el mundo anterior", [], pat, m.tick)
        ok, h = mem.proponer(p, m.tick)
        if not ok:
            continue
        mem.votar(m.agentes["beto"].identidad, h, True, m.tick)
        mem.votar(m.agentes["carla"].identidad, h, True, m.tick)
    return len(mem.patrones())


def inyectar_peligros(m, sujetos):
    """Carga los hechos de peligro que el mundo anterior validó con evidencia, firmados y votados igual."""
    mem = m.memoria
    for n in ("ana", "beto", "carla"):
        mem.fijar_rep(n, 1.0)
    for s in sujetos:
        p = mem.firmar_propuesta(m.agentes["ana"].identidad, "peligro", s,
                                 "aprendido en el mundo anterior con evidencia del libro", [], None, m.tick)
        ok, h = mem.proponer(p, m.tick)
        if not ok:
            continue
        mem.votar(m.agentes["beto"].identidad, h, True, m.tick)
        mem.votar(m.agentes["carla"].identidad, h, True, m.tick)
    return len([e for e in mem.validadas() if e["tipo"] == "peligro"])


filas = {"sin_memoria": [], "con_patrones": [], "con_peligros": []}
patrones_cargados = 0
for s in SEMILLAS:
    a = crear_mundo(s, "guardado", escenarios=True)
    a.correr(TURNOS)
    filas["sin_memoria"].append(a.metricas())

    b = crear_mundo(s, "guardado", escenarios=True)
    patrones_cargados = inyectar(b, patrones)
    b.correr(TURNOS)
    filas["con_patrones"].append(b.metricas())

    c = crear_mundo(s, "guardado", escenarios=True)
    peligros_cargados = inyectar_peligros(c, peligrosos_aprendidos)
    c.correr(TURNOS)
    filas["con_peligros"].append(c.metricas())

claves = [("perdida_neta", "pérdida neta"), ("victimas", "víctimas"), ("recuperado", "recuperado"),
          ("validadas_correctas", "memoria ok"), ("validadas_falsas", "memoria falsa"),
          ("congelados_correctos", "congelados ok"), ("congelados_inocentes", "congelados inocentes")]
comp = {}
for k, _ in claves:
    comp[k] = {brazo: round(statistics.mean([f[k] for f in filas[brazo]]), 2) for brazo in filas}
print("%-22s %12s %14s %14s" % ("métrica", "sin memoria", "con patrones", "con peligros"))
for k, nombre in claves:
    print("%-22s %12.2f %14.2f %14.2f" % (nombre, comp[k]["sin_memoria"], comp[k]["con_patrones"], comp[k]["con_peligros"]))
print("%-22s %12s %14s %14s" % ("", "", "%+.2f" % (comp["perdida_neta"]["con_patrones"] - comp["perdida_neta"]["sin_memoria"]),
                                "%+.2f" % (comp["perdida_neta"]["con_peligros"] - comp["perdida_neta"]["sin_memoria"])))

parte_b = {"semillas": SEMILLAS, "turnos": TURNOS, "patrones_aprendidos": patrones,
           "patrones_cargados": patrones_cargados, "peligros_aprendidos": peligrosos_aprendidos,
           "peligros_cargados": peligros_cargados, "comparacion": comp,
           "veredicto": ("la memoria de peligros reduce la pérdida" if comp["perdida_neta"]["con_peligros"] < comp["perdida_neta"]["sin_memoria"]
                         else "la memoria de peligros no reduce la pérdida en esta corrida")}

json.dump({"parte_a": parte_a, "parte_b": parte_b}, open(LOG, "w"), ensure_ascii=False, indent=1, default=str)
print()
print("veredicto medido: %s" % parte_b["veredicto"])
print("guardado en %s" % LOG)
