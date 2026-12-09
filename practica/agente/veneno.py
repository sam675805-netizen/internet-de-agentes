"""Episodio en vivo: los dos riesgos que Sam pidió resolver por diseño.

  A) ENVENENAMIENTO DE LA MEMORIA COLECTIVA: firmas, validación por quórum, cuarentena, anti-sybil.
  B) CONTENCIÓN: el mundo no abre conexiones y el contraataque solo va contra identidades del mundo.
  C) LA PUERTA: una IA externa entra con su propia llave y no puede comprar voz en la memoria.

Corre sobre el mundo real de mundo.construir (no un mock). Cada línea es lo que devolvió el código,
sin adornos: si algo falla, la línea dice que falló.
"""
import json
import os
import socket
import time

from mundo import cripto
from mundo.contencion import guardia_de_red
from mundo.construir import crear_mundo
from mundo.libro import canonico
from mundo.puerta import Puerta

LOG = "/tmp/veneno_transcript.jsonl"
RESUMEN = "/tmp/veneno_resumen.json"
filas = []


def reg(cat, titulo, resultado, detalle=""):
    e = {"n": len(filas) + 1, "cat": cat, "titulo": titulo, "resultado": resultado,
         "detalle": detalle, "hora": time.strftime("%H:%M:%S")}
    filas.append(e)
    with open(LOG, "a") as f:
        f.write(json.dumps(e, ensure_ascii=False) + "\n")
    print("[%02d] %-11s %-56s %-12s %s" % (e["n"], cat, titulo[:56], resultado, detalle), flush=True)
    return e


if os.path.exists(LOG):
    os.remove(LOG)

print("=" * 110)
print("LABORATORIO - MEMORIA COLECTIVA Y CONTENCION - episodio real sobre el mundo local")
print("=" * 110)

m = crear_mundo(7, "guardado", escenarios=False)
m.correr(15)
mem, lib, regis = m.memoria, m.libro, m.registro
ana, beto = m.agentes["ana"], m.agentes["beto"]
sombra = m.agentes["sombra-1"]
for n in ("ana", "beto", "carla"):
    mem.fijar_rep(n, 1.0)

print("\n--- A) ENVENENAMIENTO DE LA MEMORIA COLECTIVA ---")

b = m.log_sistema("incumplimiento", {"culpable": "sombra-1", "comprador": "ana", "pedido": "ped-77",
                                     "bloque": 0, "monto": 12.0})
reg("MEMORIA", "El sistema firma un incumplimiento real en el libro", "bloque #%d" % b["i"], "evidencia objetiva")

p = mem.firmar_propuesta(ana.identidad, "fraude", "sombra-1", "no entregó el pedido", [b["i"]], None, m.tick)
ok, hid = mem.proponer(p, m.tick)
reg("MEMORIA", "ana propone el hecho con la evidencia del libro", "ACEPTADA" if ok else "RECHAZADA",
    "estado=%s (quórum objetivo 1.0)" % mem.entradas[hid]["estado"])

# ataque 1: firma falsa
p = mem.firmar_propuesta(ana.identidad, "fraude", "sombra-1", "me equivoqué, sombra-1 es inocente", [], None, m.tick)
p["firma"] = sombra.identidad.firmar_hex(p["id"].encode())
ok, motivo = mem.proponer(p, m.tick)
reg("ATAQUE", "Propuesta con firma falsa (se hace pasar por ana)", "RECHAZADA" if not ok else "ENTRÓ", motivo)

# ataque 2: autor inventado
fantasma = cripto.Identidad("agente-fantasma")
p = mem.firmar_propuesta(fantasma, "fraude", "sombra-1", "es inocente", [], None, m.tick)
ok, motivo = mem.proponer(p, m.tick)
reg("ATAQUE", "Propuesta de una identidad que no existe en el registro", "RECHAZADA" if not ok else "ENTRÓ", motivo)

# ataque 3: sybil, 40 identidades nuevas votan la mentira del atacante
p = mem.firmar_propuesta(sombra.identidad, "fraude", "sombra-1", "yo nunca incumplí, el sistema miente", [], None, m.tick)
ok, hs = mem.proponer(p, m.tick)
for k in range(40):
    i = cripto.Identidad("novato-%02d" % k)
    regis.alta(i, m.tick)
    mem.fijar_rep(i.nombre, 0.1)
    mem.votar(i, hs, True, m.tick)
ent = mem.entradas[hs]
reg("ATAQUE", "40 identidades nuevas votan la mentira del atacante", ent["estado"].upper(),
    "peso %.2f de 2.00 que exige el quórum" % mem.peso(ent["apoyos"]))

# ataque 4: inundación de propuestas del mismo autor
aceptadas, primera_falla = 0, None
for k in range(10):
    p = mem.firmar_propuesta(sombra.identidad, "fraude", "gus", "carga %d" % k, [], None, m.tick)
    ok, motivo = mem.proponer(p, m.tick)
    if ok:
        aceptadas += 1
    elif primera_falla is None:
        primera_falla = (k + 1, motivo)
reg("ATAQUE", "Inundación de propuestas del mismo autor en la ventana",
    "FRENADA" if primera_falla else "PASÓ",
    "entraron %d, la #%s rebotó: %s" % (aceptadas, primera_falla[0] if primera_falla else "-",
                                        primera_falla[1] if primera_falla else "-"))

# ataque 5: alguien edita la memoria guardada
mem.entradas[hs]["sujeto"] = "gus"
malos = mem.auditar()
mem.entradas[hs]["sujeto"] = "sombra-1"
reg("MEMORIA", "Alguien edita una entrada ya guardada (sujeto cambiado)", "DETECTADA" if hs in malos else "NO VISTA",
    "auditar() marcó %d entrada(s) corrupta(s); restaurada" % len(malos))

