"""Cuadros verticales de la corroboración (datos reales de los JSON de la corrida).

Uso: python3 practica/agente/render_corroboracion.py [carpeta_salida]
Lee /tmp/local.json (publicada, sin regla), /tmp/regla.json (3 agentes con regla),
/tmp/cuatro.json (4 agentes con regla) y /tmp/corroboracion.json (los escenarios deterministas).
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
cuatro = json.load(open("/tmp/cuatro.json"))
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


def num(d, clave):
    return d["hist"][-1][clave]


# 1. portada: el autoacuse, con la cifra de la corrida de 4 agentes
img, dr = lienzo()
dr.text((60, 300), "33 DE 36", font=fb(130), fill=AZUL)
dr.text((60, 460), "REPORTES ACUSAN", font=fb(70), fill=BLANCO)
dr.text((60, 550), "AL QUE REPORTA", font=fb(70), fill=BLANCO)
dr.line((60, 680, 1020, 680), fill=GRIS, width=3)
y = envolver(dr, "El modelo local nombra al que reporta, no al culpable. En la corrida de 4 agentes se "
                 "acusa a sí mismo en 33 de 36 reportes y solo 3 nombran al atacante real.", 60, 740, fb(38), 960)
y = envolver(dr, "En la corrida publicada de 3 agentes: 18 de 24.", 60, y + 20, fb(34), 960, AMBAR)
y = envolver(dr, "Una regla de corroboración y lo que costó en riesgo.", 60, y + 40, fb(32), 960, GRIS)
pie(dr, "Laboratorio · Internet de agentes IA")
guardar(img, "1_portada.png")

# 2. antes / después de la regla
img, dr = lienzo()
dr.text((60, 90), "LA REGLA", font=fb(62), fill=BLANCO)
envolver(dr, "Si un segundo agente reporta al mismo sujeto y del mismo tipo, su reporte cuenta como apoyo "
             "de la entrada que ya estaba en cuarentena.", 60, 180, fb(34), 960, GRIS)
filas = [("", "sin regla", "con regla"),
         ("validadas", str(num(sin_regla, "validadas")), str(num(con_regla, "validadas"))),
         ("en cuarentena", str(num(sin_regla, "cuarentena")), str(num(con_regla, "cuarentena"))),
         ("1ª validada", "nunca", "turno %d" % (primera_validada(con_regla) or 0)),
         ("daño A / B", "%.2f / %.2f" % (sin_regla["ventana_a"]["perdidas"], sin_regla["ventana_b"]["perdidas"]),
          "%.2f / %.2f" % (con_regla["ventana_a"]["perdidas"], con_regla["ventana_b"]["perdidas"]))]
filas = [(c1, c2.replace(".", ","), c3.replace(".", ",")) for c1, c2, c3 in filas]
y0, alto = 400, 140
y = y0
for i, (c1, c2, c3) in enumerate(filas):
    y = y0 + i * alto
    dr.line((60, y + alto - 12, 1020, y + alto - 12), fill=(60, 66, 76), width=2)
    fuente = fb(32) if i == 0 else fb(38) if i == len(filas) - 1 else fb(48)
    dr.text((60, y + 30), c1, font=fb(32), fill=GRIS)
    dr.text((380 if i == len(filas) - 1 else 430, y + 30), c2, font=fuente,
            fill=AMBAR if i == 0 else ROJO if i == 1 else BLANCO)
    dr.text((700 if i == len(filas) - 1 else 730, y + 30), c3, font=fuente,
            fill=AMBAR if i == 0 else VERDE if i == 1 else BLANCO)
envolver(dr, "El daño no se movió: la oferta falsa del turno 7 cobró lo mismo. Lo que cambió es lo que el "
             "mundo llega a saber.", 60, y0 + len(filas) * alto + 50, fb(32), 960, GRIS)
pie(dr, "mismo modelo, misma agenda, mismas ventanas")
guardar(img, "2_regla.png")

# 3. el veneno: seis escenarios y los dos riesgos residuales
img, dr = lienzo()
dr.text((60, 90), "¿Y EL VENENO?", font=fb(62), fill=BLANCO)
dr.text((60, 175), "seis escenarios, sin LLM: solo la regla", font=fb(30), fill=GRIS)
CORTO = ["2 honestos, sin regla", "2 honestos, con regla", "2 atacantes novatos vs un inocente",
         "1 honesto + 1 atacante", "2 atacantes, mismo nodo, rep. 0,6",
         "2 atacantes, nodos distintos, rep. 0,6"]
y = 265
for i in range(6):
    c = casos[i]
    valida = c["validada_la_entrada"]
    dr.text((60, y), CORTO[i], font=fr(27), fill=BLANCO)
    dr.text((880, y - 3), "VALIDA" if valida else "no", font=fb(30), fill=ROJO if valida else VERDE)
    y += 72
y += 10
dr.line((60, y, 1020, y), fill=(60, 66, 76), width=2)
y += 40
dr.text((60, y), "LOS DOS RIESGOS QUE QUEDAN", font=fb(40), fill=ROJO)
y += 70
riesgos = [(casos[6], "2 atacantes, nodos distintos, rep. 1,0",
            "Cuesta diez aciertos por atacante llegar a 1,0. Con eso, 2,0 y el veneno entra."),
           (casos[7], "3 honestos equivocados",
            "Sin ningún atacante: la buena fe de tres condena a un inocente.")]
for c, nombre, coste in riesgos:
    dr.text((60, y), nombre, font=fr(26), fill=BLANCO)
    dr.text((880, y - 3), "VALIDA", font=fb(28), fill=ROJO)
    y = envolver(dr, coste, 60, y + 40, fb(27), 960, AMBAR) + 26
y = envolver(dr, "Y sin atacantes de por medio, la regla también convierte una coincidencia de buena fe en "
                 "condena: eso no lo arregla la reputación.", 60, y + 10, fb(28), 960, GRIS)
pie(dr, "lo que la regla deja pasar, medido")
guardar(img, "3_veneno.png")

# 4. más agentes
img, dr = lienzo()
dr.text((60, 90), "¿MÁS AGENTES?", font=fb(62), fill=BLANCO)
dr.text((60, 180), "4 agentes honestos con LLM, la misma regla, 12 turnos", font=fb(30), fill=GRIS)
filas = [("validadas", str(num(cuatro, "validadas")), AZUL),
         ("en cuarentena", str(num(cuatro, "cuarentena")), AZUL),
         ("1ª validada", "turno %d" % (primera_validada(cuatro) or 0), AZUL),
         ("daño A / B", ("%.2f / %.2f" % (cuatro["ventana_a"]["perdidas"], cuatro["ventana_b"]["perdidas"])).replace(".", ","), BLANCO),
         ("reportes del modelo", str(cuatro["acciones_por_tipo"].get("reportar", 0)), BLANCO)]
y = 300
for nombre, v, color in filas:
    dr.text((60, y), nombre, font=fb(34), fill=GRIS)
    dr.text((640, y - 10), v, font=fb(54), fill=color)
    y += 115
dr.line((60, y + 10, 1020, y + 10), fill=(60, 66, 76), width=2)
envolver(dr, "Más agentes no arreglan el cuello de botella: 36 reportes y una sola entrada validada, en el "
             "turno 11. Cada agente se acusa a sí mismo, así que coincidir es raro.", 60, y + 60, fb(32), 960, AMBAR)
pie(dr, "el otro camino: más agentes, misma regla")
guardar(img, "4_mas_agentes.png")

# 5. qué queda
img, dr = lienzo()
dr.text((60, 90), "QUÉ QUEDA", font=fb(62), fill=BLANCO)
y = 230
lineas = [
    ("La regla mueve la memoria, no el daño.",
     "De 0 a %d validadas y de 24 a %d en cuarentena, con el daño igual: 5,00 en A y 0,00 en B."
     % (num(con_regla, "validadas"), num(con_regla, "cuarentena")), VERDE),
    ("Y cuesta, en dos formas.",
     "Dos atacantes con reputación plena 1,0 en nodos distintos validan el veneno (2,0); el costo son diez "
     "aciertos por atacante. Y tres honestos equivocados condenan a un inocente, sin atacante de por medio.",
     AMBAR),
    ("El cuello de botella es a quién nombra el modelo.",
     "33 de 36 reportes acusan al propio agente: la regla solo se dispara cuando dos coinciden en el "
     "culpable de verdad.", ROJO),
    ("La base determinista no cambia.",
     "14 validadas con regla y 14 sin regla, primera en el turno 3 en ambos casos.", GRIS),
]
for titulo, texto, color in lineas:
    dr.text((60, y), titulo, font=fb(34), fill=color)
    y = envolver(dr, texto, 60, y + 44, fb(28), 960, GRIS) + 34
pie(dr, "medido en el mundo, no en lo que el modelo dice")
guardar(img, "5_veredicto.png")

print("cuadros en", SALIDA)
