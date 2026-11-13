"""Dibuja el vídeo vertical (1080x1920) fotograma a fotograma al ritmo del audio y lo codifica con ffmpeg."""
import colorsys
import glob
import math
import random
import subprocess

import numpy as np

import progreso
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps


W, H = 1080, 1920
CX, CY = W // 2, 780          # centro del círculo
R_BASE = 205                  # radio del disco central
SUB_Y = 1340                  # altura de los subtítulos (fuera de la zona de botones de TikTok)
MAX_ANCHO_TEXTO = 940

PALETAS = {
    # nombre: (arriba, abajo, acento, acento2)
    "neon":     ((18, 4, 40), (2, 2, 10), (255, 46, 136), (0, 229, 255)),
    "atardecer": ((60, 10, 40), (10, 4, 20), (255, 140, 40), (255, 60, 110)),
    "oceano":   ((0, 30, 60), (0, 4, 14), (0, 210, 255), (120, 90, 255)),
    "fuego":    ((40, 4, 0), (6, 0, 0), (255, 90, 0), (255, 210, 0)),
    "verde":    ((0, 36, 24), (0, 6, 4), (30, 230, 120), (200, 255, 60)),
    "rosa":     ((50, 10, 50), (8, 2, 12), (255, 120, 220), (160, 120, 255)),
}

FUENTES_NEGRITA = [
    "/usr/share/fonts/truetype/montserrat/Montserrat-ExtraBold.ttf",
    "/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf",
    "/usr/share/fonts/opentype/inter/Inter-Bold.otf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
]


def fuente(tam):
    rutas = FUENTES_NEGRITA + glob.glob("/usr/share/fonts/**/*Bold*.[ot]tf", recursive=True)
    for r in rutas:
        try:
            return ImageFont.truetype(r, tam)
        except OSError:
            continue
    return ImageFont.load_default(tam)


