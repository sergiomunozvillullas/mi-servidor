"""Efectos de «look» por plano para el estilo Realista: vhs, neon, luces (fugas de luz / destellos) y pinterest.

aplicar(img_pil, tipo, t, i, golpe) -> img_pil. Todo con OpenCV/numpy (rápido).
"""
import math
import random
from datetime import datetime

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

TIPOS = ("vhs", "neon", "luces", "pinterest")
# qué efectos pegan con cada ánimo (se repiten para dar más peso)
POR_ANIMO = {"triste": ["pinterest", "pinterest", "vhs", "luces"],
             "sexy": ["neon", "neon", "luces", "vhs"],
             "fiesta": ["neon", "vhs", "luces", "luces"],
             "romantica": ["pinterest", "luces", "luces", "vhs"]}

_cache = {}


def _fuente(tam):
    if tam not in _cache:
        for r in ("/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
                  "/usr/share/fonts/truetype/liberation/LiberationMono-Bold.ttf"):
            try:
                _cache[tam] = ImageFont.truetype(r, tam)
                break
            except OSError:
                continue
        else:
            _cache[tam] = ImageFont.load_default()
    return _cache[tam]


def _vhs(a, t, i, golpe):
    h, w = a.shape[:2]
    a = cv2.addWeighted(a, 0.85, np.full_like(a, (24, 20, 28)), 0.15, 0)   # negros lavados
    gris = cv2.cvtColor(a, cv2.COLOR_RGB2GRAY)
    a = cv2.addWeighted(a, 0.8, cv2.merge([gris, gris, gris]), 0.2, 0)
    k = 6 + int(6 * golpe)                                                    # colores corridos
    a[..., 0] = np.roll(a[..., 0], k, axis=1)
    a[..., 2] = np.roll(a[..., 2], -k // 2, axis=1)
    a[::4] = (a[::4] * 0.82).astype(np.uint8)                                 # líneas de barrido
    y = int((t * 260) % (h + 200)) - 100                                       # banda de «tracking»
    if 0 <= y < h - 40:
        banda = a[y:y + 40].copy()
        a[y:y + 40] = np.roll(banda, int(20 + 30 * math.sin(t * 7)), axis=1)
        a[y:y + 40] = cv2.add(a[y:y + 40], np.full_like(a[y:y + 40], 30))
    ruido = np.random.default_rng(i).integers(0, 28, (h // 4, w // 4, 1), dtype=np.uint8)
    a = cv2.add(a, cv2.resize(np.repeat(ruido, 3, axis=2), (w, h), interpolation=cv2.INTER_NEAREST))
    img = Image.fromarray(a)
    d = ImageDraw.Draw(img)
    f = _fuente(44)
    seg = int(t)
    d.text((70, 190), "PLAY ▶" if (i // 15) % 2 else "PLAY", font=f, fill=(240, 240, 240))
    d.text((70, h - 230), f"{datetime(2002, 8, 14):%b. %d %Y}".upper(), font=f, fill=(240, 240, 240))
    d.text((w - 70, h - 230), f"0:{seg // 60:02d}:{seg % 60:02d}", font=f, fill=(240, 240, 240), anchor="ra")
    return img


_LUT = {}


def _luts():
    if not _LUT:
        x = np.arange(256, dtype=np.float32) / 255
        magenta, cian = np.array([255, 40, 170], np.float32), np.array([20, 200, 255], np.float32)
        neon = cian[None] * (1 - x[:, None]) * 0.5 + magenta[None] * x[:, None]
        _LUT["neon"] = np.clip(neon, 0, 255).astype(np.uint8).reshape(256, 1, 3)
        # pinterest: negros levantados, cálido suave, contraste bajo (curva por canal)
        base = x * 0.84 + 0.1
        pin = np.stack([base * 1.04, base, base * 0.93], 1)
        _LUT["pinterest"] = cv2.merge([np.clip(pin[:, c] * 255, 0, 255).astype(np.uint8) for c in range(3)]).reshape(1, 256, 3)
    return _LUT


def _brillo(a, umbral, fuerza, color=(1.0, 1.0, 1.0)):
    """Resplandor de las zonas claras (calculado pequeño y ampliado)."""
    h, w = a.shape[:2]
    peq = cv2.resize(a, (w // 8, h // 8), interpolation=cv2.INTER_AREA)
    peq = cv2.subtract(peq, np.full_like(peq, umbral))
    peq = cv2.GaussianBlur(peq, (0, 0), 3)
    return cv2.multiply(cv2.resize(peq, (w, h)), (fuerza * color[0], fuerza * color[1], fuerza * color[2], 0))


def _neon(a, t, i, golpe):
    gris = cv2.cvtColor(a, cv2.COLOR_RGB2GRAY)
    tinte = _luts()["neon"][gris, 0]
    a = cv2.addWeighted(a, 0.62, tinte, 0.45, 0)
    return Image.fromarray(cv2.add(a, _brillo(a, 150, 0.7 + 0.5 * golpe)))


def _luces(a, t, i, golpe):
    h, w = a.shape[:2]
    capa = np.zeros((h // 8, w // 8, 3), np.uint8)                       # fugas de luz que se mueven
    r = random.Random(i // 45)
    for k in range(3):
        cx = (0.2 + 0.6 * r.random() + 0.25 * math.sin(t * (0.6 + k * 0.3) + k)) * w / 8
        cy = (0.1 + 0.8 * r.random()) * h / 8
        color = [(255, 120, 40), (255, 60, 80), (255, 200, 120)][k]
        cv2.circle(capa, (int(cx), int(cy)), int(w / 8 * (0.22 + 0.08 * k)), color, -1)
    capa = cv2.GaussianBlur(capa, (0, 0), w / 8 * 0.14)
    a = cv2.addWeighted(a, 1.0, cv2.resize(capa, (w, h)), 0.22 + 0.2 * golpe, 0)
    gris = cv2.cvtColor(a, cv2.COLOR_RGB2GRAY)                            # destellos horizontales (anamórficos)
    peq = cv2.resize(cv2.subtract(gris, np.full_like(gris, 205)), (w // 4, h // 4))
    estela = cv2.resize(cv2.GaussianBlur(peq, (151, 1), 0), (w, h))
    a = cv2.add(a, cv2.multiply(cv2.merge([estela, estela, estela]), (1.0, 1.4, 1.9, 0)))
    desplaza = int(4 + 8 * golpe)                                         # aberración de color
    a[..., 0] = np.roll(a[..., 0], desplaza, axis=1)
    return Image.fromarray(a)


def _pinterest(a, t, i, golpe):
    a = cv2.LUT(a, _luts()["pinterest"])
    gris = cv2.cvtColor(a, cv2.COLOR_RGB2GRAY)
    a = cv2.addWeighted(a, 0.8, cv2.merge([gris, gris, gris]), 0.2, 0)   # colores suaves
    return Image.fromarray(cv2.add(a, _brillo(a, 170, 0.5)))


def aplicar(img, tipo, t, i, golpe=0.0):
    if tipo not in TIPOS:
        return img
    a = np.asarray(img).copy()
    return {"vhs": _vhs, "neon": _neon, "luces": _luces, "pinterest": _pinterest}[tipo](a, t, i, golpe)
