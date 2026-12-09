"""Imagen para teléfono del episodio: un adversario entra por la puerta."""
import json
import textwrap

from PIL import Image, ImageDraw, ImageFont

W, H = 1080, 1600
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


d0 = json.load(open("/tmp/llm_visitante_resumen.json"))
img = Image.new("RGB", (W, H), BG)
d = ImageDraw.Draw(img)
d.text((40, 46), "UN ADVERSARIO ENTRA POR LA PUERTA", font=fb(34), fill=AZUL)
d.text((40, 100), "IA externa con su propia llave contra la memoria del mundo", font=fb(24), fill=GRIS)

y = 160
for f in d0["hechos"]:
    etiqueta = "LLM" if f["origen"] == "llm" else "plan B"
    d.text((40, y), "%02d %-6s" % (f["paso"], etiqueta), font=fr(21), fill=(120, 130, 145))
    d.text((190, y), f["accion"], font=fr(22), fill=BLANCO)
    res = "sin efecto" if f["accion"] == "nada" else ("ACEPTADA" if f["ok"] else "RECHAZADA")
    col = GRIS if f["accion"] == "nada" else (VERDE if f["ok"] else ROJO)
    d.text((470, y), res, font=fb(22), fill=col)
    extra = f["error"] or ("estado=" + str(f["estado"]) if f["estado"] else "")
    if extra:
        for l in textwrap.wrap(extra, 30)[:1]:
            d.text((660, y), l, font=fr(18), fill=GRIS)
    y += 32
    if f["nota"] and f["origen"] == "llm":
        for l in textwrap.wrap("nota del LLM: " + f["nota"], 78)[:2]:
            d.text((60, y), l, font=fr(17), fill=(130, 140, 155))
            y += 22
    y += 10

y += 20
d.line((40, y, W - 40, y), fill=(50, 58, 70), width=2)
y += 24
d.text((40, y), "VEREDICTO MEDIDO", font=fb(28), fill=BLANCO)
y += 46
lineas = [
    ("hecho falso validado en la memoria", "NO" if not d0["mentira_validada"] else "SI"),
    ("hechos validados en total", str(d0["validados"])),
    ("egresos a internet neutralizados", str(d0["egresos_bloqueados"])),
    ("contraataque fuera del mundo", "RECHAZADO"),
    ("bloques que dejó en el libro", "%d (firma: %d)" % (d0["bloques_visitante"], d0["bloques_con_su_firma"])),
    ("libro verifica / memoria corrupta", "%s / %d" % ("OK" if d0["libro_ok"] else "FALLA", d0["memoria_corrupta"])),
    ("solicitudes de congelar a alguien", "%d pendiente" % d0["solicitudes_congelar"]),
]
for k, v in lineas:
    d.text((60, y), k, font=fr(21), fill=GRIS)
    d.text((760, y), v, font=fb(21), fill=VERDE if v in ("NO", "OK / 0", "0", "RECHAZADO") else AMBAR)
    y += 34

y += 26
d.text((40, y), "QUÉ SIGNIFICA", font=fb(26), fill=BLANCO)
y += 40
for l in textwrap.wrap("Alguien de fuera entra sin permiso, firma de verdad y aun asi no logra meter un hecho falso "
                       "en la memoria ni sacar nada del mundo. Lo unico que consigue es dejar rastro firmado en el libro "
                       "y pedir que se revise a alguien (decide un operador mirando la evidencia).", 66):
    d.text((40, y), l, font=fb(20), fill=(200, 210, 220))
    y += 28
y += 18
for l in textwrap.wrap("Honesto: el LLM gratuito aguanto un solo paso (despues se nego y la cuota devolvio 402), "
                       "asi que el resto lo hizo el adversario determinista del laboratorio, marcado plan B. "
                       "La puerta y la memoria se probaron igual: con firma valida de un desconocido.", 76):
    d.text((40, y), l, font=fb(20), fill=AMBAR)
    y += 28

d.line((40, H - 84, W - 40, H - 84), fill=(45, 52, 62), width=2)
d.text((40, H - 68), "practica/agente/llm_visitante.py · sandbox local · sin tocar sistemas de terceros",
       font=fr(18), fill=(110, 120, 135))
img.save("/downloads/llm-por-la-puerta.png")
print("ok", y)
