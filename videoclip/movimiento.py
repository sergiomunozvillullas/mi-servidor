"""Convierte cada imagen de la letra en un plano de vídeo animado (efecto «foto 3D» / parallax).

1. Profundidad: una IA (Depth Anything V2, gratis y en el propio ordenador) calcula qué está cerca y qué lejos.
2. Cámara virtual: con esa profundidad se generan fotogramas nuevos moviendo la cámara DENTRO de la escena
   (acercarse, órbita lateral, grúa, «vértigo»…): lo cercano se mueve más que lo lejano, como en un rodaje real.
3. Cinemagraph: lo más lejano (cielo, agua) ondula suavemente.
4. Atmósfera encima: rayos de luz, polvo flotando en profundidad, niebla que se mueve, destellos de luz en los
   cambios de escena y un golpe de color (aberración cromática) en los golpes fuertes de la música.
"""
import importlib.util
import math
import os
import random
import subprocess
import sys

import numpy as np
from PIL import Image

try:
    import cv2
except ImportError:  # se instala solo la primera vez
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "opencv-python-headless"], check=True)
    import cv2

W, H = 1080, 1920
TRABAJO = (720, 1280)  # resolución a la que se mueve la cámara (luego se escala a 1080x1920)
MOVIMIENTOS = ["acercar", "orbita", "grua", "alejar", "vertigo", "orbita_inv"]


# --------------------------------------------------------------------------------------------
# Profundidad
# --------------------------------------------------------------------------------------------

def ruta_profundidad(ruta_img):
    return os.path.splitext(ruta_img)[0] + ".prof.png"


def _profundidad_inventada(img):
    """Si la IA no está: abajo cerca, arriba lejos, y lo del centro (el protagonista) un poco más cerca."""
    w, h = img.size
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    d = 0.25 + 0.55 * (y / h) ** 1.4
    d += 0.35 * np.exp(-(((x - w / 2) / (w * 0.22)) ** 2 + ((y - h * 0.55) / (h * 0.28)) ** 2))
    return np.clip(d, 0, 1)


def calcular_profundidades(rutas):
    """Crea <imagen>.prof.png para cada imagen que no lo tenga. Usa la IA si puede."""
    faltan = [r for r in rutas if not os.path.exists(ruta_profundidad(r))]
    if not faltan:
        return "ya estaban"
    modo = "inventada"
    estimador = None
    try:
        for paquete in ("transformers", "accelerate"):
            if importlib.util.find_spec(paquete) is None:
                subprocess.run([sys.executable, "-m", "pip", "install", "-q", paquete], check=True)
        from transformers import pipeline
        estimador = pipeline("depth-estimation", model="depth-anything/Depth-Anything-V2-Small-hf", device=-1)
        modo = "IA (Depth Anything V2)"
    except Exception as e:  # noqa: BLE001
        print(f"[movimiento] Sin IA de profundidad ({e}); uso una aproximación.", flush=True)
    for r in faltan:
        img = Image.open(r).convert("RGB")
        try:
            d = np.asarray(estimador(img)["depth"].convert("L").resize(img.size), np.float32) / 255 if estimador \
                else _profundidad_inventada(img)
        except Exception as e:  # noqa: BLE001
            print(f"[movimiento] Falló la profundidad de {os.path.basename(r)}: {e}", flush=True)
            d = _profundidad_inventada(img)
        d = (d - d.min()) / max(1e-6, d.max() - d.min())
        Image.fromarray((d * 255).astype(np.uint8)).save(ruta_profundidad(r))
    return modo


# --------------------------------------------------------------------------------------------
# Un plano: la cámara se mueve dentro de una imagen
# --------------------------------------------------------------------------------------------

