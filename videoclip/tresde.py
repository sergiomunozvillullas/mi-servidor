"""Motor 3D pequeño (sin tarjeta gráfica) y objetos 3D que aparecen cuando la letra los nombra.

Si cantas «cuervo», entra una bandada de cuervos 3D batiendo las alas justo en esa palabra; «hada» trae un hada
de luz con estela; «corazón/quiero» corazones 3D girando; «congelado/frío» cristales de hielo y nieve;
«sakura/rosa/flor» pétalos; «fuego» brasas; «llorar/lluvia» lluvia; «noche/estrellas» estrellas;
«dinero» billetes; «mariposa» mariposas.

Las mallas se proyectan con perspectiva, se ordenan por profundidad, se iluminan (luz + borde de color) y se
pintan con OpenCV con bordes suavizados. Rápido: unos pocos milisegundos por fotograma.
"""
import math
import os
import random
import re
import unicodedata

import cv2
import numpy as np

W, H = 1080, 1920
FOCAL = 1100.0
LUZ = np.array([-0.4, 0.7, -0.6], np.float32)
LUZ /= np.linalg.norm(LUZ)


# --------------------------------------------------------------------------------------------
# Motor
# --------------------------------------------------------------------------------------------

def rotacion(rx=0.0, ry=0.0, rz=0.0):
    cx, sx, cy, sy, cz, sz = math.cos(rx), math.sin(rx), math.cos(ry), math.sin(ry), math.cos(rz), math.sin(rz)
    mx = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]], np.float32)
    my = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]], np.float32)
    mz = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]], np.float32)
    return mz @ my @ mx


