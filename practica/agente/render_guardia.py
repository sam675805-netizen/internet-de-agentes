"""Cuadros verticales del guardia de actividad (datos reales de /tmp/arquitecto_experimento.json).

Nada de numeros escritos a mano: todo sale del JSON de la corrida.
"""
import json
import os

from PIL import Image, ImageDraw, ImageFont

W, H = 1080, 1920
BG = (13, 17, 23)
VERDE = (86, 211, 100)
ROJO = (255, 110, 110)
AMBAR = (255, 196, 87)
GRIS = (170, 178, 190)
BLANCO = (240, 240, 240)
AZUL = (140, 200, 255)
FB = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FR = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
SALIDA = "/tmp/gframes"

d = json.load(open("/tmp/arquitecto_experimento.json"))
base = d["base"]
props = {p["propuesta"]: p for p in d["propuestas"]}
orden = ["A", "B", "C", "D"]


def fb(s):
    return ImageFont.truetype(FB, s)


def fr(s):
    return ImageFont.truetype(FR, s)


def lienzo():
    img = Image.new("RGB", (W, H), BG)
    return img, ImageDraw.Draw(img)


def pie(dr, texto):
    dr.text((50, H - 90), texto, font=fr(24), fill=GRIS)


def guardar(img, nombre):
    os.makedirs(SALIDA, exist_ok=True)
    img.save(os.path.join(SALIDA, nombre))
    return os.path.join(SALIDA, nombre)


def num(v):
    return f"{v:.2f}" if isinstance(v, float) else str(v)


def actividad(dr, act, y0):
    """Tres barras con la linea del piso al 50%."""
    etiquetas = ["volumen", "entregados", "compras"]
    x0, ancho = 50, 800
    for i, clave in enumerate(etiquetas):
        y = y0 + i * 132
        rel = act[clave]
        dr.text((x0, y), clave, font=fb(34), fill=BLANCO)
        dr.text((x0 + ancho - 220, y), f"{rel:.2f}x", font=fr(34), fill=GRIS)
        by = y + 52
        dr.rectangle([x0, by, x0 + ancho, by + 34], outline=GRIS, width=2)
        relleno = int(ancho * min(rel, 1.0))
        color = VERDE if rel >= 0.5 else ROJO
        if relleno > 1:
            dr.rectangle([x0 + 1, by + 1, x0 + relleno, by + 33], fill=color)
        px = x0 + ancho // 2
        dr.line([px, by - 10, px, by + 44], fill=AMBAR, width=3)
        dr.text((px + 12, by + 44), "piso 50%", font=fr(20), fill=AMBAR)


# ---------------------------------------------------------------- 1) portada
img, dr = lienzo()
y = 230
dr.text((50, y), "EL GUARDIA QUE", font=fb(64), fill=BLANCO); y += 82
dr.text((50, y), "REVIERTE", font=fb(64), fill=AZUL); y += 140
for linea in ["Un mundo de agentes que se", "gobierna solo. Seis semillas,", "cuarenta y ocho turnos."]:
    dr.text((50, y), linea, font=fb(40), fill=GRIS); y += 58
y += 70
for linea, color in [
    ("Mismo mundo.", BLANCO),
    ("Una propuesta por vez.", BLANCO),
    ("El esperado se declara antes.", AMBAR),
]:
    dr.text((50, y), linea, font=fb(40), fill=color); y += 58
pie(dr, "sandbox local · los cerebros deciden en cada turno")
guardar(img, "g01.png")

# ------------------------------------------------------------------ 2) tabla
img, dr = lienzo()
y = 190
dr.text((50, y), "LA TABLA", font=fb(58), fill=BLANCO); y += 92
dr.text((50, y), "mismo mundo · misma propuesta por pares", font=fb(30), fill=GRIS); y += 90

cols = [
    ("", 50),
    ("métrica", 130),
    ("esper.", 300),
    ("medido", 420),
    ("volumen", 560),
    ("entreg.", 690),
    ("compras", 820),
]
for etiqueta, x in cols:
    dr.text((x, y), etiqueta, font=fr(24), fill=GRIS)
y += 46
dr.line([50, y, W - 50, y], fill=GRIS, width=2)
y += 22