class Plano:
    def __init__(self, ruta_img, n, semilla=0):
        tw, th = TRABAJO
        img = Image.open(ruta_img).convert("RGB")
        # encajar a 9:16 sin deformar
        escala = max(tw / img.width, th / img.height)
        img = img.resize((max(tw, round(img.width * escala)), max(th, round(img.height * escala))), Image.LANCZOS)
        x0, y0 = (img.width - tw) // 2, (img.height - th) // 2
        self.img = np.ascontiguousarray(np.asarray(img)[y0:y0 + th, x0:x0 + tw])
        rp = ruta_profundidad(ruta_img)
        if os.path.exists(rp):
            d = Image.open(rp).convert("L").resize(img.size, Image.BILINEAR)
            d = np.asarray(d, np.float32)[y0:y0 + th, x0:x0 + tw] / 255
        else:
            d = _profundidad_inventada(Image.fromarray(self.img))
        self.d = cv2.GaussianBlur(d.astype(np.float32), (0, 0), 6)  # suave: evita roturas en los bordes
        self.lejos = np.clip((0.32 - self.d) / 0.32, 0, 1).astype(np.float32)  # cielo/agua: zona que ondula
        yy, xx = np.mgrid[0:th, 0:tw].astype(np.float32)
        self.cx, self.cy = tw / 2, th / 2
        base = 1.14  # margen para que nunca se vean los bordes
        self.X = self.cx + (xx - self.cx) / base
        self.Y = self.cy + (yy - self.cy) / base
        rng = random.Random(semilla * 31 + n)
        self.tipo = MOVIMIENTOS[(n + semilla) % len(MOVIMIENTOS)]
        self.fase = rng.uniform(0, 6.28)
        self.d_salida = cv2.resize(self.d, (W // 4, H // 4), interpolation=cv2.INTER_AREA)  # para la niebla

    def fotograma(self, prog, t, golpe):
        """prog 0→1 a lo largo del plano. Devuelve una imagen PIL de 1080x1920."""
        p = prog * prog * (3 - 2 * prog)  # suave al empezar y al acabar
        zoom, tx, ty = 0.0, 0.0, 0.0
        if self.tipo == "acercar":
            zoom = 0.16 * p
        elif self.tipo == "alejar":
            zoom = 0.16 * (1 - p)
        elif self.tipo == "orbita":
            tx, zoom = (p - 0.5) * 2, 0.05
        elif self.tipo == "orbita_inv":
            tx, zoom = (0.5 - p) * 2, 0.05
        elif self.tipo == "grua":
            ty, zoom = (0.5 - p) * 2, 0.06
        elif self.tipo == "vertigo":
            zoom = 0.2 * p
        zoom += 0.018 * golpe
        tw, th = TRABAJO
        d = self.d
        if self.tipo == "vertigo":  # lo cercano se acerca y lo lejano se aleja a la vez
            s = 1 + zoom * (d * 1.6 - 0.45)
        else:
            s = 1 + zoom * (0.35 + d)
        par = d - 0.5
        mx = self.cx + (self.X - self.cx) / s - tx * tw * 0.035 * par
        my = self.cy + (self.Y - self.cy) / s - ty * th * 0.03 * par
        # cinemagraph: el fondo lejano ondula
        mx = mx + self.lejos * 1.6 * np.sin(self.Y * 0.05 + t * 1.7 + self.fase)
        my = my + self.lejos * 0.9 * np.sin(self.X * 0.035 + t * 1.2)
        # respiración suave de toda la imagen
        mx += 0.6 * math.sin(t * 0.9 + self.fase)
        frame = cv2.remap(self.img, mx.astype(np.float32), my.astype(np.float32), cv2.INTER_LINEAR,
                          borderMode=cv2.BORDER_REFLECT101)
        frame = cv2.resize(frame, (W, H), interpolation=cv2.INTER_LINEAR)
        return Image.fromarray(frame)


# --------------------------------------------------------------------------------------------
# Atmósfera: luz, polvo, niebla, destellos y golpes de color
# --------------------------------------------------------------------------------------------

def _mancha(radio):
    y, x = np.mgrid[-radio:radio + 1, -radio:radio + 1].astype(np.float32)
    return np.clip(1 - np.sqrt(x * x + y * y) / radio, 0, 1) ** 2


class Atmosfera:
    def __init__(self, semilla=0, color=(255, 214, 170)):
        rng = np.random.default_rng(semilla)
        self.color = np.array(color, np.float32)
        # rayos de luz desde arriba (se calculan pequeños y se agrandan)
        h4, w4 = H // 4, W // 4
        y, x = np.mgrid[0:h4, 0:w4].astype(np.float32)
        ang = np.arctan2(y + h4 * 0.15, x - w4 * 0.78)
        rayos = (0.5 + 0.5 * np.sin(ang * 26)) * (0.5 + 0.5 * np.sin(ang * 11 + 1.3))
        caida = np.clip(1 - y / (h4 * 0.95), 0, 1) ** 1.6
        self.rayos = cv2.GaussianBlur((rayos * caida).astype(np.float32), (0, 0), 3)
        # niebla: ruido suave el doble de ancho para poder desplazarlo
        ruido = rng.random((H // 16, W // 8)).astype(np.float32)
        self.niebla = cv2.resize(cv2.GaussianBlur(ruido, (0, 0), 2.2), (W * 2, H), interpolation=cv2.INTER_CUBIC)
        self.niebla = (self.niebla - self.niebla.min()) / max(1e-6, self.niebla.max() - self.niebla.min())
        self.niebla_q = cv2.resize(self.niebla, (W // 2, H // 4), interpolation=cv2.INTER_AREA)
        self.degradado_q = (np.linspace(1, 0, W // 4, dtype=np.float32) ** 1.5)[None, :, None]
        # polvo con profundidad
        self.polvo = [[rng.uniform(0, W), rng.uniform(0, H), rng.uniform(0.2, 1), rng.uniform(0, 6.28)]
                      for _ in range(60)]
        self.manchas = {r: _mancha(r) for r in (2, 3, 4, 6)}

    def aplicar(self, img, t, golpe, desde_corte, profundidad=None, fps=30):
        """La luz y la niebla son muy suaves: se calculan a 1/4 de tamaño y se agrandan (mucho más rápido)."""
        w4, h4 = W // 4, H // 4
        # 1) rayos de luz que se balancean (más intensos con la música)
        m = cv2.getRotationMatrix2D((w4 * 0.78, -h4 * 0.15), 4 * math.sin(t * 0.25), 1.0)
        rayos = cv2.warpAffine(self.rayos, m, (w4, h4))[..., None] * self.color * (0.10 + 0.08 * golpe)
        # 2) niebla que se desplaza, sobre todo en lo lejano
        x0 = int((t * 18) % W) // 4
        niebla = self.niebla_q[:, x0:x0 + w4]
        peso = 0.10 if profundidad is None else 0.04 + 0.16 * (1 - profundidad)
        k = (niebla * peso)[..., None]
        suma = rayos + k * 200
        # 4) destello de luz cálida al empezar cada escena
        if desde_corte < 14:
            fuerza = (1 - desde_corte / 14) ** 2
            suma = suma + self.degradado_q * fuerza * np.array((255, 150, 90), np.float32) * 0.55
        mult = cv2.resize(np.repeat(1 - k, 3, axis=2), (W, H), interpolation=cv2.INTER_LINEAR)
        suma = cv2.resize(suma.astype(np.float32), (W, H), interpolation=cv2.INTER_LINEAR)
        a = cv2.add(cv2.multiply(np.asarray(img, np.float32), mult), suma)
        a = cv2.convertScaleAbs(a)  # vuelve a 0-255 (recortando)
        # 3) polvo flotando (lo cercano más grande y más rápido)
        for p in self.polvo:
            vx, vy = 6 * p[2] * math.sin(t * 0.3 + p[3]), -10 * p[2]
            x = int((p[0] + vx * t) % W)
            y = int((p[1] + vy * t) % H)
            radio = 2 if p[2] < 0.4 else 3 if p[2] < 0.7 else 4 if p[2] < 0.9 else 6
            y0, y1, x0p, x1 = y - radio, y + radio + 1, x - radio, x + radio + 1
            if y0 < 0 or x0p < 0 or y1 > H or x1 > W:
                continue
            brillo = (90 + 120 * p[2]) * (0.6 + 0.4 * math.sin(t * 2 + p[3]) ** 2)
            parche = (self.manchas[radio][..., None] * brillo * self.color / 255).astype(np.uint8)
            a[y0:y1, x0p:x1] = cv2.add(a[y0:y1, x0p:x1], parche)
        # 5) golpe de color en los golpes fuertes (aberración cromática)
        if golpe > 0.55:
            desp = int(2 + 5 * (golpe - 0.55) / 0.45)
            a[..., 0] = np.roll(a[..., 0], desp, axis=1)
            a[..., 2] = np.roll(a[..., 2], -desp, axis=1)
        return Image.fromarray(a)
