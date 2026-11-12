"""Letras animadas (videolyrics) que se dibujan encima del fondo.

- Chat:     la letra son mensajes en un móvil: "escribiendo…", burbujas que aparecen y suben, visto ✓✓.
- Pantalla: tipografía gigante palabra a palabra, ocupando toda la pantalla y golpeando con el ritmo.
- Camara:   cada frase está colocada en un "mundo" y la cámara viaja de una a otra (gira, se acerca);
            el fondo se desplaza con ella.
"""
import glob
import math
import random
from functools import lru_cache

from PIL import Image, ImageDraw, ImageFont

W, H = 1080, 1920

_FUENTES = {
    "negra": ["/usr/share/fonts/truetype/montserrat/Montserrat-Black.ttf",
              "/usr/share/fonts/opentype/inter/Inter-Black.otf",
              "/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"],
    "seminegrita": ["/usr/share/fonts/truetype/montserrat/Montserrat-SemiBold.ttf",
                    "/usr/share/fonts/opentype/inter/Inter-SemiBold.otf",
                    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"],
    "normal": ["/usr/share/fonts/truetype/montserrat/Montserrat-Medium.ttf",
               "/usr/share/fonts/opentype/inter/Inter-Medium.otf",
               "/usr/share/fonts/opentype/inter/Inter-Regular.otf",
               "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"],
    "cursiva": ["/usr/share/fonts/opentype/ebgaramond/EBGaramond12-Italic.otf",
                "/usr/share/fonts/opentype/ebgaramond/EBGaramond-Italic.otf",
                "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Italic.ttf",
                "/usr/share/fonts/truetype/liberation/LiberationSerif-Italic.ttf"],
}


@lru_cache(maxsize=256)
def fuente(tipo, tam):
    for r in _FUENTES[tipo] + glob.glob("/usr/share/fonts/**/*Bold*.[ot]tf", recursive=True):
        try:
            return ImageFont.truetype(r, max(8, int(tam)))
        except OSError:
            continue
    return ImageFont.load_default(tam)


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


class Base:
    """Interfaz: dibujar(img, t, golpe) -> img; fondo(t, t_escena) -> (dx, dy, zoom) para mover el fondo."""

    def fondo(self, t, t_escena):
        return None

    def dibujar(self, img, t, golpe):
        return img


# ---------------------------------------------------------------------------------------
# 1. CHAT DE MÓVIL
# ---------------------------------------------------------------------------------------

class Chat(Base):
    PW, PH = 800, 1360          # móvil (con marco)
    BORDE = 20
    CABECERA = 150
    BARRA = 112

    def __init__(self, lineas, titulo="", acento=(236, 120, 170), minusculas=True, semilla=0):
        self.lineas = lineas
        self.nombre = (titulo or "❤").split("—")[-1].strip() or "❤"
        self.min = minusculas
        self.acento = acento
        self.SW, self.SH = self.PW - 2 * self.BORDE, self.PH - 2 * self.BORDE
        self.f = fuente("normal", 44)
        self.f_hora = fuente("normal", 20)
        self.f_nombre = fuente("seminegrita", 32)
        self.f_estado = fuente("normal", 22)
        self.max_txt = int(self.SW * 0.66)
        rng = random.Random(semilla)
        hora, minuto = rng.randint(20, 23), rng.randint(0, 40)
        self.msgs = []
        prev = -1e9
        for k, l in enumerate(lineas):
            propio = k % 2 == 1  # alterna: recibido / enviado
            filas = self._partir(l.palabras)
            w = int(max(max(self._ancho(f) for f in filas) + 56, 190 if propio else 130))
            h = len(filas) * 54 + 74
            aparece = l.inicio - 0.05
            escribe = max(prev + 0.35, aparece - 1.0)
            self.msgs.append({"k": k, "propio": propio, "filas": filas, "w": w, "h": h, "aparece": aparece,
                              "escribe": escribe if aparece - escribe > 0.3 else None,
                              "hora": f"{hora}:{(minuto + k // 3) % 60:02d}"})
            prev = aparece
        # marco del móvil (precalculado)
        self.marco = Image.new("RGBA", (self.PW, self.PH))
        d = ImageDraw.Draw(self.marco)
        d.rounded_rectangle((0, 0, self.PW - 1, self.PH - 1), 92, fill=(16, 16, 20, 255))
        d.rounded_rectangle((3, 3, self.PW - 4, self.PH - 4), 89, outline=(70, 70, 78, 255), width=3)
        self.mascara = Image.new("L", (self.SW, self.SH))
        ImageDraw.Draw(self.mascara).rounded_rectangle((0, 0, self.SW - 1, self.SH - 1), 74, fill=255)
        self.sombra = Image.new("L", (self.PW + 160, self.PH + 160))
        ImageDraw.Draw(self.sombra).rounded_rectangle((80, 100, self.PW + 80, self.PH + 80), 92, fill=150)
        from PIL import ImageFilter
        self.sombra = self.sombra.filter(ImageFilter.GaussianBlur(36))

    def _t(self, p):
        return p.texto.lower() if self.min else p.texto

    def _ancho(self, fila):
        return self.f.getlength(" ".join(self._t(p) for p in fila))

    def _partir(self, palabras):
        filas, fila = [], []
        for p in palabras:
            if fila and self._ancho(fila + [p]) > self.max_txt:
                filas.append(fila)
                fila = []
            fila.append(p)
        return filas + ([fila] if fila else [])

    def _burbuja(self, m, t, visto):
        """Dibuja un mensaje en su propia imagen (para poder animarlo)."""
        img = Image.new("RGBA", (m["w"] + 10, m["h"] + 10))
        d = ImageDraw.Draw(img)
        if m["propio"]:
            fondo, tinta = (*self.acento, 255), (255, 255, 255)
        else:
            fondo, tinta = (255, 255, 255, 255), (28, 28, 34)
        d.rounded_rectangle((2, 4, m["w"] + 2, m["h"] + 4), 34, fill=(0, 0, 0, 25))
        d.rounded_rectangle((0, 0, m["w"], m["h"]), 34, fill=fondo)
        y = 26
        for fila in m["filas"]:
            x = 28
            for p in fila:
                alfa = 255 if t >= p.inicio else 95
                d.text((x, y), self._t(p), font=self.f, fill=(*tinta, alfa))
                x += self.f.getlength(self._t(p) + " ")
            y += 54
        gris = (255, 255, 255, 200) if m["propio"] else (140, 140, 150, 255)
        hx = m["w"] - (78 if m["propio"] else 26)
        d.text((hx, m["h"] - 32), m["hora"], font=self.f_hora, fill=gris, anchor="ra")
        if m["propio"]:  # ✓✓ (azul cuando lo "ven")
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
            fase = math.sin(t * 9 - j * 0.9)
            y = 36 - 6 * max(0, fase)
            c = int(150 + 60 * max(0, fase))
            d.ellipse((30 + j * 26 - 8, y - 8, 30 + j * 26 + 8, y + 8), fill=(c - 40, c - 40, c - 30, 255))
        return img

    def _pantalla(self, t):
        scr = Image.new("RGBA", (self.SW, self.SH), (246, 240, 236, 255))
        d = ImageDraw.Draw(scr)
        # mensajes visibles (de abajo arriba)
        items = []
        escribiendo_otro, texto_barra = False, ""
        for j, m in enumerate(self.msgs):
            if t >= m["aparece"]:
                items.append(("msg", j, suave((t - m["aparece"]) / 0.22)))
            elif m["escribe"] is not None and t >= m["escribe"]:
                if m["propio"]:  # lo vas escribiendo tú en la barra de abajo
                    total = " ".join(self._t(p) for f in m["filas"] for p in f)
                    texto_barra = total[:int(len(total) * _lim((t - m["escribe"]) / (m["aparece"] - m["escribe"])))]
                else:
                    escribiendo_otro = True
                    items.append(("esc", j, suave((t - m["escribe"]) / 0.18)))
                break
            else:
                break
        y = self.SH - self.BARRA - 22
        for tipo, j, p in reversed(items):
            if y < self.CABECERA - 400:
                break
            m = self.msgs[j]
            if tipo == "msg":
                visto = j + 1 < len(self.msgs) and t >= self.msgs[j + 1]["aparece"] - 0.3
                b = self._burbuja(m, t, visto)
            else:
                b = self._escribiendo(t)
            alto = b.height * p + 18 * p
            y -= alto
            esc = 0.6 + 0.4 * rebote(p)
            if esc < 0.999:
                b = b.resize((max(1, int(b.width * esc)), max(1, int(b.height * esc))), Image.BILINEAR)
            x = self.SW - 26 - b.width if m["propio"] and tipo == "msg" else 26
            scr.alpha_composite(b, (int(x), int(y + (b.height * (1 - esc)) * 0.5)))
        # cabecera
        d.rectangle((0, 0, self.SW, self.CABECERA), fill=(255, 255, 255, 250))
        d.line((0, self.CABECERA, self.SW, self.CABECERA), fill=(225, 220, 218, 255), width=2)
        d.text((40, 100), "‹", font=fuente("normal", 64), fill=(*self.acento, 255), anchor="mm")
        d.ellipse((76, 66, 144, 134), fill=(*self.acento, 255))
        d.text((110, 100), self.nombre[:1].upper(), font=self.f_nombre, fill=(255, 255, 255), anchor="mm")
        d.text((162, 78), self.nombre[:18], font=self.f_nombre, fill=(25, 25, 30))
        estado = "escribiendo…" if escribiendo_otro else "en línea"
        d.text((162, 116), estado, font=self.f_estado,
               fill=(*self.acento, 255) if escribiendo_otro else (130, 130, 140))
        # barra de escribir
        yb = self.SH - self.BARRA
        d.rectangle((0, yb, self.SW, self.SH), fill=(255, 255, 255, 250))
        d.rounded_rectangle((26, yb + 22, self.SW - 110, yb + 86), 32, fill=(240, 238, 238, 255))
        if texto_barra:
            txt = texto_barra
            while self.f.getlength(txt) > self.SW - 190:
                txt = txt[1:]
            d.text((50, yb + 54), txt + ("|" if int(t * 3) % 2 else ""), font=self.f_estado.font_variant(size=32),
                   fill=(30, 30, 35), anchor="lm")
        else:
            d.text((50, yb + 54), "Mensaje", font=self.f_estado.font_variant(size=30), fill=(160, 160, 165),
                   anchor="lm")
        d.ellipse((self.SW - 90, yb + 18, self.SW - 22, yb + 86), fill=(*self.acento, 255))
        d.polygon([(self.SW - 70, yb + 36), (self.SW - 36, yb + 52), (self.SW - 70, yb + 68)], fill=(255, 255, 255))
        return scr

    def dibujar(self, img, t, golpe):
        if not self.msgs or t < self.msgs[0]["aparece"] - 2.0:
            return img
        entrada = suave((t - (self.msgs[0]["aparece"] - 2.0)) / 0.6)
        movil = self.marco.copy()
        movil.paste(self._pantalla(t), (self.BORDE, self.BORDE), self.mascara)
        ang = 2.2 * math.sin(t * 0.55)
        esc = 1 + 0.012 * golpe
        if esc != 1:
            movil = movil.resize((int(self.PW * esc), int(self.PH * esc)), Image.BILINEAR)
        movil = movil.rotate(ang, Image.BICUBIC, expand=True)
        cx = W / 2 - 10
        cy = 930 + 12 * math.sin(t * 0.8) + (1 - entrada) * 900
        img = img.convert("RGBA")
        sombra = self.sombra.rotate(ang, Image.BICUBIC, expand=True)
        img.paste((0, 0, 0, 255), (int(cx - sombra.width / 2 + 10), int(cy - sombra.height / 2 + 20)), sombra)
        img.alpha_composite(movil, (int(cx - movil.width / 2), int(cy - movil.height / 2)))
        return img.convert("RGB")


# ---------------------------------------------------------------------------------------
# 2. PANTALLA COMPLETA (tipografía cinética)
# ---------------------------------------------------------------------------------------

class Pantalla(Base):
    ANCHO = 930
    CENTRO_Y = 860

    def __init__(self, lineas, acento=(255, 120, 170), semilla=0, **_):
        self.lineas = lineas
        self.acento = acento
        self.rng = random.Random(semilla)
        self.bloques = [self._maquetar(l) for l in lineas]

    def _maquetar(self, linea):
        """Parte la frase en filas de 1-3 palabras y estira cada fila al ancho de la pantalla."""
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
            f100 = fuente(tipo, 100)
            ancho100 = f100.getlength(" ".join(textos))
            tam = _lim(100 * self.ANCHO / max(ancho100, 1), 80, 250 if not cortas else 180)
            bloque.append({"tipo": tipo, "tam": tam, "palabras": list(zip(fila, textos))})
        alto = sum(b["tam"] * 1.06 for b in bloque)
        if alto > 1150:  # demasiado alto: reducir todo
            k = 1150 / alto
            for b in bloque:
                b["tam"] *= k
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
        oscuro = 0.62 if k is not None else 0.85
        img = img.point(lambda v: int(v * oscuro))
        if k is None:
            return img
        linea = self.lineas[k]
        sig = self.lineas[k + 1].inicio if k + 1 < len(self.lineas) else 1e9
        fin_vis = min(sig - 0.02, linea.fin + 0.7)
        salida = _lim((t - (fin_vis - 0.15)) / 0.15)
        temblor = golpe * 7
        ox = math.sin(t * 53) * temblor
        oy = math.cos(t * 41) * temblor
        capa = Image.new("RGBA", (W, H))
        d = ImageDraw.Draw(capa)
        for c in self.bloques[k]:
            p = c["p"]
            if t < p.inicio - 0.04:
                continue
            prog = (t - (p.inicio - 0.04)) / 0.16
            activa = p.inicio <= t < p.fin + 0.05
            color = (*self.acento, 255) if activa else (255, 255, 255, 255)
            x, y = c["x"] + ox, c["y"] + oy - 30 * salida
            if prog < 1:  # la palabra entra grande y girada y se asienta
                esc = 1 + 0.9 * (1 - rebote(prog))
                f = c["f"]
                tmp = Image.new("RGBA", (int(c["w"] + 40), int(f.size * 1.4)))
                ImageDraw.Draw(tmp).text((20, tmp.height / 2), c["tx"], font=f, fill=color, anchor="lm",
                                         stroke_width=3, stroke_fill=(0, 0, 0, 120))
                tmp = tmp.resize((int(tmp.width * esc), int(tmp.height * esc)), Image.BILINEAR)
                tmp = tmp.rotate(c["giro"] * (1 - prog), Image.BILINEAR, expand=True)
                a = _lim(prog * 2.5)
                if a < 1:
                    tmp.putalpha(tmp.getchannel("A").point(lambda v: int(v * a)))
                capa.alpha_composite(tmp, (int(x + c["w"] / 2 - tmp.width / 2), int(y - tmp.height / 2)))
            else:
                d.text((x + 5, y + 7), c["tx"], font=c["f"], fill=(0, 0, 0, 110), anchor="lm")
                d.text((x, y), c["tx"], font=c["f"], fill=color, anchor="lm", stroke_width=3,
                       stroke_fill=(0, 0, 0, 120))
        if salida > 0:
            capa.putalpha(capa.getchannel("A").point(lambda v: int(v * (1 - salida))))
        img = img.convert("RGBA")
        img.alpha_composite(capa)
        return img.convert("RGB")


# ---------------------------------------------------------------------------------------
# 3. CÁMARA QUE VIAJA ENTRE FRASES
# ---------------------------------------------------------------------------------------

class Camara(Base):
    CENTRO = (W / 2, 900)

    def __init__(self, lineas, acento=(255, 120, 170), minusculas=True, semilla=0, **_):
        self.lineas = lineas
        self.acento = acento
        self.min = minusculas
        rng = random.Random(semilla)
        self.puntos = []
        x = y = 0.0
        for k in range(len(lineas)):
            if k:
                x += rng.choice((-1, 1)) * rng.uniform(380, 620)
                y += rng.uniform(520, 760)
            self.puntos.append((x, y, rng.uniform(-11, 11), rng.uniform(0.9, 1.15),
                                "cursiva" if k % 2 else "negra"))
        self._cache = {}

    def _capa(self, k, t):
        """Imagen de la frase k (se rehace solo cuando cambia la palabra que suena)."""
        l = self.lineas[k]
        cantadas = sum(t >= p.inicio for p in l.palabras)
        activa = next((j for j, p in enumerate(l.palabras) if p.inicio <= t < p.fin + 0.05), -1)
        clave = (k, cantadas, activa)
        if clave in self._cache:
            return self._cache[clave]
        tipo = self.puntos[k][4]
        f = fuente(tipo, 104 if tipo == "negra" else 118)
        txt = [(p.texto.upper() if tipo == "negra" else (p.texto.lower() if self.min else p.texto))
               for p in l.palabras]
        esp = f.getlength(" ")
        filas, fila, ancho = [], [], 0
        for j, tx in enumerate(txt):
            w = f.getlength(tx)
            if fila and ancho + esp + w > 860:
                filas.append((fila, ancho))
                fila, ancho = [], 0
            ancho += (esp if fila else 0) + w
            fila.append((j, tx, w))
        filas.append((fila, ancho))
        alto_f = f.size * 1.12
        img = Image.new("RGBA", (int(max(a for _, a in filas) + 80), int(alto_f * len(filas) + 60)))
        d = ImageDraw.Draw(img)
        y = 30 + alto_f / 2
        for fila, ancho in filas:
            x = (img.width - ancho) / 2
            for j, tx, w in fila:
                p = l.palabras[j]
                if j == activa:
                    c = (*self.acento, 255)
                elif t >= p.inicio:
                    c = (255, 255, 255, 255)
                else:
                    c = (255, 255, 255, 80)
                d.text((x + 4, y + 6), tx, font=f, fill=(0, 0, 0, 90 if t >= p.inicio else 30), anchor="lm")
                d.text((x, y), tx, font=f, fill=c, anchor="lm", stroke_width=2, stroke_fill=(0, 0, 0, c[3] // 3))
                x += w + esp
            y += alto_f
        if len(self._cache) > 40:
            self._cache.clear()
        self._cache[clave] = img
        return img

    def camara(self, t):
        """Posición (x, y), giro y zoom de la cámara en el instante t."""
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
            esc *= 1 - 0.18 * math.sin(math.pi * s)  # se aleja un poco a mitad del viaje
        if t < L[0].inicio:  # al principio, la cámara llega desde abajo
            s = suave((t - (L[0].inicio - 1.2)) / 1.2)
            y -= (1 - s) * 500
        x += 18 * math.sin(t * 0.7)
        y += 14 * math.cos(t * 0.5)
        return x, y, giro * 0.75, esc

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
        img = img.point(lambda v: int(v * 0.8)).convert("RGBA")
        k_act = linea_activa(self.lineas, t, antes=0.6, despues=99)
        for k, (px, py, giro, esc, _) in enumerate(self.puntos):
            if k_act is not None and not (k_act - 2 <= k <= k_act + 1):
                continue
            if t < self.lineas[k].inicio - 1.5:
                continue
            # del "mundo" a la pantalla
            dx, dy = (px - cx) * zoom, (py - cy) * zoom
            sx = self.CENTRO[0] + dx * math.cos(rad) + dy * math.sin(rad)
            sy = self.CENTRO[1] - dx * math.sin(rad) + dy * math.cos(rad)
            if not (-700 < sx < W + 700 and -700 < sy < H + 700):
                continue
            capa = self._capa(k, t)
            e = zoom * esc
            capa = capa.resize((max(1, int(capa.width * e)), max(1, int(capa.height * e))), Image.BILINEAR)
            capa = capa.rotate(giro - giro_cam, Image.BICUBIC, expand=True)
            vieja = k_act is not None and k < k_act
            if vieja:
                capa.putalpha(capa.getchannel("A").point(lambda v: int(v * 0.35)))
            img.alpha_composite(capa, (int(sx - capa.width / 2), int(sy - capa.height / 2)))
        return img.convert("RGB")


MODOS = {"chat": Chat, "pantalla": Pantalla, "camara": Camara}


def crear(modo, lineas, **opciones):
    if modo == "aleatorio":
        modo = random.Random(opciones.get("semilla", 0)).choice(list(MODOS))
    clase = MODOS.get(modo)
    return clase(lineas, **opciones) if clase else None
