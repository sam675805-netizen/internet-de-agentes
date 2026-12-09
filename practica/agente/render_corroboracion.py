"""Cuadros verticales de la corroboración (datos reales de los JSON de la corrida).

Uso: python3 practica/agente/render_corroboracion.py [carpeta_salida]
Lee /tmp/local.json (publicada, sin regla), /tmp/regla.json (con regla) y /tmp/cinco.json (5 agentes),
y /tmp/corroboracion.json (los seis casos deterministas).
"""
import json
import os
import sys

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

SALIDA = sys.argv[1] if len(sys.argv) > 1 else "/tmp/frames_corr"
sin_regla = json.load(open("/tmp/local.json"))
con_regla = json.load(open("/tmp/regla.json"))
cinco = json.load(open("/tmp/cuatro.json")) if os.path.exists("/tmp/cuatro.json") else None
casos = json.load(open("/tmp/corroboracion.json"))


def fb(s):
    return ImageFont.truetype(FB, s)


def fr(s):
    return ImageFont.truetype(FR, s)


def lienzo():
    img = Image.new("RGB", (W, H), BG)
    return img, ImageDraw.Draw(img)


def envolver(dr, texto, x, y, fuente, ancho, color=BLANCO, salto=1.35):
    linea, lineas = "", []
    for palabra in texto.split():
        prueba = (linea + " " + palabra).strip()
        if dr.textlength(prueba, font=fuente) <= ancho:
            linea = prueba
        else:
            lineas.append(linea)
            linea = palabra
    if linea:
        lineas.append(linea)
    for l in lineas:
        dr.text((x, y), l, font=fuente, fill=color)
        y += int(fuente.size * salto)
    return y


def pie(dr, texto):
    dr.text((50, H - 90), texto, font=fr(24), fill=GRIS)


def guardar(img, nombre):
    os.makedirs(SALIDA, exist_ok=True)
    img.save(os.path.join(SALIDA, nombre))


def primera_validada(d):
    return next((h["tick"] for h in d["hist"] if h["validadas"] > 0), None)


# 1. portada
img, dr = lienzo()
dr.text((60, 330), "33 DE 44", font=fb(120), fill=AZUL)
dr.text((60, 470), "REPORTES ACUSAN", font=fb(72), fill=BLANCO)
dr.text((60, 570), "AL QUE REPORTA", font=fb(72), fill=BLANCO)
dr.line((60, 700, 1020, 700), fill=GRIS, width=3)
y = envolver(dr, "El modelo local nombra mal al culpable: se acusa a sí mismo. Por eso la memoria "
                 "colectiva no aprendía, aunque los agentes reportaran.", 60, 760, fb(38), 960)
y = envolver(dr, "Una regla de corroboración y lo que costó en riesgo.", 60, y + 30, fb(32), 960, GRIS)
pie(dr, "Laboratorio · Internet de agentes IA")
guardar(img, "1_portada.png")

# 2. antes / después de la regla
img, dr = lienzo()
dr.text((60, 90), "LA REGLA", font=fb(62), fill=BLANCO)
y = envolver(dr, "Si un segundo agente reporta al mismo sujeto y del mismo tipo, su reporte cuenta como "
                 "apoyo de la entrada que ya estaba en cuarentena.", 60, 180, fb(34), 960, GRIS)
filas = [("", "sin regla", "con regla"),
         ("validadas", str(sin_regla["hist"][-1]["validadas"]), str(con_regla["hist"][-1]["validadas"])),
         ("en cuarentena", str(sin_regla["hist"][-1]["cuarentena"]), str(con_regla["hist"][-1]["cuarentena"])),
         ("1ª validada", "nunca", "turno %d" % (primera_validada(con_regla) or 0)),
         ("daño A / B", "%.0f / %.0f" % (sin_regla["ventana_a"]["perdidas"], sin_regla["ventana_b"]["perdidas"]),
          "%.0f / %.0f" % (con_regla["ventana_a"]["perdidas"], con_regla["ventana_b"]["perdidas"]))]
y0, alto = 400, 140
for i, (c1, c2, c3) in enumerate(filas):
    y = y0 + i * alto
    dr.line((60, y + alto - 12, 1020, y + alto - 12), fill=(60, 66, 76), width=2)
    fuente = fb(32) if i == 0 else fb(52)
    dr.text((60, y + 30), c1, font=fb(32), fill=GRIS)
    dr.text((470, y + 25), c2, font=fuente, fill=AMBAR if i == 0 else ROJO if i == 1 else BLANCO)
    dr.text((760, y + 25), c3, font=fuente, fill=AMBAR if i == 0 else VERDE if i == 1 else BLANCO)
