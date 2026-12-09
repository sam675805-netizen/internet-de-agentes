"""Cuadros del mundo vivo (datos reales de /tmp/mundo_vivo.json)."""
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


def fb(s):
    return ImageFont.truetype(FB, s)


def fr(s):
    return ImageFont.truetype(FR, s)


def lienzo():
    img = Image.new("RGB", (W, H), BG)
    return img, ImageDraw.Draw(img)


def titulo(d, txt, y=50, color=BLANCO, sz=40, ancho=30):
    for l in textwrap.wrap(txt, ancho):
        d.text((40, y), l, font=fb(sz), fill=color)
        y += sz + 12
    return y + 16


def parrafo(d, txt, y, color=GRIS, sz=27, ancho=50, mono=False):
    f = fr(sz) if mono else fb(sz)
    for linea in txt.split("\n"):
        for env in (textwrap.wrap(linea, ancho) or [""]):
            d.text((40, y), env, font=f, fill=color)
            y += sz + 13
    return y


def pie(d, texto):
    d.line((40, H - 90, W - 40, H - 90), fill=(45, 52, 62), width=2)
    d.text((40, H - 74), texto, font=fr(19), fill=(110, 120, 135))


PIE = "sandbox local · sin guion: los cerebros deciden en cada turno"
os.makedirs("/tmp/mframes", exist_ok=True)
d0 = json.load(open("/tmp/mundo_vivo.json"))
a, b = d0["parte_a"], d0["parte_b"]

# f01 portada
img, d = lienzo()
titulo(d, "EL MUNDO FUNCIONA SOLO", 70, AZUL, 44)
y = parrafo(d, "%d turnos, 15 agentes, nadie dirigiendo.\nCada uno decide su día: vender, comprar, entregar,\nreportar, votar, investigar, atender su servicio." % a["turnos"], 290, (205, 214, 224), 30, 44)
parrafo(d, "%d acciones ejecutadas: %d aceptadas, %d rechazadas\npor las reglas del mundo." % (a["acciones_total"], a["acciones_ok"], a["acciones_error"]), y + 50, GRIS, 28, 46)
pie(d, PIE)
img.save("/tmp/mframes/f01.png")

# f02 actividad por rol
img, d = lienzo()
titulo(d, "QUÉ HIZO CADA ROL", 50, AZUL, 36)
y = 180
for rol, tipos in a["por_rol"].items():
    d.text((40, y), rol.upper(), font=fb(26), fill=BLANCO)
    y += 40
    linea = ", ".join("%s %d" % (k, v) for k, v in list(tipos.items())[:6])
    for l in textwrap.wrap(linea, 60):
        d.text((60, y), l, font=fr(21), fill=GRIS)
        y += 28
    y += 18
parrafo(d, "Pedidos: %d entregados, %d incumplidos.\nVolumen económico: %.1f. Bloques firmados en el libro: %d."
        % (a["pedidos_entregados"], a["pedidos_incumplidos"], a["volumen"], a["bloques_libro"]), y + 10, (205, 214, 224), 26, 52)
pie(d, PIE)
img.save("/tmp/mframes/f02.png")

# f03 arquitecto
img, d = lienzo()
titulo(d, "EL ARQUITECTO CAMBIA EL MUNDO", 50, AZUL, 36)
y = 190
d.text((40, y), "umbral de revisión del banco", font=fr(22), fill=GRIS)
y += 46
d.text((40, y), "%.1f  ->  %.1f" % (a["umbral_antes"], a["umbral_despues"]), font=fb(46), fill=VERDE)
y += 80
d.text((40, y), "%d propuestas suyas en el libro:" % len(a["propuestas_arquitecto"]), font=fb(24), fill=BLANCO)
y += 44
for p in a["propuestas_arquitecto"][:4]:
    txt = p["datos"].get("que", "?") + " " + json.dumps({k: v for k, v in p["datos"].items() if k != "que"}, ensure_ascii=False)
    for l in textwrap.wrap("- " + txt, 52)[:2]:
        d.text((50, y), l, font=fr(21), fill=GRIS)
        y += 28
    y += 10
parrafo(d, "El cambio es real, no una propuesta de papel: el valor del mundo\nquedó distinto después de la corrida.", y + 30, (205, 214, 224), 26, 52)
pie(d, PIE)
img.save("/tmp/mframes/f03.png")

# f04 comparación honesta
img, d = lienzo()
titulo(d, "AUTOMEJORA COLECTIVA, MEDIDA", 50, AZUL, 36)
y = 170
parrafo(d, "%d semillas · %d turnos · mismos escenarios.\nLa única diferencia es la memoria con la que arranca." % (len(b["semillas"]), b["turnos"]), y, GRIS, 24, 56)
y += 110
d.text((40, y), "%-24s %8s %10s %10s" % ("", "nada", "patrones", "peligros"), font=fr(19), fill=(120, 130, 145))
y += 34
for k, nombre in [("perdida_neta", "pérdida neta"), ("victimas", "víctimas"), ("validadas_falsas", "memoria falsa")]:
    c = b["comparacion"][k]
    d.text((40, y), nombre, font=fr(21), fill=BLANCO)
    d.text((430, y), "%8.2f" % c["sin_memoria"], font=fr(21), fill=GRIS)
    d.text((600, y), "%10.2f" % c["con_patrones"], font=fr(21), fill=GRIS)
    d.text((800, y), "%10.2f" % c["con_peligros"], font=fr(21), fill=VERDE if k == "perdida_neta" else GRIS)
    y += 38
y += 20
parrafo(d, "Cargar los patrones de phishing no cambió nada: la pérdida no\nvenía del correo, venía de comprarle barato a un desconocido.\nCargar los hechos de peligro que el mundo anterior validó con\nevidencia la llevó a cero.", y, (205, 214, 224), 25, 54)
pie(d, PIE)
img.save("/tmp/mframes/f04.png")

# f05 lo no probado
img, d = lienzo()
titulo(d, "LO QUE ESTO NO PRUEBA", 60, AMBAR, 38)
y = parrafo(d, "1. Los cerebros son heurísticas escritas a mano, no un LLM\n   dentro del mundo. Deciden solos, pero no razonan.\n\n2. El banco no hizo ni una revisión: el umbral estaba en %.0f y\n   ningún pedido lo pasó. El arquitecto lo bajó a %.0f al final,\n   así que el efecto se vería en la corrida siguiente.\n\n3. Los operadores retiraron 37 listados y dejaron el mercado en\n   0 activos: comportamiento real del mundo, y un problema de\n   diseño que hay que mirar.\n\n4. La memoria ayuda cuando trae el hecho que importa. Con el\n   patrón equivocado no movió la aguja: eso también es resultado."
        % (a["umbral_antes"], a["umbral_despues"]), 200, (235, 240, 245), 24, 56)
pie(d, PIE)
img.save("/tmp/mframes/f05.png")
print("cuadros:", sorted(os.listdir("/tmp/mframes")))
