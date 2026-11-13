"""Escenarios dibujados por código (no hacen falta clips): lago, paisaje, lluvia en la ventana, galaxia…

Cada escena da el fondo de cada fotograma (fotograma) y, si quiere, retoca la imagen final con la letra
ya puesta (despues). El lago usa eso para que la letra se refleje en el agua.
"""
import math
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

W, H = 1080, 1920


def _degradado(colores, alto=H, ancho=W):
    """Degradado vertical con varias paradas [(pos 0-1, (r,g,b)), ...]."""
    y = np.linspace(0, 1, alto)
    pos = [p for p, _ in colores]
    canales = [np.interp(y, pos, [c[i] for _, c in colores]) for i in range(3)]
    col = np.stack(canales, axis=1).astype(np.uint8)
    return Image.fromarray(np.repeat(col[:, None, :], ancho, axis=1), "RGB")


def _perfil(rng, ancho, base, amplitud, rugosidad=1.0):
    """Línea de montañas/colinas con varias ondas superpuestas."""
    x = np.arange(ancho)
    y = np.full(ancho, float(base))
    for k in range(5):
        frec = (0.003 + rng.random() * 0.004) * (1.9 ** k) * rugosidad
        y -= amplitud / (1.8 ** k) * np.sin(x * frec + rng.random() * 6.28)
    return y


def _silueta(perfil, color, alto=H, degradado_a=None):
    ancho = len(perfil)
    capa = Image.new("RGBA", (ancho, alto))
    d = ImageDraw.Draw(capa)
    puntos = [(x, perfil[x]) for x in range(0, ancho, 3)] + [(ancho, alto), (0, alto)]
    d.polygon(puntos, fill=(*color, 255))
    if degradado_a:  # se oscurece hacia abajo
        g = _degradado([(0, color), (1, degradado_a)], alto, ancho).convert("RGBA")
        capa = Image.composite(g, capa, capa.getchannel("A"))
    return capa


def _brillo(radio, color, fuerza=1.0):
    tam = int(radio * 4)
    img = Image.new("RGBA", (tam, tam))
    d = ImageDraw.Draw(img)
    for k in range(24, 0, -1):
        r = radio * (0.5 + 1.5 * k / 24)
        a = int(255 * fuerza * (1 - k / 24) ** 2.2)
        d.ellipse((tam / 2 - r, tam / 2 - r, tam / 2 + r, tam / 2 + r), fill=(*color, a))
    return img.filter(ImageFilter.GaussianBlur(radio / 6))


class Escena:
    nombre = ""
    acento = (232, 112, 140)
    modos = None           # estilos de letra que le quedan bien (None = todos)
    filtro = False         # ¿aplicar el filtro de color de los clips?

    def __init__(self, semilla=0, analisis=None):
        self.rng = random.Random(semilla)
        self.nrng = np.random.default_rng(semilla)
        self.a = analisis

    def fotograma(self, i, t, golpe):
        raise NotImplementedError

    def despues(self, img, i, t, golpe):
        return img


# =========================================================================================
# LAGO: cielo, luna, montañas y agua que refleja todo (también la letra)
# =========================================================================================

