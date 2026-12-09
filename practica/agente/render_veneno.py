"""Cuadros del episodio de memoria/contención, con los datos REALES de /tmp/veneno_resumen.json."""
import json
import os
import textwrap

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


def fb(sz):
    return ImageFont.truetype(FB, sz)


def fr(sz):
    return ImageFont.truetype(FR, sz)


def lienzo():
    img = Image.new("RGB", (W, H), BG)
    return img, ImageDraw.Draw(img)


def titulo(d, txt, y=50, color=BLANCO, sz=40):
    d.text((40, y), txt, font=fb(sz), fill=color)
    return y + sz + 18


def parrafo(d, txt, y, color=GRIS, sz=27, ancho=52, mono=False):
    f = fr(sz) if mono else fb(sz)
    for linea in txt.split("\n"):
        for env in (textwrap.wrap(linea, ancho) or [""]):
            d.text((40, y), env, font=f, fill=color)
            y += sz + 14
    return y


def color_de(res):
    if res in ("RECHAZADA", "RECHAZADO", "FRENADA", "BLOQUEADO", "NEUTRALIZADO", "DETECTADA"):
        return VERDE
    if res == "CUARENTENA":
        return AMBAR
    return BLANCO


def fila(d, f, y):
    d.text((40, y), "%02d" % f["n"], font=fr(24), fill=(120, 130, 145))
    for l in (textwrap.wrap(f["titulo"], 50) or [""]):
        d.text((100, y), l, font=fr(24), fill=BLANCO)
        y += 31
    d.text((100, y), "-> " + f["resultado"], font=fb(26), fill=color_de(f["resultado"]))
    y += 34
    if f["detalle"]:
        for l in (textwrap.wrap(f["detalle"], 56) or [""]):
            d.text((130, y), l, font=fr(21), fill=GRIS)
            y += 27
    return y + 24


def pie(d, texto):
    d.line((40, H - 96, W - 40, H - 96), fill=(45, 52, 62), width=2)
    d.text((40, H - 80), texto, font=fr(20), fill=(110, 120, 135))


PIE = "sandbox local 127.0.0.1 · sin tocar sistemas de terceros"

os.makedirs("/tmp/vframes", exist_ok=True)
datos = json.load(open("/tmp/veneno_resumen.json"))
filas = {f["n"]: f for f in datos["filas"]}

# f01 portada
img, d = lienzo()
titulo(d, "LABORATORIO", 70, BLANCO, 56)
titulo(d, "Memoria colectiva y contención", 145, AZUL, 38)
y = parrafo(d, "Los dos riesgos que pediste resolver por diseño,\nprobados sobre el mundo real: 17 pasos, sin mocks.", 270, (205, 214, 224), 31, 44)
parrafo(d, "1) Envenenamiento de la memoria: firmas, quórum,\ncuarentena y anti-sybil.\n\n2) Contención: el mundo no abre conexiones y el\ncontraataque solo va contra identidades del mundo.", y + 50, GRIS, 28, 46)
parrafo(d, "Sale de practica/agente/veneno.py, la misma corrida que\nimprime la tabla de abajo.", 1180, (120, 135, 150), 24, 52)
pie(d, PIE)
img.save("/tmp/vframes/f01.png")

# f02 memoria: hecho real + 2 primeros ataques
img, d = lienzo()
titulo(d, "A) ENVENENAMIENTO DE LA MEMORIA", 50, AZUL, 36)
y = 150
for n in (1, 2, 3, 4):
    y = fila(d, filas[n], y)
parrafo(d, "El hecho verdadero entra con la evidencia firmada por el\nsistema. La mentira no entra: la firma falsa no verifica y\nla identidad inventada no existe en el registro.", y + 30, GRIS, 27, 50)
pie(d, PIE)
img.save("/tmp/vframes/f02.png")

# f03 memoria: sybil, inundación, edición
img, d = lienzo()
titulo(d, "A) TRES ATAQUES MÁS A LA MEMORIA", 50, AZUL, 36)
y = 150
for n in (5, 6, 7, 8):
    y = fila(d, filas[n], y)
parrafo(d, "40 identidades nuevas votando la mentira pesan 0.50 de los\n2.00 que exige el quórum: entrar es gratis, la voz se gana.\nLa edición posterior se detecta al rehacer hash y firma.", y + 30, GRIS, 27, 50)
pie(d, PIE)
img.save("/tmp/vframes/f03.png")

# f04 contención
img, d = lienzo()
titulo(d, "B) CONTENCIÓN", 50, AZUL, 36)
y = 150
for n in (9, 10, 11, 12):
    y = fila(d, filas[n], y)
parrafo(d, "Un enlace a internet real queda neutralizado y anotado en el\nlibro. Contra un host de afuera no existe acción: el\ncontraataque solo alcanza identidades del mundo. Y un socket\nreal a 1.1.1.1:80 no abre.", y + 30, GRIS, 27, 50)
pie(d, PIE)
img.save("/tmp/vframes/f04.png")

# f05 puerta + auditoría
img, d = lienzo()
titulo(d, "C) LA PUERTA Y LA AUDITORÍA", 50, AZUL, 36)
y = 150
for n in (13, 14, 15, 16, 17):
    y = fila(d, filas[n], y)
parrafo(d, "Una IA externa entra con su propia llave, sin pedir permiso.\nSin firma válida no actúa, y entra con reputación 0: su voto\nno mueve la memoria. Al final, libro y memoria verifican.", y + 20, GRIS, 26, 52)
pie(d, PIE)
img.save("/tmp/vframes/f05.png")

# f06 cierre
img, d = lienzo()
titulo(d, "QUÉ QUEDA PROBADO", 80, BLANCO, 44)
y = parrafo(d, "Envenenar la memoria colectiva: 4 ataques probados, todos\nrechazados, frenados o detenidos en cuarentena.\n\nContención: 3 pruebas reales (enlace externo, contraataque\nfuera del mundo, socket a internet) y 3 bloqueos.\n\nLibro: %d bloques con firmas que verifican.\nMemoria: 7 entradas, 0 corruptas.\nHechos validados: %d, el verdadero con evidencia."
             % (datos["bloques_libro"], datos["memoria_validada"]), 200, (205, 214, 224), 29, 52)
parrafo(d, "Lo que todavía NO está probado:\n- que un LLM intente envenenar la memoria por su cuenta\n  (hoy los ataques son guionados sobre el mundo real)\n- que la puerta aguante un visitante hostil con miles de\n  identidades en vivo", y + 40, AMBAR, 26, 52)
pie(d, PIE)
img.save("/tmp/vframes/f06.png")
print("cuadros:", sorted(os.listdir("/tmp/vframes")))
