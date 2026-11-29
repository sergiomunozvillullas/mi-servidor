"""Estilo "Pinterest aesthetic": clips de chicas/ambiente que cambian al ritmo, filtro de película,
grano, viñeta y la letra en tipografía fina y elegante.

Los clips salen de:
  1. La carpeta clips/ de la canción (tus vídeos o fotos), si la hay.
  2. Pexels (vídeos gratis y libres de derechos), buscando la temática que elijas. Necesita PEXELS_API_KEY.
"""
import glob
import math
import os
import random
import subprocess

import cv2
import numpy as np

import progreso
import requests
import escenas as mod_escenas
import letras
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, ImageOps

W, H = 1080, 1920
MARGEN = 1.2                  # los clips se cargan un 20 % más grandes para poder hacer zoom y mover la cámara
GW, GH = int(W * MARGEN) // 2 * 2, int(H * MARGEN) // 2 * 2
SUB_Y = 1330
MAX_ANCHO_TEXTO = 900
EXT_VIDEO = (".mp4", ".mov", ".webm", ".m4v")
EXT_FOTO = (".jpg", ".jpeg", ".png", ".webp")

TEMATICAS = {
    "chica aesthetic": ["aesthetic woman", "woman golden hour", "girl sunset field", "woman hair wind",
                        "woman flowers", "girl city night lights", "woman beach sunset", "woman coffee window",
                        "woman mirror", "girl walking street", "woman dancing slow motion", "woman car window"],
    "noche y ciudad": ["woman city night", "neon lights girl", "woman car night", "city lights bokeh",
                       "girl rooftop night", "woman rain window night"],
    "verano y playa": ["woman beach sunset", "girl ocean waves", "woman summer field", "woman swimming pool",
                       "girl sunglasses summer", "woman sand beach walk"],
    "romántico": ["couple sunset", "couple holding hands", "woman flowers bouquet", "couple city night",
                  "woman candle light", "couple dancing"],
    "triste": ["woman rain window", "girl alone sad", "woman looking out window", "rain drops glass",
               "woman walking alone", "girl crying"],
}

FUENTES = [
    "/usr/share/fonts/opentype/ebgaramond/EBGaramond12-Italic.otf",
    "/usr/share/fonts/opentype/ebgaramond/EBGaramond-Italic.otf",
    "/usr/share/fonts/truetype/ebgaramond/EBGaramond12-Italic.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Italic.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSerif-Italic.ttf",
    "/usr/share/fonts/truetype/freefont/FreeSerifItalic.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf",
]


def _fuente(tam):
    for r in FUENTES + glob.glob("/usr/share/fonts/**/*Serif*Italic*.[ot]tf", recursive=True):
        try:
            return ImageFont.truetype(r, tam)
        except OSError:
            continue
    return ImageFont.load_default(tam)


# --- Filtros de color (tablas para Image.point, muy rápido) --------------------------

def _curva(x, negro=0, blanco=255, contraste=1.0, gamma=1.0):
    x = np.arange(256) / 255.0
    x = x ** gamma
    x = 0.5 + (x - 0.5) * contraste
    return np.clip(negro + np.clip(x, 0, 1) * (blanco - negro), 0, 255)


def tabla_filtro(nombre):
    if nombre == "bn":
        return None  # blanco y negro se trata aparte
    ajustes = {  # (negro, blanco, contraste, gamma) por canal R, G, B
        "calido": [(22, 255, 1.05, 0.95), (16, 242, 1.02, 1.0), (10, 222, 0.98, 1.08)],
        "suave":  [(34, 255, 0.92, 0.9), (24, 240, 0.92, 0.95), (30, 238, 0.92, 0.95)],
        "noche":  [(8, 228, 1.08, 1.05), (16, 240, 1.05, 1.0), (24, 255, 1.02, 0.95)],
        # «cine»: negros algo levantados y azulados, luces cálidas, más contraste (el look teal & orange)
        "cine":   [(4, 255, 1.12, 0.96), (8, 248, 1.08, 0.99), (14, 236, 1.04, 1.02)],
    }.get(nombre, [(22, 255, 1.05, 0.95), (16, 242, 1.02, 1.0), (10, 222, 0.98, 1.08)])
    return [int(v) for canal in ajustes for v in _curva(None, *canal)]


# --- Clips ----------------------------------------------------------------------