class Lago(Escena):
    nombre = "lago"
    HORIZONTE = 1180
    acento = (255, 196, 150)
    modos = ["letras3d", "neon", "pantalla", "camara", "ventanas"]

    def __init__(self, semilla=0, analisis=None):
        super().__init__(semilla, analisis)
        hz = self.HORIZONTE
        noche = self.rng.random() < 0.5
        if noche:
            cielo = _degradado([(0, (8, 10, 34)), (0.35, (30, 26, 74)), (0.58, (120, 70, 120)),
                                (hz / H, (236, 150, 140)), (1, (20, 20, 40))])
            astro, c_astro, pos = 70, (255, 246, 226), (self.rng.uniform(260, 820), self.rng.uniform(300, 520))
            self.monte = [(52, 36, 86), (32, 22, 58)]
        else:
            cielo = _degradado([(0, (64, 70, 140)), (0.3, (190, 120, 160)), (0.52, (255, 170, 140)),
                                (hz / H, (255, 214, 160)), (1, (40, 30, 50))])
            astro, c_astro, pos = 110, (255, 236, 190), (self.rng.uniform(300, 780), hz - 160)
            self.monte = [(150, 90, 130), (90, 50, 96)]
        base = cielo.convert("RGBA")
        g = _brillo(astro, c_astro, 0.9)
        base.alpha_composite(g, (int(pos[0] - g.width / 2), int(pos[1] - g.height / 2)))
        d = ImageDraw.Draw(base)
        d.ellipse((pos[0] - astro * 0.55, pos[1] - astro * 0.55, pos[0] + astro * 0.55, pos[1] + astro * 0.55),
                  fill=(*c_astro, 255))
        self.estrellas = [(self.rng.uniform(0, W), self.rng.uniform(0, hz * 0.6), self.rng.uniform(0.8, 2.6),
                           self.rng.uniform(0, 6.28)) for _ in range(160 if noche else 30)]
        lejos = _perfil(self.rng, W, hz - 150, 120, 1.0)
        cerca = _perfil(self.rng, W, hz - 50, 90, 1.6)
        base.alpha_composite(_silueta(lejos, self.monte[0]))
        base.alpha_composite(_silueta(cerca, self.monte[1]))
        self.base = base.convert("RGB")
        self.luciernagas = [[self.rng.uniform(0, W), self.rng.uniform(hz - 400, hz - 40), self.rng.uniform(0, 6.28)]
                            for _ in range(26)]
        n = H - hz
        self.filas_src = (hz - 1 - np.arange(n)).clip(0, H - 1)
        self.profundidad = np.linspace(0, 1, n)
        tinte = np.array((14, 22, 48), float)
        self.mezcla = (0.35 + 0.45 * self.profundidad)[:, None, None]
        self.tinte = tinte[None, None, :] * self.mezcla

    def fotograma(self, i, t, golpe):
        img = self.base.copy()
        d = ImageDraw.Draw(img, "RGBA")
        for x, y, r, fase in self.estrellas:
            a = int(140 + 110 * math.sin(t * 2 + fase))
            d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 255, 255, a))
        for l in self.luciernagas:
            l[0] += math.sin(t * 0.9 + l[2]) * 0.8
            l[1] += math.cos(t * 0.7 + l[2]) * 0.5
            a = int(90 + 120 * max(0, math.sin(t * 3 + l[2])) + 60 * golpe)
            d.ellipse((l[0] - 4, l[1] - 4, l[0] + 4, l[1] + 4), fill=(255, 236, 150, min(255, a)))
        return img

    def despues(self, img, i, t, golpe):
        arr = np.asarray(img)
        hz = self.HORIZONTE
        prof = self.profundidad
        amp = (1 + 9 * prof) * (1 + 1.2 * golpe)  # las ondas crecen con el golpe de la música
        dx = amp * np.sin(prof * 40 - t * 2.0) + 0.35 * amp * np.sin(prof * 110 + t * 2.7)
        cols = np.clip(np.arange(W)[None, :] - dx[:, None], 0, W - 1).astype(np.int32)
        agua = arr[self.filas_src[:, None], cols].astype(np.float32)
        agua = agua * (1 - self.mezcla) + self.tinte
        brillo = 1 + 0.08 * np.sin(prof * 260 - t * 4)[:, None, None]  # destellos en el agua
        agua = np.clip(agua * brillo, 0, 255).astype(np.uint8)
        salida = arr.copy()
        salida[hz:] = agua
        salida[hz:hz + 2] = np.clip(salida[hz:hz + 2].astype(int) + 40, 0, 255)
        return Image.fromarray(salida)


# =========================================================================================
# PAISAJE: atardecer con colinas en capas (paralaje), nubes y pájaros
# =========================================================================================