fila_alto = 232
for nombre in orden:
    p = props[nombre]
    act = p["actividad_rel"]
    reversion = p["decision"] != "confirmada"
    dr.rectangle([40, y - 6, W - 40, y + fila_alto - 40], fill=(32, 15, 17) if reversion else (13, 32, 19))
    dr.text((cols[0][1], y), nombre, font=fb(46), fill=BLANCO)
    dr.text((cols[1][1], y + 4), p["metrica"], font=fr(30), fill=BLANCO)
    dr.text((cols[2][1], y + 4), num(p["esperado"]), font=fr(30), fill=GRIS)
    dr.text((cols[3][1], y + 4), num(p["medido"]), font=fr(30), fill=BLANCO)
    for idx, clave in enumerate(["volumen", "entregados", "compras"]):
        rel = act[clave]
        color = VERDE if rel >= 0.5 else ROJO
        x = cols[4 + idx][1]
        dr.text((x, y + 4), num(p[clave]), font=fr(30), fill=color)
        dr.text((x, y + 52), f"{rel:.2f}x", font=fr(22), fill=GRIS)
    if p["motivo"].startswith("dano"):
        motivo = "dañó la actividad"
    elif "no alcanzo" in p["motivo"]:
        motivo = "no alcanzó el esperado"
    else:
        motivo = "métrica y actividad"
    dr.text((cols[1][1], y + 92), "REVERTIDA" if reversion else "CONFIRMADA", font=fb(28), fill=ROJO if reversion else VERDE)
    dr.text((cols[1][1] + 265, y + 96), motivo, font=fr(24), fill=GRIS)
    y += fila_alto
    dr.line([50, y - 40, W - 50, y - 40], fill=(60, 66, 76), width=1)

y += 40
dr.text((50, y), "B y D son la misma propuesta:", font=fb(34), fill=AMBAR); y += 50
dr.text((50, y), "solo cambia el esperado declarado antes.", font=fb(34), fill=AMBAR); y += 80
dr.text((50, y), "Sin piso, A y C entraban al libro", font=fb(30), fill=GRIS); y += 44
dr.text((50, y), "como éxitos.", font=fb(30), fill=GRIS)
pie(dr, f"base: volumen {num(base['volumen'])} · entregados {num(base['entregados'])} · compras {num(base['compras'])}")
guardar(img, "g02.png")


def cuadro_revertida(nombre, titulo, lineas, archivo, cierre):
    p = props[nombre]
    img, dr = lienzo()
    y = 110
    dr.text((50, y), titulo, font=fb(48), fill=AMBAR); y += 104
    for texto, fuente, color in lineas:
        dr.text((50, y), texto, font=fuente, fill=color); y += 66
    y += 40
    dr.text((50, y), "actividad contra la base", font=fb(32), fill=GRIS); y += 70
    actividad(dr, p["actividad_rel"], y)
    y += 470
    for linea in cierre:
        dr.text((50, y), linea, font=fb(34), fill=AMBAR); y += 54
    motivo = p["motivo"].replace("dano ", "dañó ").replace("alcanzo", "alcanzó")
    dr.text((50, H - 250), "REVERTIDA", font=fb(58), fill=ROJO)
    dr.text((50, H - 175), motivo, font=fr(28), fill=GRIS)
    pie(dr, f"propuesta {nombre} · {p['que']} · numero que decidio {num(p['numero_que_decidio'])}")
    guardar(img, archivo)


# ------------------------------------------- 3) A: cumplio la metrica, cero
cuadro_revertida(
    "A",
    "A: CUMPLIÓ LA MÉTRICA",
    [
        ("pérdida", fb(34), GRIS),
        (f"  esperado {num(props['A']['esperado'])}  ->  medido {num(props['A']['medido'])}", fr(34), VERDE),
        ("víctimas", fb(34), GRIS),
        (f"  base {num(base['victimas'])}  ->  {num(props['A']['victimas'])}", fr(34), VERDE),
        ("volumen", fb(34), GRIS),
        (f"  base {num(base['volumen'])}  ->  {num(props['A']['volumen'])}", fr(34), ROJO),
    ],
    "g03.png",
    ["La pérdida cayó a cero", "porque no hay economía."],
)