def clips_propios(carpeta):
    rutas = sorted(glob.glob(os.path.join(carpeta, "clips", "*")))
    return [r for r in rutas if r.lower().endswith(EXT_VIDEO + EXT_FOTO)]


def clips_pexels(tematica, cuantos, destino, semilla=0):
    clave = os.environ.get("PEXELS_API_KEY")
    if not clave:
        raise RuntimeError("Falta PEXELS_API_KEY (o sube tus propios clips).")
    rng = random.Random(semilla)
    consultas = TEMATICAS.get(tematica) or [t.strip() for t in tematica.split(",") if t.strip()] \
        or TEMATICAS["chica aesthetic"]
    consultas = consultas[:]
    rng.shuffle(consultas)
    candidatos, vistos = [], set()
    for q in consultas:
        r = requests.get("https://api.pexels.com/videos/search", headers={"Authorization": clave}, timeout=30,
                         params={"query": q, "orientation": "portrait", "per_page": 15,
                                 "page": rng.randint(1, 3), "min_duration": 4})
        if r.status_code != 200:
            print(f"[pexels] '{q}': HTTP {r.status_code}", flush=True)
            continue
        for v in r.json().get("videos", []):
            archivos = [f for f in v.get("video_files", [])
                        if f.get("width") and f.get("height") and f["height"] > f["width"] and f["height"] >= 1280]
            if not archivos or v["id"] in vistos:
                continue
            mejor = min(archivos, key=lambda f: abs(f["height"] - 1920))
            vistos.add(v["id"])
            candidatos.append((q, v["id"], mejor["link"], v.get("duration", 5)))
    rng.shuffle(candidatos)
    # intercalar temas para que no salgan seguidos dos clips iguales
    elegidos, por_tema = [], {}
    for c in candidatos:
        por_tema.setdefault(c[0], []).append(c)
    while len(elegidos) < cuantos and any(por_tema.values()):
        for q in list(por_tema):
            if por_tema[q] and len(elegidos) < cuantos:
                elegidos.append(por_tema[q].pop())
    os.makedirs(destino, exist_ok=True)
    rutas = []
    for q, vid, url, _ in elegidos:
        ruta = os.path.join(destino, f"pexels-{vid}.mp4")
        with requests.get(url, stream=True, timeout=120) as r:
            r.raise_for_status()
            with open(ruta, "wb") as f:
                for trozo in r.iter_content(1 << 20):
                    f.write(trozo)
        rutas.append(ruta)
        print(f"[pexels] {q}: {url}", flush=True)
    if not rutas:
        raise RuntimeError("Pexels no devolvió ningún vídeo para esa temática.")
    return rutas


def _duracion(ruta):
    """Duración de un vídeo leyendo lo que dice ffmpeg (así no hace falta ffprobe)."""
    import re
    try:
        r = subprocess.run(["ffmpeg", "-hide_banner", "-i", ruta], capture_output=True, text=True, timeout=30)
        m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", r.stderr)
        return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3)) if m else 0.0
    except (OSError, subprocess.SubprocessError):
        return 0.0


# --- Montaje al ritmo -------------------------------------------------------------

def cortes(analisis, objetivo=2.4):
    """Tiempos de corte sobre los beats, con escenas de unos `objetivo` segundos."""
    dur, beats = analisis.duracion, list(analisis.beats)
    if len(beats) < 4:
        n = max(1, round(dur / objetivo))
        return [dur * k / n for k in range(n + 1)]
    periodo = float(np.median(np.diff(beats)))
    cada = max(1, round(objetivo / periodo))
    if cada > 2:
        cada = 2 ** round(math.log2(cada))  # 2, 4, 8 beats: queda más musical
    puntos = [0.0] + [b for b in beats[cada::cada] if b < dur - 0.8] + [dur]
    return puntos