class Lienzo:
    """Capa RGBA donde se pintan los objetos de un fotograma; luego se mezcla sobre la imagen."""

    def __init__(self):
        self.capa = np.zeros((H, W, 4), np.uint8)
        self.caja = None  # zona tocada (para mezclar solo ahí)
        self.tris = []
        self.luces = []

    def _tocar(self, x0, y0, x1, y1):
        x0, y0, x1, y1 = max(0, int(x0) - 4), max(0, int(y0) - 4), min(W, int(x1) + 4), min(H, int(y1) + 4)
        if x1 <= x0 or y1 <= y0:
            return
        self.caja = (x0, y0, x1, y1) if self.caja is None else (
            min(self.caja[0], x0), min(self.caja[1], y0), max(self.caja[2], x1), max(self.caja[3], y1))

    def malla(self, v, caras, color, opacidad=1.0, borde=(255, 255, 255), brillo=0.0, contorno=0.8, plano=False):
        """v: vértices en el mundo (N,3) con z>0 hacia el fondo. Se acumulan triángulos para pintarlos en orden."""
        if v[:, 2].min() < 0.3:
            return
        p = np.empty((len(v), 2), np.float32)
        p[:, 0] = W / 2 + FOCAL * v[:, 0] / v[:, 2]
        p[:, 1] = H / 2 - FOCAL * v[:, 1] / v[:, 2]
        idx = np.asarray(caras, np.int32)
        a, b, c = v[idx[:, 0]], v[idx[:, 1]], v[idx[:, 2]]
        n = np.cross(b - a, c - a)
        ln = np.linalg.norm(n, axis=1)
        ok = ln > 1e-9
        n = n[ok] / ln[ok, None]
        centro = ((a + b + c) / 3)[ok]
        idx = idx[ok]
        n[(n * centro).sum(1) > 0] *= -1  # mirando hacia atrás: se da la vuelta (mallas finas, 2 caras)
        luz = np.ones(len(n), np.float32) if plano else 0.35 + 0.65 * np.maximum(0, n @ LUZ)
        borde_k = np.maximum(0, 1 - np.abs(n[:, 2])) ** 1.5 * contorno  # luz de contorno de color
        cols = np.clip(np.array(color, np.float32)[None] * luz[:, None] + np.array(borde, np.float32)[None]
                       * borde_k[:, None] + brillo * 255, 0, 255)
        pts = p[idx]
        for k in range(len(idx)):
            self.tris.append((float(centro[k, 2]), pts[k], cols[k], opacidad))

    def mancha(self, x, y, radio, color, fuerza=1.0):
        """Punto de luz suave que SUMA brillo (hadas, chispas, nieve, brasas…)."""
        r = max(1, int(radio))
        if r > 16:
            r = min(400, r // 4 * 4)  # pocos tamaños distintos: los sprites se guardan
        self.luces.append((x, y, r, color, fuerza))

    def pintar(self):
        for _, pts, col, op in sorted(self.tris, key=lambda t: -t[0]):  # de lejos a cerca
            entero = np.round(pts * 16).astype(np.int32)
            cv2.fillConvexPoly(self.capa, entero, (int(col[0]), int(col[1]), int(col[2]), int(255 * op)),
                               lineType=cv2.LINE_AA, shift=4)
            self._tocar(pts[:, 0].min(), pts[:, 1].min(), pts[:, 0].max(), pts[:, 1].max())
        self.tris = []

    def mezclar(self, img):
        """Mezcla los objetos sobre la imagen (PIL RGB): luces sumando brillo y mallas encima."""
        from PIL import Image
        self.pintar()
        if self.caja is None and not self.luces:
            return img
        base = np.array(img)
        for x, y, r, color, fuerza in self.luces:
            x0, y0 = int(x) - r, int(y) - r
            sx0, sy0, dx0, dy0 = max(0, -x0), max(0, -y0), max(0, x0), max(0, y0)
            ancho, alto = min(2 * r + 1 - sx0, W - dx0), min(2 * r + 1 - sy0, H - dy0)
            if ancho <= 0 or alto <= 0:
                continue
            luz = (_sprite(r)[sy0:sy0 + alto, sx0:sx0 + ancho, None] * np.array(color, np.float32) * fuerza)
            zona = base[dy0:dy0 + alto, dx0:dx0 + ancho]
            base[dy0:dy0 + alto, dx0:dx0 + ancho] = cv2.add(zona, luz.astype(np.uint8))
        if self.caja is not None:
            x0, y0, x1, y1 = self.caja
            capa = self.capa[y0:y1, x0:x1]
            sel = capa[..., 3] > 0  # solo los píxeles donde hay algo pintado
            if sel.any():
                zona = base[y0:y1, x0:x1]
                c = capa[sel].astype(np.uint16)
                z = zona[sel].astype(np.uint16)
                al = c[:, 3:4]
                zona[sel] = ((z * (255 - al) + c[:, :3] * al) // 255).astype(np.uint8)
        return Image.fromarray(base)


_SPRITES = {}


def _sprite(r):
    if r not in _SPRITES:
        yy, xx = np.mgrid[-r:r + 1, -r:r + 1].astype(np.float32)
        _SPRITES[r] = np.clip(1 - np.sqrt(xx * xx + yy * yy) / r, 0, 1) ** 2
    return _SPRITES[r]


# --------------------------------------------------------------------------------------------
# Mallas
# --------------------------------------------------------------------------------------------

def malla_cuervo(aleteo):
    """Cuervo de pocos polígonos (alas con plumas en la punta). aleteo en radianes."""
    ca, sa = math.cos(aleteo), math.sin(aleteo)
    v = [[0, 0, 0.55], [0, 0.13, 0], [0.16, 0, 0], [-0.16, 0, 0], [0, -0.12, 0], [0, 0, -0.45],  # cuerpo 0-5
         [0, 0.08, 0.78], [0.10, 0.05, 0.62], [-0.10, 0.05, 0.62], [0, 0.0, 0.98],              # cabeza y pico 6-9
         [0.16, 0, -0.85], [-0.16, 0, -0.85], [0, 0, -0.95]]                                     # cola 10-12
    caras = [(0, 1, 2), (0, 2, 4), (0, 4, 3), (0, 3, 1), (5, 2, 1), (5, 4, 2), (5, 3, 4), (5, 1, 3),
             (6, 7, 8), (6, 8, 9), (6, 9, 7), (7, 9, 8), (0, 7, 6), (0, 6, 8), (5, 10, 12), (5, 12, 11)]
    # (envergadura, z) del contorno del ala: raíz delante, codo, 4 plumas, codo detrás, raíz detrás
    perfil = [(0.10, 0.24), (0.45, 0.22), (0.80, 0.10), (1.05, 0.0), (0.90, -0.07), (1.02, -0.13),
              (0.86, -0.19), (0.94, -0.26), (0.60, -0.30), (0.10, -0.30)]
    for lado in (1, -1):
        base = len(v)
        for envergadura, z in perfil:
            dobla = max(0.0, envergadura - 0.5)  # la mano del ala se curva un poco más
            v.append([lado * (0.1 + (envergadura - 0.1) * ca), 0.03 + (envergadura - 0.1) * sa - 0.25 * dobla * sa, z])
        n = len(perfil)
        caras += [(base, base + k, base + k + 1) for k in range(1, n - 1)]  # abanico desde la raíz delantera
    return np.array(v, np.float32), caras


def malla_corazon(segmentos=24, grosor=0.25):
    pts = []
    for k in range(segmentos):
        t = 2 * math.pi * k / segmentos
        pts.append((16 * math.sin(t) ** 3 / 17, (13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t)
                                                 - math.cos(4 * t)) / 17))
    n = len(pts)
    v = [(x, y, -grosor / 2) for x, y in pts] + [(x, y, grosor / 2) for x, y in pts] + [(0, 0.1, -grosor / 2),
                                                                                         (0, 0.1, grosor / 2)]
    caras = []
    for k in range(n):
        j = (k + 1) % n
        caras += [(2 * n, k, j), (2 * n + 1, n + j, n + k), (k, n + k, n + j), (k, n + j, j)]
    return np.array(v, np.float32), caras


def malla_cristal():
    v = np.array([[0, 1, 0], [0, -1, 0], [0.35, 0, 0], [-0.35, 0, 0], [0, 0, 0.35], [0, 0, -0.35]], np.float32)
    caras = [(0, 2, 4), (0, 4, 3), (0, 3, 5), (0, 5, 2), (1, 4, 2), (1, 3, 4), (1, 5, 3), (1, 2, 5)]
    return v, caras


def malla_toro(R=0.8, r=0.22, n=18, m=8):
    v = []
    for a in np.linspace(0, 2 * math.pi, n, endpoint=False):
        for b in np.linspace(0, 2 * math.pi, m, endpoint=False):
            v.append(((R + r * math.cos(b)) * math.cos(a), (R + r * math.cos(b)) * math.sin(a), r * math.sin(b)))
    caras = []
    for i in range(n):
        for j in range(m):
            a, b = i * m + j, ((i + 1) % n) * m + j
            c, d = ((i + 1) % n) * m + (j + 1) % m, i * m + (j + 1) % m
            caras += [(a, b, c), (a, c, d)]
    return np.array(v, np.float32), caras


def malla_abanico(contorno):
    """Lámina con forma (pétalo, ala) a partir de un contorno 2D, en triángulos desde el centro."""
    v = [(0.0, 0.0, 0.0)] + [(x, y, 0.0) for x, y in contorno]
    n = len(contorno)
    return np.array(v, np.float32), [(0, 1 + k, 1 + (k + 1) % n) for k in range(n)]


def malla_petalo():
    return malla_abanico([(0.5 * math.sin(a) * (1 - 0.3 * math.cos(a)), 0.32 * math.cos(a))
                          for a in np.linspace(0, 2 * math.pi, 10, endpoint=False)])


def malla_ala():
    return malla_abanico([(0.0, 0.1), (0.35, 0.55), (0.75, 0.6), (0.95, 0.25), (0.7, -0.05), (0.85, -0.45),
                          (0.45, -0.6), (0.1, -0.2)])


def malla_lamina(ancho=1.0, alto=0.5):
    """Plano fino (billetes, pétalos, alas de mariposa)."""
    v = np.array([[-ancho / 2, -alto / 2, 0], [ancho / 2, -alto / 2, 0], [ancho / 2, alto / 2, 0],
                  [-ancho / 2, alto / 2, 0]], np.float32)
    return v, [(0, 1, 2), (0, 2, 3)]


# --------------------------------------------------------------------------------------------
# Efectos (cada uno vive desde que se canta su palabra hasta un poco después de la frase)
# --------------------------------------------------------------------------------------------

def _norm(t):
    t = unicodedata.normalize("NFD", t.lower())
    return re.sub(r"[^a-z0-9ñ]", "", "".join(c for c in t if unicodedata.category(c) != "Mn"))


PALABRAS = {
    "cuervos": ("cuervo", "cuervos", "crow", "crows", "pajaro", "pajaros", "alas", "volar", "vuelo", "vuela"),
    "hada": ("hada", "hadas", "fairy", "magia", "magico", "magica", "angel"),
    "corazones": ("corazon", "corazones", "amor", "quiero", "querer", "quieres", "enamorado", "enamorada", "beso",
                  "besos", "love", "heart"),
    "hielo": ("congelado", "congelada", "frio", "fria", "hielo", "subzero", "nieve", "invierno", "helado", "helados",
              "cero", "ice", "frozen", "cold"),
    "petalos": ("sakura", "rosa", "rosas", "flor", "flores", "petalos", "primavera", "jardin"),
    "fuego": ("fuego", "quema", "quemar", "arde", "arder", "llamas", "infierno", "caliente", "fire", "lava"),
    "lluvia": ("llorar", "lloro", "lloras", "lagrimas", "lagrima", "lluvia", "llueve", "tormenta", "rain"),
    "estrellas": ("estrella", "estrellas", "noche", "luna", "cielo", "universo", "stars", "night"),
    "dinero": ("dinero", "money", "billete", "billetes", "pasta", "plata", "rico", "millones", "cash"),
    "mariposas": ("mariposa", "mariposas", "butterfly"),
}
INDICE = {_norm(p): efecto for efecto, lista in PALABRAS.items() for p in lista}


def detectar(lineas):
    """[(efecto, inicio, fin)] según las palabras de la letra (con su tiempo exacto)."""
    eventos = []
    for k, l in enumerate(lineas):
        sig = lineas[k + 1].inicio if k + 1 < len(lineas) else l.fin + 3
        for p in l.palabras:
            efecto = INDICE.get(_norm(p.texto))
            if efecto and not any(e == efecto and abs(i - p.inicio) < 2.5 for e, i, _ in eventos):
                eventos.append((efecto, max(0.0, p.inicio - 0.25), max(p.inicio + 3.2, min(sig + 1.0, l.fin + 2.5))))
    return eventos


class Efectos:
    def __init__(self, lineas, semilla=0, acento=(255, 120, 180)):
        self.eventos = detectar(lineas)
        self.semilla = semilla
        self.acento = tuple(int(c) for c in acento)
        self.corazon = malla_corazon()
        self.cristal = malla_cristal()
        self.lamina = malla_lamina()
        self.petalo = malla_petalo()
        self.ala = malla_ala()
        if self.eventos:
            print("[3d] Objetos 3D por la letra: " + ", ".join(f"{e} {i:.1f}s" for e, i, _ in self.eventos), flush=True)

    def hay(self, t):
        return any(i <= t < f for _, i, f in self.eventos)

    def aplicar(self, img, t, golpe):
        activos = [(e, i, f) for e, i, f in self.eventos if i <= t < f]
        if not activos:
            return img
        lz = Lienzo()
        for efecto, ini, fin in activos:
            vida = t - ini
            aparece = min(1.0, vida / 0.4) * min(1.0, (fin - t) / 0.6)
            rng = random.Random(hash((efecto, round(ini, 2), self.semilla)) & 0xFFFFFFFF)
            getattr(self, "_" + efecto)(lz, vida, aparece, golpe, rng)
        return lz.mezclar(img)

    # --- cada efecto -------------------------------------------------------------------------

    def _cuervos(self, lz, vida, aparece, golpe, rng):
        lado = rng.choice((-1, 1))
        for k in range(rng.randint(4, 6)):
            vel = rng.uniform(1.3, 2.0)
            x = lado * (-3.6 + vida * vel + k * 0.55) + rng.uniform(-0.3, 0.3)
            y = rng.uniform(-0.6, 2.2) + 0.2 * math.sin(vida * 2 + k)
            z = rng.uniform(5.0, 8.0) - vida * 0.25
            aleteo = 0.85 * math.sin(vida * 10 + k * 1.7)
            v, caras = malla_cuervo(aleteo)
            giro = rotacion(-0.9 + 0.15 * math.sin(vida * 3 + k), lado * (math.pi / 2 - 0.5),
                            0.2 * math.sin(vida * 5 + k))
            v = (v * 0.95) @ giro.T + np.array([x, y, z], np.float32)
            if v[:, 2].min() < 0.3:
                continue
            cx, cy = v[:, 0].mean() / v[:, 2].mean(), v[:, 1].mean() / v[:, 2].mean()
            lz.mancha(W / 2 + FOCAL * cx, H / 2 - FOCAL * cy, 1.1 * FOCAL / v[:, 2].mean(), self.acento,
                      0.35 * aparece)  # halo de luz detrás: el cuervo se recorta incluso en fondos oscuros
            lz.malla(v, caras, (14, 13, 20), opacidad=aparece, contorno=0, plano=True)

    def _hada(self, lz, vida, aparece, golpe, rng):
        cx = math.sin(vida * 1.1) * 1.4
        cy = 0.6 + math.sin(vida * 1.7) * 0.8
        z = 4.2 + math.cos(vida * 0.9) * 1.2
        sx, sy = W / 2 + FOCAL * cx / z, H / 2 - FOCAL * cy / z
        brillo = (255, 236, 170)
        for k in range(14):  # estela de chispas
            tt = vida - k * 0.06
            px = W / 2 + FOCAL * math.sin(tt * 1.1) * 1.4 / (4.2 + math.cos(tt * 0.9) * 1.2)
            py = H / 2 - FOCAL * (0.6 + math.sin(tt * 1.7) * 0.8) / (4.2 + math.cos(tt * 0.9) * 1.2)
            lz.mancha(px + rng.uniform(-6, 6), py + rng.uniform(-6, 6), 7 - k * 0.4, brillo, aparece * (1 - k / 14))
        aleteo = 0.9 * math.sin(vida * 26)
        for lado in (-1, 1):  # alas transparentes
            v, caras = self.lamina
            ala = (v * np.array([0.5, 0.75, 1], np.float32)) @ rotacion(0, lado * (0.4 + aleteo), lado * 0.5).T
            ala = ala + np.array([cx + lado * 0.22, cy + 0.12, z], np.float32)
            lz.malla(ala, caras, (190, 230, 255), opacidad=0.45 * aparece, borde=(255, 255, 255), brillo=0.15)
        lz.mancha(sx, sy, 34 * (1 + 0.2 * golpe), brillo, 0.55 * aparece)
        lz.mancha(sx, sy, 12, (255, 255, 255), aparece)

    def _corazones(self, lz, vida, aparece, golpe, rng):
        v0, caras = self.corazon
        for k in range(rng.randint(4, 6)):
            x = rng.uniform(-2.2, 2.2)
            y = -3.5 + (vida * rng.uniform(0.9, 1.4) + rng.uniform(0, 2.5)) % 7.5
            z = rng.uniform(4.5, 8)
            esc = rng.uniform(0.35, 0.6) * (1 + 0.12 * golpe)
            v = (v0 * esc) @ rotacion(0.2, vida * rng.uniform(1.5, 2.5) + k, 0.1).T + np.array([x, y, z], np.float32)
            lz.malla(v, caras, (235, 40, 90), opacidad=aparece, borde=(255, 200, 220), brillo=0.05 * golpe)

    def _hielo(self, lz, vida, aparece, golpe, rng):
        v0, caras = self.cristal
        for k in range(rng.randint(5, 7)):
            x, y, z = rng.uniform(-2.4, 2.4), rng.uniform(-3, 3), rng.uniform(4, 9)
            esc = rng.uniform(0.25, 0.55)
            v = (v0 * esc) @ rotacion(vida * 0.7 + k, vida * 1.1 + k, 0.3).T + np.array([x, y - vida * 0.12, z], np.float32)
            lz.malla(v, caras, (150, 220, 255), opacidad=0.75 * aparece, borde=(255, 255, 255), brillo=0.1)
        for k in range(70):  # nieve
            x = (rng.uniform(0, W) + math.sin(vida + k) * 30) % W
            y = (rng.uniform(0, H) + vida * rng.uniform(60, 160)) % H
            lz.mancha(x, y, rng.uniform(2, 5), (240, 248, 255), 0.85 * aparece)

    def _petalos(self, lz, vida, aparece, golpe, rng):
        v0, caras = self.petalo
        for k in range(22):
            x = rng.uniform(-2.6, 2.6) + math.sin(vida * 1.3 + k) * 0.4
            y = 3.6 - (vida * rng.uniform(0.6, 1.1) + rng.uniform(0, 7)) % 7.5
            z = rng.uniform(3, 7.5)
            v = (v0 * 0.55) @ rotacion(0.9 + 0.5 * math.sin(vida * 1.6 + k), vida * 1.2 + k, k).T
            lz.malla(v + np.array([x, y, z], np.float32), caras, (255, 170, 205), opacidad=0.9 * aparece,
                     borde=(255, 235, 245))

    def _fuego(self, lz, vida, aparece, golpe, rng):
        for k in range(55):
            x = rng.uniform(0, W) + math.sin(vida * 2 + k) * 25
            y = H - (vida * rng.uniform(140, 320) + rng.uniform(0, H)) % H
            r = rng.uniform(5, 14) * (1 + 0.5 * golpe)
            col = (255, rng.randint(110, 190), 40)
            lz.mancha(x, y, r * 2.5, col, 0.35 * aparece)
            lz.mancha(x, y, r * 0.6, (255, 230, 170), aparece)

    def _lluvia(self, lz, vida, aparece, golpe, rng):
        for k in range(90):
            x = rng.uniform(0, W)
            y = (rng.uniform(0, H) + vida * rng.uniform(900, 1400)) % H
            largo = rng.uniform(20, 46)
            for s in range(4):
                lz.mancha(x - s * 2, y - s * largo / 4, 2, (200, 220, 255), 0.5 * aparece * (1 - s / 4))

    def _estrellas(self, lz, vida, aparece, golpe, rng):
        for k in range(45):
            x, y = rng.uniform(0, W), rng.uniform(0, H * 0.6)
            parpadeo = 0.5 + 0.5 * math.sin(vida * rng.uniform(2, 5) + k)
            r = rng.uniform(2, 5) * (1 + parpadeo)
            lz.mancha(x, y, r, (255, 250, 230), aparece * (0.4 + 0.6 * parpadeo))
            if r > 6:
                for dx, dy in ((r * 2, 0), (-r * 2, 0), (0, r * 2), (0, -r * 2)):
                    lz.mancha(x + dx, y + dy, 2, (255, 250, 230), 0.6 * aparece * parpadeo)

    def _dinero(self, lz, vida, aparece, golpe, rng):
        v0, caras = self.lamina
        for k in range(14):
            x = rng.uniform(-2.4, 2.4)
            y = 3.8 - (vida * rng.uniform(0.7, 1.2) + rng.uniform(0, 7.5)) % 7.8
            z = rng.uniform(3.5, 7.5)
            v = (v0 * np.array([0.95, 0.45, 1], np.float32)) @ rotacion(0.8 + 0.6 * math.sin(vida * 2 + k),
                                                                         vida * 1.1 + k, 0.4 * k).T
            lz.malla(v + np.array([x, y, z], np.float32), caras, (70, 170, 90), opacidad=aparece, borde=(210, 255, 210))

    def _mariposas(self, lz, vida, aparece, golpe, rng):
        v0, caras = self.ala
        for k in range(5):
            cx = math.sin(vida * 0.8 + k * 1.3) * 1.8
            cy = math.cos(vida * 0.6 + k) * 2.2
            z = 3.5 + k * 0.6
            aleteo = 1.2 * abs(math.sin(vida * 12 + k))
            color = [(255, 150, 60), (120, 200, 255), (255, 120, 210)][k % 3]
            for lado in (-1, 1):
                ala = (v0 * np.array([lado * 0.55, 0.55, 1], np.float32)) @ rotacion(0.5, lado * aleteo, 0).T
                ala = ala + np.array([cx, cy, z], np.float32)
                lz.malla(ala, caras, color, opacidad=0.95 * aparece, borde=(255, 255, 255))


# --------------------------------------------------------------------------------------------
# Objetos creados por IA (objetos.py): una imagen recortada + su profundidad = figura con relieve
# que gira en perspectiva y se mueve por la pantalla.
# --------------------------------------------------------------------------------------------

def _pegar(base, rgba, x, y, opacidad=1.0):
    """Pega rgba (uint8 HxWx4) con su esquina en (x, y) sobre base (uint8 HxWx3), recortando bordes."""
    h, w = rgba.shape[:2]
    x, y = int(x), int(y)
    sx0, sy0, dx0, dy0 = max(0, -x), max(0, -y), max(0, x), max(0, y)
    ancho, alto = min(w - sx0, W - dx0), min(h - sy0, H - dy0)
    if ancho <= 0 or alto <= 0:
        return
    trozo = rgba[sy0:sy0 + alto, sx0:sx0 + ancho]
    al = trozo[..., 3:4].astype(np.uint16)
    if opacidad < 0.999:
        al = (al * opacidad).astype(np.uint16)
    zona = base[dy0:dy0 + alto, dx0:dx0 + ancho]
    zona[:] = ((zona.astype(np.uint16) * (255 - al) + trozo[..., :3].astype(np.uint16) * al) // 255).astype(np.uint8)


class Figura:
    RELIEVE = 0.12  # cuánto sobresale (en proporción al tamaño)

    def __init__(self, ruta_png):
        from PIL import Image
        img = Image.open(ruta_png).convert("RGBA")
        w0, h0 = img.size
        try:
            d = np.asarray(Image.open(ruta_png[:-4] + ".prof.png").convert("L").resize((w0, h0)), np.float32) / 255
        except OSError:
            d = np.zeros((h0, w0), np.float32)
        m = int(max(w0, h0) * 0.22)  # margen: para el halo y para que al girar no se corte
        self.rgba = cv2.copyMakeBorder(np.asarray(img), m, m, m, m, cv2.BORDER_CONSTANT, value=(0, 0, 0, 0))
        d = cv2.copyMakeBorder(d, m, m, m, m, cv2.BORDER_CONSTANT, value=0)
        h, w = self.rgba.shape[:2]
        self.lado = max(w0, h0)
        a = self.rgba[..., 3].astype(np.float32) / 255
        d = cv2.GaussianBlur(d * a, (0, 0), 2)
        self.prof = d * self.RELIEVE * self.lado
        gy, gx = np.gradient(cv2.GaussianBlur(d, (0, 0), 3))
        self.nx, self.ny = np.clip(gx * 40, -1, 1), np.clip(gy * 40, -1, 1)  # inclinación de la superficie
        self.h, self.w = h, w
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        self.u, self.v = xx - w / 2, yy - h / 2
        halo = cv2.GaussianBlur(self.rgba[..., 3], (0, 0), self.lado / 16)
        self._cache = {}
        self.halo = np.clip(halo.astype(np.float32) / 255 * 1.6, 0, 1)

    def _tam(self, escala):
        """Copias ya reducidas (se guardan por tamaño): así el giro se calcula solo con los píxeles necesarios."""
        escala = max(0.05, round(escala * 20) / 20)
        if escala not in self._cache:
            w, h = max(4, int(self.w * escala)), max(4, int(self.h * escala))
            interp = cv2.INTER_AREA if escala < 1 else cv2.INTER_LINEAR
            yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
            self._cache[escala] = (cv2.resize(self.rgba, (w, h), interpolation=interp),
                                   cv2.resize(self.prof, (w, h)) * escala, cv2.resize(self.nx, (w, h)),
                                   cv2.resize(self.ny, (w, h)), xx - w / 2, yy - h / 2, w, h)
        return self._cache[escala]

    def vista(self, giro, cabeceo, escala):
        """La figura vista girada (giro: eje vertical, cabeceo: horizontal), en RGBA al tamaño pedido."""
        rgba, prof, nx, ny, u, v, w, h = self._tam(escala)
        s, c = math.sin(giro), max(0.25, abs(math.cos(giro)))
        sp, cp = math.sin(cabeceo), max(0.4, math.cos(cabeceo))
        mx = ((u + prof * s) / c + w / 2).astype(np.float32)
        my = ((v + prof * sp) / cp + h / 2).astype(np.float32)
        if math.cos(giro) < 0:  # se ve por detrás: espejo
            mx = w - mx
        img = cv2.remap(rgba, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))
        # brillo que se desliza por la superficie al girar (luz fija, objeto que gira)
        luz = cv2.remap((1 + 0.55 * (nx * (-s) + ny * (-0.4 + sp))).astype(np.float32), mx, my, cv2.INTER_LINEAR)
        img[..., :3] = np.clip(img[..., :3] * luz[..., None], 0, 255).astype(np.uint8)
        return img


class ObjetosIA:
    """Pinta en cada fotograma los objetos que decidió la IA para cada frase."""

    def __init__(self, lista, carpeta, semilla=0):
        self.eventos = []
        figuras = {}
        for e in lista or []:
            ruta = os.path.join(carpeta, e["imagen"])
            if e["imagen"] not in figuras and os.path.exists(ruta):
                try:
                    figuras[e["imagen"]] = Figura(ruta)
                except Exception as err:  # noqa: BLE001
                    print(f"[3d] No pude cargar {ruta}: {err}", flush=True)
            if e["imagen"] in figuras:
                self.eventos.append((e["inicio"], e["fin"], e.get("mov", "flota"), int(e.get("n", 1)), figuras[e["imagen"]]))
        self.semilla = semilla
        if self.eventos:
            print("[3d] Objetos de la IA: " + ", ".join(f"{e['objeto']} ({e['mov']}) {e['inicio']:.1f}s"
                                                      for e in lista if e["imagen"] in figuras), flush=True)

    def tramos(self):
        return [(i, f) for i, f, *_ in self.eventos]

    def aplicar(self, img, t, golpe, acento=(255, 200, 150)):
        activos = [e for e in self.eventos if e[0] <= t < e[1]]
        if not activos:
            return img
        from PIL import Image
        base = np.array(img)
        piezas = []
        for ini, fin, mov, n, fig in activos:
            vida, dur = t - ini, max(0.5, fin - ini)
            aparece = min(1.0, vida / 0.45) * min(1.0, (fin - t) / 0.5)
            rng = random.Random(hash((round(ini, 2), mov, self.semilla)) & 0xFFFFFFFF)
            lado = rng.choice((-1, 1))
            for k in range(n):
                r = random.Random(rng.random())
                fase = r.uniform(0, 6.28)
                prof = r.uniform(0.75, 1.25)  # unos más cerca (grandes) y otros más lejos
                grande = (0.85 if n == 1 else 0.48) * prof
                giro, cabeceo = 0.45 * math.sin(t * 0.9 + fase), 0.12 * math.sin(t * 0.7 + fase)
                if mov == "vuela":
                    p = vida / dur
                    x = W / 2 + lado * (-0.75 + 1.5 * p * r.uniform(0.85, 1.15) - k * 0.12) * W
                    y = H * r.choice((0.2, 0.28, 0.66, 0.74)) + 60 * math.sin(t * 2.2 + fase) - 120 * p
                    giro, cabeceo = lado * 0.6 + 0.15 * math.sin(t * 3 + fase), 0.25 * math.sin(t * 6 + fase)
                    grande *= 0.8
                elif mov in ("cae", "sube"):
                    v = r.uniform(0.18, 0.3) * H
                    y = (-0.15 * H + (vida * v + r.uniform(0, H)) % (1.3 * H))
                    y = y if mov == "cae" else H - y
                    x = r.uniform(0.1, 0.9) * W + 40 * math.sin(t * 1.5 + fase)
                    giro, cabeceo = 1.1 * math.sin(t * 1.4 + fase), 0.4 * math.sin(t * 1.1 + fase)
                    grande *= 0.75
                elif mov == "aparece":
                    e = min(1.0, vida / 1.3)
                    e = 1 - (1 - e) ** 3
                    grande *= 0.12 + 0.88 * e
                    x = W / 2 + (k - (n - 1) / 2) * 320 + 30 * math.sin(t + fase)
                    y = H * 0.27 + 25 * math.sin(t * 1.2 + fase) + (k % 2) * 160
                else:  # flota / gira / late: arriba, encima de la letra
                    x = W / 2 + (k - (n - 1) / 2) * 330 + 40 * math.sin(t * 0.6 + fase)
                    y = H * 0.27 + 35 * math.sin(t * 1.1 + fase) + (k % 2) * 170
                    if mov == "gira":
                        giro = 0.95 * math.sin(t * 1.5 + fase)
                    elif mov == "late":
                        grande *= 1 + 0.18 * golpe
                grande *= 1 + 0.05 * golpe
                piezas.append((grande, x, y, giro, cabeceo, fig, aparece))
        for grande, x, y, giro, cabeceo, fig, aparece in sorted(piezas, key=lambda p: p[0]):  # lejos primero
            esc = grande * 560 / fig.lado
            vista = fig.vista(giro, cabeceo, esc)
            hh, ww = vista.shape[:2]
            # halo de luz detrás (tono de la letra): se separa del fondo
            halo = cv2.resize(fig.halo, (ww, hh))
            luz = (halo[..., None] * np.array(acento, np.float32) * 0.55 * aparece).astype(np.uint8)
            x0, y0 = int(x - ww / 2), int(y - hh / 2)
            sx0, sy0, dx0, dy0 = max(0, -x0), max(0, -y0), max(0, x0), max(0, y0)
            a, b = min(ww - sx0, W - dx0), min(hh - sy0, H - dy0)
            if a > 0 and b > 0:
                zona = base[dy0:dy0 + b, dx0:dx0 + a]
                zona[:] = cv2.add(zona, luz[sy0:sy0 + b, sx0:sx0 + a])
            _pegar(base, vista, x0, y0, aparece)
        return Image.fromarray(base)
