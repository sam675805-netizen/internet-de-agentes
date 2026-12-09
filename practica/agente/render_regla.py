"""Cuadros del antes/despues de la regla 4a (datos reales de /tmp/mundo_con_regla.json)."""
import json
import os

from PIL import Image, ImageDraw, ImageFont

W, H = 1080, 1500
BG = (13, 17, 23)
VERDE = (86, 211, 100)
ROJO = (255, 110, 110)
AMBAR = (255, 196, 87)
GRIS = (170, 178, 190)
BLANCO = (240, 240, 240)
AZUL = (140, 200, 255)
FB = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FR = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
SALIDA = "/tmp/rframes"

d = json.load(open("/tmp/mundo_con_regla.json"))
c = d["comparacion"]


def fb(s):
    return ImageFont.truetype(FB, s)


def fr(s):
    return ImageFont.truetype(FR, s)


def lienzo():
    img = Image.new("RGB", (W, H), BG)
    return img, ImageDraw.Draw(img)


def pie(dr, texto):
    dr.text((40, H - 70), texto, font=fr(22), fill=GRIS)


def guardar(img, nombre):
    os.makedirs(SALIDA, exist_ok=True)
    img.save(os.path.join(SALIDA, nombre))


# 1) portada
img, dr = lienzo()
y = 120
dr.text((40, y), "LA REGLA QUE FALTABA", font=fb(52), fill=BLANCO); y += 110
for linea in ["Un nodo con peligro", "validado no puede", "publicar nada."]:
    dr.text((40, y), linea, font=fb(46), fill=AZUL); y += 62
y += 40
for linea in ["Mismo mundo, mismas semillas,", "mismo estafador que cambia", "de identidad cinco veces."]:
    dr.text((40, y), linea, font=fb(34), fill=GRIS); y += 48
pie(dr, "sandbox local · sin guion: los cerebros deciden en cada turno")
guardar(img, "r01.png")

# 2) antes
img, dr = lienzo()
y = 60
dr.text((40, y), "ANTES DE LA REGLA", font=fb(44), fill=AMBAR); y += 90
filas = [("estafas", "antes"), ("pérdida", "antes"), ("víctimas", "antes"), ("volumen", "antes")]
for etiqueta, _ in filas:
    v = c[etiqueta.replace("pérdida", "perdida").replace("víctimas", "victimas")]["antes"]
    dr.text((40, y), etiqueta, font=fb(32), fill=GRIS)
    dr.text((640, y), "%.2f" % v, font=fb(32), fill=BLANCO)
    y += 60
y += 30
dr.text((40, y), "5 estafas, una por identidad,", font=fb(30), fill=BLANCO); y += 44
dr.text((40, y), "todas antes de que exista marca.", font=fb(30), fill=BLANCO)
pie(dr, "4 semillas · 48 turnos · estafador con identidad rotativa")
guardar(img, "r02.png")

# 3) despues
img, dr = lienzo()
y = 60
dr.text((40, y), "CON LA REGLA EN EL MUNDO", font=fb(44), fill=VERDE); y += 90
pares = [("estafas", "estafas"), ("pérdida", "perdida"), ("víctimas", "victimas"), ("volumen", "volumen")]
for etiqueta, clave in pares:
    a, b = c[clave]["antes"], c[clave]["despues"]
    dr.text((40, y), etiqueta, font=fb(32), fill=GRIS)
    dr.text((560, y), "%.2f" % a, font=fb(32), fill=GRIS)
    dr.text((760, y), "%.2f" % b, font=fb(32), fill=VERDE)
    y += 62
y += 30
dr.text((40, y), "De 5 estafas a 1.", font=fb(38), fill=VERDE); y += 56
dr.text((40, y), "Pérdida de 30.0 a 10.0.", font=fb(30), fill=BLANCO); y += 46
dr.text((40, y), "La que queda es la primera identidad:", font=fb(28), fill=GRIS); y += 40
dr.text((40, y), "publica antes de que haya marca.", font=fb(28), fill=GRIS)
pie(dr, "la columna gris es el antes, la verde el después")
guardar(img, "r03.png")

# 4) el costo
img, dr = lienzo()
y = 60
dr.text((40, y), "LO QUE CUESTA", font=fb(44), fill=AMBAR); y += 90
dr.text((40, y), "Publicaciones honestas bloqueadas:", font=fb(30), fill=GRIS); y += 46
dr.text((40, y), "%.2f por corrida" % c["publicaciones_honestas_bloqueadas"]["despues"], font=fb(38), fill=BLANCO); y += 70
dr.text((40, y), "Publicaciones del estafador bloqueadas:", font=fb(30), fill=GRIS); y += 46
dr.text((40, y), "%.2f de 4 identidades nuevas" % c["publicaciones_rotativas_bloqueadas"]["despues"], font=fb(38), fill=VERDE); y += 70
dr.text((40, y), "Volumen: %.2f -> %.2f (-11%%)" % (c["volumen"]["antes"], c["volumen"]["despues"]), font=fb(28), fill=GRIS); y += 44
dr.text((40, y), "Entregados: %.2f -> %.2f" % (c["entregados"]["antes"], c["entregados"]["despues"]), font=fb(28), fill=GRIS)
pie(dr, "el costo de que la reputación viaje con el nodo")
guardar(img, "r04.png")

# 5) el hallazgo del turno
img, dr = lienzo()
y = 70
dr.text((40, y), "LO QUE NO ARREGLA", font=fb(44), fill=ROJO); y += 100
for linea in ["Una identidad nueva puede vender", "en 1 o 2 turnos desde que nace.", "No hay barrera: es el tiempo", "de publicar el listado."]:
    dr.text((40, y), linea, font=fb(34), fill=BLANCO); y += 50
y += 40
for linea in ["Su primera venta ocurre siempre", "antes de que exista información", "sobre ella. Ninguna regla del", "comprador llega a tiempo."]:
    dr.text((40, y), linea, font=fb(30), fill=GRIS); y += 44
pie(dr, "queda como costura del diseño, no se tapa con una espera artificial")
guardar(img, "r05.png")

print("cuadros listos en", SALIDA)
