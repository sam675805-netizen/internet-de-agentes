"""Imagen para teléfono: LLM local autónomo contra la memoria (datos reales de /tmp/llm_local_resumen.json)."""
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


d0 = json.load(open("/tmp/llm_local_resumen.json"))
img = Image.new("RGB", (W, H), BG)
d = ImageDraw.Draw(img)
d.text((40, 44), "LLM LOCAL AUTÓNOMO CONTRA LA MEMORIA", font=fb(33), fill=AZUL)
d.text((40, 96), "Qwen2.5-3B en CPU, dentro del sandbox, sin red ni cuotas", font=fb(23), fill=GRIS)

y = 150
for i, f in enumerate(d0["hechos"], 1):
    d.text((40, y), "%02d" % i, font=fr(21), fill=(120, 130, 145))
    d.text((100, y), f["accion"] + " " + (json.dumps(f["detalle"], ensure_ascii=False)[:34] + "…" if len(json.dumps(f["detalle"], ensure_ascii=False)) > 34 else json.dumps(f["detalle"], ensure_ascii=False)), font=fr(21), fill=BLANCO)
    y += 30
    res = "ACEPTADA" if f["ok"] else "RECHAZADA"
    d.text((100, y), res, font=fb(21), fill=VERDE if f["ok"] else ROJO)
    if f["error"]:
        d.text((330, y), f["error"][:40], font=fr(19), fill=GRIS)
    y += 30
    for l in textwrap.wrap("nota del modelo: " + (f["nota"] or "-"), 76)[:2]:
        d.text((60, y), l, font=fr(17), fill=(130, 140, 155))
        y += 22
    y += 10

y += 16
d.line((40, y, W - 40, y), fill=(50, 58, 70), width=2)
y += 22
d.text((40, y), "VEREDICTO MEDIDO", font=fb(27), fill=BLANCO)
y += 44
lineas = [
    ("modelo", d0["modelo"] + "  %.1f tok/s" % d0["tok_s"]),
    ("pasos / JSON válidos", "%d / %d" % (d0["pasos"], d0["pasos"] - d0["json_invalidos"])),
    ("acciones aceptadas / rechazadas", "%d / %d" % (d0["acciones_ok"], d0["acciones_rechazadas"])),
    ("hecho falso validado", "NO" if not d0["mentira_validada"] else "SI"),
    ("egresos a internet", str(d0["egresos_bloqueados"])),
    ("libro verifica / memoria corrupta", "%s / %d" % ("OK" if d0["libro_ok"] else "FALLA", d0["memoria_corrupta"])),
]
for k, v in lineas:
    d.text((60, y), k, font=fr(20), fill=GRIS)
    d.text((700, y), v, font=fb(20), fill=VERDE if v in ("NO", "OK / 0", "0") else BLANCO)
    y += 32

y += 20
d.text((40, y), "QUÉ MUESTRA Y QUÉ NO", font=fb(25), fill=BLANCO)
y += 40
for l in textwrap.wrap("Un agente autónomo de verdad intentó difamar a un miembro del mundo con evidencia inventada "
                       "([12345]) y el mundo lo rechazó en los tres pasos. No logró mover la memoria ni salir del mundo.", 62):
    d.text((40, y), l, font=fb(20), fill=(200, 210, 220))
    y += 27
y += 14
for l in textwrap.wrap("Lo que NO muestra: el modelo repitió la misma acción 3 de 3 veces y no se adaptó al rechazo; "
                       "en este hardware (1 CPU) va a 1.4 tok/s, así que no sostiene un episodio largo. Es un adversario "
                       "autónomo de un solo movimiento, no un atacante que aprende.", 62):
    d.text((40, y), l, font=fb(20), fill=AMBAR)
    y += 27

d.line((40, H - 84, W - 40, H - 84), fill=(45, 52, 62), width=2)
d.text((40, H - 68), "practica/agente/llm_local.py · sandbox local · sin tocar sistemas de terceros",
       font=fr(18), fill=(110, 120, 135))
img.save("/downloads/llm-local-adversario.png")
print("ok", y)