class Paisaje(Escena):
    nombre = "paisaje"
    acento = (255, 150, 120)

    def __init__(self, semilla=0, analisis=None):
        super().__init__(semilla, analisis)
        paletas = [
            [(0, (98, 92, 170)), (0.4, (236, 150, 170)), (0.62, (255, 196, 150)), (1, (255, 226, 190))],
            [(0, (40, 60, 120)), (0.45, (120, 150, 200)), (0.65, (250, 200, 170)), (1, (255, 236, 210))],
            [(0, (60, 30, 80)), (0.4, (200, 80, 110)), (0.62, (255, 150, 90)), (1, (255, 210, 140))],
        ]
        self.cielo = _degradado(self.rng.choice(paletas))
        self.sol = (self.rng.uniform(300, 780), 1000)
        self.g_sol = _brillo(150, (255, 228, 180), 0.8)
        nubes = Image.new("RGBA", (W * 2, 700))
        d = ImageDraw.Draw(nubes)
        for _ in range(26):
            x, y = self.rng.uniform(0, W * 2), self.rng.uniform(120, 560)
            for _ in range(5):
                rx, ry = self.rng.uniform(80, 220), self.rng.uniform(26, 60)
                ox, oy = self.rng.uniform(-120, 120), self.rng.uniform(-20, 20)
                d.ellipse((x + ox - rx, y + oy - ry, x + ox + rx, y + oy + ry), fill=(255, 236, 236, 70))
        self.nubes = nubes.filter(ImageFilter.GaussianBlur(14))
        tonos = [(170, 120, 160), (130, 86, 130), (90, 56, 100), (52, 30, 64)]
        self.capas = []
        for k, c in enumerate(tonos):
            perfil = _perfil(self.rng, W * 3, 1050 + k * 130, 110 - k * 12, 0.7 + 0.3 * k)
            self.capas.append((_silueta(perfil, c, degradado_a=tuple(int(v * 0.6) for v in c)), 4 + k * 10))
        self.pajaros = [[self.rng.uniform(-200, W), self.rng.uniform(300, 800), self.rng.uniform(1.5, 3),
                         self.rng.uniform(0, 6)] for _ in range(7)]

    def fotograma(self, i, t, golpe):
        img = self.cielo.convert("RGBA")
        img.alpha_composite(self.g_sol, (int(self.sol[0] - self.g_sol.width / 2), int(self.sol[1] - self.g_sol.height / 2)))
        d = ImageDraw.Draw(img)
        r = 80 * (1 + 0.04 * golpe)
        d.ellipse((self.sol[0] - r, self.sol[1] - r, self.sol[0] + r, self.sol[1] + r), fill=(255, 240, 210, 255))
        x_n = int(t * 12) % W
        img.alpha_composite(self.nubes.crop((x_n, 0, x_n + W, 700)), (0, 60))
        for p in self.pajaros:
            p[0] += p[2]
            if p[0] > W + 50:
                p[0] = -60
            ala = 12 * math.sin(t * 8 + p[3])
            d.line((p[0] - 18, p[1] - ala, p[0], p[1], p[0] + 18, p[1] - ala), fill=(50, 30, 60, 200), width=4)
        for capa, vel in self.capas:
            x = int(t * vel) % (capa.width - W)
            img.alpha_composite(capa.crop((x, 0, x + W, H)))
        return img.convert("RGB")


# =========================================================================================
# LLUVIA EN LA VENTANA: luces de ciudad desenfocadas, cristal empañado y gotas
# =========================================================================================

class Lluvia(Escena):
    nombre = "lluvia"
    acento = (255, 170, 110)

    def __init__(self, semilla=0, analisis=None):
        super().__init__(semilla, analisis)
        fondo = _degradado([(0, (10, 12, 28)), (0.6, (26, 22, 46)), (1, (40, 26, 40))], H + 200, W + 200).convert("RGBA")
        d = ImageDraw.Draw(fondo)
        colores = [(255, 170, 90), (255, 120, 140), (120, 180, 255), (255, 220, 150), (200, 120, 255)]
        for _ in range(70):
            x, y, r = self.rng.uniform(0, W + 200), self.rng.uniform(500, H + 200), self.rng.uniform(16, 70)
            c = self.rng.choice(colores)
            d.ellipse((x - r, y - r, x + r, y + r), fill=(*c, self.rng.randint(25, 80)))
        self.fondo = fondo.filter(ImageFilter.GaussianBlur(20)).convert("RGB")
        gotas = Image.new("RGBA", (W, H))
        d = ImageDraw.Draw(gotas)
        for _ in range(420):
            x, y, r = self.rng.uniform(0, W), self.rng.uniform(0, H), self.rng.uniform(2, 9)
            d.ellipse((x - r, y - r * 1.1, x + r, y + r * 1.1), fill=(200, 210, 240, 70))
            d.ellipse((x - r * 0.4, y - r * 0.7, x + r * 0.1, y - r * 0.2), fill=(255, 255, 255, 140))
        self.gotas = gotas
        self.chorros = [[self.rng.uniform(0, W), self.rng.uniform(-H, H), self.rng.uniform(4, 12),
                         self.rng.uniform(3, 7)] for _ in range(28)]

    def fotograma(self, i, t, golpe):
        dx, dy = 100 + 60 * math.sin(t * 0.13), 100 + 60 * math.cos(t * 0.1)
        img = self.fondo.crop((int(dx), int(dy), int(dx) + W, int(dy) + H))
        img = img.point(lambda v: min(255, int(v * (1 + 0.25 * golpe)))).convert("RGBA")
        img.alpha_composite(Image.new("RGBA", (W, H), (180, 190, 220, 34)))  # vaho
        img.alpha_composite(self.gotas)
        d = ImageDraw.Draw(img)
        for c in self.chorros:
            c[1] += c[2]
            if c[1] > H + 100:
                c[0], c[1] = self.rng.uniform(0, W), -100
            x = c[0] + 3 * math.sin(c[1] * 0.02)
            d.line((x, c[1] - 90, x, c[1]), fill=(220, 230, 255, 70), width=int(c[3] * 0.6))
            d.ellipse((x - c[3], c[1] - c[3], x + c[3], c[1] + c[3] * 1.3), fill=(230, 236, 255, 150))
        return img.convert("RGB")


