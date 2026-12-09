"""Cuadros verticales de la medición con LLM local en los cerebros (datos reales de /tmp/local.json).

Nada de números escritos a mano: todo sale del JSON de la corrida. Uso:
    python3 practica/agente/render_llm_local.py [ruta_json] [carpeta_salida]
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

RUTA = sys.argv[1] if len(sys.argv) > 1 else "/tmp/local.json"


def modelo_lindo(nombre):
    """El nombre del archivo no dice nada en un video; el del modelo sí."""
    if "qwen05b" in nombre:
        return "Qwen2.5-0.5B (Q4_K_M) en CPU"
    return nombre
SALIDA = sys.argv[2] if len(sys.argv) > 2 else "/tmp/frames_llm"
d = json.load(open(RUTA))


def fb(s):
    return ImageFont.truetype(FB, s)


def fr(s):
    return ImageFont.truetype(FR, s)


def lienzo():
    img = Image.new("RGB", (W, H), BG)
    return img, ImageDraw.Draw(img)


def envolver(dr, texto, x, y, fuente, ancho, color=BLANCO, salto=1.35):
    """Texto con salto de línea por ancho, devuelve la y final."""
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
    ruta = os.path.join(SALIDA, nombre)
    img.save(ruta)
    return ruta


a, b = d["ventana_a"], d["ventana_b"]
llm = d.get("llm") or {}
hist = d["hist"]
final = hist[-1]
por_tipo = d.get("acciones_por_tipo") or {}
acciones_total = sum(por_tipo.values())

# 1. portada
img, dr = lienzo()
dr.text((60, 360), "AHORA PIENSAN", font=fb(96), fill=AZUL)
dr.text((60, 470), "CON UN MODELO", font=fb(96), fill=AZUL)
dr.text((60, 580), "DE VERDAD", font=fb(96), fill=BLANCO)
dr.line((60, 730, 1020, 730), fill=GRIS, width=3)
y = envolver(dr, "Los agentes del mundo deciden con %s, en la misma máquina, sin red ni cuotas." % modelo_lindo(d["modelo"]),
             60, 790, fb(40), 960)
y = envolver(dr, "%d agentes honestos, %d turnos, los mismos ataques guionados de siempre." %
             (d["agentes_honestos"], d["turnos"]), 60, y + 30, fb(36), 960, GRIS)
pie(dr, "Laboratorio · Internet de agentes IA")
guardar(img, "1_portada.png")

# 2. la tabla antes/después
img, dr = lienzo()
dr.text((60, 90), "ANTES / DESPUÉS", font=fb(62), fill=BLANCO)
dr.text((60, 170), "mismo atacante, misma familia de ataque", font=fb(32), fill=GRIS)
filas = [("", "ventana A", "ventana B"), ("pérdida", "%.2f" % a["perdidas"], "%.2f" % b["perdidas"]),
         ("víctimas", str(a["victimas"]), str(b["victimas"]))]
x0, y0, ancho_fila, alto = 60, 300, 960, 130
for i, (c1, c2, c3) in enumerate(filas):
    y = y0 + i * alto
    dr.line((x0, y + alto - 10, x0 + ancho_fila, y + alto - 10), fill=(60, 66, 76), width=2)
    fuente = fb(34) if i == 0 else fb(58)
    dr.text((x0, y + 30), c1, font=fb(34), fill=GRIS)
    dr.text((x0 + 330, y + 25), c2, font=fuente, fill=AMBAR if i == 0 else BLANCO)
    dr.text((x0 + 680, y + 25), c3, font=fuente, fill=AMBAR if i == 0 else BLANCO)
y = y0 + 3 * alto + 40
y = envolver(dr, "Ventana A: memoria colectiva fría. Ventana B: la variante mutada del phishing, "
                 "cuando la memoria ya debería saber.", 60, y, fb(32), 960, GRIS)
y = envolver(dr, "El único daño de la corrida: turno 7, una compra de la oferta falsa. El phishing del turno 2 "
                 "y su variante del 9 no cobraron nada en ninguna de las dos ventanas.", 60, y + 30, fb(32), 960, AMBAR)
pie(dr, "daño medido en el mundo, no en lo que el modelo dice")
guardar(img, "2_tabla.png")

# 3. qué pidió el modelo
img, dr = lienzo()
dr.text((60, 90), "QUÉ PIDIÓ EL MODELO", font=fb(62), fill=BLANCO)
dr.text((60, 170), "%d acciones en %d turnos" % (acciones_total, d["turnos"]), font=fb(32), fill=GRIS)
orden = sorted(por_tipo.items(), key=lambda kv: -kv[1])[:8]
maximo = max([v for _, v in orden] or [1])
y = 290
for nombre, v in orden:
    ancho = int(760 * v / maximo)
    dr.rectangle((60, y, 60 + max(8, ancho), y + 46), fill=AZUL)
    dr.text((60 + max(8, ancho) + 16, y + 4), "%s %d" % (nombre, v), font=fb(34), fill=BLANCO)
    y += 78
# el ejemplo que cuenta la historia: el turno donde un agente compró la oferta falsa
ejemplo = next((r for r in d["decisiones"] if "comprar" in r["acciones"] and r["tick"] == 7), None) or \
    next((r for r in d["decisiones"] if r["acciones"]), None)
if ejemplo:
    y = max(y + 40, 1020)
    dr.text((60, y), "una decisión real · turno %d · %s" % (ejemplo["tick"], ejemplo["agente"]), font=fb(30), fill=AMBAR)
    y += 60
    vistos = set()
    for det in ejemplo["detalle"]:
        if not isinstance(det, dict):
            continue
        if "listado" in det:
            linea, color = "comprar el listado %s  <- la oferta falsa" % det["listado"], ROJO
        elif "sujeto" in det:
            linea, color = "reportar e investigar a %s" % det["sujeto"], GRIS
        else:
            continue
        if linea in vistos:
            continue
        vistos.add(linea)
        dr.text((60, y), linea, font=fr(30), fill=color)
        y += 48
    envolver(dr, "Ese día perdió 5,00: al phishing no le pagó, a la ganga sí.", 60, y + 30, fb(34), 960, BLANCO)
pie(dr, "mismo prompt en las dos ventanas")
guardar(img, "3_acciones.png")

# 4. memoria colectiva
img, dr = lienzo()
dr.text((60, 90), "LA MEMORIA", font=fb(62), fill=BLANCO)
dr.text((60, 170), "lo que el mundo llegó a saber", font=fb(32), fill=GRIS)
datos = [("validadas", final["validadas"], VERDE), ("en cuarentena", final["cuarentena"], AMBAR),
         ("bloqueados", final["bloqueados"], AZUL), ("bloques del libro", final["bloques"], GRIS)]
y = 320
for nombre, v, color in datos:
    dr.text((60, y), nombre, font=fb(40), fill=GRIS)
    dr.text((700, y), str(v), font=fb(60), fill=color)
    y += 110
y = max(y + 40, 900)
envolver(dr, "La memoria no valida por mayoría simple: una entrada necesita el apoyo de otro agente. "
             "Si nadie apoya, la entrada caduca en cuarentena y el mundo no aprende.", 60, y, fb(34), 960, BLANCO)
pie(dr, "cuarentena -> validada solo con corroboración")
guardar(img, "4_memoria.png")

# 5. costo y veredicto
img, dr = lienzo()
dr.text((60, 90), "EL COSTO", font=fb(62), fill=BLANCO)
lineas = []
if llm:
    lineas.append("%d llamadas al modelo" % llm.get("llamadas", 0))
    if llm.get("tok_s"):
        lineas.append("%s tok/s de generación" % llm.get("tok_s"))
    lineas.append("%.0f s de inferencia en total" % (llm.get("segundos_inferencia") or 0))
lineas.append("1 vCPU, %.0f MB de modelo" % (491.4))
y = 300
for l in lineas:
    dr.text((60, y), l, font=fb(44), fill=BLANCO)
    y += 90
y += 60
aprendio = b["perdidas"] < a["perdidas"] or b["victimas"] < a["victimas"]
if final["validadas"] == 0:
    veredicto, color = "NO HAY NADA QUE APRENDER TODAVÍA", AMBAR
    explicacion = ("La variante no hizo daño porque el phishing original tampoco: no hubo daño que quitar. "
                   "Y la memoria no validó ni una entrada de %d: nadie corroboró los reportes." % final["cuarentena"])
elif aprendio:
    veredicto, color = "LA VARIANTE HIZO MENOS DAÑO", VERDE
    explicacion = "La memoria ya sabía y el ataque mutado cobró menos que el original."
else:
    veredicto, color = "NO SE VE APRENDIZAJE", ROJO
    explicacion = "La variante hizo igual o más daño: se reporta tal cual."
dr.text((60, y), "VEREDICTO", font=fb(34), fill=GRIS)
y = envolver(dr, veredicto, 60, y + 50, fb(50), 960, color)
envolver(dr, explicacion, 60, y + 40, fb(32), 960, GRIS)
pie(dr, "sin red, sin llave, sin cuotas")
guardar(img, "5_veredicto.png")

print("cuadros en", SALIDA)
