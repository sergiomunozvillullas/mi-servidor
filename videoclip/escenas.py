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
                            for _ in range(14)]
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


# =========================================================================================
# CARRERA: una carrera de karts propia (dibujada por código, sin vídeo de ningún juego).
# Carretera en perspectiva con curvas, rivales, árboles/farolas; acelera con la energía de la
# canción y en los golpes fuertes hay turbo (llamas, chispas y líneas de velocidad).
# =========================================================================================

class Carrera(Escena):
    nombre = "carrera"
    acento = (255, 210, 80)
    modos = ["pro"]
    RW, RH = 540, 960            # se dibuja a media resolución y se amplía (rápido)
    HORIZONTE = 0.40
    PALETAS = [
        dict(cielo=[(0, (40, 110, 220)), (0.4, (120, 190, 255))], sol=(255, 250, 220), monte=(60, 120, 90),
             cesped=((70, 170, 60), (60, 150, 52)), asfalto=((92, 92, 100), (86, 86, 94)), niebla=(150, 200, 255),
             borde=((230, 40, 40), (245, 245, 245)), objeto="arbol", noche=False),
        dict(cielo=[(0, (30, 10, 70)), (0.25, (160, 40, 120)), (0.4, (255, 140, 80))], sol=(255, 200, 90),
             monte=(70, 20, 90), cesped=((40, 20, 70), (30, 14, 56)), asfalto=((40, 34, 60), (34, 30, 52)),
             niebla=(255, 140, 120), borde=((255, 60, 180), (60, 230, 255)), objeto="palmera", noche=False),
        dict(cielo=[(0, (4, 6, 20)), (0.4, (20, 30, 70))], sol=(230, 240, 255), monte=(16, 20, 44),
             cesped=((14, 30, 30), (10, 24, 24)), asfalto=((30, 30, 40), (26, 26, 36)), niebla=(40, 60, 120),
             borde=((255, 230, 60), (30, 30, 40)), objeto="farola", noche=True),
    ]
    COLORES_KART = [(230, 40, 50), (40, 120, 240), (250, 200, 30), (60, 200, 90), (240, 120, 30), (180, 70, 230)]

    def __init__(self, semilla=0, analisis=None):
        super().__init__(semilla, analisis)
        self.p = self.PALETAS[semilla % len(self.PALETAS)]
        RW, RH = self.RW, self.RH
        self.y0 = int(RH * self.HORIZONTE)
        filas = np.arange(self.y0 + 1, RH, dtype=np.float32)
        dy = filas - self.y0
        self.z = 4.0 * (RH - self.y0) / dy             # distancia de cada fila (cerca abajo, lejos arriba)
        self.esc = 4.0 / self.z                         # tamaño relativo
        self.xs = np.arange(RW, dtype=np.float32)[None, :]
        self.niebla = np.clip(self.z / 220, 0, 1)[:, None, None] ** 0.8
        cielo = np.asarray(_degradado(self.p["cielo"], alto=self.y0 + 1, ancho=RW * 3)).copy()
        img = Image.fromarray(cielo).convert("RGBA")
        d = ImageDraw.Draw(img)
        sx = RW * 1.5 + self.rng.uniform(-120, 120)
        if self.p["noche"]:  # luna y estrellas
            for _ in range(140):
                x, y = self.rng.uniform(0, RW * 3), self.rng.uniform(0, self.y0 * 0.8)
                d.point((x, y), fill=(255, 255, 255, self.rng.randint(120, 255)))
            d.ellipse((sx - 26, 60, sx + 26, 112), fill=(*self.p["sol"], 255))
        else:
            g = _brillo(60, self.p["sol"], 0.8)
            img.alpha_composite(g, (int(sx - g.width / 2), int(self.y0 * 0.55 - g.height / 2)))
        perfil = _perfil(self.rng, RW * 3, self.y0 - 10, 70, 1.3)
        img.alpha_composite(_silueta(perfil, self.p["monte"], alto=self.y0 + 1))
        self.fondo = img.convert("RGB")
        self.pos = 0.0        # metros recorridos
        self.giro_fondo = 0.0
        self.px = 0.0         # posición lateral del jugador (en medios anchos de carretera)
        self.rivales = [[self.rng.uniform(30, 260), self.rng.uniform(-0.6, 0.6), self.rng.uniform(0.85, 1.05),
                         self.COLORES_KART[(k + 1) % len(self.COLORES_KART)]] for k in range(4)]
        self.objetos = [k * 23.0 + self.rng.uniform(0, 8) for k in range(14)]
        self._sprites = {}
        self.chispas = []
        self.t_ant = 0.0
        self.vel = 40.0

    # --- dibujo -------------------------------------------------------------------------

    def _curva(self, d):
        return 6e-4 * math.sin(d / 260) + 3.5e-4 * math.sin(d / 97 + 1.3)

    def _kart(self, color, ancho):
        """Kart visto desde atrás (dibujo propio). Se guarda por color y tamaño."""
        clave = (color, int(ancho))
        if clave not in self._sprites:
            w = int(ancho)
            h = int(w * 0.8)
            k = Image.new("RGBA", (w, h))
            d = ImageDraw.Draw(k)
            oscuro = tuple(int(c * 0.6) for c in color)
            rueda = (22, 22, 26, 255)
            d.rounded_rectangle((0, h * 0.52, w * 0.24, h * 0.98), w * 0.05, fill=rueda)        # ruedas
            d.rounded_rectangle((w * 0.76, h * 0.52, w, h * 0.98), w * 0.05, fill=rueda)
            d.rounded_rectangle((w * 0.14, h * 0.45, w * 0.86, h * 0.86), w * 0.08, fill=(*color, 255))  # chasis
            d.rectangle((w * 0.18, h * 0.74, w * 0.82, h * 0.86), fill=(*oscuro, 255))
            d.rounded_rectangle((w * 0.08, h * 0.30, w * 0.92, h * 0.40), w * 0.03, fill=(*oscuro, 255))  # alerón
            d.rectangle((w * 0.2, h * 0.38, w * 0.26, h * 0.5), fill=(*oscuro, 255))
            d.rectangle((w * 0.74, h * 0.38, w * 0.8, h * 0.5), fill=(*oscuro, 255))
            d.ellipse((w * 0.33, h * 0.02, w * 0.67, h * 0.40), fill=(245, 245, 245, 255))       # casco
            d.chord((w * 0.33, h * 0.02, w * 0.67, h * 0.40), 200, 340, fill=(*color, 255))
            d.ellipse((w * 0.36, h * 0.72, w * 0.46, h * 0.84), fill=(60, 60, 66, 255))          # tubos de escape
            d.ellipse((w * 0.54, h * 0.72, w * 0.64, h * 0.84), fill=(60, 60, 66, 255))
            d.rectangle((w * 0.22, h * 0.56, w * 0.32, h * 0.62), fill=(255, 80, 60, 255))       # pilotos
            d.rectangle((w * 0.68, h * 0.56, w * 0.78, h * 0.62), fill=(255, 80, 60, 255))
            self._sprites[clave] = k
        return self._sprites[clave]

    def _objeto(self, d, x, y, s):
        tipo, p = self.p["objeto"], self.p
        if tipo == "arbol":
            d.rectangle((x - 3 * s, y - 30 * s, x + 3 * s, y), fill=(90, 60, 30))
            d.ellipse((x - 18 * s, y - 70 * s, x + 18 * s, y - 22 * s), fill=(34, 110, 40))
        elif tipo == "palmera":
            d.line((x, y, x + 6 * s, y - 70 * s), fill=(30, 10, 40), width=max(1, int(5 * s)))
            for a in range(6):
                ang = a * math.pi / 3
                d.line((x + 6 * s, y - 70 * s, x + 6 * s + 28 * s * math.cos(ang), y - 70 * s + 14 * s * math.sin(ang) + 6 * s),
                       fill=(30, 10, 40), width=max(1, int(4 * s)))
        else:
            d.line((x, y, x, y - 80 * s), fill=(60, 60, 70), width=max(1, int(3 * s)))
            d.ellipse((x - 7 * s, y - 86 * s, x + 7 * s, y - 74 * s), fill=p["sol"])

    def fotograma(self, i, t, golpe):
        RW, RH, y0 = self.RW, self.RH, self.y0
        dt = max(0.0, min(0.1, t - self.t_ant)) if i else 1 / 30
        self.t_ant = t
        e = self.a.energia[i] if self.a is not None else 0.5
        objetivo = 45 + 70 * e + 60 * golpe
        self.vel += (objetivo - self.vel) * 0.12
        self.pos += self.vel * dt
        curva = self._curva(self.pos)
        self.giro_fondo += curva * self.vel * dt * 900
        self.px += (max(-0.6, min(0.6, -curva * 700)) - self.px) * 0.05   # el jugador se abre en las curvas
        # carretera (todas las filas a la vez)
        z, esc = self.z, self.esc
        cx = RW / 2 + (curva * z * z - self.px) * 230 * esc   # la curva se nota más cuanto más lejos
        hw = 230 * esc
        dist = np.abs(self.xs - cx[:, None]) / hw[:, None]
        franja = (np.floor((z + self.pos) / 6) % 2).astype(bool)[:, None]
        p = self.p
        c_cesped = np.where(franja[..., None], np.array(p["cesped"][0], np.float32), np.array(p["cesped"][1], np.float32))
        c_asf = np.where(franja[..., None], np.array(p["asfalto"][0], np.float32), np.array(p["asfalto"][1], np.float32))
        c_bord = np.where(franja[..., None], np.array(p["borde"][0], np.float32), np.array(p["borde"][1], np.float32))
        suelo = np.where((dist < 1.0)[..., None], c_asf, c_cesped)
        suelo = np.where(((dist >= 1.0) & (dist < 1.13))[..., None], c_bord, suelo)
        lineas = (np.abs(dist - 0.5) < 0.025) & ~franja
        suelo = np.where(lineas[..., None], np.float32(235), suelo)
        suelo = suelo * (1 - self.niebla) + np.array(p["niebla"], np.float32) * self.niebla
        img = np.empty((RH, RW, 3), np.uint8)
        s0 = RW // 2 + int(self.giro_fondo) % RW  # el cielo y los montes se desplazan al girar
        img[:y0 + 1] = np.asarray(self.fondo)[:, s0:s0 + RW]
        img[y0 + 1:] = suelo.astype(np.uint8)
        lienzo = Image.fromarray(img)
        d = ImageDraw.Draw(lienzo)
        # objetos de la orilla y rivales, de lejos a cerca
        cosas = []
        for k, o in enumerate(self.objetos):
            rel = (o - self.pos) % (len(self.objetos) * 23.0)
            if 4 < rel < 220:
                cosas.append((rel, "obj", 1 if k % 2 else -1))
        for r in self.rivales:
            r[0] += (self.vel * r[2] - self.vel) * dt + 6 * dt * math.sin(t + r[1] * 5)
            if r[0] < 6:
                r[0] += 240
            elif r[0] > 260:
                r[0] -= 240
            cosas.append((r[0], "kart", r))
        for rel, tipo, dato in sorted(cosas, key=lambda c: -c[0]):
            fila = int(np.clip(y0 + 4.0 * (RH - y0) / rel, y0 + 1, RH - 1))
            j = fila - y0 - 1
            s = float(esc[j])
            if tipo == "obj":
                self._objeto(d, float(cx[j] + dato * hw[j] * 1.35), fila, s * 2.2)
            else:
                ancho = 230 * 2 * s * 0.42
                if ancho > 3:
                    spr = self._sprite_rival(dato, ancho)
                    lienzo.paste(spr, (int(cx[j] + dato[1] * hw[j] - spr.width / 2), int(fila - spr.height)), spr)
        img = lienzo.resize((W, H), Image.BILINEAR)
        return self._jugador(img, t, golpe, curva)

    def _sprite_rival(self, dato, ancho):
        return self._kart(dato[3], ancho)

    def _jugador(self, img, t, golpe, curva):
        # el kart del jugador (a resolución completa: nítido), con un botecito al ritmo
        kart = self._kart(self.COLORES_KART[0], 330)
        inclina = max(-8, min(8, -curva * 9000))
        kart_r = kart.rotate(inclina, Image.BICUBIC, expand=True)
        kx = W / 2 - kart_r.width / 2
        ky = H - 300 - kart_r.height / 2 - 14 * golpe + 3 * math.sin(t * 25)
        d = ImageDraw.Draw(img, "RGBA")
        if golpe > 0.55:  # turbo: llamas de los tubos de escape
            for lado in (0.41, 0.59):
                fx = kx + kart_r.width * lado
                fy = ky + kart_r.height * 0.8
                largo = 40 + 90 * golpe
                d.ellipse((fx - 18, fy, fx + 18, fy + largo), fill=(255, 150, 40, 200))
                d.ellipse((fx - 9, fy, fx + 9, fy + largo * 0.6), fill=(255, 245, 200, 230))
        if abs(curva) > 5e-4 or golpe > 0.6:  # chispas de derrape
            for _ in range(6):
                lado = self.rng.choice((0.1, 0.9))
                self.chispas.append([kx + kart_r.width * lado, ky + kart_r.height * 0.95,
                                     self.rng.uniform(-8, 8), self.rng.uniform(-14, -4), 1.0])
        vivas = []
        for c in self.chispas:
            c[0] += c[2]
            c[1] += c[3]
            c[3] += 1.2
            c[4] -= 0.08
            if c[4] > 0:
                d.ellipse((c[0] - 4, c[1] - 4, c[0] + 4, c[1] + 4), fill=(255, 220, 90, int(255 * c[4])))
                vivas.append(c)
        self.chispas = vivas[-120:]
        img.paste(kart_r, (int(kx), int(ky)), kart_r)
        if golpe > 0.5:  # líneas de velocidad en los bordes
            for _ in range(int(10 * golpe)):
                x = self.rng.choice((self.rng.uniform(0, 160), self.rng.uniform(W - 160, W)))
                y = self.rng.uniform(H * 0.45, H)
                d.line((x, y, x + (x - W / 2) * 0.12, y + 70), fill=(255, 255, 255, int(120 * golpe)), width=3)
        return img