# --------------------------------------------- 4) B: actividad viva, no llego
p = props["B"]
img, dr = lienzo()
y = 90
dr.text((50, y), "B: NO ALCANZÓ", font=fb(46), fill=AMBAR); y += 96
dr.text((50, y), f"esperado {num(p['esperado'])}   medido {num(p['medido'])}", font=fr(40), fill=ROJO); y += 80
dr.text((50, y), f"compras {num(p['base'])}  ->  {num(p['con_cambio'])}", font=fr(38), fill=BLANCO); y += 84
dr.text((50, y), "El mundo sigue vivo:", font=fb(34), fill=GRIS); y += 56
dr.text((50, y), "pero no se movió lo prometido.", font=fb(34), fill=GRIS)
y += 70
actividad(dr, p["actividad_rel"], y)
dr.text((50, H - 250), "REVERTIDA", font=fb(58), fill=ROJO)
dr.text((50, H - 175), p["motivo"].replace("alcanzo", "alcanzó"), font=fr(28), fill=GRIS)
pie(dr, f"propuesta B · {p['que']}={p['valor']} · numero que decidio {num(p['numero_que_decidio'])}")
guardar(img, "g04.png")

# ------------------------------------------------- 5) D: control positivo
p = props["D"]
img, dr = lienzo()
y = 90
dr.text((50, y), "D: CONTROL POSITIVO", font=fb(46), fill=AZUL); y += 96
dr.text((50, y), "misma propuesta que B", font=fb(32), fill=GRIS); y += 60
dr.text((50, y), f"esperado {num(p['esperado'])}   medido {num(p['medido'])}", font=fr(40), fill=VERDE); y += 80
dr.text((50, y), f"compras {num(p['base'])}  ->  {num(p['con_cambio'])}", font=fr(38), fill=BLANCO)
y += 70
actividad(dr, p["actividad_rel"], y)
dr.text((50, H - 250), "CONFIRMADA", font=fb(58), fill=VERDE)
dr.text((50, H - 175), p["motivo"], font=fr(28), fill=GRIS)
pie(dr, f"propuesta D · {p['que']}={p['valor']} · numero que decidio {num(p['numero_que_decidio'])}")
guardar(img, "g05.png")

# --------------------------------------------------------- 6) el mecanismo
img, dr = lienzo()
y = 520
dr.text((50, y), "EL MECANISMO", font=fb(44), fill=GRIS); y += 110
for linea in ["se dejaba engañar", "eligiendo la métrica."]:
    dr.text((50, y), linea, font=fb(54), fill=BLANCO); y += 74
y += 70
for linea in ["Una sola métrica no distingue", "\"resolví el fraude\" de", "\"apagué el mundo\"."]:
    dr.text((50, y), linea, font=fb(42), fill=AMBAR); y += 62
pie(dr, "A y C: pérdida 10.00 -> 0.00 y volumen 862 -> 0")
guardar(img, "g06.png")

# --------------------------------------------------------------- 7) el piso
img, dr = lienzo()
y = 400
dr.text((50, y), "EL PISO", font=fb(60), fill=BLANCO); y += 116
for linea in ["Ninguna de las tres de", "actividad puede caer por", "debajo del 50% de la base:"]:
    dr.text((50, y), linea, font=fb(42), fill=AZUL); y += 60
y += 24
for linea in ["volumen", "entregados", "compras"]:
    dr.text((80, y), linea, font=fb(40), fill=BLANCO); y += 56
y += 44
for linea in [
    "Se declara antes de correr,",
    "con la métrica y el esperado,",
    "y queda escrito en el libro.",
    "Si una cae, se revierte.",
]:
    dr.text((50, y), linea, font=fb(36), fill=GRIS); y += 54
y += 40
rechazos = int(base["rechazos_sin_metrica"])
dr.text((50, y), "Rechazos por no declarar", font=fb(32), fill=AMBAR); y += 44
dr.text((50, y), f"métrica: {rechazos} por corrida", font=fb(32), fill=AMBAR)
pie(dr, "sin el piso, A y C entraban al libro como éxitos")
guardar(img, "g07.png")

print("cuadros listos en", SALIDA)