# =========================================================================================
# GALAXIA: viaje por el espacio, las estrellas aceleran con la música
# =========================================================================================

class Galaxia(Escena):
    nombre = "galaxia"
    acento = (190, 140, 255)
    modos = ["letras3d", "neon", "pantalla", "camara", "notificaciones", "ventanas", "maquina", "reproductor", "chat"]

    def __init__(self, semilla=0, analisis=None):
        super().__init__(semilla, analisis)
        neb = Image.new("RGBA", (W // 4, H // 4), (4, 2, 14, 255))
        d = ImageDraw.Draw(neb)
        for _ in range(40):
            c = self.rng.choice([(120, 40, 160), (40, 80, 180), (200, 60, 120), (60, 140, 200)])
            x, y, r = self.rng.uniform(0, W / 4), self.rng.uniform(0, H / 4), self.rng.uniform(20, 90)
            d.ellipse((x - r, y - r * 0.6, x + r, y + r * 0.6), fill=(*c, self.rng.randint(8, 26)))
        self.nebulosa = neb.filter(ImageFilter.GaussianBlur(14)).resize((int(W * 1.3), int(H * 1.3)), Image.BILINEAR).convert("RGB")
        self.estrellas = self.nrng.uniform([-1, -1, 0.05], [1, 1, 1], (420, 3))
        self.vel = 0.0

    def fotograma(self, i, t, golpe):
        e = self.a.energia[i] if self.a is not None else 0.5
        self.vel = self.vel * 0.85 + (0.004 + 0.02 * e + 0.03 * golpe) * 0.15
        z = 1 + 0.15 * (0.5 + 0.5 * math.sin(t * 0.08))
        cw, ch = self.nebulosa.width / z, self.nebulosa.height / z
        x0, y0 = (self.nebulosa.width - cw) / 2, (self.nebulosa.height - ch) / 2
        img = self.nebulosa.resize((W, H), Image.BILINEAR, box=(x0, y0, x0 + cw, y0 + ch))
        d = ImageDraw.Draw(img, "RGBA")
        s = self.estrellas
        z_ant = s[:, 2].copy()
        s[:, 2] -= self.vel
        nuevas = s[:, 2] <= 0.02
        s[nuevas] = self.nrng.uniform([-1, -1, 0.9], [1, 1, 1], (int(nuevas.sum()), 3))
        z_ant[nuevas] = s[nuevas, 2]
        cx, cy, f = W / 2, H * 0.45, 520
        for (x, y, zz), za in zip(s, z_ant):
            px, py = cx + x / zz * f, cy + y / zz * f
            qx, qy = cx + x / za * f, cy + y / za * f
            if -50 < px < W + 50 and -50 < py < H + 50:
                b = int(min(255, 60 + 200 * (1 - zz)))
                d.line((qx, qy, px, py), fill=(b, b, 255, b), width=max(1, int(3 * (1 - zz))))
        return img


# =========================================================================================
# MUNDO 3D: nada de fotos; un espacio animado con figuras 3D, luces y niebla que siguen la música.
# Los objetos de la letra (cuervos, corazones, hielo…) los añade tresde por encima.
# =========================================================================================

class Mundo3D(Escena):
    nombre = "mundo3d"
    acento = (255, 170, 120)
    modos = ["letras3d", "pantalla", "camara", "neon", "notificaciones", "ventanas", "reproductor"]
    PALETAS = [  # (arriba, medio, abajo, color de las figuras)
        ((10, 8, 30), (52, 24, 84), (150, 60, 110), (170, 150, 255)),
        ((4, 16, 30), (16, 60, 90), (40, 140, 150), (150, 240, 255)),
        ((24, 6, 16), (90, 20, 50), (230, 110, 80), (255, 190, 150)),
        ((6, 6, 10), (30, 30, 46), (90, 80, 110), (220, 220, 240)),
        ((14, 4, 32), (90, 20, 120), (255, 120, 170), (255, 170, 230)),
    ]

    def __init__(self, semilla=0, analisis=None):
        super().__init__(semilla, analisis)
        import tresde
        self.t3 = tresde
        orden = list(range(len(self.PALETAS)))
        self.rng.shuffle(orden)
        self.fondos = [np.asarray(_degradado([(0, self.PALETAS[k][0]), (0.55, self.PALETAS[k][1]),
                                              (1, self.PALETAS[k][2])]), np.float32) for k in orden[:3]]
        self.colores = [self.PALETAS[k][3] for k in orden[:3]]
        self.dur = analisis.duracion if analisis is not None else 30
        formas = [tresde.malla_cristal(), tresde.malla_toro(n=14, m=6)]
        self.figuras = []
        for k in range(5):
            v, c = formas[k % len(formas)]
            self.figuras.append(dict(v=v, c=c, x=self.rng.uniform(-3.2, 3.2), y=self.rng.uniform(-5, 5),
                                     z=self.rng.uniform(5, 14), esc=self.rng.uniform(0.5, 1.3),
                                     giro=(self.rng.uniform(-0.6, 0.6), self.rng.uniform(-0.8, 0.8)),
                                     fase=self.rng.uniform(0, 6.28)))
        self.polvo = self.nrng.uniform([-6, -9, 2], [6, 9, 16], (45, 3))

    def fotograma(self, i, t, golpe):
        tz = self.t3
        e = self.a.energia[i] if self.a is not None else 0.5
        # el fondo pasa de una paleta a otra a lo largo de la canción
        pos = (t / max(1.0, self.dur)) * (len(self.fondos) - 1)
        k = min(int(pos), len(self.fondos) - 2)
        f = suave_paso(pos - k)
        f = round(f * 24) / 24  # el degradado cambia a saltitos invisibles: se guarda y no se recalcula
        clave = (k, f)
        if getattr(self, "_clave", None) != clave:
            self._clave = clave
            self._fondo = Image.fromarray((self.fondos[k] * (1 - f) + self.fondos[k + 1] * f).astype(np.uint8))
        col = tuple(a * (1 - f) + b * f for a, b in zip(self.colores[k], self.colores[k + 1]))
        img = self._fondo
        if golpe > 0.05:  # destello suave en cada golpe
            img = Image.eval(img, lambda v, g=golpe: min(255, int(v * (1 + 0.12 * g))))
        lz = tz.Lienzo()
        cam_x, cam_y = 0.6 * math.sin(t * 0.21), 0.5 * math.sin(t * 0.17)
        avance = t * (0.5 + 0.6 * e)
        for fg in self.figuras:
            z = (fg["z"] - avance - 3) % 12 + 3  # la cámara avanza entre las figuras
            niebla = min(1.0, (z - 3) / 2) * max(0.0, 1 - (z - 9) / 6)
            v = (fg["v"] * fg["esc"] * (1 + 0.08 * golpe)) @ tz.rotacion(t * fg["giro"][0] + fg["fase"],
                                                                        t * fg["giro"][1], 0.3).T
            v = v + np.array([fg["x"] - cam_x, fg["y"] + 0.4 * math.sin(t * 0.5 + fg["fase"]) - cam_y, z], np.float32)
            lz.malla(v, fg["c"], col, opacidad=0.32 * niebla, borde=(255, 255, 255), brillo=0.05 + 0.2 * golpe)
        for x, y, z0 in self.polvo:  # motas de luz flotando (bokeh)
            z = (z0 - avance * 1.3 - 2) % 14 + 2
            px, py = W / 2 + tz.FOCAL * (x - cam_x) / z, H / 2 - tz.FOCAL * (y - cam_y) / z
            if -40 < px < W + 40 and -40 < py < H + 40:
                r = 60 / z * (1 + 0.6 * golpe)
                lz.mancha(px, py, r * 3, col, 0.35 * min(1.0, (z - 2) / 2))
        return lz.mezclar(img)


def suave_paso(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


ESCENAS = {"mundo3d": Mundo3D, "lago": Lago, "paisaje": Paisaje, "lluvia": Lluvia, "galaxia": Galaxia}


def crear(nombre, semilla=0, analisis=None):
    if nombre == "sorpresa":
        nombre = random.Random(semilla).choice(list(ESCENAS))
    clase = ESCENAS.get(nombre)
    return clase(semilla, analisis) if clase else None