# =========================================================================================
# CORREDOR: una persona corre sin parar por una avenida de 3 carriles esquivando vallas,
# cambia de carril y salta con el ritmo (dibujo propio).
# =========================================================================================

class Corredor(Carrera):
    nombre = "corredor"
    acento = (120, 230, 255)
    PALETAS = [
        dict(cielo=[(0, (255, 170, 120)), (0.4, (255, 220, 170))], sol=(255, 240, 200), monte=(120, 110, 150),
             cesped=((150, 140, 170), (140, 130, 160)), asfalto=((200, 120, 80), (190, 112, 74)),
             niebla=(255, 210, 170), borde=((250, 250, 250), (90, 90, 110)), objeto="farola", noche=False),
        dict(cielo=[(0, (6, 4, 24)), (0.4, (40, 20, 80))], sol=(255, 120, 220), monte=(30, 14, 60),
             cesped=((20, 12, 40), (16, 10, 32)), asfalto=((34, 30, 54), (30, 26, 48)), niebla=(120, 50, 160),
             borde=((60, 230, 255), (255, 60, 200)), objeto="farola", noche=True),
    ]
    COLORES_ROPA = [(255, 90, 90), (80, 200, 255), (255, 210, 60), (150, 255, 120)]

    def __init__(self, semilla=0, analisis=None):
        super().__init__(semilla, analisis)
        self.carril = 0.0
        self.carril_obj = 0
        self.salto_t = -10.0
        self.ult_golpe = 0.0
        self.ropa = self.COLORES_ROPA[semilla % len(self.COLORES_ROPA)]
        for r in self.rivales:  # obstáculos y monedas en los carriles
            r[1] = self.rng.choice((-0.62, 0, 0.62))
            r[2] = 0.0
            r[3] = self.rng.choice(("valla", "moneda", "moneda"))

    def _curva(self, d):
        return 1.2e-4 * math.sin(d / 300)

    def _sprite_rival(self, dato, ancho):
        clave = (dato[3], int(ancho))
        if clave not in self._sprites:
            w = int(ancho)
            k = Image.new("RGBA", (w, w))
            d = ImageDraw.Draw(k)
            if dato[3] == "valla":
                d.rectangle((0, w * 0.35, w, w * 0.6), fill=(250, 250, 250, 255))
                for x in range(0, w, max(2, w // 5)):
                    d.rectangle((x, w * 0.35, x + w / 10, w * 0.6), fill=(230, 50, 50, 255))
                d.rectangle((w * 0.08, w * 0.6, w * 0.16, w), fill=(80, 80, 90, 255))
                d.rectangle((w * 0.84, w * 0.6, w * 0.92, w), fill=(80, 80, 90, 255))
            else:
                d.ellipse((w * 0.25, w * 0.3, w * 0.75, w * 0.8), fill=(255, 210, 40, 255), outline=(200, 140, 0, 255),
                          width=max(1, w // 14))
            self._sprites[clave] = k
        return self._sprites[clave]

    def _jugador(self, img, t, golpe, curva):
        if golpe > 0.55 and t - self.ult_golpe > 0.4:  # en cada golpe: cambia de carril o salta
            self.ult_golpe = t
            if golpe > 0.8 and t - self.salto_t > 0.7:
                self.salto_t = t
            else:
                self.carril_obj = self.rng.choice([c for c in (-1, 0, 1) if c != self.carril_obj])
        self.carril += (self.carril_obj - self.carril) * 0.18
        salto = max(0.0, math.sin(min(1.0, (t - self.salto_t) / 0.65) * math.pi)) if t - self.salto_t < 0.65 else 0
        x = W / 2 + self.carril * 300
        y = H - 230 - salto * 260
        fase = t * 14
        d = ImageDraw.Draw(img, "RGBA")
        d.ellipse((x - 70, H - 200, x + 70, H - 170), fill=(0, 0, 0, int(90 * (1 - salto * 0.6))))  # sombra
        piel, ropa, osc = (240, 190, 150), self.ropa, tuple(int(c * 0.6) for c in self.ropa)
        for lado, f in ((-1, fase), (1, fase + math.pi)):  # piernas
            dy = 26 * math.sin(f) if not salto else -20
            d.line((x + lado * 20, y - 60, x + lado * 24, y + 20 - dy), fill=(40, 40, 60), width=22)
            d.ellipse((x + lado * 24 - 18, y + 10 - dy, x + lado * 24 + 18, y + 34 - dy), fill=(250, 250, 250))
        d.rounded_rectangle((x - 50, y - 170, x + 50, y - 50), 26, fill=ropa)                        # sudadera
        d.rounded_rectangle((x - 40, y - 140, x + 40, y - 120), 8, fill=osc)
        for lado, f in ((-1, fase + math.pi), (1, fase)):  # brazos
            d.line((x + lado * 50, y - 150, x + lado * 66, y - 90 + 18 * math.sin(f)), fill=ropa, width=20)
        d.ellipse((x - 36, y - 240, x + 36, y - 168), fill=piel)                                      # cabeza
        d.chord((x - 40, y - 246, x + 40, y - 186), 180, 360, fill=osc)                                # gorra
        d.rectangle((x - 46, y - 214, x + 46, y - 204), fill=osc)
        return img


# =========================================================================================
# PLATAFORMAS: un personaje corre de lado, salta plataformas y coge monedas con el ritmo.
# =========================================================================================

class Plataformas(Escena):
    nombre = "plataformas"
    acento = (255, 230, 90)
    modos = ["pro"]
    letra_y = 520
    RW, RH = 540, 960
    SUELO = 700
    BLOQUE = 40

    def __init__(self, semilla=0, analisis=None):
        super().__init__(semilla, analisis)
        RW, RH = self.RW, self.RH
        noche = semilla % 2 == 1
        self.cielo = _degradado([(0, (20, 24, 70) if noche else (90, 170, 255)),
                                 (1, (90, 60, 140) if noche else (190, 230, 255))], alto=RH, ancho=RW)
        self.colinas = []
        for k, (alto, color) in enumerate(((520, (60, 70, 120) if noche else (120, 200, 130)),
                                           (600, (40, 50, 90) if noche else (80, 170, 90)))):
            perfil = _perfil(self.rng, RW * 2, alto, 60 + 30 * k, 1.5 + k)
            self.colinas.append(_silueta(np.concatenate([perfil[:RW], perfil[:RW]]), color, alto=RH))
        self.nubes = [(self.rng.uniform(0, RW * 2), self.rng.uniform(60, 300), self.rng.uniform(30, 60))
                      for _ in range(6)]
        self.x = 0.0
        self.salto_t = -10.0
        self.ult = 0.0
        self.cogidas = set()
        self.particulas = []
        self.t_ant = 0.0
        self.cuerpo = [(255, 110, 70), (90, 200, 255), (180, 120, 255)][semilla % 3]

    def _tramo(self, k):
        r = random.Random(k * 7919 + 13)
        hueco = k > 3 and r.random() < 0.18
        plataforma = (r.randint(2, 4) * self.BLOQUE) if r.random() < 0.45 else 0
        return hueco, plataforma

    def fotograma(self, i, t, golpe):
        RW, RH, B = self.RW, self.RH, self.BLOQUE
        dt = max(0.0, min(0.1, t - self.t_ant)) if i else 1 / 30
        self.t_ant = t
        e = self.a.energia[i] if self.a is not None else 0.5
        self.x += (160 + 140 * e) * dt
        if golpe > 0.6 and t - self.ult > 0.35 and t - self.salto_t > 0.55:
            self.ult = self.salto_t = t
        img = self.cielo.copy().convert("RGBA")
        d = ImageDraw.Draw(img)
        for nx, ny, r in self.nubes:
            x = (nx - self.x * 0.15) % (RW * 2) - RW * 0.5
            for dx in (-r, 0, r):
                d.ellipse((x + dx - r, ny - r * 0.6, x + dx + r, ny + r * 0.6), fill=(255, 255, 255, 220))
        for k, c in enumerate(self.colinas):
            off = int(self.x * (0.3 + 0.25 * k)) % RW
            img.alpha_composite(c.crop((off, 0, off + RW, RH)))
        d = ImageDraw.Draw(img)
        primero = int(self.x // B) - 1
        for k in range(primero, primero + RW // B + 3):
            x = k * B - self.x
            hueco, plat = self._tramo(k)
            if not hueco:
                d.rectangle((x, self.SUELO, x + B, RH), fill=(150, 90, 50))
                d.rectangle((x, self.SUELO, x + B, self.SUELO + 12), fill=(90, 200, 80))
                d.line((x, self.SUELO + 12, x, RH), fill=(120, 70, 40))
            if plat:
                py = self.SUELO - plat - 40
                d.rectangle((x, py, x + B - 2, py + 22), fill=(220, 150, 70), outline=(140, 80, 30), width=2)
                if k not in self.cogidas:  # moneda encima
                    gx, gy = x + B / 2, py - 30 + 4 * math.sin(t * 6 + k)
                    ancho = 12 * abs(math.cos(t * 4 + k)) + 3
                    d.ellipse((gx - ancho, gy - 13, gx + ancho, gy + 13), fill=(255, 215, 40), outline=(200, 140, 0), width=2)
                    if abs(x + B / 2 - 150) < 26:
                        self.cogidas.add(k)
                        self.particulas += [[gx, gy, self.rng.uniform(-4, 4), self.rng.uniform(-7, -2), 1.0]
                                            for _ in range(10)]
        # el personaje (bloque redondito con ojos), en x = 150
        salto = math.sin(min(1.0, (t - self.salto_t) / 0.55) * math.pi) if t - self.salto_t < 0.55 else 0
        px, py = 150, self.SUELO - 4 - salto * 150
        estira = 1 + 0.15 * salto
        d.ellipse((px - 26, self.SUELO - 6, px + 26, self.SUELO + 4), fill=(0, 0, 0, 70))
        d.rounded_rectangle((px - 24 / estira, py - 56 * estira, px + 24 / estira, py), 14, fill=self.cuerpo)
        d.ellipse((px + 2, py - 46 * estira, px + 14, py - 34 * estira), fill=(255, 255, 255))
        d.ellipse((px + 7, py - 43 * estira, px + 13, py - 37 * estira), fill=(20, 20, 30))
        if not salto:
            for lado, f in ((-1, 0), (1, math.pi)):
                d.ellipse((px + lado * 10 - 8 + 6 * math.sin(t * 16 + f), py - 6, px + lado * 10 + 8 + 6 * math.sin(t * 16 + f), py + 4),
                          fill=(40, 40, 50))
        vivas = []
        for p in self.particulas:
            p[0] += p[2]
            p[1] += p[3]
            p[3] += 0.5
            p[4] -= 0.05
            if p[4] > 0:
                d.ellipse((p[0] - 3, p[1] - 3, p[0] + 3, p[1] + 3), fill=(255, 230, 90, int(255 * p[4])))
                vivas.append(p)
        self.particulas = vivas
        return img.convert("RGB").resize((W, H), Image.BILINEAR)


# =========================================================================================
# NAVES: una nave dispara al ritmo a enemigos geométricos que explotan en partículas.
# =========================================================================================

class Naves(Escena):
    nombre = "naves"
    acento = (120, 255, 200)
    modos = ["pro"]
    RW, RH = 540, 960

    def __init__(self, semilla=0, analisis=None):
        super().__init__(semilla, analisis)
        self.estrellas = self.nrng.uniform([0, 0, 0.3], [self.RW, self.RH, 1.0], (160, 3))
        self.balas, self.enemigos, self.chispas = [], [], []
        self.t_ant = 0.0
        self.ult_disparo = 0.0
        self.ult_enemigo = 0.0
        self.color = [(90, 220, 255), (255, 120, 200), (140, 255, 140)][semilla % 3]

    def fotograma(self, i, t, golpe):
        RW, RH = self.RW, self.RH
        dt = max(0.0, min(0.1, t - self.t_ant)) if i else 1 / 30
        self.t_ant = t
        e = self.a.energia[i] if self.a is not None else 0.5
        img = Image.new("RGB", (RW, RH), (6, 4, 18))
        d = ImageDraw.Draw(img, "RGBA")
        s = self.estrellas
        s[:, 1] = (s[:, 1] + (80 + 260 * e) * dt * s[:, 2]) % RH
        for x, y, z in s:
            d.line((x, y, x, y + 10 * z), fill=(int(150 + 100 * z),) * 3 + (int(255 * z),), width=1)
        nx = RW / 2 + math.sin(t * 1.2) * 160 + math.sin(t * 3.1) * 30
        ny = RH - 170
        if t - self.ult_enemigo > max(0.35, 1.1 - e):
            self.ult_enemigo = t
            self.enemigos.append([self.rng.uniform(60, RW - 60), -40, self.rng.uniform(0, 6.28),
                                  self.rng.choice((3, 4, 5, 6)), self.rng.uniform(16, 28)])
        if (golpe > 0.45 and t - self.ult_disparo > 0.12) or t - self.ult_disparo > 0.4:
            self.ult_disparo = t
            for dx in (-14, 14):
                self.balas.append([nx + dx, ny - 30])
        for b in self.balas:
            b[1] -= 900 * dt
        for en in self.enemigos:
            en[1] += (70 + 90 * e) * dt
            en[0] += math.sin(t * 2 + en[2]) * 1.5
        vivos = []
        for en in self.enemigos:
            golpeado = next((b for b in self.balas if abs(b[0] - en[0]) < en[4] and abs(b[1] - en[1]) < en[4]), None)
            if golpeado:
                self.balas.remove(golpeado)
                self.chispas += [[en[0], en[1], self.rng.uniform(-6, 6), self.rng.uniform(-6, 6), 1.0,
                                  self.rng.choice(((255, 220, 90), (255, 120, 60), self.color))] for _ in range(24)]
            elif en[1] < RH + 40:
                vivos.append(en)
        self.enemigos = vivos
        self.balas = [b for b in self.balas if b[1] > -20]
        for en in self.enemigos:
            x, y, f, lados, r = en
            pts = [(x + r * math.cos(f + t * 2 + k * 2 * math.pi / lados), y + r * math.sin(f + t * 2 + k * 2 * math.pi / lados))
                   for k in range(lados)]
            d.polygon(pts, fill=(255, 70, 110, 220), outline=(255, 200, 220))
        for b in self.balas:
            d.rounded_rectangle((b[0] - 3, b[1] - 14, b[0] + 3, b[1] + 6), 3, fill=(*self.color, 255))
        vivas = []
        for c in self.chispas:
            c[0] += c[2]
            c[1] += c[3]
            c[4] -= 0.04
            if c[4] > 0:
                r = 2 + 3 * c[4]
                d.ellipse((c[0] - r, c[1] - r, c[0] + r, c[1] + r), fill=(*c[5], int(255 * c[4])))
                vivas.append(c)
        self.chispas = vivas[-400:]
        llama = 20 + 30 * golpe + 6 * math.sin(t * 40)
        d.polygon([(nx - 10, ny + 22), (nx + 10, ny + 22), (nx, ny + 22 + llama)], fill=(255, 170, 60, 230))
        d.polygon([(nx, ny - 40), (nx - 34, ny + 26), (nx, ny + 12), (nx + 34, ny + 26)], fill=(*self.color, 255),
                  outline=(255, 255, 255))
        d.ellipse((nx - 7, ny - 14, nx + 7, ny + 2), fill=(255, 255, 255, 230))
        return img.resize((W, H), Image.BILINEAR)


# =========================================================================================
# GEMAS: un tablero de gemas que hacen combinaciones de 3 en cada golpe y caen como cascada.
# =========================================================================================

class Gemas(Escena):
    nombre = "gemas"
    acento = (255, 200, 255)
    modos = ["pro"]
    letra_y = 1640
    RW, RH = 540, 960
    COLS, FILAS, CELDA = 7, 9, 68
    COLORES = [(255, 70, 90), (70, 170, 255), (255, 210, 60), (90, 220, 120), (200, 110, 255), (255, 140, 50)]

    def __init__(self, semilla=0, analisis=None):
        super().__init__(semilla, analisis)
        self.x0 = (self.RW - self.COLS * self.CELDA) / 2
        self.y0 = 90
        self.cols = [[dict(c=self.rng.randrange(len(self.COLORES)), y=float(f * self.CELDA)) for f in range(self.FILAS)]
                     for _ in range(self.COLS)]
        self.brillos = []
        self.ult = 0.0
        self.t_ant = 0.0
        self.puntos = 0
        self.fondo = _degradado([(0, (30, 10, 60)), (1, (80, 30, 110))], alto=self.RH, ancho=self.RW)

    def _combinar(self):
        """Quita 3-5 gemas seguidas (en fila o columna) y las de arriba caen."""
        if self.rng.random() < 0.5:
            c = self.rng.randrange(self.COLS)
            n = self.rng.choice((3, 3, 4, 5))
            f0 = self.rng.randrange(self.FILAS - n + 1)
            quitar = [(c, f) for f in range(f0, f0 + n)]
        else:
            f = self.rng.randrange(self.FILAS)
            n = self.rng.choice((3, 3, 4))
            c0 = self.rng.randrange(self.COLS - n + 1)
            quitar = [(c, f) for c in range(c0, c0 + n)]
        por_col = {}
        for c, f in quitar:
            por_col.setdefault(c, []).append(f)
            gx = self.x0 + (c + 0.5) * self.CELDA
            gy = self.y0 + (self.FILAS - 1 - f + 0.5) * self.CELDA
            self.brillos.append([gx, gy, 1.0, self.COLORES[self.cols[c][f]["c"]]])
        for c, filas in por_col.items():
            col = self.cols[c]
            for f in sorted(filas, reverse=True):
                col.pop(f)
            alto = max((g["y"] for g in col), default=0)
            for k in range(len(filas)):  # nuevas gemas por arriba
                col.append(dict(c=self.rng.randrange(len(self.COLORES)), y=max(alto, self.FILAS * self.CELDA) + (k + 1) * self.CELDA))
        self.puntos += 30 * len(quitar)

    def fotograma(self, i, t, golpe):
        C = self.CELDA
        dt = max(0.0, min(0.1, t - self.t_ant)) if i else 1 / 30
        self.t_ant = t
        if golpe > 0.5 and t - self.ult > 0.3:
            self.ult = t
            self._combinar()
        img = self.fondo.copy()
        d = ImageDraw.Draw(img, "RGBA")
        d.rounded_rectangle((self.x0 - 10, self.y0 - 10, self.x0 + self.COLS * C + 10, self.y0 + self.FILAS * C + 10),
                            18, fill=(0, 0, 0, 90), outline=(255, 255, 255, 60), width=2)
        for c, col in enumerate(self.cols):
            for f, g in enumerate(col):
                g["y"] = max(f * C, g["y"] - 900 * dt)  # caen hasta su sitio
                if g["y"] >= self.FILAS * C:
                    continue
                cx = self.x0 + (c + 0.5) * C
                cy = self.y0 + (self.FILAS - 0.5) * C - g["y"]
                r = C * 0.38 * (1 + 0.06 * golpe)
                col_ = self.COLORES[g["c"]]
                osc = tuple(int(v * 0.6) for v in col_)
                d.polygon([(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy)], fill=col_, outline=osc)
                d.polygon([(cx, cy - r), (cx + r * 0.5, cy - r * 0.2), (cx - r * 0.2, cy - r * 0.2)],
                          fill=(255, 255, 255, 150))
        vivos = []
        for b in self.brillos:
            b[2] -= 0.06
            if b[2] > 0:
                r = C * (0.5 + (1 - b[2]) * 0.8)
                d.ellipse((b[0] - r, b[1] - r, b[0] + r, b[1] + r), outline=(*b[3], int(255 * b[2])), width=4)
                vivos.append(b)
        self.brillos = vivos
        img = img.resize((W, H), Image.BILINEAR)
        d = ImageDraw.Draw(img)
        from letras import fuente
        d.text((W / 2, 110), f"{self.puntos:,}".replace(",", "."), font=fuente("negra", 70), anchor="mm",
               fill=(255, 255, 255), stroke_width=4, stroke_fill=(60, 20, 90))
        return img


# =========================================================================================
# APP: fondo casi negro con un brillo de color que respira (para el estilo «app de música» en 3D)
# =========================================================================================

class AppFondo(Escena):
    nombre = "app"
    acento = (255, 92, 170)
    modos = ["app"]
    BARRAS = 28

    def __init__(self, semilla=0, analisis=None):
        super().__init__(semilla, analisis)
        yy, xx = np.mgrid[0:H // 4, 0:W // 4].astype(np.float32)
        self.yy, self.xx = yy, xx
        self.base = np.full((H // 4, W // 4, 3), (14, 12, 18), np.float32)
        # motas de luz (bokeh) que suben despacio
        self.motas = [[self.rng.uniform(0, W / 4), self.rng.uniform(0, H / 4), self.rng.uniform(2, 7),
                       self.rng.uniform(4, 14), self.rng.choice(((255, 92, 170), (170, 90, 255), (255, 170, 220)))]
                      for _ in range(14)]
        self.barras = np.zeros(self.BARRAS, np.float32)
        self.fases = self.nrng.uniform(0, 6.28, self.BARRAS)
        self.t_ant = 0.0

    def fotograma(self, i, t, golpe):
        dt = max(0.0, min(0.1, t - self.t_ant)) if i else 1 / 30
        self.t_ant = t
        e = float(self.a.energia[i]) if self.a is not None else 0.5
        cx = W / 8 + 60 * math.sin(t * 0.3)
        cy = H / 8 + 90 * math.cos(t * 0.23)
        d = ((self.xx - cx) ** 2 + (self.yy - cy) ** 2) / (W / 4) ** 2
        brillo = np.exp(-d * 3.5)[..., None] * (0.55 + 0.35 * golpe)
        img = Image.fromarray(np.clip(self.base + brillo * np.array([70, 26, 80], np.float32), 0, 255).astype(np.uint8))
        dr = ImageDraw.Draw(img, "RGBA")
        for m in self.motas:
            m[1] -= m[3] * dt * (1 + 2 * e)
            m[0] += math.sin(t + m[3]) * 0.2
            if m[1] < -10:
                m[1] = H / 4 + 10
            r = m[2] * (1 + 0.3 * golpe)
            dr.ellipse((m[0] - r, m[1] - r, m[0] + r, m[1] + r), fill=(*m[4], int(26 + 40 * golpe)))
        img = img.resize((W, H), Image.BILINEAR)
        dr = ImageDraw.Draw(img, "RGBA")
        # ecualizador que salta con la música (abajo)
        objetivo = np.clip((0.25 + 0.75 * e) * (0.45 + 0.55 * np.abs(np.sin(t * 7 + self.fases)))
                           + golpe * 0.5 * self.nrng.uniform(0.4, 1.0, self.BARRAS), 0, 1)
        self.barras = np.maximum(objetivo, self.barras - dt * 2.2)
        ancho = W / self.BARRAS
        for k, v in enumerate(self.barras):
            alto = 20 + 150 * v
            x = k * ancho + ancho * 0.18
            col = (255, 92, 170) if k % 2 else (186, 84, 230)
            dr.rounded_rectangle((x, H - 40 - alto, x + ancho * 0.64, H - 40), 8, fill=(*col, 120))
        # barra de progreso arriba (como en las historias)
        dur = self.a.duracion if self.a is not None else 30
        dr.rounded_rectangle((40, 40, W - 40, 48), 4, fill=(255, 255, 255, 60))
        dr.rounded_rectangle((40, 40, 40 + (W - 80) * min(1.0, t / max(1, dur)), 48), 4, fill=(255, 255, 255, 230))
        return img


class Plano(Escena):
    """Fondo liso: para estilos de letra que pintan la pantalla entera (Notas tipográficas, Póster verde)."""
    def __init__(self, semilla=0, analisis=None, nombre="", color=(0, 0, 0)):
        super().__init__(semilla, analisis)
        self.nombre, self.modos = nombre, [nombre]
        self.lienzo = Image.new("RGB", (W, H), color)

    def fotograma(self, i, t, golpe):
        return self.lienzo.copy()


class TipografiaFondo(Plano):
    acento = (110, 14, 26)

    def __init__(self, semilla=0, analisis=None):
        super().__init__(semilla, analisis, "tipografia", (250, 249, 245))


class PosterFondo(Plano):
    acento = (140, 255, 58)

    def __init__(self, semilla=0, analisis=None):
        super().__init__(semilla, analisis, "poster", (8, 8, 8))


class UrbanoFondo(Escena):
    """Fondo casi negro con una luz suave que se mueve (lyric video urbano)."""
    nombre = "urbano"
    acento = (235, 30, 45)
    modos = ["urbano"]

    def __init__(self, semilla=0, analisis=None):
        super().__init__(semilla, analisis)
        yy, xx = np.mgrid[0:H // 8, 0:W // 8].astype(np.float32)
        self.yy, self.xx = yy, xx

    def fotograma(self, i, t, golpe):
        cx = W / 16 + W / 20 * math.sin(t * 0.25)
        cy = H / 16 + H / 24 * math.cos(t * 0.19)
        d = ((self.xx - cx) ** 2 + (self.yy - cy) ** 2) / (W / 8) ** 2
        luz = np.exp(-d * 2.2)[..., None] * (0.6 + 0.2 * golpe)
        img = np.full((H // 8, W // 8, 3), 12, np.float32) + luz * np.array([26, 24, 30], np.float32)
        return Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).resize((W, H), Image.BILINEAR)


class RojoFondo(Plano):
    acento = (192, 28, 28)

    def __init__(self, semilla=0, analisis=None):
        super().__init__(semilla, analisis, "rojo", (10, 26, 26))


JUEGOS = ["carrera", "corredor", "plataformas", "naves", "gemas"]

ESCENAS = {"mundo3d": Mundo3D, "lago": Lago, "paisaje": Paisaje, "lluvia": Lluvia, "galaxia": Galaxia,
           "app": AppFondo, "tipografia": TipografiaFondo, "poster": PosterFondo, "urbano": UrbanoFondo, "rojo": RojoFondo, "carrera": Carrera, "corredor": Corredor, "plataformas": Plataformas, "naves": Naves, "gemas": Gemas}


def crear(nombre, semilla=0, analisis=None):
    if nombre == "juegos":  # un juego distinto cada vez
        nombre = random.Random(semilla).choice(JUEGOS)
    if nombre == "sorpresa":
        nombre = random.Random(semilla).choice(list(ESCENAS))
    clase = ESCENAS.get(nombre)
    return clase(semilla, analisis) if clase else None