class Fuente:
    """Da fotogramas de un clip (vídeo o foto) ya recortados a GWxGH."""

    def __init__(self, ruta, inicio, duracion, fps, velocidad=1.0):
        self.foto = None
        self.proc = None
        self.ultimo = None
        if ruta.lower().endswith(EXT_FOTO):
            self.foto = ImageOps.fit(Image.open(ruta).convert("RGB"), (GW, GH))
        else:
            vf = (("" if velocidad == 1 else f"setpts=PTS/{velocidad:.2f},")
                  + f"scale={GW}:{GH}:force_original_aspect_ratio=increase,crop={GW}:{GH},fps={fps}")
            self.proc = subprocess.Popen(
                ["ffmpeg", "-loglevel", "error", "-stream_loop", "-1", "-ss", f"{inicio:.2f}", "-i", ruta,
                 "-t", f"{duracion * velocidad + 0.5:.2f}", "-an", "-vf", vf, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                stdout=subprocess.PIPE)

    def siguiente(self):
        if self.foto is not None:
            return self.foto
        datos = self.proc.stdout.read(GW * GH * 3)
        if len(datos) == GW * GH * 3:
            self.ultimo = Image.frombytes("RGB", (GW, GH), datos)
        return self.ultimo or Image.new("RGB", (GW, GH), (20, 16, 14))

    def cerrar(self):
        if self.proc:
            self.proc.kill()
            self.proc.wait()


class Estetico:
    def __init__(self, analisis, lineas, clips, titulo="", filtro="calido", minusculas=True, semilla=0,
                 modo_letra="clasica", modos_mezcla=None, escena=None, puntos=None, mov3d=False,
                 objetos=None, dir_objetos=None, pro=False, juego=False, portada=None, artista="", cine=False, efectos_plano=None):
        self.efectos_plano = efectos_plano or []  # «look» de cada plano (vhs, neon, luces, pinterest)
        self.cine = cine  # «de película»: clips acelerados, cámara con mucho movimiento, barridos y bandas negras
        self.velocidad = 1.35 if cine else 1.0
        self.juego = juego  # un solo vídeo de fondo (p. ej. un juego) que corre seguido, sin cortes ni filtros
        self.a = analisis
        self.lineas = lineas
        self.titulo = titulo.lower() if minusculas else titulo
        self.minusculas = minusculas
        self.rng = random.Random(semilla)
        self.semilla = semilla
        self.f_sub = _fuente(78)
        self.f_tit = _fuente(40)
        self.filtro = filtro
        self._sombra_k = None
        acento = {"calido": (232, 112, 140), "suave": (214, 120, 190), "noche": (90, 150, 255),
                  "bn": (150, 150, 150)}.get(filtro, (232, 112, 140))
        self.escena = mod_escenas.crear(escena, semilla, analisis) if escena else None
        if self.escena:
            acento = self.escena.acento
            if self.escena.modos and modo_letra in ("mezcla", "aleatorio"):
                modos_mezcla = [m for m in (modos_mezcla or self.escena.modos) if m in self.escena.modos] \
                    or self.escena.modos
        self.anim = letras.crear(modo_letra, lineas, titulo=titulo, acento=acento, minusculas=minusculas,
                                 semilla=semilla, duracion=analisis.duracion,
                                 modos=modos_mezcla, letra_y=getattr(self.escena, "letra_y", None),
                                 portada=portada, artista=artista)
        self.tabla = tabla_filtro(filtro)
        import tresde
        self.efectos = tresde.Efectos(lineas, semilla, acento)  # objetos 3D según lo que dice la letra
        self.objetos = tresde.ObjetosIA(objetos, dir_objetos, semilla) if objetos else None
        self.pro = pro  # montaje de editor: transiciones al ritmo, color de cine, sin figuras 3D encima
        if pro:
            self.efectos.eventos = []
            self.tabla = tabla_filtro("cine")
        if juego:
            self.efectos.eventos = []
        if self.objetos and self.objetos.eventos:  # lo que ya anima la IA no se repite con las figuras fijas
            tramos = self.objetos.tramos()
            self.efectos.eventos = [(e, i, f) for e, i, f in self.efectos.eventos
                                    if e in ("fuego", "lluvia", "estrellas") or
                                    not any(i < f2 and i2 < f for i2, f2 in tramos)]
        self.color_letra = (255, 250, 244)
        # puntos fijos = una imagen por frase (escenario «historia»), en orden; si no, cortes al ritmo
        self.fundido = puntos is not None and not juego
        self.mov3d = mov3d  # imágenes convertidas en planos animados (cámara 3D + atmósfera)
        if mov3d:
            import movimiento
            self.atm = movimiento.Atmosfera(semilla)
        self.puntos = list(puntos) + [analisis.duracion] if puntos else cortes(analisis)
        orden = clips[:] or [None]
        if not puntos:
            self.rng.shuffle(orden)  # clips al azar (sin repetir seguidos)
        self.escenas = []
        for k in range(len(self.puntos) - 1):
            ruta = orden[k % len(orden)]
            dur = self.puntos[k + 1] - self.puntos[k]
            total = _duracion(ruta) if ruta and ruta.lower().endswith(EXT_VIDEO) else 0
            ini = self.rng.uniform(0, max(0.0, total - dur - 0.5)) if total else 0
            if juego and total:  # el vídeo sigue donde se quedó (los trozos son solo para hacerlo en paralelo)
                if k == 0:
                    self._juego_ini = self.rng.uniform(0, max(0.0, total - analisis.duracion)) \
                        if total > analisis.duracion else 0.0
                ini = (self._juego_ini + self.puntos[k]) % max(1.0, total - 0.2)
            self.escenas.append((self.puntos[k], self.puntos[k + 1], ruta, ini))
        # viñeta y grano precalculados
        y, x = np.mgrid[0:H, 0:W]
        d = np.sqrt(((x - W / 2) / (W * 0.62)) ** 2 + ((y - H / 2) / (H * 0.62)) ** 2)
        vin = np.clip(1.08 - 0.55 * d ** 2.2, 0.35, 1) * 255
        self.vineta = Image.fromarray(np.repeat(vin[:, :, None], 3, axis=2).astype(np.uint8))
        rng = np.random.default_rng(semilla)
        self.granos = [Image.fromarray(np.repeat(rng.integers(0, 15, (H, W, 1), dtype=np.uint8), 3, axis=2))
                       for _ in range(6)]

    # --- imagen ---------------------------------------------------------------------

    def _encuadre(self, img, avance, golpe, direccion, extra=None):
        """Zoom lento (Ken Burns) + empujón en cada beat; en modo cámara, el fondo sigue a la cámara."""
        if self.juego:  # vídeo seguido: sin zoom que se reinicie ni paneo; solo un empujón con el beat
            avance, direccion, extra = 0.5, 0, None
        z = (1.04 if self.juego else 1 + 0.07 * avance) + 0.025 * golpe
        if self.cine:  # cámara viva: acercar o alejar rápido según el plano, con empujón fuerte al beat
            z = (1.05 + 0.16 * avance if direccion > 0 else 1.21 - 0.16 * avance) + 0.06 * golpe
        if extra:
            z *= max(0.9, min(1.25, extra[2]))
        z = max(1.0, min(z, MARGEN - 0.001))
        cw, ch = GW / z, GH / z
        libre_x, libre_y = (GW - cw) / 2, (GH - ch) / 2
        if extra:
            dx = libre_x + max(-libre_x, min(libre_x, extra[0]))
            dy = libre_y + max(-libre_y, min(libre_y, extra[1]))
        else:
            dx = libre_x + direccion * libre_x * (avance - 0.5) * (1.8 if self.cine else 1)
            dy = libre_y
        if self.cine and golpe > 0.4:  # temblor de cámara en los golpes
            r = random.Random(int(avance * 1000) + int(golpe * 97))
            dx += r.uniform(-1, 1) * 18 * golpe
            dy += r.uniform(-1, 1) * 18 * golpe
        dx = max(0.0, min(GW - cw, dx))
        dy = max(0.0, min(GH - ch, dy))
        return img.resize((W, H), Image.BILINEAR, box=(dx, dy, dx + cw, dy + ch))

    def _color(self, img, i):
        if self.juego:  # el juego tal cual, solo una viñeta suave para que la letra se lea mejor
            return ImageChops.multiply(img, self.vineta)
        if self.pro:
            return self._color_pro(img, i)
        if self.filtro == "bn":
            img = ImageOps.grayscale(img).point(lambda v: 18 + v * 0.9).convert("RGB")
        else:
            img = img.point(self.tabla)
        img = ImageChops.multiply(img, self.vineta)
        return ImageChops.add(img, self.granos[i % len(self.granos)], scale=1, offset=-7)

    def _prep_pro(self):
        """Tablas del etalonaje de cine (se preparan una vez)."""
        t = np.array(self.tabla, np.uint8).reshape(3, 256)
        self._lut = cv2.merge([t[0], t[1], t[2]]).reshape(1, 256, 3)
        lum = np.arange(256, dtype=np.float32)
        sombra = np.clip(1 - lum / 110, 0, 1)
        luz = np.clip((lum - 150) / 105, 0, 1)
        tono = sombra[:, None] * np.array([-3, 2, 6], np.float32) + luz[:, None] * np.array([12, 5, -9], np.float32)
        self._mas = [np.clip(tono[:, c], 0, 255).astype(np.uint8) for c in range(3)]   # sombras frías, luces cálidas
        self._menos = [np.clip(-tono[:, c], 0, 255).astype(np.uint8) for c in range(3)]
        self._brillo_lut = np.clip((np.arange(256) - 175) * 1.0, 0, 255).astype(np.uint8)
        self._vin = np.asarray(self.vineta)
        self._granos = [np.asarray(g) for g in self.granos]

    def _color_pro(self, img, i):
        """Etalonaje de cine: curvas, algo menos de saturación, sombras frías / luces cálidas, resplandor en las
        luces (halation), viñeta y grano fino. Todo con OpenCV (unos 20 ms por fotograma)."""
        if not hasattr(self, "_lut"):
            self._prep_pro()
        a = cv2.LUT(np.asarray(img), self._lut)
        gris = cv2.cvtColor(a, cv2.COLOR_RGB2GRAY)
        a = cv2.addWeighted(a, 0.86, cv2.merge([gris, gris, gris]), 0.14, 0)
        a = cv2.add(a, cv2.merge([cv2.LUT(gris, t) for t in self._mas]))
        a = cv2.subtract(a, cv2.merge([cv2.LUT(gris, t) for t in self._menos]))
        peq = cv2.resize(a, (W // 8, H // 8), interpolation=cv2.INTER_AREA)
        peq = cv2.GaussianBlur(cv2.LUT(peq, self._brillo_lut), (0, 0), 3)
        brillo = cv2.resize(peq, (W, H), interpolation=cv2.INTER_LINEAR)
        a = cv2.add(a, cv2.multiply(brillo, (0.55, 0.38, 0.3, 0)))
        a = cv2.multiply(a, self._vin, scale=1 / 255)
        a = cv2.subtract(cv2.add(a, self._granos[i % len(self._granos)]), (6, 6, 6, 0))
        return Image.fromarray(a)

    # --- letra ----------------------------------------------------------------------

    def _texto(self, p):
        return p.texto.lower() if self.minusculas else p.texto

    def _filas(self, palabras):
        f, esp = self.f_sub, self.f_sub.getlength(" ")
        anchos = [f.getlength(self._texto(p)) for p in palabras]

        def medir(r):
            return sum(anchos[j] for j in r) + esp * (len(r) - 1)

        n = len(palabras)
        if n > 1 and medir(range(n)) > MAX_ANCHO_TEXTO:
            c = min(range(1, n), key=lambda c: max(medir(range(c)), medir(range(c, n))))
            rangos = [range(c), range(c, n)]
        else:
            rangos = [range(n)]
        return [([(palabras[j], anchos[j]) for j in r], medir(r)) for r in rangos], esp

    def _subtitulos(self, img, t):
        k = None
        for j, l in enumerate(self.lineas):
            sig = self.lineas[j + 1].inicio if j + 1 < len(self.lineas) else 1e9
            if l.inicio - 0.3 <= t < min(sig - 0.05, l.fin + 1.2):
                k = j
                break
        if k is None:
            return
        linea = self.lineas[k]
        a = min(1, (t - (linea.inicio - 0.3)) / 0.35)
        sale = max(0.0, min(1, (min(self.lineas[k + 1].inicio if k + 1 < len(self.lineas) else 1e9,
                                    linea.fin + 1.2) - t) / 0.25))
        a = min(a, sale)
        filas, esp = self._filas(linea.palabras)
        alto = 96
        y0 = SUB_Y - (len(filas) - 1) * alto / 2 + 14 * (1 - a)
        img.paste((0, 0, 0), (0, int(y0) - 150), self._sombra(k, filas, esp, alto, a))
        d = ImageDraw.Draw(img, "RGBA")
        y = y0
        for fila, ancho in filas:
            x = (W - ancho) / 2
            for p, w in fila:
                op = 1.0 if t >= p.inicio else 0.55
                d.text((x, y), self._texto(p), font=self.f_sub, anchor="lm", fill=(*self.color_letra, int(255 * a * op)),
                       stroke_width=1, stroke_fill=(40, 28, 24, int(90 * a * op)))
                x += w + esp
            y += alto

    def _sombra(self, k, filas, esp, alto, a):
        """Sombra difuminada detrás de la frase (se calcula una vez por frase)."""
        if self._sombra_k != k:
            capa = Image.new("L", (W, 300 + alto * len(filas)), 0)
            d = ImageDraw.Draw(capa)
            y = 150
            for fila, ancho in filas:
                x = (W - ancho) / 2
                for p, w in fila:
                    d.text((x, y + 4), self._texto(p), font=self.f_sub, anchor="lm", fill=200,
                           stroke_width=10, stroke_fill=200)
                    x += w + esp
                y += alto
            self._sombra_k, self._sombra_capa = k, capa.filter(ImageFilter.GaussianBlur(22))
        return self._sombra_capa.point(lambda v: int(v * 0.8 * a))

    def _titulo(self, img):
        if not self.titulo:
            return
        d = ImageDraw.Draw(img, "RGBA")
        texto = " ".join(self.titulo)  # letras espaciadas, muy "pinterest"
        while self.f_tit.getlength(texto) > W - 120 and len(texto) > 3:
            texto = texto[:-2]
        d.text((W / 2, 230), texto, font=self.f_tit, anchor="mm", fill=(255, 250, 244, 210),
               stroke_width=2, stroke_fill=(0, 0, 0, 70))


def color_inverso(img):
    """Tono complementario al del fondo, vivo y claro, para que la letra resalte."""
    import colorsys
    r, g, b = np.asarray(img.resize((12, 20), Image.BILINEAR), np.float32).reshape(-1, 3).mean(0) / 255
    h, s, v = colorsys.rgb_to_hsv(r, g, b)
    if s < 0.08:  # fondo casi gris: un tono cálido o frío según lo claro que sea
        h = 0.08 if v < 0.5 else 0.6
    rr, gg, bb = colorsys.hsv_to_rgb((h + 0.5) % 1, 0.62, 1.0)
    return rr * 255, gg * 255, bb * 255


def suave_fundido(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


class _SinClip:
    def siguiente(self):
        return None

    def cerrar(self):
        pass


CODIFICAR = ["-c:v", "libx264", "-preset", "faster", "-crf", "21", "-maxrate", "6M", "-bufsize", "12M",
             "-pix_fmt", "yuv420p", "-profile:v", "high", "-g", "15"]


def _dibujar_tramo(est, analisis, desde, hasta, salida, contador=None):
    """Dibuja las escenas [desde, hasta) y las guarda (solo imagen) en «salida»."""
    fps = analisis.fps
    total = analisis.frames
    proc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                             "-s", f"{W}x{H}", "-r", str(fps), "-i", "-", *CODIFICAR, "-threads", "2", "-an", salida],
                            stdin=subprocess.PIPE)
    anterior = None
    color = None
    if (est.fundido or est.pro) and desde > 0:  # el último fotograma de la escena anterior, para el fundido
        ini, fin, ruta, offset = est.escenas[desde - 1]
        f_fin = min(total, int(round(fin * fps)))
        if est.mov3d and ruta:
            import movimiento
            plano = movimiento.Plano(ruta, desde - 1, est.semilla)
            anterior = est._color(plano.fotograma(1.0, (f_fin - 1) / fps, analisis.golpe[max(0, f_fin - 1)]), f_fin - 1)
        else:
            fuente = Fuente(ruta, offset, fin - ini, fps) if ruta else _SinClip()
            try:
                base = fuente.siguiente()
                if base is not None:
                    anterior = est._color(est._encuadre(base, 1.0, analisis.golpe[max(0, f_fin - 1)],
                                                        1 if (desde - 1) % 2 else -1), f_fin - 1)
            finally:
                fuente.cerrar()
    for n in range(desde, hasta):
        ini, fin, ruta, offset = est.escenas[n]
        plano = None
        if est.mov3d and ruta:
            import movimiento
            plano = movimiento.Plano(ruta, n, est.semilla)
            fuente = _SinClip()
        else:
            fuente = Fuente(ruta, offset, fin - ini, fps, est.velocidad) if ruta else _SinClip()
        direccion = 1 if n % 2 else -1
        f_ini, f_fin = int(round(ini * fps)), min(total, int(round(fin * fps)))
        try:
            for i in range(f_ini, f_fin):
                prog = (i - f_ini) / max(1, f_fin - f_ini)
                if plano is not None:  # plano animado: la cámara se mueve dentro de la imagen
                    img = est._color(plano.fotograma(prog, i / fps, analisis.golpe[i]), i)
                    img = est.atm.aplicar(img, i / fps, analisis.golpe[i], i - f_ini, plano.d_salida)
                elif est.escena:  # escenario dibujado (lago, paisaje…)
                    img = est.escena.fotograma(i, i / fps, analisis.golpe[i])
                    img = ImageChops.add(ImageChops.multiply(img, est.vineta), est.granos[i % len(est.granos)],
                                         scale=1, offset=-7)
                else:
                    extra = est.anim.fondo(i / fps, ini) if est.anim else None
                    img = est._encuadre(fuente.siguiente(), prog, analisis.golpe[i], direccion, extra)
                    img = est._color(img, i)
                    if n < len(est.efectos_plano) and est.efectos_plano[n]:
                        import efectos_cine
                        img = efectos_cine.aplicar(img, est.efectos_plano[n], i / fps, i, analisis.golpe[i])
                desde_corte = i - f_ini
                if est.cine and n > 0 and anterior is not None and desde_corte < 4:
                    # barrido de cámara (whip): el plano anterior sale volando y el nuevo entra con desenfoque
                    lado = 1 if n % 2 else -1
                    k = 1 - desde_corte / 4
                    capas = [img] + [ImageChops.offset(img, int(lado * s * 90 * k), 0) for s in (1, 2, 3)]
                    if desde_corte < 2:
                        capas += [ImageChops.offset(anterior, int(-lado * s * 120 * k), 0) for s in (1, 2)]
                    mezcla = capas[0]
                    for j, c in enumerate(capas[1:], 2):
                        mezcla = Image.blend(mezcla, c, 1 / j)
                    img = Image.blend(img, mezcla, k)
                    if analisis.golpe[f_ini] > 0.8 and desde_corte < 2:
                        img = Image.blend(img, Image.new("RGB", (W, H), (255, 246, 236)), 0.25 * k)
                elif est.pro and n > 0 and anterior is not None:
                    golpe_corte = analisis.golpe[f_ini]
                    if golpe_corte > 0.45 and desde_corte < 7:  # corte con «punch»: entra con un zoom rápido
                        k = (1 - desde_corte / 7) ** 2
                        z = 1 + 0.12 * k
                        cw, ch = W / z, H / z
                        img = img.resize((W, H), Image.BILINEAR,
                                         box=((W - cw) / 2, (H - ch) / 2, (W + cw) / 2, (H + ch) / 2))
                        if desde_corte < 2:  # desenfoque de movimiento: un poco del plano anterior
                            img = Image.blend(img, anterior, 0.3 * (1 - desde_corte / 2))
                        if golpe_corte > 0.8 and desde_corte < 2:  # en los golpes fuertes, destello corto
                            img = Image.blend(img, Image.new("RGB", (W, H), (255, 246, 236)), 0.3 * (1 - desde_corte / 2))
                    elif desde_corte < 6:  # en lo suave, fundido corto
                        img = Image.blend(anterior, img, suave_fundido(desde_corte / 6))
                elif est.fundido and n > 0 and desde_corte < 12 and anterior is not None:  # fundido entre imágenes
                    img = Image.blend(anterior, img, suave_fundido(desde_corte / 12))
                elif n > 0 and desde_corte < 4 and not est.escena and not est.pro and not est.juego:  # destello en cada corte
                    img = Image.blend(img, Image.new("RGB", (W, H), (255, 244, 235)), 0.22 * (1 - desde_corte / 4))
                if est.cine:  # bandas negras de cine (después de los barridos)
                    img.paste((0, 0, 0), (0, 0, W, 150))
                    img.paste((0, 0, 0), (0, H - 150, W, H))
                if (est.fundido or est.pro) and f_fin - i <= 1:
                    anterior = img.copy()  # último fotograma (sin letra) para fundirlo con la siguiente imagen
                img = est.efectos.aplicar(img, i / fps, analisis.golpe[i])
                if est.objetos:
                    img = est.objetos.aplicar(img, i / fps, analisis.golpe[i], color or (255, 200, 150))
                if i % 6 == 0 or color is None:  # color de la letra: inverso al fondo (suavizado)
                    nuevo = color_inverso(img)
                    color = nuevo if color is None else tuple(c * 0.7 + n * 0.3 for c, n in zip(color, nuevo))
                    if est.anim:
                        est.anim.poner_color(color)
                    est.color_letra = tuple(int(c * 0.55 + 255 * 0.45) for c in color)
                if est.anim:
                    img = est.anim.dibujar(img, i / fps, analisis.golpe[i])
                    if est.anim.titulo(i / fps):
                        est._titulo(img)
                else:
                    est._titulo(img)
                    est._subtitulos(img, i / fps)
                if est.escena:
                    img = est.escena.despues(img, i, i / fps, analisis.golpe[i])
                if i < 8:
                    img = Image.blend(Image.new("RGB", (W, H)), img, i / 8)
                proc.stdin.write(img.tobytes())
                if contador is not None:
                    with contador.get_lock():
                        contador.value += 1
        finally:
            fuente.cerrar()
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("ffmpeg falló al crear un trozo del vídeo")


_TRABAJO = {}


def _trabajador(k, desde, hasta, salida, contador):
    """Proceso aparte: monta su propio dibujante (mismo resultado) y hace su trozo."""
    t = _TRABAJO
    est = Estetico(t["analisis"], t["lineas"], t["clips"], **t["opciones"])
    _dibujar_tramo(est, t["analisis"], desde, hasta, salida, contador)


def _repartir(est, total, partes):
    """Corta en «partes» trozos con más o menos los mismos fotogramas, siempre en un cambio de escena."""
    fps = est.a.fps
    finales = [min(total, int(round(fin * fps))) for _, fin, _, _ in est.escenas]
    cortes, objetivo = [0], total / partes
    for n, f in enumerate(finales[:-1]):
        if len(cortes) < partes and f >= objetivo * len(cortes):
            cortes.append(n + 1)
    cortes.append(len(est.escenas))
    return [(a, b) for a, b in zip(cortes, cortes[1:]) if b > a]


def renderizar(analisis, lineas, audio, salida, clips, **opciones):
    import multiprocessing as mp
    import tempfile
    import time as _time

    est = Estetico(analisis, lineas, clips, **opciones)
    total = analisis.frames
    partes = max(1, min(os.cpu_count() or 1, 4, len(est.escenas)))
    trozos = _repartir(est, total, partes)
    print(f"[video] {total} fotogramas en {len(trozos)} trozos a la vez", flush=True)
    with tempfile.TemporaryDirectory() as tmp:
        rutas = [os.path.join(tmp, f"trozo{k}.mp4") for k in range(len(trozos))]
        if len(trozos) == 1:
            _dibujar_tramo(est, analisis, trozos[0][0], trozos[0][1], rutas[0])
        else:
            ctx = mp.get_context("fork")
            _TRABAJO.update(analisis=analisis, lineas=lineas, clips=clips, opciones=opciones)
            contador = ctx.Value("i", 0)
            procs = [ctx.Process(target=_trabajador, args=(k, a, b, rutas[k], contador))
                     for k, (a, b) in enumerate(trozos)]
            for pr in procs:
                pr.start()
            ultimo = -1
            while any(pr.is_alive() for pr in procs):
                hechos = contador.value
                progreso.tramo(56, 95, hechos / total, f"Creando el vídeo… {100 * hechos // total} %")
                if hechos // (analisis.fps * 10) != ultimo:
                    ultimo = hechos // (analisis.fps * 10)
                    print(f"[video] {hechos}/{total} fotogramas", flush=True)
                _time.sleep(1)
            for pr in procs:
                pr.join()
            if any(pr.exitcode != 0 for pr in procs):
                raise RuntimeError("Falló uno de los trozos del vídeo")
        lista = os.path.join(tmp, "lista.txt")
        with open(lista, "w") as f:
            f.writelines(f"file '{r}'\n" for r in rutas)
        r = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lista,
                            "-i", audio, "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                            "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-shortest", "-movflags", "+faststart",
                            salida])
        if r.returncode != 0:
            raise RuntimeError("ffmpeg falló al juntar el vídeo")
    print(f"[video] Listo: {salida}", flush=True)
