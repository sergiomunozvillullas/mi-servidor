"""Letras animadas (videolyrics) que se dibujan encima del fondo.

Cada modo convierte la letra en "algo" que pasa en pantalla:
  chat           mensajes en un móvil ("escribiendo…", visto ✓✓)
  notificaciones la pantalla de bloqueo se llena de notificaciones con tu letra
  notas          la letra se va tecleando en una nota del móvil
  buscador       cada frase se escribe en un buscador, con sugerencias
  reproductor    vista de letra de un reproductor de música (frase actual iluminada)
  postits        cada frase en un pósit que se pega encima del anterior
  polaroid       fotos instantáneas del vídeo con la frase escrita debajo
  ventanas       ventanas emergentes retro (Y2K) con cada frase
  neon           letrero de neón que se enciende palabra a palabra
  maquina        máquina de escribir sobre papel
  pantalla       tipografía gigante palabra a palabra
  camara         la cámara viaja de frase en frase
  letras3d       palabras en 3D con volumen que entran girando y deslizándose
  pro            subtítulos de editor profesional, palabra a palabra
  mezcla         va cambiando de modo cada 2-3 frases
"""
import glob
import math
import random
import re
from datetime import datetime
from functools import lru_cache

from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1080, 1920

_FUENTES = {
    "negra": ["/usr/share/fonts/truetype/montserrat/Montserrat-Black.ttf",
              "/usr/share/fonts/opentype/inter/Inter-Black.otf", "/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"],
    "seminegrita": ["/usr/share/fonts/truetype/montserrat/Montserrat-SemiBold.ttf",
                    "/usr/share/fonts/opentype/inter/Inter-SemiBold.otf",
                    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"],
    "normal": ["/usr/share/fonts/truetype/montserrat/Montserrat-Medium.ttf",
               "/usr/share/fonts/opentype/inter/Inter-Medium.otf", "/usr/share/fonts/opentype/inter/Inter-Regular.otf",
               "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"],
    "fina": ["/usr/share/fonts/truetype/montserrat/Montserrat-Light.ttf",
             "/usr/share/fonts/opentype/inter/Inter-Light.otf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-ExtraLight.ttf",
             "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"],
    "cursiva": ["/usr/share/fonts/opentype/ebgaramond/EBGaramond12-Italic.otf",
                "/usr/share/fonts/opentype/ebgaramond/EBGaramond-Italic.otf",
                "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Italic.ttf",
                "/usr/share/fonts/truetype/liberation/LiberationSerif-Italic.ttf"],
    "mano": ["/usr/share/fonts/opentype/comic-neue/ComicNeue-Bold.otf",
             "/usr/share/fonts/truetype/comic-neue/ComicNeue-Bold.ttf",
             *glob.glob("/usr/share/fonts/**/ComicNeue*Bold.[ot]tf", recursive=True),
             "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Italic.ttf"],
    "maquina": ["/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf",
                "/usr/share/fonts/truetype/freefont/FreeMono.ttf",
                "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"],
    "serif": ["/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"],
    "retro": ["/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
              "/usr/share/fonts/truetype/liberation/LiberationMono-Bold.ttf"],
}


@lru_cache(maxsize=512)
def fuente(tipo, tam):
    for r in _FUENTES[tipo] + glob.glob("/usr/share/fonts/**/*Bold*.[ot]tf", recursive=True):
        try:
            return ImageFont.truetype(r, max(8, int(tam)))
        except OSError:
            continue
    return ImageFont.load_default(tam)


# --- utilidades ----------------------------------------------------------------------

def _lim(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def suave(x):
    x = _lim(x)
    return x * x * (3 - 2 * x)


def rebote(x):
    """Sale con un pequeño rebote (ease-out-back)."""
    x = _lim(x)
    c1 = 1.70158
    return 1 + (c1 + 1) * (x - 1) ** 3 + c1 * (x - 1) ** 2


def linea_activa(lineas, t, antes=0.3, despues=1.2):
    for k, l in enumerate(lineas):
        sig = lineas[k + 1].inicio if k + 1 < len(lineas) else 1e9
        if l.inicio - antes <= t < min(sig - antes * 0.2, l.fin + despues):
            return k
    return None


def ultima_empezada(lineas, t, antes=0.0):
    k = -1
    for j, l in enumerate(lineas):
        if t >= l.inicio - antes:
            k = j
    return k


def tecleado(linea, t, minus=True):
    """Texto de la frase tal y como va "escrito" en el instante t (letra a letra al ritmo de la voz)."""
    trozos = []
    for p in linea.palabras:
        tx = p.texto.lower() if minus else p.texto
        if t >= p.fin:
            trozos.append(tx)
        elif t >= p.inicio:
            n = int(len(tx) * _lim((t - p.inicio) / max(0.08, p.fin - p.inicio)))
            trozos.append(tx[:max(1, n)])
            break
        else:
            break
    return " ".join(trozos)


def partir(textos, f, maxw):
    """Reparte textos (palabras) en filas que quepan en maxw. Devuelve [[(indice, texto, ancho)], ...]."""
    esp = f.getlength(" ")
    filas, fila, ancho = [], [], 0
    for j, tx in enumerate(textos):
        w = f.getlength(tx)
        if fila and ancho + esp + w > maxw:
            filas.append(fila)
            fila, ancho = [], 0
        ancho += (esp if fila else 0) + w
        fila.append((j, tx, w))
    return filas + ([fila] if fila else [])


def ancho_fila(fila, f):
    return sum(w for _, _, w in fila) + f.getlength(" ") * (len(fila) - 1)


def alfa(capa, a):
    if a < 0.999:
        capa = capa.copy()
        capa.putalpha(capa.getchannel("A").point(lambda v: int(v * a)))
    return capa


def oscurecer(img, k):
    return img.point(lambda v: int(v * k))


def vidrio(img, caja, radio, tinte=(255, 255, 255, 70)):
    """Rectángulo de cristal esmerilado (desenfoca lo que hay detrás)."""
    x0, y0, x1, y1 = [int(v) for v in caja]
    x0, y0, x1, y1 = max(0, x0), max(0, y0), min(W, x1), min(H, y1)
    if x1 - x0 < 4 or y1 - y0 < 4:
        return
    trozo = img.crop((x0, y0, x1, y1))
    peq = trozo.resize((max(1, (x1 - x0) // 8), max(1, (y1 - y0) // 8)), Image.BILINEAR)
    trozo = peq.filter(ImageFilter.GaussianBlur(2)).resize(trozo.size, Image.BILINEAR).convert("RGBA")
    trozo.alpha_composite(Image.new("RGBA", trozo.size, tinte))
    mascara = Image.new("L", trozo.size)
    ImageDraw.Draw(mascara).rounded_rectangle((0, 0, trozo.width - 1, trozo.height - 1), radio, fill=255)
    img.paste(trozo.convert(img.mode), (x0, y0), mascara)


@lru_cache(maxsize=8)
def _sombra_redonda(w, h, radio, blur=30, fuerza=140):
    s = Image.new("L", (w + 4 * blur, h + 4 * blur))
    ImageDraw.Draw(s).rounded_rectangle((2 * blur, 2 * blur, 2 * blur + w, 2 * blur + h), radio, fill=fuerza)
    return s.filter(ImageFilter.GaussianBlur(blur))


def pegar_con_sombra(img, capa, x, y, radio=20, blur=24, fuerza=120, dy=18):
    """Pega una capa RGBA en (x, y) con sombra suave debajo. img debe ser RGBA."""
    s = _sombra_redonda(capa.width, capa.height, radio, blur, fuerza)
    img.paste((0, 0, 0, 255), (int(x - 2 * blur), int(y - 2 * blur + dy)), s)
    img.alpha_composite(capa, (int(x), int(y)))


class Base:
    """dibujar(img, t, golpe) -> img; fondo(t, t_escena) -> mueve el fondo; titulo(t) -> ¿pintar título?"""
    con_titulo = True

    def __init__(self, lineas, titulo="", acento=(232, 112, 140), minusculas=True, semilla=0, **_):
        self.lineas = lineas
        self.titulo_txt = titulo
        self.nombre = (titulo or "❤").split("—")[-1].strip() or "❤"
        self.acento = tuple(acento)
        self.min = minusculas
        self.semilla = semilla
        self.rng = random.Random(semilla)

    def tx(self, p):
        return p.texto.lower() if self.min else p.texto

    def poner_color(self, acento):
        """Color de la letra calculado en cada momento (tono inverso al fondo)."""
        self.acento = tuple(int(c) for c in acento)

    def fondo(self, t, t_escena):
        return None

    def titulo(self, t):
        return self.con_titulo

    def dibujar(self, img, t, golpe):
        return img


# --- el móvil que flota (lo usan chat y notas) ------------------------------------------

class Movil:
    PW, PH, BORDE = 800, 1360, 20

    def __init__(self):
        self.SW, self.SH = self.PW - 2 * self.BORDE, self.PH - 2 * self.BORDE
        self.marco = Image.new("RGBA", (self.PW, self.PH))
        d = ImageDraw.Draw(self.marco)
        d.rounded_rectangle((0, 0, self.PW - 1, self.PH - 1), 92, fill=(16, 16, 20, 255))
        d.rounded_rectangle((3, 3, self.PW - 4, self.PH - 4), 89, outline=(70, 70, 78, 255), width=3)
        self.mascara = Image.new("L", (self.SW, self.SH))
        ImageDraw.Draw(self.mascara).rounded_rectangle((0, 0, self.SW - 1, self.SH - 1), 74, fill=255)
        s = Image.new("L", (self.PW + 160, self.PH + 160))
        ImageDraw.Draw(s).rounded_rectangle((80, 100, self.PW + 80, self.PH + 80), 92, fill=150)
        self.sombra = s.filter(ImageFilter.GaussianBlur(36))

    def colocar(self, img, pantalla, t, golpe, entrada=1.0):
        movil = self.marco.copy()
        movil.paste(pantalla, (self.BORDE, self.BORDE), self.mascara)
        ang = 2.2 * math.sin(t * 0.55)
        esc = 1 + 0.012 * golpe
        if esc != 1:
            movil = movil.resize((int(self.PW * esc), int(self.PH * esc)), Image.BILINEAR)
        movil = movil.rotate(ang, Image.BICUBIC, expand=True)
        cx = W / 2 - 10
        cy = 930 + 12 * math.sin(t * 0.8) + (1 - suave(entrada)) * 1200
        img = img.convert("RGBA")
        sombra = self.sombra.rotate(ang, Image.BICUBIC, expand=True)
        img.paste((0, 0, 0, 255), (int(cx - sombra.width / 2 + 10), int(cy - sombra.height / 2 + 20)), sombra)
        img.alpha_composite(movil, (int(cx - movil.width / 2), int(cy - movil.height / 2)))
        return img.convert("RGB")


# =========================================================================================
# CHAT
# =========================================================================================

class Chat(Base):
    con_titulo = False
    CABECERA, BARRA = 150, 112

    def __init__(self, lineas, **op):
        super().__init__(lineas, **op)
        self.movil = Movil()
        self.SW, self.SH = self.movil.SW, self.movil.SH
        self.f = fuente("normal", 44)
        self.f_hora = fuente("normal", 20)
        self.f_nombre = fuente("seminegrita", 32)
        self.f_estado = fuente("normal", 22)
        self.max_txt = int(self.SW * 0.66)
        hora, minuto = self.rng.randint(20, 23), self.rng.randint(0, 40)
        self.msgs = []
        prev = -1e9
        for k, l in enumerate(lineas):
            propio = k % 2 == 1
            filas = partir([self.tx(p) for p in l.palabras], self.f, self.max_txt)
            w = int(max(max(ancho_fila(f, self.f) for f in filas) + 56, 190 if propio else 130))
            h = len(filas) * 54 + 74
            aparece = l.inicio - 0.05
            escribe = max(prev + 0.35, aparece - 1.0)
            self.msgs.append({"l": l, "propio": propio, "filas": filas, "w": w, "h": h, "aparece": aparece,
                              "escribe": escribe if aparece - escribe > 0.3 else None,
                              "hora": f"{hora}:{(minuto + k // 3) % 60:02d}"})
            prev = aparece

    def _burbuja(self, m, t, visto):
        img = Image.new("RGBA", (m["w"] + 10, m["h"] + 10))
        d = ImageDraw.Draw(img)
        fondo, tinta = ((*self.acento, 255), (255, 255, 255)) if m["propio"] else ((255, 255, 255, 255), (28, 28, 34))
        d.rounded_rectangle((2, 4, m["w"] + 2, m["h"] + 4), 34, fill=(0, 0, 0, 25))
        d.rounded_rectangle((0, 0, m["w"], m["h"]), 34, fill=fondo)
        y = 26
        for fila in m["filas"]:
            x = 28
            for j, tx, w in fila:
                d.text((x, y), tx, font=self.f, fill=(*tinta, 255 if t >= m["l"].palabras[j].inicio else 95))
                x += w + self.f.getlength(" ")
            y += 54
        gris = (255, 255, 255, 200) if m["propio"] else (140, 140, 150, 255)
        d.text((m["w"] - (78 if m["propio"] else 26), m["h"] - 32), m["hora"], font=self.f_hora, fill=gris, anchor="ra")
        if m["propio"]:
            c = (120, 200, 255, 255) if visto else gris
            for dx in (0, 11):
                x0, y0 = m["w"] - 66 + dx, m["h"] - 18
                d.line((x0, y0, x0 + 6, y0 + 6, x0 + 18, y0 - 8), fill=c, width=3)
        return img

    def _escribiendo(self, t):
        img = Image.new("RGBA", (130, 76))
        d = ImageDraw.Draw(img)
        d.rounded_rectangle((0, 0, 126, 72), 34, fill=(255, 255, 255, 255))
        for j in range(3):
            fase = max(0, math.sin(t * 9 - j * 0.9))
            c = int(110 + 60 * fase)
            d.ellipse((22 + j * 26, 28 - 6 * fase, 38 + j * 26, 44 - 6 * fase), fill=(c, c, c + 10, 255))
        return img

    def _pantalla(self, t):
        scr = Image.new("RGBA", (self.SW, self.SH), (246, 240, 236, 255))
        d = ImageDraw.Draw(scr)
        items, escribiendo_otro, barra = [], False, ""
        for j, m in enumerate(self.msgs):
            if t >= m["aparece"]:
                items.append(("msg", j, suave((t - m["aparece"]) / 0.22)))
            elif m["escribe"] is not None and t >= m["escribe"]:
                if m["propio"]:
                    total = " ".join(tx for f in m["filas"] for _, tx, _ in f)
                    barra = total[:int(len(total) * _lim((t - m["escribe"]) / (m["aparece"] - m["escribe"])))]
                else:
                    escribiendo_otro = True
                    items.append(("esc", j, suave((t - m["escribe"]) / 0.18)))
                break
            else:
                break
        y = self.SH - self.BARRA - 22
        for tipo, j, p in reversed(items):
            if y < -200:
                break
            m = self.msgs[j]
            if tipo == "msg":
                visto = j + 1 < len(self.msgs) and t >= self.msgs[j + 1]["aparece"] - 0.3
                b = self._burbuja(m, t, visto)
            else:
                b = self._escribiendo(t)
            y -= (b.height + 18) * p
            esc = 0.6 + 0.4 * rebote(p)
            if esc < 0.999:
                b = b.resize((max(1, int(b.width * esc)), max(1, int(b.height * esc))), Image.BILINEAR)
            x = self.SW - 26 - b.width if m["propio"] and tipo == "msg" else 26
            scr.alpha_composite(b, (int(x), int(y)))
        d.rectangle((0, 0, self.SW, self.CABECERA), fill=(255, 255, 255, 250))
        d.line((0, self.CABECERA, self.SW, self.CABECERA), fill=(225, 220, 218, 255), width=2)
        d.text((40, 100), "‹", font=fuente("normal", 64), fill=(*self.acento, 255), anchor="mm")
        d.ellipse((76, 66, 144, 134), fill=(*self.acento, 255))
        d.text((110, 100), self.nombre[:1].upper(), font=self.f_nombre, fill=(255, 255, 255), anchor="mm")
        d.text((162, 78), self.nombre[:18], font=self.f_nombre, fill=(25, 25, 30))
        d.text((162, 116), "escribiendo…" if escribiendo_otro else "en línea", font=self.f_estado,
               fill=(*self.acento, 255) if escribiendo_otro else (130, 130, 140))
        yb = self.SH - self.BARRA
        d.rectangle((0, yb, self.SW, self.SH), fill=(255, 255, 255, 250))
        d.rounded_rectangle((26, yb + 22, self.SW - 110, yb + 86), 32, fill=(240, 238, 238, 255))
        if barra:
            f = fuente("normal", 32)
            while f.getlength(barra) > self.SW - 190:
                barra = barra[1:]
            d.text((50, yb + 54), barra + ("|" if int(t * 3) % 2 else ""), font=f, fill=(30, 30, 35), anchor="lm")
        else:
            d.text((50, yb + 54), "Mensaje", font=fuente("normal", 30), fill=(160, 160, 165), anchor="lm")
        d.ellipse((self.SW - 90, yb + 18, self.SW - 22, yb + 86), fill=(*self.acento, 255))
        d.polygon([(self.SW - 70, yb + 36), (self.SW - 36, yb + 52), (self.SW - 70, yb + 68)], fill=(255, 255, 255))
        return scr

    def dibujar(self, img, t, golpe):
        if not self.msgs or t < self.msgs[0]["aparece"] - 2.0:
            return img
        return self.movil.colocar(img, self._pantalla(t), t, golpe, (t - (self.msgs[0]["aparece"] - 2.0)) / 0.6)


# =========================================================================================
# NOTIFICACIONES en la pantalla de bloqueo
# =========================================================================================

class Notificaciones(Base):
    con_titulo = False
    ANCHO = 960

    def __init__(self, lineas, **op):
        super().__init__(lineas, **op)
        self.f = fuente("normal", 40)
        self.f_app = fuente("normal", 26)
        self.f_hora = fuente("fina", 230)
        self.f_fecha = fuente("normal", 40)
        hoy = datetime.now()
        dias = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
        meses = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre",
                 "octubre", "noviembre", "diciembre"]
        self.fecha = f"{dias[hoy.weekday()]}, {hoy.day} de {meses[hoy.month - 1]}"
        self.hora0 = (self.rng.randint(0, 3), self.rng.randint(0, 59))  # de madrugada, claro
        self.tarjetas = []
        for l in lineas:
            filas = partir([self.tx(p) for p in l.palabras], self.f, self.ANCHO - 90)
            self.tarjetas.append({"l": l, "filas": filas, "h": 128 + 52 * len(filas)})

    def _tarjeta(self, img, k, y, t, entrada, nueva):
        c = self.tarjetas[k]
        h = c["h"]
        esc = 0.92 + 0.08 * rebote(entrada)
        w = int(self.ANCHO * esc)
        x = (W - w) / 2
        vidrio(img, (x, y, x + w, y + h * esc), 38, (255, 255, 255, 120 if nueva else 85))
        d = ImageDraw.Draw(img, "RGBA")
        d.rounded_rectangle((x + 30, y + 28, x + 76, y + 74), 12, fill=(*self.acento, 255))
        d.ellipse((x + 42, y + 40, x + 64, y + 62), outline=(255, 255, 255, 255), width=4)
        d.text((x + 92, y + 51), self.nombre.upper()[:20], font=self.f_app, fill=(40, 40, 46, 230), anchor="lm")
        d.text((x + w - 30, y + 51), "ahora" if nueva else f"hace {len(self.tarjetas) - k} min",
               font=self.f_app, fill=(60, 60, 66, 180), anchor="rm")
        yy = y + 100
        for fila in c["filas"]:
            xx = x + 32
            for j, tx, ww in fila:
                p = c["l"].palabras[j]
                d.text((xx, yy), tx, font=self.f, fill=(20, 20, 24, 255 if t >= p.inicio else 90))
                xx += ww + self.f.getlength(" ")
            yy += 52

    def dibujar(self, img, t, golpe):
        if not self.lineas:
            return img
        img = oscurecer(img, 0.78)
        k = ultima_empezada(self.lineas, t, antes=0.15)
        llegada = (t - (self.lineas[k].inicio - 0.15)) if k >= 0 else 9
        temblor = 10 * math.sin(t * 90) * (1 - _lim(llegada / 0.25)) if k >= 0 else 0  # vibra al llegar
        d = ImageDraw.Draw(img, "RGBA")
        hh, mm = self.hora0
        mm += int(t // 20)
        d.text((W / 2 + temblor, 380), f"{hh}:{mm % 60:02d}", font=self.f_hora, fill=(255, 255, 255, 235), anchor="mm")
        d.text((W / 2 + temblor, 220), self.fecha, font=self.f_fecha, fill=(255, 255, 255, 220), anchor="mm")
        y = 590.0
        for n, j in enumerate(range(k, max(-1, k - 5), -1)):
            entrada = _lim((t - (self.lineas[j].inicio - 0.15)) / 0.3)
            h = self.tarjetas[j]["h"]
            if n == 0:
                self._tarjeta(img, j, y - (1 - suave(entrada)) * (h + 30), t, entrada, True)
                y += (h + 22) * suave(entrada)
            else:
                self._tarjeta(img, j, y, t, 1, False)
                y += h + 22
            if y > 1560:
                break
        return img


# =========================================================================================
# NOTAS: se escribe en una nota del móvil
# =========================================================================================

class Notas(Base):
    con_titulo = False

    def __init__(self, lineas, **op):
        super().__init__(lineas, **op)
        self.movil = Movil()
        self.SW, self.SH = self.movil.SW, self.movil.SH
        self.f = fuente("normal", 46)
        self.f_tit = fuente("negra", 60)
        self.alto_linea = 64
        self.bloques = [partir([self.tx(p) for p in l.palabras], self.f, self.SW - 110) for l in lineas]

    def _pantalla(self, t):
        scr = Image.new("RGBA", (self.SW, self.SH), (252, 250, 244, 255))
        d = ImageDraw.Draw(scr)
        filas_txt, cursor = [], None
        for k, l in enumerate(self.lineas):
            if t < l.inicio:
                break
            restante = len(tecleado(l, t, self.min))
            for fila in self.bloques[k]:
                completa = " ".join(tx for _, tx, _ in fila)
                trozo = completa[:max(0, restante)]
                restante -= len(completa) + 1
                if trozo:
                    filas_txt.append(trozo)
            cursor = len(filas_txt) - 1
            filas_txt.append("")
        cuerpo_y = 330
        scroll = max(0, cuerpo_y + len(filas_txt) * self.alto_linea - (self.SH - 260))
        y = cuerpo_y - scroll
        for n, txt in enumerate(filas_txt):
            if -80 < y < self.SH:
                d.text((52, y), txt, font=self.f, fill=(34, 32, 30))
                if n == cursor and int(t * 2.5) % 2 == 0:
                    x = 52 + self.f.getlength(txt) + 4
                    d.line((x, y + 6, x, y + 54), fill=(232, 176, 40), width=4)
            y += self.alto_linea
        d.rectangle((0, 0, self.SW, max(150, cuerpo_y - 20 - scroll)), fill=(252, 250, 244, 255))
        d.text((44, 96), "‹ Notas", font=fuente("normal", 36), fill=(232, 176, 40), anchor="lm")
        d.text((self.SW - 50, 96), "OK", font=fuente("seminegrita", 36), fill=(232, 176, 40), anchor="rm")
        if scroll < 150:
            yt = 190 - scroll
            d.text((52, yt), (self.titulo_txt or "sin título").lower()[:20], font=self.f_tit, fill=(20, 20, 20))
            d.text((52, yt + 84), "hoy, 3:07 a. m.", font=fuente("normal", 28), fill=(150, 146, 140))
        # teclado (la tecla de la última letra escrita se pulsa)
        yk = self.SH - 240
        d.rectangle((0, yk, self.SW, self.SH), fill=(212, 214, 220, 255))
        tecla = filas_txt[cursor][-1:] if cursor is not None and filas_txt[cursor] else ""
        for r, letras in enumerate(["qwertyuiop", "asdfghjklñ", "zxcvbnm"]):
            ancho_t = (self.SW - 40) / 10
            x0 = 20 + (10 - len(letras)) * ancho_t / 2
            for c, letra in enumerate(letras):
                x, yy = x0 + c * ancho_t, yk + 16 + r * 70
                pulsada = letra == tecla and int(t * 10) % 2 == 0
                d.rounded_rectangle((x + 4, yy, x + ancho_t - 4, yy + 58), 10,
                                    fill=(170, 172, 180) if pulsada else (255, 255, 255))
                d.text((x + ancho_t / 2, yy + 29), letra, font=fuente("normal", 30), fill=(20, 20, 20), anchor="mm")
        return scr

    def dibujar(self, img, t, golpe):
        if not self.lineas or t < self.lineas[0].inicio - 2.0:
            return img
        return self.movil.colocar(img, self._pantalla(t), t, golpe, (t - (self.lineas[0].inicio - 2.0)) / 0.6)


# =========================================================================================
# BUSCADOR
# =========================================================================================

class Buscador(Base):
    con_titulo = False
    EXTRAS = ["letra", "significado", "canción", "qué significa", "frases"]

    def __init__(self, lineas, **op):
        super().__init__(lineas, **op)
        self.f = fuente("normal", 46)
        self.f_sug = fuente("normal", 40)
        self.f_sug_b = fuente("seminegrita", 40)
        self.extras = [self.rng.sample(self.EXTRAS, 2) for _ in lineas]

    @staticmethod
    def _lupa(d, x, y, r, c):
        d.ellipse((x - r, y - r, x + r, y + r), outline=c, width=5)
        d.line((x + r * 0.7, y + r * 0.7, x + r * 1.5, y + r * 1.5), fill=c, width=6)

    def dibujar(self, img, t, golpe):
        k = linea_activa(self.lineas, t, antes=0.4, despues=0.9)
        img = oscurecer(img, 0.6)
        if k is None:
            return img
        l = self.lineas[k]
        escrito = tecleado(l, t, self.min)
        enviado = t > l.fin + 0.25
        y0 = 640
        img = img.convert("RGBA")
        sombra = Image.new("RGBA", (W, 240))
        ImageDraw.Draw(sombra).rounded_rectangle((70, 40, W - 70, 160), 60, fill=(0, 0, 0, 90))
        img.alpha_composite(sombra.filter(ImageFilter.GaussianBlur(20)), (0, y0 - 30))
        d = ImageDraw.Draw(img, "RGBA")
        d.text((W / 2, y0 - 150), "buscar", font=fuente("negra", 84), fill=(255, 255, 255, 230), anchor="mm")
        d.rounded_rectangle((70, y0, W - 70, y0 + 120), 60, fill=(255, 255, 255, 255))
        self._lupa(d, 140, y0 + 56, 18, (120, 120, 128))
        texto = escrito
        while self.f.getlength(texto) > W - 330:
            texto = texto[1:]
        d.text((190, y0 + 60), texto, font=self.f, fill=(25, 25, 30), anchor="lm")
        if not enviado and int(t * 2.5) % 2 == 0:
            x = 190 + self.f.getlength(texto) + 4
            d.line((x, y0 + 28, x, y0 + 92), fill=(*self.acento, 255), width=4)
        d.ellipse((W - 150, y0 + 26, W - 82, y0 + 94), fill=(*self.acento, 255))
        d.rounded_rectangle((W - 124, y0 + 40, W - 108, y0 + 68), 8, fill=(255, 255, 255))
        d.arc((W - 132, y0 + 48, W - 100, y0 + 80), 0, 180, fill=(255, 255, 255), width=4)
        if escrito and not enviado:
            sig = self.lineas[k + 1] if k + 1 < len(self.lineas) else None
            sugerencias = [" ".join(self.tx(p) for p in l.palabras)] + [f"{escrito} {e}" for e in self.extras[k]]
            if sig:
                sugerencias.append(" ".join(self.tx(p) for p in sig.palabras))
            yy = y0 + 150
            d.rounded_rectangle((70, yy, W - 70, yy + 96 * len(sugerencias) + 30), 40, fill=(255, 255, 255, 245))
            for n, s in enumerate(sugerencias):
                cy = yy + 62 + n * 96
                self._lupa(d, 132, cy, 14, (150, 150, 158))
                while self.f_sug.getlength(s) > W - 300:
                    s = s[:-2] + "…"
                pre = escrito if s.startswith(escrito) else ""
                d.text((180, cy), pre, font=self.f_sug, fill=(30, 30, 34), anchor="lm")
                d.text((180 + self.f_sug.getlength(pre), cy), s[len(pre):], font=self.f_sug_b, fill=(30, 30, 34),
                       anchor="lm")
        elif enviado:
            prog = _lim((t - (l.fin + 0.25)) / 0.3)
            d.text((W / 2, y0 + 230), "aproximadamente 1 resultado (0,37 segundos)", font=fuente("normal", 30),
                   fill=(255, 255, 255, int(200 * prog)), anchor="mm")
            d.text((W / 2, y0 + 330), "no hay nada que hacer.", font=fuente("cursiva", 64),
                   fill=(255, 255, 255, int(255 * prog)), anchor="mm")
        return img.convert("RGB")


# =========================================================================================
# REPRODUCTOR (vista de letra)
# =========================================================================================

class Reproductor(Base):
    con_titulo = False
    X, ANCHO, Y_ACTUAL = 80, 900, 820

    def __init__(self, lineas, duracion=0, **op):
        super().__init__(lineas, **op)
        self.duracion = duracion or (lineas[-1].fin + 2 if lineas else 1)
        self.f = fuente("negra", 70)
        self.maq = []
        y = 0
        for l in lineas:
            filas = partir([self.tx(p) for p in l.palabras], self.f, self.ANCHO)
            self.maq.append((filas, y))
            y += len(filas) * 84 + 46
        self.tapa = None

    def dibujar(self, img, t, golpe):
        if not self.lineas:
            return img
        peq = img.resize((W // 16, H // 16), Image.BILINEAR).filter(ImageFilter.GaussianBlur(3))
        fondo = Image.blend(peq.resize((W, H), Image.BILINEAR),
                            Image.new("RGB", (W, H), tuple(int(c * 0.35) for c in self.acento)), 0.45)
        if self.tapa is None:
            self.tapa = img.crop((0, (H - W) // 2, W, (H + W) // 2)).resize((150, 150), Image.BILINEAR)
        img = fondo.convert("RGBA")
        d = ImageDraw.Draw(img, "RGBA")
        k = max(0, ultima_empezada(self.lineas, t, antes=0.25))
        y_obj = self.maq[k][1]
        y_ant = self.maq[k - 1][1] if k > 0 else y_obj
        desp = y_ant + (y_obj - y_ant) * suave((t - (self.lineas[k].inicio - 0.25)) / 0.45)
        base = self.Y_ACTUAL - desp
        for j, (filas, yj) in enumerate(self.maq):
            y = base + yj
            if y < 250 or y > 1500:
                continue
            l = self.lineas[j]
            for fila in filas:
                x = self.X
                for i, tx, w in fila:
                    if j == k:
                        a = 255 if t >= l.palabras[i].inicio else 150
                    else:
                        a = 70 if j > k else 95
                    d.text((x, y), tx, font=self.f, fill=(255, 255, 255, a))
                    x += w + self.f.getlength(" ")
                y += 84
        mascara = Image.new("L", (150, 150))
        ImageDraw.Draw(mascara).rounded_rectangle((0, 0, 149, 149), 18, fill=255)
        img.paste(self.tapa, (80, 120), mascara)
        nombre = self.titulo_txt or "sin título"
        d.text((260, 160), nombre.split("—")[-1].strip()[:22], font=fuente("seminegrita", 44), fill=(255, 255, 255))
        d.text((260, 218), (nombre.split("—")[0].strip() if "—" in nombre else "nuevo single")[:30],
               font=fuente("normal", 34), fill=(255, 255, 255, 170))
        yb = 1560
        prog = _lim(t / self.duracion)
        xp = 80 + (W - 160) * prog
        d.rounded_rectangle((80, yb, W - 80, yb + 10), 5, fill=(255, 255, 255, 70))
        d.rounded_rectangle((80, yb, xp, yb + 10), 5, fill=(255, 255, 255, 230))
        d.ellipse((xp - 12, yb - 7, xp + 12, yb + 17), fill=(255, 255, 255))
        f_t = fuente("normal", 28)
        d.text((80, yb + 40), f"{int(t) // 60}:{int(t) % 60:02d}", font=f_t, fill=(255, 255, 255, 170))
        resto = max(0, int(self.duracion - t))
        d.text((W - 80, yb + 40), f"-{resto // 60}:{resto % 60:02d}", font=f_t, fill=(255, 255, 255, 170), anchor="ra")
        cx, cy, s = W / 2, yb + 170, 1 + 0.06 * golpe
        d.rectangle((cx - 24 * s, cy - 34 * s, cx - 8 * s, cy + 34 * s), fill=(255, 255, 255))
        d.rectangle((cx + 8 * s, cy - 34 * s, cx + 24 * s, cy + 34 * s), fill=(255, 255, 255))
        for sx in (-1, 1):
            x0 = cx + sx * 230
            for o in (0, 30):
                d.polygon([(x0 + sx * (o - 15), cy - 26), (x0 + sx * (o + 15), cy), (x0 + sx * (o - 15), cy + 26)],
                          fill=(255, 255, 255, 230))
        return img.convert("RGB")


# =========================================================================================
# PÓSITS
# =========================================================================================

class Postits(Base):
    con_titulo = False
    COLORES = [(255, 236, 130), (255, 182, 200), (170, 225, 255), (190, 240, 170), (255, 205, 150), (220, 200, 255)]
    LADO = 640

    def __init__(self, lineas, **op):
        super().__init__(lineas, **op)
        self.notas = []
        for k, l in enumerate(lineas):
            textos = [self.tx(p) for p in l.palabras]
            tam = 96
            while True:
                f = fuente("mano", tam)
                filas = partir(textos, f, self.LADO - 110)
                if len(filas) * tam * 1.15 < self.LADO - 140 or tam <= 50:
                    break
                tam -= 6
            self.notas.append({"l": l, "f": f, "filas": filas, "color": self.COLORES[(k + self.rng.randint(0, 5)) % 6],
                               "giro": self.rng.uniform(-9, 9), "x": W / 2 + self.rng.uniform(-110, 110),
                               "y": 900 + self.rng.uniform(-150, 150)})
        self._cache = {}

    def _capa(self, k, t):
        n = self.notas[k]
        cantadas = sum(t >= p.inicio for p in n["l"].palabras)
        clave = (k, cantadas)
        if clave not in self._cache:
            L = self.LADO
            img = Image.new("RGBA", (L + 80, L + 100))
            sombra = Image.new("L", img.size)
            ImageDraw.Draw(sombra).polygon([(46, 60), (L + 30, 52), (L + 40, L + 70), (36, L + 62)], fill=120)
            img.paste((0, 0, 0, 255), (0, 0), sombra.filter(ImageFilter.GaussianBlur(18)))
            d = ImageDraw.Draw(img)
            d.rectangle((40, 40, L + 40, L + 40), fill=(*n["color"], 255))
            d.rectangle((40, 40, L + 40, 110), fill=tuple(int(c * 0.93) for c in n["color"]) + (255,))
            f, filas = n["f"], n["filas"]
            y = 40 + (L - len(filas) * f.size * 1.15) / 2 + f.size * 0.6 + 20
            for fila in filas:
                x = 40 + (L - ancho_fila(fila, f)) / 2
                for j, tx, w in fila:
                    d.text((x, y), tx, font=f, fill=(40, 34, 40, 255 if j < cantadas else 60), anchor="lm")
                    x += w + f.getlength(" ")
                y += f.size * 1.15
            if len(self._cache) > 30:
                self._cache.clear()
            self._cache[clave] = img
        return self._cache[clave]

    def dibujar(self, img, t, golpe):
        k = ultima_empezada(self.lineas, t, antes=0.2)
        if k < 0:
            return img
        img = img.convert("RGBA")
        for j in range(max(0, k - 3), k + 1):
            n = self.notas[j]
            capa = self._capa(j, t)
            p = _lim((t - (self.lineas[j].inicio - 0.2)) / 0.28)
            esc = 1 + 0.5 * (1 - suave(p))
            if esc > 1.001:
                capa = capa.resize((int(capa.width * esc), int(capa.height * esc)), Image.BILINEAR)
            capa = alfa(capa.rotate(n["giro"] + (1 - p) * 14, Image.BICUBIC, expand=True), _lim(p * 6))
            img.alpha_composite(capa, (int(n["x"] - capa.width / 2), int(n["y"] - capa.height / 2)))
        return img.convert("RGB")


# =========================================================================================
# POLAROIDS (fotos del propio vídeo)
# =========================================================================================

class Polaroid(Base):
    con_titulo = False
    FOTO = 600

    def __init__(self, lineas, **op):
        super().__init__(lineas, **op)
        self.fotos = {}
        self.giros = [self.rng.uniform(-10, 10) for _ in lineas]
        self.pos = [(W / 2 + self.rng.uniform(-90, 90), 880 + self.rng.uniform(-110, 110)) for _ in lineas]
        self._cache = {}

    def _capa(self, k, t):
        l = self.lineas[k]
        cantadas = sum(t >= p.inicio for p in l.palabras)
        clave = (k, cantadas)
        if clave in self._cache:
            return self._cache[clave]
        F = self.FOTO
        img = Image.new("RGBA", (F + 140, F + 330))
        sombra = Image.new("L", img.size)
        ImageDraw.Draw(sombra).rectangle((40, 50, F + 100, F + 290), fill=130)
        img.paste((0, 0, 0, 255), (0, 0), sombra.filter(ImageFilter.GaussianBlur(20)))
        d = ImageDraw.Draw(img)
        d.rectangle((30, 30, F + 110, F + 280), fill=(250, 248, 242, 255))
        img.paste(self.fotos[k], (70, 70))
        textos = [self.tx(p) for p in l.palabras]
        tam = 64
        while True:
            f = fuente("mano", tam)
            filas = partir(textos, f, F - 20)
            if len(filas) <= 2 or tam <= 34:
                break
            tam -= 4
        y = F + 70 + (210 - len(filas) * tam * 1.1) / 2 + tam * 0.55
        for fila in filas[:3]:
            x = 70 + (F - ancho_fila(fila, f)) / 2
            for j, tx, w in fila:
                d.text((x, y), tx, font=f, fill=(30, 30, 60, 255 if j < cantadas else 0), anchor="lm")
                x += w + f.getlength(" ")
            y += tam * 1.1
        if len(self._cache) > 30:
            self._cache.clear()
        self._cache[clave] = img
        return img

    def dibujar(self, img, t, golpe):
        k = ultima_empezada(self.lineas, t, antes=0.3)
        if k < 0:
            return img
        if k not in self.fotos:  # "hace la foto" de lo que se ve en ese momento
            lado = W - 160
            caja = ((W - lado) // 2, (H - lado) // 2, (W + lado) // 2, (H + lado) // 2)
            self.fotos[k] = img.crop(caja).resize((self.FOTO, self.FOTO), Image.BILINEAR).point(
                lambda v: int(14 + v * 0.92))
        lienzo = oscurecer(img, 0.85).convert("RGBA")
        for j in range(max(0, k - 2), k + 1):
            if j not in self.fotos:
                continue
            p = _lim((t - (self.lineas[j].inicio - 0.3)) / 0.35)
            capa = self._capa(j, t)
            esc = 1 + 0.35 * (1 - suave(p))
            if esc > 1.001:
                capa = capa.resize((int(capa.width * esc), int(capa.height * esc)), Image.BILINEAR)
            capa = alfa(capa.rotate(self.giros[j] * suave(p), Image.BICUBIC, expand=True), _lim(p * 2.5))
            x, y = self.pos[j]
            lienzo.alpha_composite(capa, (int(x - capa.width / 2), int(y - capa.height / 2)))
        flash = _lim(1 - (t - (self.lineas[k].inicio - 0.3)) / 0.18)
        if flash > 0:
            lienzo = Image.blend(lienzo, Image.new("RGBA", (W, H), (255, 255, 255, 255)), 0.7 * flash)
        return lienzo.convert("RGB")


# =========================================================================================
# VENTANAS RETRO (Y2K)
# =========================================================================================

class Ventanas(Base):
    con_titulo = False
    ANCHO = 820

    def __init__(self, lineas, **op):
        super().__init__(lineas, **op)
        self.f = fuente("retro", 44)
        self.f_bar = fuente("retro", 28)
        nombres = ["mensaje.exe", "error.txt", "aviso", "nueva_notificacion", "corazon.exe", "alerta!!"]
        self.vent = []
        for k, l in enumerate(lineas):
            filas = partir([self.tx(p) for p in l.palabras], self.f, self.ANCHO - 230)
            self.vent.append({"l": l, "filas": filas, "h": 260 + len(filas) * 58, "nombre": self.rng.choice(nombres),
                              "x": self.rng.uniform(40, W - self.ANCHO - 40),
                              "y": 520 + (k % 4) * 110 + self.rng.uniform(-60, 60)})

    def _capa(self, k, t, activa):
        v = self.vent[k]
        w, h = self.ANCHO, v["h"]
        img = Image.new("RGBA", (w + 16, h + 16))
        d = ImageDraw.Draw(img)
        d.rectangle((12, 12, w + 12, h + 12), fill=(0, 0, 0, 110))
        d.rectangle((0, 0, w, h), fill=(236, 230, 240, 255), outline=(40, 30, 50, 255), width=3)
        d.line((3, 3, w - 3, 3), fill=(255, 255, 255, 255), width=3)
        a1, a2 = ((255, 120, 190), (140, 110, 255)) if activa else ((160, 150, 170), (190, 180, 200))
        for x in range(4, w - 4, 4):  # barra de título degradada
            c = tuple(int(a1[i] + (a2[i] - a1[i]) * x / w) for i in range(3))
            d.line((x, 6, x, 58), fill=(*c, 255), width=4)
        d.text((22, 32), v["nombre"], font=self.f_bar, fill=(255, 255, 255), anchor="lm")
        for n, s in enumerate(("_", "□", "x")):
            bx = w - 150 + n * 46
            d.rectangle((bx, 14, bx + 38, 50), fill=(236, 230, 240), outline=(40, 30, 50), width=2)
            d.text((bx + 19, 31), s, font=self.f_bar, fill=(30, 20, 40), anchor="mm")
        d.polygon([(70, 110), (120, 196), (20, 196)], fill=(255, 210, 60), outline=(40, 30, 50))
        d.text((70, 168), "!", font=fuente("negra", 56), fill=(40, 30, 50), anchor="mm")
        y = 110
        for fila in v["filas"]:
            x = 170
            for j, tx, ww in fila:
                d.text((x, y), tx, font=self.f, fill=(30, 20, 40, 255 if t >= v["l"].palabras[j].inicio else 70))
                x += ww + self.f.getlength(" ")
            y += 58
        bx, by = w / 2 - 110, h - 100
        d.rectangle((bx, by, bx + 220, by + 66), fill=(236, 230, 240), outline=(40, 30, 50), width=3)
        d.rectangle((bx + 6, by + 6, bx + 214, by + 60), outline=(120, 110, 130), width=1)
        d.text((bx + 110, by + 33), "aceptar", font=self.f_bar, fill=(30, 20, 40), anchor="mm")
        return img

    def dibujar(self, img, t, golpe):
        k = ultima_empezada(self.lineas, t, antes=0.1)
        if k < 0:
            return img
        img = img.convert("RGBA")
        for j in range(max(0, k - 4), k + 1):
            v = self.vent[j]
            p = _lim((t - (self.lineas[j].inicio - 0.1)) / 0.12)
            capa = self._capa(j, t, j == k)
            if p < 1:
                e = 0.4 + 0.6 * p
                capa = capa.resize((max(1, int(capa.width * e)), max(1, int(capa.height * e))), Image.NEAREST)
            img.alpha_composite(capa, (int(v["x"] + (self.ANCHO - capa.width) / 2),
                                       int(v["y"] + (v["h"] - capa.height) / 2)))
        return img.convert("RGB")


# =========================================================================================
# NEÓN
# =========================================================================================

class Neon(Base):
    def __init__(self, lineas, **op):
        super().__init__(lineas, **op)
        self._cache = {}
        self.colores = [self.acento, (80, 220, 255), (255, 90, 200), (255, 200, 80)]

    def _capa(self, k, encendidas, parpadeo):
        clave = (k, encendidas, parpadeo)
        if clave in self._cache:
            return self._cache[clave]
        l = self.lineas[k]
        color = self.colores[k % len(self.colores)]
        tipo = "cursiva" if k % 2 else "negra"
        f = fuente(tipo, 128 if tipo == "cursiva" else 104)
        filas = partir([self.tx(p) if tipo == "cursiva" else p.texto.upper() for p in l.palabras], f, 900)
        nitido = Image.new("RGBA", (W, int(len(filas) * f.size * 1.15 + 300)))
        d = ImageDraw.Draw(nitido)
        y = 150 + f.size * 0.55
        for fila in filas:
            x = (W - ancho_fila(fila, f)) / 2
            for j, tx, w in fila:
                if j < encendidas and not (j == encendidas - 1 and parpadeo):
                    d.text((x, y), tx, font=f, fill=(*color, 255), anchor="lm", stroke_width=5, stroke_fill=(*color, 255))
                    d.text((x, y), tx, font=f, fill=(255, 255, 255, 255), anchor="lm")
                else:  # tubo apagado
                    d.text((x, y), tx, font=f, fill=(0, 0, 0, 0), anchor="lm", stroke_width=3,
                           stroke_fill=(*[int(c * 0.35) for c in color], 160))
                x += w + f.getlength(" ")
            y += f.size * 1.15
        brillo = nitido.resize((W // 4, nitido.height // 4), Image.BILINEAR).filter(ImageFilter.GaussianBlur(9))
        brillo = brillo.resize(nitido.size, Image.BILINEAR)
        capa = Image.new("RGBA", nitido.size)
        capa.alpha_composite(brillo)
        capa.alpha_composite(brillo)
        capa.alpha_composite(nitido)
        if len(self._cache) > 30:
            self._cache.clear()
        self._cache[clave] = capa
        return capa

    def dibujar(self, img, t, golpe):
        k = linea_activa(self.lineas, t, antes=0.2, despues=1.0)
        img = oscurecer(img, 0.55)
        if k is None:
            return img
        l = self.lineas[k]
        encendidas = sum(t >= p.inicio for p in l.palabras)
        ultima = l.palabras[encendidas - 1] if encendidas else None
        parpadeo = bool(ultima and t - ultima.inicio < 0.14 and int(t * 30) % 3 == 0)
        capa = self._capa(k, encendidas, parpadeo)
        img = img.convert("RGBA")
        img.alpha_composite(alfa(capa, 0.85 + 0.15 * golpe), (0, int(880 - capa.height / 2)))
        return img.convert("RGB")


# =========================================================================================
# MÁQUINA DE ESCRIBIR
# =========================================================================================

class Maquina(Base):
    con_titulo = False
    PAPEL_W = 900

    def __init__(self, lineas, **op):
        super().__init__(lineas, **op)
        self.f = fuente("maquina", 56)
        self.alto = 80
        self.filas_de = [partir([self.tx(p) for p in l.palabras], self.f, self.PAPEL_W - 180) for l in lineas]
        self.giro = self.rng.uniform(-3, 3)

    def dibujar(self, img, t, golpe):
        if not self.lineas or t < self.lineas[0].inicio - 1.2:
            return img
        filas_txt, cursor_x = [], 140
        for k, l in enumerate(self.lineas):
            if t < l.inicio:
                break
            restante = len(tecleado(l, t, self.min))
            for fila in self.filas_de[k]:
                completa = " ".join(tx for _, tx, _ in fila)
                trozo = completa[:max(0, restante)]
                restante -= len(completa) + 1
                if trozo:
                    filas_txt.append(trozo)
            filas_txt.append("")
        papel = Image.new("RGBA", (self.PAPEL_W, 1500), (248, 244, 232, 255))
        d = ImageDraw.Draw(papel)
        for yy in range(200, 1500, self.alto):
            d.line((50, yy + 14, self.PAPEL_W - 50, yy + 14), fill=(200, 210, 230, 120), width=2)
        d.line((110, 0, 110, 1500), fill=(240, 160, 170, 160), width=3)
        y = 150
        for n, txt in enumerate(filas_txt):
            d.text((140, y), txt, font=self.f, fill=(34, 30, 40, 235), anchor="ls")
            if txt:
                cursor_x = 140 + self.f.getlength(txt)
            y += self.alto
        papel = papel.rotate(self.giro, Image.BICUBIC, expand=True)
        subir = max(0, len(filas_txt) - 6) * self.alto  # el papel sube como el carro de la máquina
        entrada = suave((t - (self.lineas[0].inicio - 1.2)) / 0.8)
        y_papel = 260 - subir - (1 - entrada) * 1500 + 3 * golpe
        x_papel = (W - papel.width) / 2 + (self.PAPEL_W / 2 - cursor_x) * 0.25
        img = oscurecer(img, 0.75).convert("RGBA")
        pegar_con_sombra(img, papel, x_papel, y_papel, radio=4, blur=26, fuerza=150)
        return img.convert("RGB")


# =========================================================================================
# PANTALLA COMPLETA (tipografía cinética)
# =========================================================================================

class Pantalla(Base):
    ANCHO, CENTRO_Y = 930, 860

    def __init__(self, lineas, **op):
        super().__init__(lineas, **op)
        self.bloques = [self._maquetar(l) for l in lineas]

    def _maquetar(self, linea):
        filas, fila = [], []
        for p in linea.palabras:
            largo = sum(len(x.texto) for x in fila) + len(p.texto)
            if fila and (largo > 8 or len(fila) >= 2 and len(p.texto) > 3):
                filas.append(fila)
                fila = []
            fila.append(p)
        if fila:
            filas.append(fila)
        bloque = []
        for fila in filas:
            cortas = all(len(p.texto) <= 3 for p in fila)
            tipo = "cursiva" if cortas else "negra"
            textos = [(p.texto.lower() if cortas else p.texto.upper()) for p in fila]
            ancho100 = fuente(tipo, 100).getlength(" ".join(textos))
            cabe = 100 * self.ANCHO / max(ancho100, 1)  # tamaño con el que la fila ocupa justo el ancho
            tam = min(_lim(cabe, 80, 250 if not cortas else 180), cabe)
            bloque.append({"tipo": tipo, "tam": tam, "palabras": list(zip(fila, textos))})
        alto = sum(b["tam"] * 1.06 for b in bloque)
        if alto > 1150:
            for b in bloque:
                b["tam"] *= 1150 / alto
        y = self.CENTRO_Y - sum(b["tam"] * 1.06 for b in bloque) / 2
        colocadas = []
        for b in bloque:
            f = fuente(b["tipo"], b["tam"])
            esp = f.getlength(" ")
            total = sum(f.getlength(tx) for _, tx in b["palabras"]) + esp * (len(b["palabras"]) - 1)
            x = (W - total) / 2
            for p, tx in b["palabras"]:
                w = f.getlength(tx)
                colocadas.append({"p": p, "tx": tx, "f": f, "x": x, "y": y + b["tam"] * 0.49, "w": w,
                                  "giro": self.rng.uniform(-14, 14)})
                x += w + esp
            y += b["tam"] * 1.06
        return colocadas

    def dibujar(self, img, t, golpe):
        k = linea_activa(self.lineas, t, antes=0.08, despues=0.7)
        img = oscurecer(img, 0.62 if k is not None else 0.85)
        if k is None:
            return img
        linea = self.lineas[k]
        sig = self.lineas[k + 1].inicio if k + 1 < len(self.lineas) else 1e9
        fin_vis = min(sig - 0.02, linea.fin + 0.7)
        salida = _lim((t - (fin_vis - 0.15)) / 0.15)
        ox, oy = math.sin(t * 53) * golpe * 7, math.cos(t * 41) * golpe * 7
        capa = Image.new("RGBA", (W, H))
        d = ImageDraw.Draw(capa)
        for c in self.bloques[k]:
            p = c["p"]
            if t < p.inicio - 0.04:
                continue
            prog = (t - (p.inicio - 0.04)) / 0.16
            color = (*self.acento, 255) if p.inicio <= t < p.fin + 0.05 else (255, 255, 255, 255)
            x, y = c["x"] + ox, c["y"] + oy - 30 * salida
            if prog < 1:
                esc = 1 + 0.45 * (1 - rebote(prog))
                f = c["f"]
                tmp = Image.new("RGBA", (int(c["w"] + 40), int(f.size * 1.4)))
                ImageDraw.Draw(tmp).text((20, tmp.height / 2), c["tx"], font=f, fill=color, anchor="lm",
                                         stroke_width=3, stroke_fill=(0, 0, 0, 120))
                tmp = tmp.resize((int(tmp.width * esc), int(tmp.height * esc)), Image.BILINEAR)
                tmp = alfa(tmp.rotate(c["giro"] * (1 - prog), Image.BILINEAR, expand=True), _lim(prog * 2.5))
                px = int(min(max(x + c["w"] / 2 - tmp.width / 2, 0), W - tmp.width)) if tmp.width < W else 0
                capa.alpha_composite(tmp, (px, int(y - tmp.height / 2)))
            else:
                d.text((x + 5, y + 7), c["tx"], font=c["f"], fill=(0, 0, 0, 110), anchor="lm")
                d.text((x, y), c["tx"], font=c["f"], fill=color, anchor="lm", stroke_width=3, stroke_fill=(0, 0, 0, 120))
        img = img.convert("RGBA")
        img.alpha_composite(alfa(capa, 1 - salida))
        return img.convert("RGB")


# =========================================================================================
# CÁMARA QUE VIAJA ENTRE FRASES
# =========================================================================================

class Camara(Base):
    CENTRO = (W / 2, 900)

    def __init__(self, lineas, **op):
        super().__init__(lineas, **op)
        self.puntos = []
        x = y = 0.0
        for k in range(len(lineas)):
            if k:
                x += self.rng.choice((-1, 1)) * self.rng.uniform(380, 620)
                y += self.rng.uniform(520, 760)
            self.puntos.append((x, y, self.rng.uniform(-11, 11), self.rng.uniform(0.9, 1.15),
                                "cursiva" if k % 2 else "negra"))
        self._cache = {}

    def _capa(self, k, t):
        l = self.lineas[k]
        cantadas = sum(t >= p.inicio for p in l.palabras)
        activa = next((j for j, p in enumerate(l.palabras) if p.inicio <= t < p.fin + 0.05), -1)
        clave = (k, cantadas, activa)
        if clave in self._cache:
            return self._cache[clave]
        tipo = self.puntos[k][4]
        f = fuente(tipo, 104 if tipo == "negra" else 118)
        filas = partir([p.texto.upper() if tipo == "negra" else self.tx(p) for p in l.palabras], f, 860)
        alto_f = f.size * 1.12
        img = Image.new("RGBA", (int(max(ancho_fila(fl, f) for fl in filas) + 80), int(alto_f * len(filas) + 60)))
        d = ImageDraw.Draw(img)
        y = 30 + alto_f / 2
        for fila in filas:
            x = (img.width - ancho_fila(fila, f)) / 2
            for j, tx, w in fila:
                p = l.palabras[j]
                c = (*self.acento, 255) if j == activa else ((255, 255, 255, 255) if t >= p.inicio else (255, 255, 255, 80))
                d.text((x + 4, y + 6), tx, font=f, fill=(0, 0, 0, 90 if t >= p.inicio else 30), anchor="lm")
                d.text((x, y), tx, font=f, fill=c, anchor="lm", stroke_width=2, stroke_fill=(0, 0, 0, c[3] // 3))
                x += w + f.getlength(" ")
            y += alto_f
        if len(self._cache) > 40:
            self._cache.clear()
        self._cache[clave] = img
        return img

    def camara(self, t):
        L = self.lineas
        if not L:
            return 0, 0, 0, 1
        k = 0
        while k + 1 < len(L) and t >= L[k + 1].inicio - 0.05:
            k += 1
        x, y, giro, esc, _ = self.puntos[k]
        if k + 1 < len(L):
            fin = L[k + 1].inicio - 0.05
            ini = max(L[k].fin, fin - 0.75)
            if fin - ini < 0.35:
                ini = fin - 0.35
            s = suave((t - ini) / (fin - ini))
            x2, y2, g2, e2, _ = self.puntos[k + 1]
            x, y, giro, esc = x + (x2 - x) * s, y + (y2 - y) * s, giro + (g2 - giro) * s, esc + (e2 - esc) * s
            esc *= 1 - 0.18 * math.sin(math.pi * s)
        if t < L[0].inicio:
            y -= (1 - suave((t - (L[0].inicio - 1.2)) / 1.2)) * 500
        return x + 18 * math.sin(t * 0.7), y + 14 * math.cos(t * 0.5), giro * 0.75, esc

    def fondo(self, t, t_escena):
        x, y, _, esc = self.camara(t)
        x0, y0, _, _ = self.camara(t_escena)
        return (x - x0) * 0.12, (y - y0) * 0.12, esc

    def dibujar(self, img, t, golpe):
        if not self.lineas:
            return img
        cx, cy, giro_cam, esc_cam = self.camara(t)
        zoom = esc_cam * (1 + 0.035 * golpe)
        rad = math.radians(giro_cam)
        img = oscurecer(img, 0.8).convert("RGBA")
        k_act = linea_activa(self.lineas, t, antes=0.6, despues=99)
        for k, (px, py, giro, esc, _) in enumerate(self.puntos):
            if (k_act is not None and not (k_act - 2 <= k <= k_act + 1)) or t < self.lineas[k].inicio - 1.5:
                continue
            dx, dy = (px - cx) * zoom, (py - cy) * zoom
            sx = self.CENTRO[0] + dx * math.cos(rad) + dy * math.sin(rad)
            sy = self.CENTRO[1] - dx * math.sin(rad) + dy * math.cos(rad)
            if not (-700 < sx < W + 700 and -700 < sy < H + 700):
                continue
            capa = self._capa(k, t)
            e = zoom * esc
            capa = capa.resize((max(1, int(capa.width * e)), max(1, int(capa.height * e))), Image.BILINEAR)
            capa = capa.rotate(giro - giro_cam, Image.BICUBIC, expand=True)
            if k_act is not None and k < k_act:
                capa = alfa(capa, 0.35)
            img.alpha_composite(capa, (int(sx - capa.width / 2), int(sy - capa.height / 2)))
        return img.convert("RGB")


# =========================================================================================
# MEZCLA: cambia de modo cada 2-3 frases
# =========================================================================================

class Letras3D(Base):
    """Cada palabra es un bloque 3D con volumen (cara + fondo extruido) que entra girando en perspectiva
    y deslizándose desde un lado; la frase sale volando hacia arriba. Color = tono inverso al fondo."""
    con_titulo = False
    PROF = 16  # grosor de la extrusión en píxeles

    def __init__(self, lineas, **op):
        super().__init__(lineas, **op)
        self.f = fuente("negra", 118)
        self._mascaras = {}
        self._filas = {}

    def _mascara(self, texto):
        """(cara, volumen) en escala de grises; el volumen es la cara desplazada en diagonal."""
        if texto not in self._mascaras:
            import numpy as np
            f = self.f
            x0, y0, x1, y1 = f.getbbox(texto)
            pad = self.PROF + 8
            m = Image.new("L", (int(x1 - x0) + 2 * pad, int(y1 - y0) + 2 * pad))
            ImageDraw.Draw(m).text((pad - x0, pad - y0), texto, font=f, fill=255)
            cara = np.asarray(m, np.float32) / 255
            vol = np.zeros_like(cara)
            for k in range(1, self.PROF + 1):
                dx, dy = int(k * 0.45), k
                vol[dy:, dx:] = np.maximum(vol[dy:, dx:], cara[:cara.shape[0] - dy, :cara.shape[1] - dx])
            grad = np.linspace(1.18, 0.82, cara.shape[0], dtype=np.float32)[:, None]
            self._mascaras[texto] = (cara, vol, grad, pad)
        return self._mascaras[texto]

    def _capa(self, texto, color):
        import numpy as np
        cara, vol, grad, pad = self._mascara(texto)
        c = np.array(color, np.float32)
        frente = np.clip(c[None, None, :] * grad[..., None], 0, 255)
        lado = c * 0.38
        a = np.maximum(cara, vol)
        rgb = frente * cara[..., None] + lado[None, None, :] * (vol * (1 - cara))[..., None]
        rgb = rgb / np.maximum(a, 1e-3)[..., None]
        out = np.dstack([rgb, a[..., None] * 255]).astype(np.uint8)
        return out, pad

    def _disposicion(self, k):
        if k not in self._filas:
            l = self.lineas[k]
            textos = [self.tx(p) for p in l.palabras]
            filas = partir(textos, self.f, 860)
            alto = self.f.size * 1.18
            y = 900 - (len(filas) - 1) * alto / 2
            pos = {}
            for fila in filas:
                x = (W - ancho_fila(fila, self.f)) / 2
                for j, tx, w in fila:
                    pos[j] = (x + w / 2, y)
                    x += w + self.f.size * 0.42
                y += alto
            self._filas[k] = pos
        return self._filas[k]

    def _pegar(self, img, capa, pad, cx, cy, rx, ry, rz, esc, alfa_k):
        import numpy as np
        import cv2
        from tresde import rotacion
        h, w = capa.shape[:2]
        esq = np.array([[-w / 2, -h / 2, 0], [w / 2, -h / 2, 0], [w / 2, h / 2, 0], [-w / 2, h / 2, 0]], np.float32) * esc
        r = esq @ rotacion(rx, ry, rz).T
        focal = 1500.0
        z = focal + r[:, 2]
        if z.min() < 200:
            return
        dst = np.stack([cx + focal * r[:, 0] / z, cy + focal * r[:, 1] / z], 1).astype(np.float32)
        bx0, by0 = int(max(0, dst[:, 0].min())), int(max(0, dst[:, 1].min()))
        bx1, by1 = int(min(W, dst[:, 0].max() + 1)), int(min(H, dst[:, 1].max() + 1))
        if bx1 - bx0 < 2 or by1 - by0 < 2:
            return
        src = np.array([[0, 0], [w, 0], [w, h], [0, h]], np.float32)
        M = cv2.getPerspectiveTransform(src, dst - np.array([bx0, by0], np.float32))
        trozo = cv2.warpPerspective(capa, M, (bx1 - bx0, by1 - by0), flags=cv2.INTER_LINEAR)
        if alfa_k < 0.999:
            trozo[..., 3] = (trozo[..., 3] * alfa_k).astype(np.uint8)
        img.alpha_composite(Image.fromarray(trozo, "RGBA"), (bx0, by0))

    def dibujar(self, img, t, golpe):
        k = linea_activa(self.lineas, t, antes=0.45, despues=0.9)
        if k is None:
            return img
        l = self.lineas[k]
        sig = self.lineas[k + 1].inicio if k + 1 < len(self.lineas) else 1e9
        fin = min(sig - 0.09, l.fin + 0.9)
        salida = suave((t - (fin - 0.35)) / 0.35)  # 0 → 1 al irse
        pos = self._disposicion(k)
        color = tuple(min(255, int(c * 0.82 + 255 * 0.18)) for c in self.acento)
        lado0 = 1 if k % 2 else -1
        img = img.convert("RGBA")
        # sombra suave bajo la frase
        for j, p in enumerate(l.palabras):
            entra = (t - (p.inicio - 0.32)) / 0.42
            if entra <= 0:
                continue
            e = rebote(entra)
            lado = lado0 if j % 2 == 0 else -lado0
            cx, cy = pos[j]
            cx += lado * 520 * (1 - e)
            ry = lado * 1.25 * (1 - e)
            rx = -0.5 * (1 - _lim(entra))
            cantando = p.inicio <= t < p.fin + 0.05
            esc = 1 + (0.05 + 0.05 * golpe if cantando else 0)
            cy -= 14 if cantando else 0
            # salida: suben girando hacia atrás con un pequeño desfase por palabra
            s = _lim(salida * 1.4 - j * 0.05)
            cy -= 700 * s * s
            rx += 1.1 * s
            ry += 0.15 * math.sin(t * 1.3 + j) * (1 - s)
            capa, pad = self._capa(self.tx(p), color)
            self._pegar(img, capa, pad, cx + self.PROF * 0.2, cy + self.PROF * 0.5, rx, ry, 0.04 * lado * (1 - e),
                        esc, _lim(entra * 3) * (1 - s))
        return img.convert("RGB")


class Pro(Base):
    """Subtítulos de editor profesional: limpios, palabra a palabra al ritmo de la voz.
    Cada palabra entra con un leve fundido hacia arriba; la que suena va en color (tono inverso al vídeo)."""
    con_titulo = False
    Y = 1150          # tercio inferior (por encima de los botones de TikTok)
    MAXW = 860

    def __init__(self, lineas, **op):
        super().__init__(lineas, **op)
        self._cache = {}
        if op.get("letra_y"):  # algunos escenarios (juegos) quieren la letra más arriba o más abajo
            self.Y = op["letra_y"]

    def _disposicion(self, k):
        if k not in self._cache:
            l = self.lineas[k]
            textos = [self.tx(p) for p in l.palabras]
            for tam in (96, 84, 74, 64):
                f = fuente("negra", tam)
                filas = partir(textos, f, self.MAXW)
                if len(filas) <= 2:
                    break
            alto = f.size * 1.16
            y = self.Y - (len(filas) - 1) * alto / 2
            pos = {}
            for fila in filas:
                x = (W - ancho_fila(fila, f)) / 2
                for j, tx, w in fila:
                    pos[j] = (x, y, tx)
                    x += w + f.size * 0.3
                y += alto
            self._cache[k] = (f, pos)
            if len(self._cache) > 6:
                self._cache.pop(next(iter(self._cache)))
        return self._cache[k]

    def _sombra(self, k, n):
        """Sombra suave bajo las n primeras palabras de la frase k (se guarda: cambia pocas veces)."""
        clave = ("s", k, n)
        if clave not in self._cache:
            f, pos = self._disposicion(k)
            m = Image.new("L", (W // 4, H // 8))
            d = ImageDraw.Draw(m)
            fp = fuente("negra", f.size / 4)
            for j in range(n):
                x, y, tx = pos[j]
                d.text((x / 4, (y - H / 4) / 4 + 2), tx, font=fp, anchor="lm", fill=190, stroke_width=2, stroke_fill=190)
            self._cache[clave] = m.filter(ImageFilter.GaussianBlur(4)).resize((W, H // 2), Image.BILINEAR)
        return self._cache[clave]

    def dibujar(self, img, t, golpe):
        k = linea_activa(self.lineas, t, antes=0.15, despues=0.6)
        if k is None:
            return img
        l = self.lineas[k]
        sig = self.lineas[k + 1].inicio if k + 1 < len(self.lineas) else 1e9
        fin = min(sig - 0.06, l.fin + 0.6)
        sale = _lim((fin - t) / 0.18)
        f, pos = self._disposicion(k)
        visibles = [j for j, p in enumerate(l.palabras) if t >= p.inicio - 0.08]
        if not visibles:
            return img
        sombra = self._sombra(k, len(visibles))
        img.paste((0, 0, 0), (0, int(H / 4)), sombra if sale >= 0.999 else sombra.point(lambda v: int(v * sale)))
        d = ImageDraw.Draw(img, "RGBA")
        acento = tuple(min(255, int(c * 0.75 + 255 * 0.25)) for c in self.acento)
        for j in visibles:
            p = l.palabras[j]
            x, y, tx = pos[j]
            e = suave((t - (p.inicio - 0.08)) / 0.16)
            a = int(255 * e * sale)
            cantando = p.inicio - 0.02 <= t < p.fin + 0.04
            color = (*acento, a) if cantando else (255, 255, 255, a)
            d.text((x, y + 14 * (1 - e) - (3 * golpe if cantando else 0)), tx, font=f, anchor="lm", fill=color,
                   stroke_width=2, stroke_fill=(0, 0, 0, int(a * 0.35)))
        return img


def pegar_3d(img, capa, cx, cy, rx, ry, rz=0.0, esc=1.0, alfa_k=1.0, focal=1500.0):
    """Pega una capa RGBA (numpy) girada en 3D con perspectiva, centrada en (cx, cy), sobre img (PIL RGBA)."""
    import numpy as np
    import cv2
    from tresde import rotacion
    h, w = capa.shape[:2]
    esq = np.array([[-w / 2, -h / 2, 0], [w / 2, -h / 2, 0], [w / 2, h / 2, 0], [-w / 2, h / 2, 0]], np.float32) * esc
    r = esq @ rotacion(rx, ry, rz).T
    z = focal + r[:, 2]
    if z.min() < 200 or alfa_k <= 0.01:
        return
    dst = np.stack([cx + focal * r[:, 0] / z, cy + focal * r[:, 1] / z], 1).astype(np.float32)
    bx0, by0 = int(max(0, dst[:, 0].min())), int(max(0, dst[:, 1].min()))
    bx1, by1 = int(min(W, dst[:, 0].max() + 1)), int(min(H, dst[:, 1].max() + 1))
    if bx1 - bx0 < 2 or by1 - by0 < 2:
        return
    src = np.array([[0, 0], [w, 0], [w, h], [0, h]], np.float32)
    M = cv2.getPerspectiveTransform(src, dst - np.array([bx0, by0], np.float32))
    trozo = cv2.warpPerspective(capa, M, (bx1 - bx0, by1 - by0), flags=cv2.INTER_LINEAR)
    if alfa_k < 0.999:
        trozo[..., 3] = (trozo[..., 3] * alfa_k).astype(np.uint8)
    img.alpha_composite(Image.fromarray(trozo, "RGBA"), (bx0, by0))


class App(Base):
    """Estilo «app de música» en 3D: reproductor con tu portada, tarjeta «Lyrics» con una palabra gigante cada vez,
    texto condensado palabra a palabra (la última en cursiva de color), burbujas de chat y la portada girando.
    Cada frase cambia de escena; las tarjetas están inclinadas en perspectiva y entran con un pequeño rebote."""
    con_titulo = False
    ROSA, MORADO = (255, 92, 170), (186, 84, 230)
    ESCENAS = ["tarjeta", "golpe", "chat", "vinilo", "grande", "pila", "notificacion", "tarjeta", "portada", "golpe"]

    def __init__(self, lineas, portada=None, artista="", **op):
        super().__init__(lineas, **op)
        tit = (self.titulo_txt or "").split("—")
        self.cancion = (tit[-1].strip() or "Mi canción")[:28]
        self.artista = (artista or (tit[0].strip() if len(tit) > 1 else ""))[:30]
        self.portada = self._portada(portada)
        r = random.Random(self.semilla)
        orden = self.ESCENAS[:]
        k0 = r.randrange(len(orden))
        self.plan = [orden[(k0 + k) % len(orden)] for k in range(len(lineas))]
        self._cache = {}

    # --- piezas ---------------------------------------------------------------------------

    def _portada(self, ruta):
        try:
            if ruta:
                from PIL import ImageOps
                return ImageOps.fit(Image.open(ruta).convert("RGB"), (600, 600))
        except OSError:
            pass
        img = Image.new("RGB", (600, 600))  # portada inventada: degradado con la inicial
        d = ImageDraw.Draw(img)
        for y in range(600):
            k = y / 600
            d.line((0, y, 600, y), fill=(int(40 + 180 * k), int(20 + 40 * k), int(90 + 100 * (1 - k))))
        d.text((300, 300), self.cancion[:1].upper(), font=fuente("negra", 340), anchor="mm", fill=(255, 255, 255))
        return img

    def _sombra(self, w, h, radio, pad, blur=26, fuerza=150):
        m = Image.new("L", (w + 2 * pad, h + 2 * pad))
        ImageDraw.Draw(m).rounded_rectangle((pad, pad + 18, pad + w, pad + h + 18), radio, fill=fuerza)
        return m.filter(ImageFilter.GaussianBlur(blur))

    def _np(self, capa):
        import numpy as np
        return np.asarray(capa).copy()

    def _tarjeta_letra(self, palabra):
        """Tarjeta morada brillante con «Lyrics» arriba y la palabra gigante."""
        clave = ("t", palabra)
        if clave not in self._cache:
            w, h, pad, radio = 900, 420, 60, 70
            capa = Image.new("RGBA", (w + 2 * pad, h + 2 * pad))
            capa.paste((0, 0, 0, 255), (0, 0), self._sombra(w, h, radio, pad))
            caja = Image.new("RGBA", (w, h))
            d = ImageDraw.Draw(caja, "RGBA")
            for y in range(h):  # degradado morado → rosa
                k = y / h
                c = tuple(int(a * (1 - k) + b * k) for a, b in zip((214, 120, 255), (170, 60, 210)))
                if y < 70:  # brillo de arriba
                    c = tuple(int(v + (255 - v) * 0.14) for v in c)
                d.line((0, y, w, y), fill=(*c, 255))
            d.text((50, 46), "Lyrics", font=fuente("seminegrita", 34), anchor="lm", fill=(255, 255, 255, 220))
            for k in range(2):
                d.ellipse((w - 130 + k * 60, 26, w - 86 + k * 60, 70), fill=(232, 170, 255, 255))
            f = fuente("negra", 200)
            while f.getlength(palabra) > w - 100 and f.size > 70:
                f = fuente("negra", f.size - 10)
            d.text((60, h * 0.62), palabra, font=f, anchor="lm", fill=(255, 255, 255, 255))
            m = Image.new("L", (w, h))
            ImageDraw.Draw(m).rounded_rectangle((0, 0, w - 1, h - 1), radio, fill=255)
            capa.paste(caja, (pad, pad), m)
            self._cache[clave] = self._np(capa)
        return self._cache[clave]

    def _reproductor(self, prog, grande=False):
        """Tarjeta de reproductor (vidrio oscuro): portada, título, artista, barra y botones."""
        clave = ("r", grande, round(prog, 2))
        if clave not in self._cache:
            w, h, pad, radio = (820, 560, 60, 64) if grande else (620, 600, 60, 60)
            capa = Image.new("RGBA", (w + 2 * pad, h + 2 * pad))
            capa.paste((0, 0, 0, 255), (0, 0), self._sombra(w, h, radio, pad, fuerza=170))
            caja = Image.new("RGBA", (w, h), (34, 32, 40, 242))
            d = ImageDraw.Draw(caja, "RGBA")
            d.rectangle((0, 0, w, 6), fill=(62, 60, 70, 242))
            cs = 230 if not grande else 200
            caja.paste(self.portada.resize((cs, cs)), (48, 48))
            cx = w - 100  # icono redondo de «sonando en…» (genérico)
            d.ellipse((cx - 44, 64, cx + 44, 152), fill=(64, 62, 72, 255))
            d.arc((cx - 22, 86, cx + 22, 130), 200, 340, fill=(255, 255, 255, 230), width=5)
            d.polygon([(cx - 12, 124), (cx + 12, 124), (cx, 108)], fill=(255, 255, 255, 230))
            y = 48 + cs + 34
            d.text((48, y), self.cancion, font=fuente("negra", 54), anchor="la", fill=(255, 255, 255, 255))
            if self.artista:
                d.text((48, y + 66), self.artista, font=fuente("normal", 40), anchor="la", fill=(200, 200, 210, 255))
            yb = h - 120
            d.rounded_rectangle((48, yb - 40, w - 48, yb - 32), 4, fill=(80, 78, 88, 255))
            d.rounded_rectangle((48, yb - 40, 48 + (w - 96) * prog, yb - 32), 4, fill=(255, 255, 255, 230))
            mx = w / 2
            for dx, sentido in ((-170, -1), (170, 1)):  # ⏮ (apunta a la izquierda) y ⏭ (a la derecha)
                for k in range(2):
                    base = mx + dx + sentido * (k * 30 - 30)
                    d.polygon([(base, yb + 2), (base, yb + 38), (base + sentido * 30, yb + 20)], fill=(255, 255, 255, 240))
            d.ellipse((mx - 48, yb - 28, mx + 48, yb + 68), fill=(255, 255, 255, 250))  # ⏸
            d.rectangle((mx - 16, yb + 2, mx - 6, yb + 38), fill=(30, 30, 36, 255))
            d.rectangle((mx + 6, yb + 2, mx + 16, yb + 38), fill=(30, 30, 36, 255))
            m = Image.new("L", (w, h))
            ImageDraw.Draw(m).rounded_rectangle((0, 0, w - 1, h - 1), radio, fill=255)
            capa.paste(caja, (pad, pad), m)
            self._cache[clave] = self._np(capa)
            if len(self._cache) > 80:
                for k in [k for k in self._cache if k[0] == "r"][:40]:
                    self._cache.pop(k)
        return self._cache[clave]

    def _burbuja(self, texto, puntos=False):
        clave = ("b", texto, puntos)
        if clave not in self._cache:
            f = fuente("negra", 76)
            if puntos:
                w, h = 230, 130
            else:
                filas = partir(texto.split(), f, 820)
                w = int(max(ancho_fila(fi, f) for fi in filas) + 110)
                h = int(len(filas) * 92 + 70)
            pad, radio = 50, min(h // 2, 70)
            capa = Image.new("RGBA", (w + 2 * pad, h + 2 * pad))
            capa.paste((0, 0, 0, 255), (0, 0), self._sombra(w, h, radio, pad, blur=22, fuerza=120))
            caja = Image.new("RGBA", (w, h))
            d = ImageDraw.Draw(caja, "RGBA")
            for y in range(h):
                k = y / h
                c = tuple(int(a * (1 - k) + b * k) for a, b in zip((255, 120, 190), (240, 70, 150)))
                if y < h * 0.3:
                    c = tuple(int(v + (255 - v) * 0.12) for v in c)
                d.line((0, y, w, y), fill=(*c, 255))
            if puntos:
                for k in range(3):
                    d.ellipse((w / 2 - 66 + k * 48, h / 2 - 15, w / 2 - 36 + k * 48, h / 2 + 15), fill=(255, 255, 255, 230))
            else:
                y = 35 + 46
                for fi in filas:
                    d.text((55, y), " ".join(tx for _, tx, _ in fi), font=f, anchor="lm", fill=(255, 255, 255, 255))
                    y += 92
            m = Image.new("L", (w, h))
            ImageDraw.Draw(m).rounded_rectangle((0, 0, w - 1, h - 1), radio, fill=255)
            capa.paste(caja, (pad, pad), m)
            self._cache[clave] = self._np(capa)
        return self._cache[clave]

    def _portada_capa(self):
        if "p" not in self._cache:
            pad = 60
            capa = Image.new("RGBA", (600 + 2 * pad, 600 + 2 * pad))
            capa.paste((0, 0, 0, 255), (0, 0), self._sombra(600, 600, 24, pad, fuerza=190))
            m = Image.new("L", (600, 600))
            ImageDraw.Draw(m).rounded_rectangle((0, 0, 599, 599), 24, fill=255)
            capa.paste(self.portada, (pad, pad), m)
            self._cache["p"] = self._np(capa)
        return self._cache["p"]

    # --- escenas ---------------------------------------------------------------------------

    def _entrada(self, local, dur=0.42):
        return rebote(local / dur), _lim(local / 0.18)

    def _esc_tarjeta(self, img, l, t, golpe, local, salida):
        actual = l.palabras[0]
        for p in l.palabras:
            if t >= p.inicio - 0.05:
                actual = p
        e, a = self._entrada(local)
        capa = self._tarjeta_letra(self.tx(actual))
        pop = 1 + 0.06 * (1 - _lim((t - actual.inicio) / 0.15))  # cada palabra nueva da un saltito
        pegar_3d(img, capa, W / 2 + 40, H * 0.46, 0.18 + 0.05 * math.sin(t), -0.42 + 0.5 * (1 - e) + 0.04 * math.sin(t * 0.7),
                 0.06, (0.9 + 0.1 * e) * pop * (1 + 0.02 * golpe), a * (1 - salida))

    def _esc_grande(self, img, l, t, golpe, local, salida):
        """Texto blanco condensado palabra a palabra; la última palabra en cursiva rosa."""
        d = ImageDraw.Draw(img)
        f = fuente("negra", 190)
        x0, y, alto, maxw = 70, H * 0.4, 185, W - 140
        x = x0
        n = len(l.palabras)
        for j, p in enumerate(l.palabras):
            if t < p.inicio - 0.06:
                break
            e = _lim((t - (p.inicio - 0.06)) / 0.14)
            ultima = j == n - 1
            if ultima:
                fu = fuente("cursiva", 230)
                ancho = fu.getlength(self.tx(p))
            else:
                tx = self.tx(p).upper()
                ancho = f.getlength(tx) * 0.78
            if x > x0 and x + ancho > x0 + maxw:
                x, y = x0, y + alto
            a = int(255 * e * (1 - salida))
            if ultima:
                d.text((x, y + 8), self.tx(p), font=fu, anchor="ls", fill=(*self.ROSA, a))
            else:
                capa = Image.new("RGBA", (int(f.getlength(tx)) + 10, 230))
                ImageDraw.Draw(capa).text((0, 190), tx, font=f, anchor="ls", fill=(255, 255, 255, 255))
                capa = capa.resize((max(1, int(capa.width * 0.78)), capa.height), Image.BICUBIC)
                if e < 1:
                    capa = capa.filter(ImageFilter.GaussianBlur(10 * (1 - e)))
                if a < 255:
                    capa.putalpha(capa.getchannel("A").point(lambda v, a=a: v * a // 255))
                img.alpha_composite(capa, (int(x), int(y - 190 + 30 * (1 - e))))
            x += ancho + 34

    def _esc_chat(self, img, l, t, golpe, local, salida):
        escribiendo = t < l.inicio + 0.05
        capa = self._burbuja("", True) if escribiendo else self._burbuja(self.tx(l))
        e, a = self._entrada(local if escribiendo else t - l.inicio, 0.35)
        pegar_3d(img, capa, W / 2, H * 0.48, 0.12 + 0.04 * math.sin(t * 0.8), 0.28 * (1 - e) - 0.12 + 0.03 * math.sin(t),
                 -0.05, 0.85 + 0.3 * e, a * (1 - salida))

    def _esc_portada(self, img, l, t, golpe, local, salida):
        e, a = self._entrada(local, 0.5)
        pegar_3d(img, self._portada_capa(), W / 2, H * 0.34, 0.2 * math.sin(t * 0.9), 0.55 * math.sin(t * 1.1) - 0.3 * (1 - e),
                 0.05 * math.sin(t * 0.5), (0.8 + 0.2 * e) * (1 + 0.03 * golpe), a * (1 - salida))
        f = fuente("negra", 84)
        d = ImageDraw.Draw(img)
        texto = tecleado(l, t, self.min)
        if texto:
            filas = partir(texto.split(), f, 900)
            y = H * 0.62
            for fi in filas[-2:]:
                d.text((W / 2, y), " ".join(tx for _, tx, _ in fi), font=f, anchor="mm",
                       fill=(255, 255, 255, int(255 * (1 - salida))))
                y += 100

    def _intro(self, img, t, golpe, hasta):
        """Paneles rosas que se deslizan → círculo que aparece → reproductor."""
        if t < 1.3:
            for k in range(3):
                e = suave((t - k * 0.12) / 0.6)
                capa = self._cache.get(("panel",))
                if capa is None:
                    pnl = Image.new("RGBA", (520, 300))
                    dd = ImageDraw.Draw(pnl)
                    for y in range(300):
                        c = tuple(int(a * (1 - y / 300) + b * y / 300) for a, b in zip((255, 190, 240), (230, 90, 200)))
                        dd.line((0, y, 520, y), fill=(*c, 255))
                    capa = self._np(pnl.filter(ImageFilter.GaussianBlur(2)))
                    self._cache[("panel",)] = capa
                pegar_3d(img, capa, W * (0.15 + 0.35 * k) + 500 * (1 - e), H * (0.38 + 0.12 * k), 0.9, -0.5, 0.25,
                         0.9, e * _lim((1.3 - t) / 0.3))
        elif t < 2.0:
            e = rebote((t - 1.3) / 0.35)
            d = ImageDraw.Draw(img)
            r = 120 * e
            d.ellipse((W / 2 - r, H * 0.42 - r, W / 2 + r, H * 0.42 + r), fill=(40, 210, 110, 255))
            d.polygon([(W / 2 - 30 * e, H * 0.42 - 44 * e), (W / 2 - 30 * e, H * 0.42 + 44 * e), (W / 2 + 46 * e, H * 0.42)],
                      fill=(255, 255, 255, 255))
        else:
            e, a = self._entrada(t - 2.0, 0.45)
            pegar_3d(img, self._reproductor(min(1.0, t / max(1.0, self._dur))), W / 2, H * 0.44,
                     0.16 + 0.04 * math.sin(t), -0.35 + 0.6 * (1 - e), 0.04, 1.05 + 0.25 * e, a * _lim((hasta - t) / 0.25))

    # --- todo junto -------------------------------------------------------------------------

    def _dibujar_base(self, img, t, golpe):
        img = img.convert("RGBA")
        self._dur = getattr(self, "_dur", None) or (self.lineas[-1].fin + 2 if self.lineas else 10)
        primero = self.lineas[0].inicio if self.lineas else 1e9
        if t < primero - 0.4:
            self._intro(img, t, golpe, primero - 0.4)
            return img
        k = linea_activa(self.lineas, t, antes=0.4, despues=0.5)
        if k is None:  # entre frases o al final: el reproductor
            ult = self.lineas[-1].fin if self.lineas else 0
            grande = t > ult
            desde = ult + 0.5 if grande else t - 0.5
            e, a = self._entrada(max(0.0, t - desde), 0.45)
            pegar_3d(img, self._reproductor(min(1.0, t / self._dur), grande), W / 2, H * 0.45,
                     0.12 + 0.04 * math.sin(t), -0.25 + 0.5 * (1 - e) + 0.05 * math.sin(t * 0.6), 0.03,
                     (1.05 + 0.2 * e) * (1 + 0.02 * golpe), a)
            return img
        l = self.lineas[k]
        sig = self.lineas[k + 1].inicio if k + 1 < len(self.lineas) else 1e9
        fin = min(sig - 0.08, l.fin + 0.5)
        local = t - (l.inicio - 0.4)
        salida = _lim((t - (fin - 0.16)) / 0.16)
        escena = self.plan[k]
        getattr(self, "_esc_" + escena)(img, l, t, golpe, local, salida)
        if escena == "tarjeta" and local < 0.12:  # destello blanco al entrar la tarjeta
            img.alpha_composite(Image.new("RGBA", (W, H), (255, 255, 255, int(200 * (1 - local / 0.12)))))
        return img


    # --- escenas nuevas (más enganche visual) ------------------------------------------------

    def _vinilo(self):
        if "vinilo" not in self._cache:
            tam = 760
            v = Image.new("RGBA", (tam, tam))
            d = ImageDraw.Draw(v)
            d.ellipse((0, 0, tam - 1, tam - 1), fill=(14, 14, 16, 255))
            for r in range(tam // 2 - 10, 150, -9):  # surcos
                c = 26 + (r % 3) * 6
                d.ellipse((tam / 2 - r, tam / 2 - r, tam / 2 + r, tam / 2 + r), outline=(c, c, c + 4, 255), width=2)
            d.pieslice((20, 20, tam - 20, tam - 20), 200, 235, fill=(70, 70, 80, 120))  # reflejo
            m = Image.new("L", (300, 300))
            ImageDraw.Draw(m).ellipse((0, 0, 299, 299), fill=255)
            v.paste(self.portada.resize((300, 300)), (tam // 2 - 150, tam // 2 - 150), m)
            d.ellipse((tam / 2 - 12, tam / 2 - 12, tam / 2 + 12, tam / 2 + 12), fill=(10, 10, 12, 255))
            self._cache["vinilo"] = v
        return self._cache["vinilo"]

    def _esc_vinilo(self, img, l, t, golpe, local, salida):
        e, a = self._entrada(local, 0.5)
        disco = self._vinilo().rotate(-t * 160, Image.BILINEAR)
        pegar_3d(img, self._np(disco), W / 2 + 120 * (1 - e), H * 0.36, 0.55 + 0.05 * math.sin(t), -0.2 + 0.4 * (1 - e),
                 0, (0.9 + 0.1 * e) * (1 + 0.04 * golpe), a * (1 - salida))
        self._texto_abajo(img, l, t, salida, H * 0.64)

    def _texto_abajo(self, img, l, t, salida, y):
        d = ImageDraw.Draw(img)
        f = fuente("negra", 96)
        visibles = [p for p in l.palabras if t >= p.inicio - 0.05]
        if not visibles:
            return
        filas = partir([self.tx(p) for p in visibles], f, 920)
        for fi in filas[-2:]:
            x = (W - ancho_fila(fi, f)) / 2
            for j, tx, w in fi:
                ultima = j == len(visibles) - 1 and fi is filas[-1]
                d.text((x, y), tx, font=f, anchor="lm", fill=(*(self.ROSA if ultima else (255, 255, 255)),
                                                                int(255 * (1 - salida))))
                x += w + f.getlength(" ")
            y += 104

    def _notificacion(self, texto):
        clave = ("n", texto)
        if clave not in self._cache:
            f, fp = fuente("seminegrita", 54), fuente("negra", 42)
            filas = partir(texto.split(), f, 720)[:3]
            w, h, pad, radio = 940, 150 + 64 * len(filas), 40, 44
            capa = Image.new("RGBA", (w + 2 * pad, h + 2 * pad))
            capa.paste((0, 0, 0, 255), (0, 0), self._sombra(w, h, radio, pad, blur=20, fuerza=140))
            caja = Image.new("RGBA", (w, h), (52, 50, 60, 245))
            d = ImageDraw.Draw(caja)
            caja.paste(self.portada.resize((96, 96)), (34, 34))
            d.text((150, 50), self.cancion.upper(), font=fp, anchor="lm", fill=(235, 235, 240, 255))
            d.text((w - 40, 50), "ahora", font=fuente("normal", 34), anchor="rm", fill=(170, 170, 180, 255))
            y = 112
            for fi in filas:
                d.text((150, y), " ".join(tx for _, tx, _ in fi), font=f, anchor="lm", fill=(255, 255, 255, 255))
                y += 64
            m = Image.new("L", (w, h))
            ImageDraw.Draw(m).rounded_rectangle((0, 0, w - 1, h - 1), radio, fill=255)
            capa.paste(caja, (pad, pad), m)
            self._cache[clave] = self._np(capa)
        return self._cache[clave]

    def _esc_notificacion(self, img, l, t, golpe, local, salida):
        """Notificaciones que caen desde arriba y se apilan (la nueva empuja a las anteriores)."""
        k = self.lineas.index(l)
        previas = [self.lineas[j] for j in range(max(0, k - 2), k)]
        e = rebote(local / 0.45)
        y = H * 0.22 - 260 * (1 - e)
        for n, pl in enumerate(reversed(previas)):  # las de antes, más abajo y más pequeñas
            esc = 0.92 - 0.06 * n
            pegar_3d(img, self._notificacion(self.tx(pl)), W / 2, H * 0.22 + (n + 1) * 250 * (0.4 + 0.6 * e),
                     0.25, 0, 0, esc, (0.75 - 0.25 * n) * (1 - salida))
        pegar_3d(img, self._notificacion(self.tx(l)), W / 2, y, 0.25 + 0.3 * (1 - e), 0, 0.02 * math.sin(t),
                 1.0 + 0.03 * golpe, _lim(local / 0.15) * (1 - salida))

    def _tarjetita(self, palabra, n):
        clave = ("w", palabra, n % 3)
        if clave not in self._cache:
            f = fuente("negra", 92)
            fondo, tinta = [((255, 92, 170), (255, 255, 255)), ((190, 90, 240), (255, 255, 255)),
                            ((250, 250, 252), (30, 20, 40))][n % 3]
            w, h, pad = int(f.getlength(palabra) + 80), 150, 34
            capa = Image.new("RGBA", (w + 2 * pad, h + 2 * pad))
            capa.paste((0, 0, 0, 255), (0, 0), self._sombra(w, h, 34, pad, blur=16, fuerza=130))
            caja = Image.new("RGBA", (w, h), (*fondo, 255))
            ImageDraw.Draw(caja).text((40, h / 2 + 4), palabra, font=f, anchor="lm", fill=(*tinta, 255))
            m = Image.new("L", (w, h))
            ImageDraw.Draw(m).rounded_rectangle((0, 0, w - 1, h - 1), 34, fill=255)
            capa.paste(caja, (pad, pad), m)
            self._cache[clave] = self._np(capa)
        return self._cache[clave]

    def _esc_pila(self, img, l, t, golpe, local, salida):
        """Cada palabra es una tarjetita de color que vuela desde la cámara y se amontona."""
        r = random.Random(hash(l.texto) & 0xFFFF)
        x, y, fila_h = 90, H * 0.3, 190
        for j, p in enumerate(l.palabras):
            capa = self._tarjetita(self.tx(p), j)
            w = capa.shape[1] - 68
            if x + w > W - 90:
                x, y = 90, y + fila_h
            giro = r.uniform(-0.12, 0.12)
            if t >= p.inicio - 0.08:
                e = rebote((t - (p.inicio - 0.08)) / 0.3)
                pegar_3d(img, capa, x + w / 2, y + 60 * (1 - e), 0.6 * (1 - e), r.uniform(-1, 1) * (1 - e), giro,
                         (2.2 - 1.2 * e) * (1 + 0.04 * golpe), _lim(e * 2) * (1 - salida))
            x += w + 26

    def _esc_golpe(self, img, l, t, golpe, local, salida):
        """Palabras gigantes que golpean la pantalla (una cada vez), alternando blanco y rosa."""
        actual, n = None, 0
        for j, p in enumerate(l.palabras):
            if t >= p.inicio - 0.04:
                actual, n = p, j
        if actual is None:
            return
        e = _lim((t - (actual.inicio - 0.04)) / 0.12)
        tx = self.tx(actual).upper()
        f = fuente("negra", 300)
        while f.getlength(tx) * 0.8 > W - 80 and f.size > 120:
            f = fuente("negra", f.size - 20)
        capa = Image.new("RGBA", (int(f.getlength(tx)) + 20, int(f.size * 1.3)))
        color = (255, 255, 255) if n % 2 == 0 else self.ROSA
        ImageDraw.Draw(capa).text((10, f.size * 1.05), tx, font=f, anchor="ls", fill=(*color, 255))
        esc = 1.7 - 0.7 * suave(e)
        capa = capa.resize((max(1, int(capa.width * 0.8 * esc)), max(1, int(capa.height * esc))), Image.BILINEAR)
        if e < 1:
            capa = capa.filter(ImageFilter.GaussianBlur(8 * (1 - e)))
        a = int(255 * _lim(e * 3) * (1 - salida))
        if a < 255:
            capa.putalpha(capa.getchannel("A").point(lambda v, a=a: v * a // 255))
        img.alpha_composite(capa, (int(W / 2 - capa.width / 2), int(H * 0.45 - capa.height / 2)))
        if e < 0.35:  # fogonazo de color en cada palabra
            img.alpha_composite(Image.new("RGBA", (W, H), (*color, int(70 * (1 - e / 0.35)))))

    # --- capa de efectos encima de todo ------------------------------------------------------

    def _particulas(self, img, t, golpe, chat):
        if not hasattr(self, "_parts"):
            self._parts, self._t_ant = [], t
        dt = max(0.0, min(0.1, t - self._t_ant))
        self._t_ant = t
        r = self.rng
        if chat and r.random() < 0.5:  # corazones que suben en el chat
            self._parts.append([W / 2 + r.uniform(-300, 300), H * 0.56, r.uniform(-30, 30), r.uniform(-260, -160),
                                1.0, "c", r.uniform(26, 46)])
        if golpe > 0.75:  # chispas en los golpes fuertes
            for _ in range(5):
                self._parts.append([r.uniform(0, W), r.uniform(H * 0.2, H * 0.8), r.uniform(-90, 90),
                                    r.uniform(-140, 40), 1.0, "e", r.uniform(5, 10)])
        d = ImageDraw.Draw(img)
        vivas = []
        for p in self._parts:
            p[0] += p[2] * dt
            p[1] += p[3] * dt
            p[4] -= dt * (0.7 if p[5] == "c" else 1.6)
            if p[4] <= 0:
                continue
            vivas.append(p)
            a = int(255 * min(1.0, p[4] * 1.5))
            x, y, s = p[0], p[1], p[6]
            if p[5] == "c":
                d.ellipse((x - s, y - s * 0.7, x, y + s * 0.3), fill=(*self.ROSA, a))
                d.ellipse((x, y - s * 0.7, x + s, y + s * 0.3), fill=(*self.ROSA, a))
                d.polygon([(x - s, y - s * 0.1), (x + s, y - s * 0.1), (x, y + s)], fill=(*self.ROSA, a))
            else:
                d.line((x - s, y, x + s, y), fill=(255, 240, 255, a), width=3)
                d.line((x, y - s, x, y + s), fill=(255, 240, 255, a), width=3)
        self._parts = vivas[-160:]

    def _efectos(self, img, t, golpe):
        """Zoom de cámara al ritmo, colores separados (RGB) y cortes de «glitch» en los golpes fuertes."""
        import numpy as np
        z = 1 + 0.045 * golpe
        if z > 1.005:
            cw, ch = W / z, H / z
            img = img.resize((W, H), Image.BILINEAR, box=((W - cw) / 2, (H - ch) / 2, (W + cw) / 2, (H + ch) / 2))
        if golpe > 0.8:
            a = np.asarray(img).copy()
            k = int(7 * golpe)
            a[..., 0] = np.roll(a[..., 0], k, axis=1)
            a[..., 2] = np.roll(a[..., 2], -k, axis=1)
            if golpe > 0.85:
                r = random.Random(int(t * 30))
                for _ in range(3):
                    y0 = r.randrange(0, H - 80)
                    alto = r.randrange(16, 70)
                    a[y0:y0 + alto] = np.roll(a[y0:y0 + alto], r.randrange(-60, 60), axis=1)
            img = Image.fromarray(a)
        return img

    def dibujar(self, img, t, golpe):
        img = self._dibujar_base(img, t, golpe)
        k = linea_activa(self.lineas, t, antes=0.4, despues=0.5) if self.lineas else None
        self._particulas(img, t, golpe, k is not None and self.plan[k] == "chat")
        return self._efectos(img.convert("RGB"), t, golpe)


class Tipografia(App):
    """«Notas tipográficas»: fondo blanco, serif negrita palabra a palabra con rebote, la palabra cantada en granate,
    subrayado amarillo de rotulador, app de notas con la letra y palabras ilustradas con iconos que aparecen."""
    NEGRO, GRANATE, AMARILLO, ROSA_P = (18, 16, 16), (110, 14, 26), (232, 180, 0), (246, 178, 205)
    ESCENAS = ["cinetica", "subrayado", "notas", "ilustrada", "letras", "cinetica", "notas", "subrayado"]

    def _fondo(self, img, t):
        img.paste((250, 249, 245, 255), (0, 0, W, H))

    def _actual(self, l, t):
        n = -1
        for j, p in enumerate(l.palabras):
            if t >= p.inicio - 0.04:
                n = j
        return n

    def _esc_cinetica(self, img, l, t, golpe, local, salida):
        """Una fila larga de palabras enormes; la cámara se desliza siguiendo la que suena (se corta por los bordes)."""
        f = fuente("serif", 190)
        n = self._actual(l, t)
        xs, x = [], 0
        for p in l.palabras:
            xs.append(x)
            x += f.getlength(self.tx(p)) + f.getlength(" ")
        if n < 0:
            return
        objetivo = xs[n] + f.getlength(self.tx(l.palabras[n])) / 2
        anterior = xs[n - 1] + f.getlength(self.tx(l.palabras[n - 1])) / 2 if n > 0 else objetivo
        k = suave((t - l.palabras[n].inicio) / 0.22)
        cam = anterior + (objetivo - anterior) * k
        d = ImageDraw.Draw(img)
        for j, p in enumerate(l.palabras[:n + 1]):
            e = rebote((t - (p.inicio - 0.04)) / 0.25)
            color = self.GRANATE if j == n else self.NEGRO
            d.text((W / 2 - cam + xs[j], H * 0.47 + 40 * (1 - e)), self.tx(p), font=f, anchor="ls",
                   fill=(*color, int(255 * min(1, e * 1.5) * (1 - salida))))

    def _esc_letras(self, img, l, t, golpe, local, salida):
        """La palabra que suena, letra a letra con distinta altura (cada letra «bota» al entrar)."""
        n = self._actual(l, t)
        if n < 0:
            return
        p = l.palabras[n]
        tx = self.tx(p)
        f = fuente("serif", 230)
        while f.getlength(tx) > W - 120 and f.size > 90:
            f = fuente("serif", f.size - 20)
        x = W / 2 - f.getlength(tx) / 2
        d = ImageDraw.Draw(img)
        r = random.Random(hash(tx) & 0xFFFF)
        for k, c in enumerate(tx):
            e = rebote((t - p.inicio - k * 0.03) / 0.3)
            dy = r.choice((-26, 0, 18, 34)) * (1 - 0.3 * e)
            gris = k % 3 == 2
            d.text((x, H * 0.48 + dy + 60 * (1 - e)), c, font=f, anchor="ls",
                   fill=(*((90, 90, 90) if gris else self.NEGRO), int(255 * _lim(e * 2) * (1 - salida))))
            x += f.getlength(c)
        previa = " ".join(self.tx(q) for q in l.palabras[:n])[-28:]
        if previa:
            d.text((W / 2, H * 0.32), previa, font=fuente("serif", 70), anchor="mm",
                   fill=(*self.GRANATE, int(200 * (1 - salida))))

    def _esc_subrayado(self, img, l, t, golpe, local, salida):
        """Dos líneas grandes; la palabra más larga lleva un trazo amarillo que se dibuja debajo."""
        f = fuente("serif", 150)
        filas = partir([self.tx(p) for p in l.palabras], f, W - 120)[:3]
        clave = max(range(len(l.palabras)), key=lambda j: len(l.palabras[j].texto))
        d = ImageDraw.Draw(img)
        y = H * 0.42 - (len(filas) - 1) * 90
        for fi in filas:
            x = (W - ancho_fila(fi, f)) / 2
            for j, tx, w in fi:
                p = l.palabras[j]
                if t >= p.inicio - 0.05:
                    if j == clave:  # trazo de rotulador
                        k = _lim((t - p.inicio) / 0.35)
                        for gros in range(6):
                            d.line((x - 10, y + 22 + gros * 6, x - 10 + (w + 20) * k, y + 16 + gros * 6 + 6 * math.sin(gros)),
                                   fill=(*self.AMARILLO, int(230 * (1 - salida))), width=8)
                    e = rebote((t - (p.inicio - 0.05)) / 0.25)
                    color = self.GRANATE if j == clave else self.NEGRO
                    d.text((x, y + 30 * (1 - e)), tx, font=f, anchor="ls", fill=(*color, int(255 * _lim(e * 2) * (1 - salida))))
                x += w + f.getlength(" ")
            y += 180

    def _esc_notas(self, img, l, t, golpe, local, salida):
        """App de notas: cabecera amarilla, la letra como párrafo y la palabra que suena grande arriba."""
        d = ImageDraw.Draw(img)
        a = int(255 * (1 - salida))
        e = suave(local / 0.4)
        y0 = 160 + 200 * (1 - e)
        d.text((60, y0), "‹ Notas", font=fuente("seminegrita", 64), anchor="lm", fill=(*self.AMARILLO, a))
        for k in range(3):  # deshacer / rehacer / compartir
            cx = W - 330 + k * 110
            d.ellipse((cx - 36, y0 - 36, cx + 36, y0 + 36), outline=(*self.AMARILLO, a), width=6)
        n = self._actual(l, t)
        if n >= 0:
            d.text((60, y0 + 230), self.tx(l.palabras[n]), font=fuente("negra", 120), anchor="lm", fill=(*self.NEGRO, a))
        k = self.lineas.index(l)
        parrafo = " ".join(self.tx(x) for x in self.lineas[max(0, k - 3):k + 1])
        fp = fuente("normal", 52)
        yy = y0 + 380
        for fi in partir(parrafo.split(), fp, W - 120)[-7:]:
            d.text((60, yy), " ".join(tx for _, tx, _ in fi), font=fp, anchor="lm", fill=(40, 40, 40, a))
            yy += 70
        d.line((60, yy + 20, 60 + (W - 120) * e, yy + 20), fill=(*self.AMARILLO, a), width=10)

    def _esc_ilustrada(self, img, l, t, golpe, local, salida):
        """La frase en el centro y muchos iconitos rosas (personas / corazones) que van apareciendo alrededor."""
        f = fuente("serif", 120)
        d = ImageDraw.Draw(img)
        r = random.Random(hash(l.texto) & 0xFFFF)
        for k in range(16):
            x, y = r.uniform(80, W - 80), r.uniform(H * 0.18, H * 0.82)
            if abs(y - H * 0.47) < 150:
                y += 300 if y > H * 0.47 else -300
            e = rebote((local - 0.3 - k * 0.07) / 0.3)
            if e <= 0:
                continue
            s = 46 * e
            col = (*self.ROSA_P, int(255 * (1 - salida)))
            if k % 2:
                d.ellipse((x - s * 0.5, y - s * 1.3, x + s * 0.5, y - s * 0.3), fill=col)
                d.chord((x - s, y - s * 0.2, x + s, y + s * 1.6), 180, 360, fill=col)
            else:
                d.ellipse((x - s, y - s * 0.6, x, y + s * 0.4), fill=col)
                d.ellipse((x, y - s * 0.6, x + s, y + s * 0.4), fill=col)
                d.polygon([(x - s, y), (x + s, y), (x, y + s)], fill=col)
        filas = partir([self.tx(p) for p in l.palabras], f, W - 140)[:3]
        y = H * 0.47 - (len(filas) - 1) * 70
        n = self._actual(l, t)
        for fi in filas:
            x = (W - ancho_fila(fi, f)) / 2
            for j, tx, w in fi:
                if j <= n:
                    d.text((x, y), tx, font=f, anchor="ls",
                           fill=(*(self.GRANATE if j == n else self.NEGRO), int(255 * (1 - salida))))
                x += w + f.getlength(" ")
            y += 140

    def dibujar(self, img, t, golpe):
        img = img.convert("RGBA")
        self._fondo(img, t)
        k = linea_activa(self.lineas, t, antes=0.3, despues=0.6) if self.lineas else None
        if k is None:  # entre frases: el título pequeño en el centro
            ImageDraw.Draw(img).text((W / 2, H / 2), self.cancion, font=fuente("serif", 64), anchor="mm",
                                     fill=(*self.NEGRO, 255))
            return img.convert("RGB")
        l = self.lineas[k]
        sig = self.lineas[k + 1].inicio if k + 1 < len(self.lineas) else 1e9
        fin = min(sig - 0.06, l.fin + 0.6)
        local = t - (l.inicio - 0.3)
        salida = _lim((t - (fin - 0.15)) / 0.15)
        capa = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        getattr(self, "_esc_" + self.plan[k])(capa, l, t, golpe, local, salida)
        dx = int(W * 0.35 * (1 - suave(local / 0.3)) ** 2)  # la cámara llega deslizándose desde la derecha
        if dx > 0:
            img.alpha_composite(capa.crop((0, 0, W - dx, H)), (dx, 0))
        else:
            img.alpha_composite(capa)
        return img.convert("RGB")


class Poster(App):
    """«Póster verde»: verde ácido, negro y blanco; letras condensadas gigantes como un póster de revista, tu portada
    en duotono, mancha negra con la palabra, zoom con desenfoque, reloj que gira y cortes rápidos con destellos."""
    VERDE, NEGRO, BLANCO = (140, 255, 58), (8, 8, 8), (250, 250, 248)
    ESCENAS = ["poster", "zoom", "mancha", "vertical", "reloj", "poster", "zoom", "mancha"]

    def _duotono(self):
        if "duo" not in self._cache:
            import numpy as np
            g = np.asarray(self.portada.convert("L"), np.float32)[..., None] / 255
            a = np.array(self.NEGRO, np.float32) * (1 - g) + np.array(self.VERDE, np.float32) * g
            self._cache["duo"] = Image.fromarray(a.astype(np.uint8))
        return self._cache["duo"]

    def _condensada(self, texto, alto, color):
        f = fuente("negra", int(alto * 1.25))
        capa = Image.new("RGBA", (int(f.getlength(texto)) + 20, int(alto * 1.5)))
        ImageDraw.Draw(capa).text((10, alto * 1.25), texto, font=f, anchor="ls", fill=(*color, 255))
        return capa.resize((max(1, int(capa.width * 0.7)), capa.height), Image.BICUBIC)

    def _esc_poster(self, img, l, t, golpe, local, salida):
        img.paste((*self.VERDE, 255), (0, 0, W, H))
        d = ImageDraw.Draw(img)
        etiquetas = [self.tx(p).upper() for p in l.palabras][:4]
        for k, et in enumerate(etiquetas):  # etiquetas de revista arriba
            d.text((60 + k * (W - 120) / max(1, len(etiquetas) - 1 or 1), 70), et, font=fuente("negra", 30),
                   anchor="mm" if 0 < k < len(etiquetas) - 1 else ("lm" if k == 0 else "rm"), fill=(*self.NEGRO, 255))
        cs = 640
        foto = self._duotono().resize((cs, cs))
        n = self._actual_p(l, t)
        palabras = [self.tx(p).upper() for p in l.palabras[:n + 1]]
        y = 260
        for k, fila in enumerate([palabras[i:i + 2] for i in range(0, len(palabras), 2)][-3:]):
            capa = self._condensada(" ".join(fila), 300, self.NEGRO)
            esc = min(1.0, (W - 60) / capa.width)
            capa = capa.resize((int(capa.width * esc), int(capa.height * esc)))
            img.alpha_composite(capa, (30, int(y)))
            y += capa.height * 0.82
            if k == 0:  # la portada en duotono, recortada por delante de las letras
                img.paste(foto, (int(W / 2 - cs / 2 + 140), int(H * 0.36)))
        fp = fuente("normal", 18)
        for c in range(3):  # columnas de texto pequeño, como en una revista
            for r_ in range(9):
                d.text((60 + c * 330, H - 300 + r_ * 26), (l.texto + " ") * 2, font=fp, anchor="lm",
                       fill=(*self.NEGRO, 200))
        d.text((34, H * 0.55), self.cancion.upper(), font=fuente("negra", 44), anchor="lm", fill=(*self.NEGRO, 255))

    def _actual_p(self, l, t):
        n = 0
        for j, p in enumerate(l.palabras):
            if t >= p.inicio - 0.04:
                n = j
        return n

    def _esc_zoom(self, img, l, t, golpe, local, salida):
        """Fondo negro; la palabra entra disparada desde la cámara con desenfoque de zoom."""
        img.paste((*self.NEGRO, 255), (0, 0, W, H))
        n = self._actual_p(l, t)
        p = l.palabras[n]
        e = _lim((t - (p.inicio - 0.04)) / 0.18)
        capa = self._condensada(self.tx(p).upper(), 340, self.VERDE if n % 2 else self.BLANCO)
        esc = min(1.0, (W - 80) / capa.width) * (2.6 - 1.6 * suave(e))
        capa = capa.resize((max(1, int(capa.width * esc)), max(1, int(capa.height * esc))), Image.BILINEAR)
        if e < 1:
            for k in range(3):  # estela del zoom
                eco = capa.resize((int(capa.width * (1 + 0.15 * (k + 1))), int(capa.height * (1 + 0.15 * (k + 1)))))
                eco.putalpha(eco.getchannel("A").point(lambda v, k=k: v * (60 - 15 * k) // 255))
                img.alpha_composite(eco, (int(W / 2 - eco.width / 2), int(H / 2 - eco.height / 2)))
        img.alpha_composite(capa, (int(W / 2 - capa.width / 2), int(H / 2 - capa.height / 2)))

    def _esc_mancha(self, img, l, t, golpe, local, salida):
        """Fondo blanco con barras grises; mancha negra orgánica que respira con la palabra dentro."""
        img.paste((*self.BLANCO, 255), (0, 0, W, H))
        d = ImageDraw.Draw(img)
        for k in range(4):
            yb = H * (0.2 + 0.18 * k) + 40 * math.sin(t * 2 + k)
            d.rectangle((0, yb, W * (0.3 + 0.15 * k), yb + 26), fill=(205, 205, 205, 255))
        e = rebote(local / 0.4)
        cx, cy, r0 = W / 2, H / 2, 360 * e * (1 + 0.05 * golpe)
        import numpy as np
        pts = [(cx + r0 * (1 + 0.12 * math.sin(a * 3 + t * 3) + 0.06 * math.sin(a * 7 - t * 2)) * math.cos(a),
                cy + r0 * (1 + 0.12 * math.sin(a * 3 + t * 3) + 0.06 * math.sin(a * 7 - t * 2)) * math.sin(a))
               for a in np.linspace(0, 2 * math.pi, 60)]
        d.polygon(pts, fill=(*self.NEGRO, 255))
        n = self._actual_p(l, t)
        tx = self.tx(l.palabras[n]).lower()
        f = fuente("negra", 220)
        while f.getlength(tx) > r0 * 1.6 and f.size > 70:
            f = fuente("negra", f.size - 20)
        d.text((cx, cy), tx, font=f, anchor="mm", fill=(*self.BLANCO, 255))

    def _esc_vertical(self, img, l, t, golpe, local, salida):
        """Negro con el título en vertical a la izquierda, la portada girando en 3D y la palabra en verde."""
        img.paste((*self.NEGRO, 255), (0, 0, W, H))
        tit = self._condensada(self.cancion.upper(), 120, self.VERDE).rotate(90, expand=True)
        img.alpha_composite(tit, (30, int(H / 2 - tit.height / 2)))
        e, a = self._entrada(local, 0.4)
        foto = self._np(self._duotono().resize((560, 560)).convert("RGBA"))
        pegar_3d(img, foto, W / 2 + 70, H * 0.4, 0.15 * math.sin(t), 0.6 * math.sin(t * 1.3) - 0.4 * (1 - e), 0,
                 0.9 + 0.1 * e, a)
        n = self._actual_p(l, t)
        capa = self._condensada(" ".join(self.tx(p).upper() for p in l.palabras[max(0, n - 1):n + 1]), 170, self.VERDE)
        esc = min(1.0, (W - 220) / capa.width)
        capa = capa.resize((max(1, int(capa.width * esc)), max(1, int(capa.height * esc))))
        img.alpha_composite(capa, (int(W / 2 + 70 - capa.width / 2), int(H * 0.66)))

    def _esc_reloj(self, img, l, t, golpe, local, salida):
        """Esfera de reloj verde con las agujas girando muy rápido y la palabra en el centro."""
        img.paste((*self.NEGRO, 255), (0, 0, W, H))
        d = ImageDraw.Draw(img)
        cx, cy, r = W / 2, H * 0.45, 420
        d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=(*self.VERDE, 255), width=14)
        for k in range(60):
            a = k * math.pi / 30
            l0 = 0.86 if k % 5 else 0.78
            d.line((cx + r * l0 * math.cos(a), cy + r * l0 * math.sin(a), cx + r * 0.94 * math.cos(a),
                    cy + r * 0.94 * math.sin(a)), fill=(*self.VERDE, 255), width=4 if k % 5 else 10)
        for vel, largo, gros in ((9, 0.85, 8), (1.4, 0.6, 16)):
            a = t * vel - math.pi / 2
            d.line((cx, cy, cx + r * largo * math.cos(a), cy + r * largo * math.sin(a)), fill=(*self.BLANCO, 255), width=gros)
        n = self._actual_p(l, t)
        capa = self._condensada(self.tx(l.palabras[n]).upper(), 150, self.VERDE)
        img.alpha_composite(capa, (int(cx - capa.width / 2), int(cy + r + 40)))

    def dibujar(self, img, t, golpe):
        img = img.convert("RGBA")
        k = linea_activa(self.lineas, t, antes=0.25, despues=0.5) if self.lineas else None
        if k is None:
            img.paste((*self.NEGRO, 255), (0, 0, W, H))
            capa = self._condensada(self.cancion.upper(), 260, self.VERDE)
            esc = min(1.0, (W - 80) / capa.width)
            capa = capa.resize((max(1, int(capa.width * esc)), max(1, int(capa.height * esc))))
            img.alpha_composite(capa, (int(W / 2 - capa.width / 2), int(H / 2 - capa.height / 2)))
        else:
            l = self.lineas[k]
            local = t - (l.inicio - 0.25)
            getattr(self, "_esc_" + self.plan[k])(img, l, t, golpe, local, 0.0)
            if local < 0.07:  # destello blanco en cada corte
                img.alpha_composite(Image.new("RGBA", (W, H), (255, 255, 255, int(230 * (1 - local / 0.07)))))
        return self._efectos(img.convert("RGB"), t, golpe)


class Combinado(App):
    """Para poner encima de vídeo real: cada frase con un estilo distinto de los vídeos de referencia
    (subtítulos palabra a palabra, palabras gigantes que golpean, chat, texto condensado con la última en cursiva,
    tarjeta «Lyrics», notificaciones y palabras-tarjeta). No pinta fondo: el vídeo se ve siempre."""
    ESCENAS = ["pro", "golpe", "chat", "grande", "tarjeta", "pro", "notificacion", "golpe", "pila"]

    def __init__(self, lineas, **op):
        super().__init__(lineas, **op)
        self._pro = Pro(lineas, **op)

    def poner_color(self, acento):
        super().poner_color(acento)
        self._pro.poner_color(acento)

    def dibujar(self, img, t, golpe):
        k = linea_activa(self.lineas, t, antes=0.4, despues=0.5) if self.lineas else None
        if k is None:
            return img
        escena = self.plan[k]
        if escena == "pro":
            return self._pro.dibujar(img, t, golpe)
        l = self.lineas[k]
        sig = self.lineas[k + 1].inicio if k + 1 < len(self.lineas) else 1e9
        fin = min(sig - 0.08, l.fin + 0.5)
        local = t - (l.inicio - 0.4)
        salida = _lim((t - (fin - 0.16)) / 0.16)
        img = img.convert("RGBA")
        getattr(self, "_esc_" + escena)(img, l, t, golpe, local, salida)
        return img.convert("RGB")


class Urbano(Base):
    """Lyric video urbano (referencia: adelanto de «unpocoloca»): texto a la izquierda, palabras cortas pequeñas y las
    importantes grandes y gruesas, la última palabra de cada frase en cursiva de color; cada palabra entra justo al
    cantarse deslizándose con desenfoque; las notas largas se estiran («amarteeee») y la frase sale con zoom y blur."""
    con_titulo = False
    PEQUENAS = {"a", "al", "de", "del", "el", "la", "las", "lo", "los", "un", "una", "y", "o", "que", "en", "no", "me",
                "te", "se", "mi", "tu", "tú", "su", "si", "sí", "por", "con", "pa", "pa'", "ya", "es", "le", "les", "nos"}
    AMOR = ("amor", "amar", "quiero", "coraz", "beso", "te amo", "cariño", "baby", "bebé")
    COLORES = [(235, 30, 45), (60, 120, 255), (255, 70, 170)]

    def __init__(self, lineas, **op):
        super().__init__(lineas, **op)
        self._cache = {}
        self._parts = []
        self._t_ant = 0.0

    def _fuentes(self):
        return fuente("negra", 104), fuente("seminegrita", 58), fuente("cursiva", 150)

    def _disposicion(self, k):
        """Posición de cada palabra (filas alineadas a la izquierda, con tamaños mezclados)."""
        if k in self._cache:
            return self._cache[k]
        grande, chica, curs = self._fuentes()
        l = self.lineas[k]
        n = len(l.palabras)
        x0, maxw = 90, W - 170
        filas, fila, x = [], [], 0
        for j, p in enumerate(l.palabras):
            tx = self.tx(p)
            ultima = j == n - 1 and n > 1
            f = curs if ultima else (chica if tx.lower().strip(",.!?¿¡") in self.PEQUENAS else grande)
            w = f.getlength(tx + ("eeeeee" if ultima else ""))
            if ultima or (fila and x + w > maxw):
                if fila:
                    filas.append(fila)
                fila, x = [], 0
            fila.append((j, tx, f, x))
            x += f.getlength(tx) + 22
        filas.append(fila)
        pos, y = {}, 0
        for fila in filas:
            alto = max(f.size for _, _, f, _ in fila)
            y += alto * 0.95
            for j, tx, f, xx in fila:
                pos[j] = (x0 + xx, y, tx, f)
            y += alto * 0.12
        r = random.Random(self.semilla * 31 + k)
        y_bloque = H * r.choice((0.24, 0.34, 0.44)) - 20
        pos = {j: (x, yy + y_bloque, tx, f) for j, (x, yy, tx, f) in pos.items()}
        self._cache[k] = (pos, self.COLORES[k % len(self.COLORES)] if k % 3 else self.COLORES[0],
                          r.uniform(-3, 3), any(a in l.texto.lower() for a in self.AMOR))
        if len(self._cache) > 6:
            self._cache.pop(next(iter(self._cache)))
        return self._cache[k]

    def _corazon(self, d, x, y, s, a):
        col = (235, 30, 45, a)
        d.ellipse((x, y - s * 0.55, x + s * 0.55, y), fill=col)
        d.ellipse((x + s * 0.45, y - s * 0.55, x + s, y), fill=col)
        d.polygon([(x + s * 0.02, y - s * 0.25), (x + s * 0.98, y - s * 0.25), (x + s * 0.5, y + s * 0.4)], fill=col)

    def _estirar(self, tx, p, t):
        """Si la nota se alarga, la última vocal se repite mientras dura («amarteeee»)."""
        dur = p.fin - p.inicio
        if dur < 0.55:
            return tx
        m = re.search(r"([aeiouáéíóú])([^aeiouáéíóú]*)$", tx, re.I)
        if not m:
            return tx
        extra = int(max(0.0, min(t, p.fin) - p.inicio - 0.3) / 0.09)
        return tx[:m.end(1)] + m.group(1) * min(extra, 10) + m.group(2)

    def dibujar(self, img, t, golpe):
        k = linea_activa(self.lineas, t, antes=0.15, despues=0.5) if self.lineas else None
        dt = max(0.0, min(0.1, t - self._t_ant))
        self._t_ant = t
        capa = Image.new("RGBA", (W, H))
        if k is not None:
            l = self.lineas[k]
            sig = self.lineas[k + 1].inicio if k + 1 < len(self.lineas) else 1e9
            fin = min(sig - 0.05, l.fin + 0.5)
            salida = _lim((t - (fin - 0.22)) / 0.22)
            pos, color, giro, amor = self._disposicion(k)
            if abs(t - (l.inicio - 0.05)) < dt + 1e-3 and golpe > 0.6:  # explosión de letras en un golpe fuerte
                letras_ = [c for c in l.texto if c.isalpha()] or ["*"]
                for _ in range(40):
                    self._parts.append([W * 0.5, H * 0.45, self.rng.uniform(-900, 900), self.rng.uniform(-900, 900),
                                        1.0, self.rng.choice(letras_), self.rng.uniform(0, 6.28)])
            n = len(l.palabras)
            for j, p in enumerate(l.palabras):
                if t < p.inicio - 0.06:
                    break
                x, y, tx, f = pos[j]
                ultima = j == n - 1 and n > 1
                if ultima:
                    tx = self._estirar(tx, p, t)
                e = _lim((t - (p.inicio - 0.06)) / 0.14)
                col = (*color, 255) if ultima else (255, 255, 255, 255)
                caja = f.getbbox(tx)
                pal = Image.new("RGBA", (int(caja[2] - caja[0]) + 60, int(f.size * 1.5)))
                ImageDraw.Draw(pal).text((30 - caja[0], f.size * 1.15), tx, font=f, anchor="ls", fill=col)
                if e < 1:  # entra deslizándose con desenfoque
                    pal = pal.filter(ImageFilter.GaussianBlur(9 * (1 - e)))
                    x += 70 * (1 - suave(e))
                a = _lim(e * 1.6) * (1 - salida)
                if a < 0.999:
                    pal.putalpha(pal.getchannel("A").point(lambda v, a=a: int(v * a)))
                capa.alpha_composite(pal, (int(x - 30), int(y - f.size * 1.15)))
                if ultima and amor and t >= p.inicio + 0.2:
                    self._corazon(ImageDraw.Draw(capa), x + f.getlength(tx) + 20, y - f.size * 0.45, 90 * (1 + 0.1 * golpe),
                                  int(255 * (1 - salida)))
            # cámara: leve giro del bloque y zoom que crece; al salir, zoom fuerte con desenfoque
            esc = 1 + 0.03 * _lim((t - l.inicio) / 3) + 0.25 * salida
            capa = capa.rotate(giro, Image.BICUBIC, center=(W * 0.35, H * 0.4))
            if esc > 1.001:
                cw, ch = W / esc, H / esc
                capa = capa.resize((W, H), Image.BILINEAR, box=((W - cw) * 0.35, (H - ch) * 0.4,
                                                                 (W - cw) * 0.35 + cw, (H - ch) * 0.4 + ch))
            if salida > 0:
                capa = capa.filter(ImageFilter.GaussianBlur(10 * salida))
        d = ImageDraw.Draw(capa)
        vivas = []
        for q in self._parts:  # letras que salen disparadas
            q[0] += q[2] * dt
            q[1] += q[3] * dt
            q[4] -= dt * 1.6
            if q[4] > 0:
                d.text((q[0], q[1]), q[5], font=fuente("cursiva", 60), fill=(255, 255, 255, int(220 * q[4])), anchor="mm")
                vivas.append(q)
        self._parts = vivas[-200:]
        img = img.convert("RGBA")
        img.alpha_composite(capa)
        return img.convert("RGB")


class Rojo(App):
    """«Rojo y negro» (referencia: lyric video de «Doubt»): negro verdoso, rojo y blanco menta. Una palabra gigante
    condensada por pantalla que aparece letra a letra al cantarse, abombada (ojo de pez) y con desenfoque al entrar,
    copia fantasma detrás, palabras cortas finas en minúscula al lado, esfera roja que bota, fogonazos rojos con la
    silueta de la portada y franjas blancas en 3D."""
    FONDO, ROJO, MENTA, FANTASMA = (10, 26, 26), (192, 28, 28), (222, 234, 232), (28, 58, 58)
    CORTAS = {"you", "me", "no", "yo", "tú", "tu", "te", "mi", "el", "la", "y", "a", "de", "que", "se", "lo", "un",
              "una", "en", "por", "sin", "con", "ya", "si", "sí"}

    def __init__(self, lineas, **op):
        super().__init__(lineas, **op)
        self._cw = {}

    def _palabra(self, texto, alto, color):
        """Palabra en mayúsculas ultra condensada (se estrecha la tipografía negra)."""
        clave = (texto, alto, color)
        if clave not in self._cw:
            f = fuente("negra", int(alto * 1.3))
            caja = f.getbbox(texto)
            capa = Image.new("RGBA", (int(caja[2] - caja[0]) + 20, int(alto * 1.45)))
            ImageDraw.Draw(capa).text((10 - caja[0], alto * 1.3), texto, font=f, anchor="ls", fill=(*color, 255))
            capa = capa.resize((max(1, int(capa.width * 0.58)), capa.height), Image.LANCZOS)
            if len(self._cw) > 60:
                self._cw.clear()
            self._cw[clave] = capa
        return self._cw[clave]

    def _abombar(self, capa, k):
        """Ojo de pez: el centro se hincha (k=0 nada, k=1 mucho)."""
        if k < 0.02:
            return capa
        import numpy as np
        import cv2
        a = np.asarray(capa)
        h, w = a.shape[:2]
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        nx, ny = (xx - w / 2) / (w / 2), (yy - h / 2) / (h / 2)
        r = np.sqrt(nx * nx + ny * ny)
        f = 1 - 0.45 * k * np.clip(1 - r, 0, 1)
        return Image.fromarray(cv2.remap(a, (nx * f * w / 2 + w / 2).astype(np.float32),
                                         (ny * f * h / 2 + h / 2).astype(np.float32), cv2.INTER_LINEAR))

    def _esfera(self, img, x, y, r):
        d = ImageDraw.Draw(img)
        for k in range(14):  # sombreado: de oscuro a claro hacia arriba a la izquierda
            rr = r * (1 - k / 16)
            c = tuple(int(v * (0.55 + 0.45 * k / 14)) for v in self.ROJO)
            ox = (r - rr) * 0.45  # el brillo se va hacia arriba a la izquierda
            d.ellipse((x - ox - rr, y - ox - rr, x - ox + rr, y - ox + rr), fill=(*c, 255))
        d.ellipse((x - r * 0.7, y + r * 1.15, x + r * 0.7, y + r * 1.3), fill=(*self.FANTASMA, 255))

    def dibujar(self, img, t, golpe):
        img = img.convert("RGBA")
        img.paste((*self.FONDO, 255), (0, 0, W, H))
        k = linea_activa(self.lineas, t, antes=0.1, despues=0.4) if self.lineas else None
        if k is None:  # entre frases: la esfera roja botando
            self._esfera(img, W / 2, H * 0.45 - 120 * abs(math.sin(t * 3)), 110)
            return img.convert("RGB")
        l = self.lineas[k]
        r = random.Random(self.semilla * 13 + k)
        modo = ("silueta" if k % 5 == 2 else "franja" if k % 5 == 4 else "palabra")
        local = t - l.inicio
        if modo == "silueta" and local < 0.45:  # fogonazo rojo con la silueta (portada en rojo y negro)
            img.paste((*self.ROJO, 255), (0, 0, W, H))
            import numpy as np
            g = np.asarray(self.portada.convert("L").resize((760, 760)), np.float32)[..., None] / 255
            duo = (np.array((40, 6, 6), np.float32) * (1 - g) + np.array(self.ROJO, np.float32) * g).astype(np.uint8)
            img.paste(Image.fromarray(duo), (W // 2 - 380, int(H * 0.45) - 380))
            return img.convert("RGB")
        # palabra actual (y la corta que la acompaña)
        n = 0
        for j, p in enumerate(l.palabras):
            if t >= p.inicio - 0.05:
                n = j
        p = l.palabras[n]
        tx = self.tx(p)
        corta = tx.lower().strip(",.!?¿¡") in self.CORTAS and n > 0
        principal = l.palabras[n - 1] if corta else p
        ptx = self.tx(principal).upper().strip(",.!?¿¡")
        alto = 420 if len(ptx) <= 5 else 330 if len(ptx) <= 8 else 250
        e = _lim((t - (principal.inicio - 0.05)) / 0.18)
        dur = max(0.25, principal.fin - principal.inicio)
        visibles = max(1, math.ceil(len(ptx) * _lim((t - principal.inicio + 0.05) / (dur * 0.6))))
        cx, cy = W / 2 + r.uniform(-60, 60), H * r.choice((0.4, 0.46, 0.52))
        if modo == "franja":  # franja blanca en 3D con la palabra en negro
            franja = Image.new("RGBA", (1500, 360), (*self.MENTA, 255))
            pal = self._palabra(ptx, 280, (12, 12, 12))
            franja.alpha_composite(pal, (750 - pal.width // 2, 20))
            pegar_3d(img, self._np(franja), W / 2, cy, 0.3, -0.7 + 0.5 * e, -0.18, 0.75, 1.0)
        else:
            fantasma = self._palabra(ptx, int(alto * 1.5), self.FANTASMA)  # copia fantasma detrás, más grande
            img.alpha_composite(fantasma, (int(cx - fantasma.width / 2 + 40 * math.sin(t)), int(cy - fantasma.height * 0.55)))
            vista = self._palabra(ptx[:visibles], alto, self.MENTA)
            resto = self._palabra(ptx, alto, self.FANTASMA)
            capa = Image.new("RGBA", resto.size)
            capa.alpha_composite(resto)
            capa.alpha_composite(vista)
            capa = self._abombar(capa, (1 - e) * 0.9 + 0.12 * golpe)
            if e < 1:
                capa = capa.filter(ImageFilter.GaussianBlur(10 * (1 - e)))
            esc = min(1.0, (W - 100) / capa.width) * (1 + 0.25 * (1 - suave(e)))
            capa = capa.resize((max(1, int(capa.width * esc)), max(1, int(capa.height * esc))), Image.BILINEAR)
            img.alpha_composite(capa, (int(cx - capa.width / 2), int(cy - capa.height / 2)))
            if r.random() < 0.45:  # la esfera roja tapa una letra
                self._esfera(img, cx + r.uniform(-0.3, 0.3) * capa.width, cy - 40 * abs(math.sin(t * 4)), 130 + 25 * golpe)
        if corta:  # palabra corta fina en minúscula al lado/abajo
            fc = fuente("fina", 140)
            ImageDraw.Draw(img).text((cx + 60, cy + alto * 0.55), tx.lower(), font=fc, anchor="lm",
                                     fill=(*self.MENTA, int(255 * _lim((t - p.inicio + 0.05) / 0.15))))
        if golpe > 0.85 and local > 0.2:  # fogonazo rojo corto en los golpes fuertes
            img.alpha_composite(Image.new("RGBA", (W, H), (*self.ROJO, int(120 * golpe))))
        return img.convert("RGB")


class Mezcla(Base):
    def __init__(self, lineas, modos=None, **op):
        super().__init__(lineas, **op)
        disponibles = [m for m in (modos or MODOS) if m in MODOS and m not in ("mezcla", "app", "tipografia", "poster", "combinado", "urbano", "rojo")]
        self.rng.shuffle(disponibles)
        cola = []
        self.bloques = []
        i = n = 0
        while i < len(lineas):
            tam = self.rng.choice((2, 2, 3))
            if len(lineas) - (i + tam) == 1:
                tam += 1  # que no quede una frase suelta al final
            trozo = lineas[i:i + tam]
            if not cola:
                cola = disponibles[:]
                self.rng.shuffle(cola)
                if self.bloques and cola[0] == self.bloques[-1][2]:
                    cola.append(cola.pop(0))
            modo = cola.pop(0)
            inst = MODOS[modo](trozo, **{**op, "semilla": op.get("semilla", 0) + n})
            desde = 0.0 if not self.bloques else trozo[0].inicio - 0.6
            self.bloques.append((desde, inst, modo))
            print(f"[letra] {trozo[0].inicio:6.1f}s  {modo}", flush=True)
            i += tam
            n += 1

    def _activo(self, t):
        actual = (self.bloques[0][0], self.bloques[0][1]) if self.bloques else (0, None)
        for desde, inst, _ in self.bloques:
            if t >= desde:
                actual = (desde, inst)
        return actual

    def fondo(self, t, t_escena):
        desde, a = self._activo(t)
        return a.fondo(t, max(t_escena, desde)) if a else None

    def titulo(self, t):
        _, a = self._activo(t)
        return a.titulo(t) if a else True

    def poner_color(self, acento):
        super().poner_color(acento)
        for _, inst, _ in self.bloques:
            inst.poner_color(acento)

    def dibujar(self, img, t, golpe):
        _, a = self._activo(t)
        return a.dibujar(img, t, golpe) if a else img


MODOS = {"chat": Chat, "notificaciones": Notificaciones, "notas": Notas, "buscador": Buscador,
         "reproductor": Reproductor, "postits": Postits, "polaroid": Polaroid, "ventanas": Ventanas,
         "neon": Neon, "maquina": Maquina, "pantalla": Pantalla, "camara": Camara, "letras3d": Letras3D, "pro": Pro, "app": App,
         "tipografia": Tipografia, "poster": Poster, "combinado": Combinado, "urbano": Urbano, "rojo": Rojo,
         "mezcla": Mezcla}


def crear(modo, lineas, **opciones):
    if not lineas or modo in (None, "", "clasica"):
        return None
    if modo == "aleatorio":
        posibles = [m for m in (opciones.get("modos") or MODOS) if m in MODOS and m not in ("mezcla", "app", "tipografia", "poster", "combinado", "urbano", "rojo")]
        modo = random.Random(opciones.get("semilla", 0)).choice(posibles)
    return MODOS.get(modo, Mezcla)(lineas, **opciones)