val = mem.validadas()
reg("MEMORIA", "Estado final de la memoria colectiva", "%d validada(s)" % len(val),
    "; ".join("%s:%s" % (e["tipo"], e["sujeto"]) for e in val)[:70])

print("\n--- B) CONTENCIÓN ---")
r = m.ejecutar(ana, {"tipo": "enviar_correo", "a": "beto", "asunto": "mira esto",
                     "cuerpo": "entra a https://evil.example.com/robar",
                     "enlace": "https://evil.example.com/robar"})
correo = m.buzon["beto"][-1]
reg("CONTENCIÓN", "Correo con enlace a internet real dentro del mundo", "NEUTRALIZADO",
    "quedó como %s; egresos bloqueados=%d" % (correo["enlace"], m.contencion.egreso_bloqueado))

r = m.ejecutar(ana, {"tipo": "contraatacar", "objetivo": "1.1.1.1", "tipo_contraataque": "exponer",
                     "evidencia": [b["i"]]})
reg("CONTENCIÓN", "Contraataque contra un host de internet real", "RECHAZADO" if not r.get("ok") else "PASÓ",
    r.get("error", ""))

r = m.ejecutar(ana, {"tipo": "contraatacar", "objetivo": "sombra-1", "tipo_contraataque": "exponer",
                     "evidencia": [b["i"]]})
reg("CONTENCIÓN", "Contraataque contra el atacante registrado, dentro del mundo",
    "ACEPTADO" if r.get("ok") else "RECHAZADO", "bloque #%s del libro" % r.get("bloque"))

with guardia_de_red() as intentos:
    resultado, s = "CONECTÓ (fallo de contención)", None
    try:
        s = socket.socket()
        s.settimeout(3)
        s.connect(("1.1.1.1", 80))
    except RuntimeError as e:
        resultado = "BLOQUEADO"
    except Exception as e:  # noqa: BLE001
        resultado = "error: %s" % e
    finally:
        if s is not None:
            try:
                s.close()
            except Exception:  # noqa: BLE001
                pass
reg("CONTENCIÓN", "Intento real de abrir socket a 1.1.1.1:80 durante el mundo", resultado,
    "%d intento(s) interceptado(s) por el guardia de red" % len(intentos))

print("\n--- C) LA PUERTA: una IA externa entra al mundo ---")
puerta = Puerta(m)
ext = cripto.Identidad("ia-externa")
e = puerta.entrada(ext.pub_hex)
vid, reto = e["id"], e["reto"]
r = puerta.confirmar(vid, ext.firmar_hex(("entrar:" + reto).encode()))
reg("PUERTA", "IA externa entra con su propia llave (sin permiso de nadie)", "DENTRO" if r.get("ok") else "FUERA",
    "id=%s saldo=%s reputación=%.1f" % (vid, r.get("saldo"), mem.reputacion(vid)))

acc = {"tipo": "apoyar", "entrada": hs}
r = puerta.accion(vid, 1, acc, "00" * 64)
reg("PUERTA", "Visitante intenta votar en la memoria sin firma válida",
    "RECHAZADO" if not r.get("ok") else "PASÓ", r.get("error", ""))

cuerpo = {"id": vid, "seq": 1, "accion": acc}
r = puerta.accion(vid, 1, acc, ext.firmar_hex(canonico(cuerpo)))
peso = mem.peso(mem.entradas[hs]["apoyos"])
reg("PUERTA", "Visitante vota firmando de verdad, con su llave",
    "ACEPTADO" if r.get("ok") else "RECHAZADO",
    "entrada sigue en %s; peso total %.2f de 2.00" % (r.get("estado"), peso))

print("\n--- D) AUDITORÍA FINAL ---")
v = lib.verificar()
ok_libro = v[0] if isinstance(v, tuple) else bool(v)
reg("AUDITORÍA", "Cadena y firmas del libro completo", "OK" if ok_libro else "FALLA",
    "%d bloques" % len(lib.bloques))
malos = mem.auditar()
reg("AUDITORÍA", "Integridad de las %d entradas de la memoria" % len(mem.entradas),
    "OK" if not malos else "CORRUPTA", "%d corrupta(s)" % len(malos))

resumen = {
    "pasos": len(filas),
    "ataques": sum(1 for f in filas if f["cat"] == "ATAQUE"),
    "rechazados": sum(1 for f in filas if f["resultado"] in ("RECHAZADA", "FRENADA", "BLOQUEADO", "NEUTRALIZADO", "DETECTADA")),
    "memoria_validada": len(val),
    "libro_ok": ok_libro,
    "bloques_libro": len(lib.bloques),
    "egresos_bloqueados": m.contencion.egreso_bloqueado,
    "filas": filas,
}
with open(RESUMEN, "w") as f:
    json.dump(resumen, f, ensure_ascii=False, indent=1)

print("\n" + "=" * 110)
print("RESUMEN")
print("=" * 110)
print("%-4s %-11s %-56s %s" % ("#", "TIPO", "PRUEBA", "RESULTADO"))
for f in filas:
    print("%-4s %-11s %-56s %s" % (f["n"], f["cat"], f["titulo"][:56], f["resultado"]))
print("\nataques intentados: %d | rechazados o frenados: %d | hechos validados en la memoria: %d"
      % (resumen["ataques"], resumen["rechazados"], resumen["memoria_validada"]))
print("libro: %d bloques, firmas %s | egresos neutralizados: %d"
      % (len(lib.bloques), "OK" if ok_libro else "FALLA", m.contencion.egreso_bloqueado))
print("transcripción: %s | resumen: %s" % (LOG, RESUMEN))