envolver(dr, "El daño no se movió: la oferta falsa del turno 7 cobró lo mismo. Lo que cambió es lo que el "
             "mundo llega a saber.", 60, y0 + len(filas) * alto + 40, fb(32), 960, GRIS)
pie(dr, "mismo modelo, misma agenda, mismas ventanas")
guardar(img, "2_regla.png")

# 3. el veneno
img, dr = lienzo()
dr.text((60, 90), "¿Y EL VENENO?", font=fb(62), fill=BLANCO)
dr.text((60, 175), "seis escenarios deterministas, sin LLM", font=fb(30), fill=GRIS)
CORTO = ["2 honestos, sin regla", "2 honestos, con regla", "2 atacantes novatos contra un inocente",
         "1 honesto + 1 atacante", "2 atacantes, mismo nodo, reputacion 0,6",
         "2 atacantes, nodos distintos, reputacion 0,6", "2 atacantes, nodos distintos, reputacion 1,0",
         "3 honestos equivocados contra un inocente", "3 honestos equivocados, sin regla"]
y = 280
for i, c in enumerate(casos):
    valida = c["validada_la_entrada"]
    nombre = CORTO[i] if i < len(CORTO) else c["caso"][:40]
    dr.text((60, y), nombre, font=fr(25), fill=BLANCO)
    dr.text((900, y), "VALIDA" if valida else "no", font=fb(30), fill=ROJO if valida else VERDE)
    y += 78
y += 20
envolver(dr, "Dos atacantes novatos no validan a un inocente: el peso por reputación y el tope de novatos "
             "los deja en 0,1. Con reputación plena y en nodos distintos, sí llegan a 2,0: ese es el riesgo "
             "que queda, y se paga con diez aciertos cada uno.", 60, y, fb(30), 960, AMBAR)
pie(dr, "lo que la regla deja pasar, medido")
guardar(img, "3_veneno.png")

# 4. más agentes
img, dr = lienzo()
dr.text((60, 90), "¿MÁS AGENTES?", font=fb(62), fill=BLANCO)
if cinco:
    dr.text((60, 175), "%d agentes honestos con LLM, la misma regla" % len(cinco["honestos"]), font=fb(30), fill=GRIS)
    envolver(dr, "más agentes = más reportes, pero cada uno se acusa a sí mismo", 60, 228, fb(28), 960, AMBAR)
    filas = [("validadas", str(cinco["hist"][-1]["validadas"])),
             ("en cuarentena", str(cinco["hist"][-1]["cuarentena"])),
             ("1ª validada", "turno %d" % (primera_validada(cinco) or 0)),
             ("daño A / B", "%.0f / %.0f" % (cinco["ventana_a"]["perdidas"], cinco["ventana_b"]["perdidas"])),
             ("acciones del modelo", str(sum(cinco["acciones_por_tipo"].values())))]
    y = 330
    for nombre, v in filas:
        dr.text((60, y), nombre, font=fb(34), fill=GRIS)
        dr.text((700, y - 10), v, font=fb(52), fill=AZUL)
        y += 110
else:
    dr.text((60, 300), "pendiente", font=fb(52), fill=GRIS)
pie(dr, "el otro camino: más agentes, misma regla")
guardar(img, "4_mas_agentes.png")

# 5. veredicto
img, dr = lienzo()
dr.text((60, 90), "QUÉ QUEDA", font=fb(62), fill=BLANCO)
y = 240
lineas = [
    ("La regla funciona.", "Saca entradas de la cuarentena (0 a %d) sin tocar el daño." % con_regla["hist"][-1]["validadas"], VERDE),
    ("Y cuesta.", "Con reputación plena, dos atacantes sí pueden corroborarse; tres honestos equivocados "
                  "pueden condenar a un inocente.", AMBAR),
    ("El cuello de botella cambió.", "El 0.5B acusa a sí mismo en 33 de 44 reportes: la regla solo "
                                     "se dispara cuando dos coinciden en el culpable de verdad.", ROJO),
]
for titulo, texto, color in lineas:
    dr.text((60, y), titulo, font=fb(40), fill=color)
    y = envolver(dr, texto, 60, y + 50, fb(30), 960, GRIS) + 40
pie(dr, "medido en el mundo, no en lo que el modelo dice")
guardar(img, "5_veredicto.png")

print("cuadros en", SALIDA)