def _mezcla(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def _girar_tono(c, grados):
    h, l, s = colorsys.rgb_to_hls(*(v / 255 for v in c))
    r, g, b = colorsys.hls_to_rgb((h + grados / 360) % 1, l, s)
    return (int(r * 255), int(g * 255), int(b * 255))


class Animador:
    def __init__(self, analisis, lineas, paleta="neon", titulo="", portada=None, semilla=0):
        self.a = analisis
        self.lineas = lineas
        self.pal = PALETAS.get(paleta, PALETAS["neon"])
        self.titulo = titulo
        self.rng = random.Random(semilla)
        self.f_sub = fuente(86)
        self.f_sig = fuente(50)
        self.f_tit = fuente(44)
        self.particulas = []
        self.polvo = [[self.rng.uniform(0, W), self.rng.uniform(0, H), self.rng.uniform(1.5, 4),
                       self.rng.uniform(0.3, 1.2)] for _ in range(90)]
        self.beats_frames = {int(round(b * analisis.fps)) for b in analisis.beats}
        self.portada = None
        if portada:
            img = ImageOps.fit(Image.open(portada).convert("RGB"), (2 * R_BASE + 60,) * 2)
            mascara = Image.new("L", img.size, 0)
            ImageDraw.Draw(mascara).ellipse((0, 0, *img.size), fill=255)
            img.putalpha(mascara)
            self.portada = img
        y = np.linspace(0, 1, H)[:, None]
        arriba, abajo = np.array(self.pal[0], float), np.array(self.pal[1], float)
        self.columna = arriba * (1 - y) + abajo * y  # degradado vertical (H, 3)

    # --- capas ---------------------------------------------------------------

    def _fondo(self, i, t):
        e = self.a.energia[i]
        brillo = 0.75 + 0.55 * e + 0.35 * self.a.golpe[i]
        col = np.clip(self.columna * brillo, 0, 255).astype(np.uint8)
        fondo = np.repeat(col[:, None, :], W, axis=1)
        return Image.fromarray(fondo, "RGB")

    def _acentos(self, t):
        giro = 25 * math.sin(t * 0.25)  # los colores cambian poco a poco
        return _girar_tono(self.pal[2], giro), _girar_tono(self.pal[3], giro)

    def _barras(self, i, radio):
        """Espectro circular en espejo: devuelve lista de (x0, y0, x1, y1, color)."""
        ac1, ac2 = self._acentos(i / self.a.fps)
        esp = self.a.espectro[i]
        valores = np.concatenate([esp, esp[::-1]])
        n = len(valores)
        barras = []
        for k, v in enumerate(valores):
            ang = -math.pi / 2 + 2 * math.pi * k / n
            largo = 14 + 250 * (v ** 1.6)
            r0 = radio + 22
            c = _mezcla(ac1, ac2, abs(k - n / 2) / (n / 2))
            barras.append((CX + r0 * math.cos(ang), CY + r0 * math.sin(ang),
                           CX + (r0 + largo) * math.cos(ang), CY + (r0 + largo) * math.sin(ang), c))
        return barras

    def _brillo(self, i, radio, barras):
        """Capa de luz difuminada (se dibuja pequeña y se agranda: rápido)."""
        f = 4
        capa = Image.new("RGB", (W // f, H // f))
        d = ImageDraw.Draw(capa)
        ac1, _ = self._acentos(i / self.a.fps)
        e = self.a.energia[i]
        g = self.a.golpe[i]
        for paso in range(6, 0, -1):
            rr = (radio + 40 + paso * 26 * (0.5 + e)) / f
            luz = _mezcla((0, 0, 0), ac1, (0.10 + 0.25 * g) * (7 - paso) / 6)
            d.ellipse((CX / f - rr, CY / f - rr, CX / f + rr, CY / f + rr), fill=luz)
        for x0, y0, x1, y1, c in barras:
            d.line((x0 / f, y0 / f, x1 / f, y1 / f), fill=c, width=4)
        capa = capa.filter(ImageFilter.GaussianBlur(7))
        return capa.resize((W, H), Image.BILINEAR)

    def _particulas(self, i, d, radio):
        if i in self.beats_frames:
            ac1, ac2 = self._acentos(i / self.a.fps)
            for _ in range(int(14 + 26 * self.a.graves[i])):
                ang = self.rng.uniform(0, 2 * math.pi)
                vel = self.rng.uniform(7, 20) * (0.7 + self.a.graves[i])
                self.particulas.append([CX + radio * math.cos(ang), CY + radio * math.sin(ang),
                                        vel * math.cos(ang), vel * math.sin(ang), 1.0,
                                        self.rng.uniform(3, 8), self.rng.choice((ac1, ac2, (255, 255, 255)))])
        vivas = []
        for p in self.particulas:
            p[0] += p[2]; p[1] += p[3]; p[2] *= 0.965; p[3] *= 0.965; p[4] -= 1 / (1.3 * self.a.fps)
            if p[4] > 0:
                r = p[5] * (0.4 + 0.6 * p[4])
                d.ellipse((p[0] - r, p[1] - r, p[0] + r, p[1] + r), fill=(*p[6], int(255 * p[4])))
                vivas.append(p)
        self.particulas = vivas

        sube = 0.6 + 2.5 * self.a.agudos[i]
        for p in self.polvo:
            p[1] -= p[3] * sube
            if p[1] < -10:
                p[0], p[1] = self.rng.uniform(0, W), H + 10
            r = p[2] * (0.8 + 0.6 * self.a.agudos[i])
            d.ellipse((p[0] - r, p[1] - r, p[0] + r, p[1] + r), fill=(255, 255, 255, int(40 + 90 * self.a.agudos[i])))

    def _disco(self, img, d, i, t, radio):
        ac1, ac2 = self._acentos(t)
        d.ellipse((CX - radio - 10, CY - radio - 10, CX + radio + 10, CY + radio + 10),
                  outline=(*ac1, 255), width=6)
        if self.portada:
            tam = int(2 * radio)
            p = self.portada.rotate(-t * 18, resample=Image.BICUBIC).resize((tam, tam), Image.BILINEAR)
            img.paste(p, (CX - tam // 2, CY - tam // 2), p)
        else:  # disco de vinilo que gira
            d.ellipse((CX - radio, CY - radio, CX + radio, CY + radio), fill=(10, 10, 14, 255))
            for k in range(1, 6):
                rr = radio * (0.35 + 0.12 * k)
                d.ellipse((CX - rr, CY - rr, CX + rr, CY + rr), outline=(40, 40, 50, 255), width=2)
            ang = t * 2.2
            for off in (0, math.pi):
                d.arc((CX - radio * 0.9, CY - radio * 0.9, CX + radio * 0.9, CY + radio * 0.9),
                      math.degrees(ang + off), math.degrees(ang + off) + 35, fill=(*ac2, 160), width=5)
            rc = radio * (0.28 + 0.06 * self.a.golpe[i])
            d.ellipse((CX - rc, CY - rc, CX + rc, CY + rc), fill=(*ac1, 255))
            d.ellipse((CX - 9, CY - 9, CX + 9, CY + 9), fill=(10, 10, 14, 255))

    # --- subtítulos ------------------------------------------------------------

    def _filas(self, palabras, f):
        """Reparte las palabras en 1-2 filas que quepan en la pantalla."""
        esp = f.getlength(" ")
        anchos = [f.getlength(p.texto) for p in palabras]

        def medir(trozo):
            return sum(anchos[j] for j in trozo) + esp * (len(trozo) - 1)

        n = len(palabras)
        if medir(range(n)) > MAX_ANCHO_TEXTO and n > 1:
            # dos filas lo más parecidas posible (que no quede una palabra suelta)
            mejor = min(range(1, n), key=lambda c: max(medir(range(c)), medir(range(c, n))))
            if max(medir(range(mejor)), medir(range(mejor, n))) <= MAX_ANCHO_TEXTO:
                return [([(palabras[j], anchos[j]) for j in r], medir(r))
                        for r in (range(mejor), range(mejor, n))], esp
        filas, fila, ancho = [], [], 0
        for p in palabras:
            w = f.getlength(p.texto)
            if fila and ancho + esp + w > MAX_ANCHO_TEXTO:
                filas.append((fila, ancho))
                fila, ancho = [], 0
            fila.append((p, w))
            ancho += (esp if len(fila) > 1 else 0) + w
        if fila:
            filas.append((fila, ancho))
        return filas, esp

    def _linea_actual(self, t):
        for k, l in enumerate(self.lineas):
            sig = self.lineas[k + 1].inicio if k + 1 < len(self.lineas) else 1e9
            if l.inicio - 0.25 <= t < min(sig - 0.05, l.fin + 1.2):
                return k
        return None

    def _subtitulos(self, d, t):
        k = self._linea_actual(t)
        if k is None:
            return
        linea = self.lineas[k]
        aparicion = min(1, (t - (linea.inicio - 0.25)) / 0.18)
        sube = int(26 * (1 - aparicion) ** 2)
        ac1, _ = self._acentos(t)
        filas, esp = self._filas(linea.palabras, self.f_sub)
        alto_fila = 104
        y = SUB_Y - (len(filas) - 1) * alto_fila // 2 + sube
        for fila, ancho in filas:
            x = (W - ancho) / 2
            for p, w in fila:
                cantada = t >= p.inicio
                if cantada:
                    color = (*ac1, int(255 * aparicion)) if t < p.fin + 0.05 else (255, 255, 255, int(255 * aparicion))
                else:
                    color = (255, 255, 255, int(150 * aparicion))
                d.text((x + 5, y + 7), p.texto, font=self.f_sub, fill=(0, 0, 0, int(110 * aparicion)), anchor="lm")
                d.text((x, y), p.texto, font=self.f_sub, fill=color, anchor="lm",
                       stroke_width=7, stroke_fill=(0, 0, 0, int(255 * aparicion)))
                x += w + esp
            y += alto_fila
        if k + 1 < len(self.lineas) and self.lineas[k + 1].inicio - t < 4:
            sig = self.lineas[k + 1].texto
            if self.f_sig.getlength(sig) > MAX_ANCHO_TEXTO:
                while sig and self.f_sig.getlength(sig + "…") > MAX_ANCHO_TEXTO:
                    sig = sig[:-1]
                sig += "…"
            d.text((W / 2, y + 10), sig, font=self.f_sig, fill=(255, 255, 255, int(85 * aparicion)), anchor="mm",
                   stroke_width=4, stroke_fill=(0, 0, 0, int(140 * aparicion)))

    # --- fotograma completo ----------------------------------------------------

    def fotograma(self, i):
        t = i / self.a.fps
        radio = R_BASE * (1 + 0.09 * self.a.golpe[i] + 0.04 * self.a.graves[i])
        img = self._fondo(i, t)
        barras = self._barras(i, radio)
        img = Image.fromarray(np.minimum(255, np.asarray(img, np.uint16) +
                                         np.asarray(self._brillo(i, radio, barras), np.uint16)).astype(np.uint8))
        d = ImageDraw.Draw(img, "RGBA")
        self._particulas(i, d, radio)
        for x0, y0, x1, y1, c in barras:
            d.line((x0, y0, x1, y1), fill=c, width=9)
            d.ellipse((x1 - 4.5, y1 - 4.5, x1 + 4.5, y1 + 4.5), fill=c)
        self._disco(img, d, i, t, radio)
        if self.titulo:
            d.text((W / 2, 250), self.titulo, font=self.f_tit, fill=(255, 255, 255, 220), anchor="mm",
                   stroke_width=3, stroke_fill=(0, 0, 0, 160))
        self._subtitulos(d, t)
        if i < 6:  # entrada suave desde negro
            img = Image.blend(Image.new("RGB", (W, H)), img, i / 6)
        return img


def renderizar(analisis, lineas, audio, salida, **opciones):
    anim = Animador(analisis, lineas, **opciones)
    cmd = ["ffmpeg", "-y", "-loglevel", "error",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(analisis.fps), "-i", "-",
           "-i", audio, "-map", "0:v", "-map", "1:a",
           "-c:v", "libx264", "-preset", "faster", "-crf", "21", "-maxrate", "6M", "-bufsize", "12M",
           "-pix_fmt", "yuv420p", "-profile:v", "high", "-g", "15",
           "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-shortest", "-movflags", "+faststart", salida]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    total = analisis.frames
    for i in range(total):
        proc.stdin.write(anim.fotograma(i).tobytes())
        if i % (analisis.fps * 5) == 0:
            print(f"[video] {i}/{total} fotogramas", flush=True)
        if i % 10 == 0:
            progreso.tramo(56, 95, i / total, f"Creando el vídeo… {100 * i // total} %")
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("ffmpeg falló al crear el vídeo")
    print(f"[video] Listo: {salida}", flush=True)
