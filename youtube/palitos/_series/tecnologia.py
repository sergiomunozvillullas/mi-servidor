"""Genera los guiones de la serie «Tecnología por dentro» (3D explicativo, 10 vídeos de ~2 min, 1920x1080).

    python palitos/_series/tecnologia.py   -> palitos/tecnologia-por-dentro-N/{guion3d,info}.json
"""
import json
import math
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
MARCA = "TECNOLOGÍA POR DENTRO"
AZUL, AMARILLO, ROJO, VERDE, GRIS = "#2f7fe0", "#ffc81f", "#e23b2e", "#2fb85a", "#9aa1ab"


# ------------------------------------------------------------------ ayudas
def cam(pos=(0, 2.6, 9), mira=(0, 1, 0), fov=38, pos2=None, mira2=None, fov2=None, orbita=None):
    c = [{"t": 0, "pos": list(pos), "mira": list(mira), "fov": fov}]
    if orbita:
        c[0]["orbita"] = orbita
    if pos2 or mira2 or fov2 or orbita:
        c.append({"t": 1, "pos": list(pos2 or pos), "mira": list(mira2 or mira), "fov": fov2 or fov})
    return c


def esc(texto, objetos=None, camara=None, seccion=None, mundo="estudio", **extra):
    e = {"texto": texto, "mundo": mundo, "objetos": objetos or [], "camara": camara or cam()}
    if seccion:
        e["seccion"] = {"n": str(seccion[0]), "t": seccion[1]}
    e.update(extra)
    return e


def portada(texto, n, titulo, subtitulo):
    return {"texto": texto, "mundo": "vacio", "tarjeta": {"tipo": "portada", "antetitulo": f"{MARCA} · {n}", "titulo": titulo, "subtitulo": subtitulo}}


def dato(texto, grande, pequeno, en=None, icono=None, objetos=None, camara=None, seccion=None, mundo="estudio", **kw):
    tj = {"tipo": "dato", "grande": grande, "pequeno": pequeno, "encima": True}
    if en:
        tj["en"] = en
    if icono:
        tj["icono"] = icono
    return esc(texto, objetos, camara or cam((2.2, 2.4, 9), (2.6, 1, 0)), seccion, mundo, tarjeta=tj, **kw)


def lista(texto, titulo, items, color="azul", objetos=None, camara=None, seccion=None, mundo="estudio", **kw):
    tj = {"tipo": "lista", "titulo": titulo, "color": color, "encima": True,
          "items": [{"texto": t, "en": e} if isinstance((t, e), tuple) else t for t, e in items]}
    return esc(texto, objetos, camara or cam((2.2, 2.4, 9), (2.6, 1, 0)), seccion, mundo, tarjeta=tj, **kw)


def token(txt, x, y=1.2, color=AZUL, aparece=None, z=0, ancho=None, **kw):
    w = ancho or max(0.85, 0.24 * len(txt) + 0.5)
    caja = {"tipo": "caja", "tam": [w, 0.8, 0.5], "color": color, "redondo": True, "pos": [x, y - 0.4, z], **kw}
    letras = {"tipo": "texto3d", "texto": txt, "color": "#ffffff", "alto": 0.5, "ancho": w * 0.9, "pos": [x, y, z + 0.27], **kw}
    if aparece is not None:
        caja["aparece"] = letras["aparece"] = aparece
    return [caja, letras]


def letrero(txt, x, y, z=0, color="#15171c", ancho=3, aparece=None, tam=130, **kw):
    d = {"tipo": "texto3d", "texto": txt, "color": color, "ancho": ancho, "alto": round(0.6 * tam / 130, 2), "pos": [x, y, z], **kw}
    if aparece is not None:
        d["aparece"] = aparece
    return d


def persona(x, z=0, **kw):
    return {"tipo": "persona", "pos": [x, 0, z], "camisa": kw.pop("camisa", AZUL), "pantalon": "#2d3446", **kw}


def arco_esfera(lat1, lon1, lat2, lon2, r=3.03, n=24, alto=0.0):
    """Puntos de un cable sobre una esfera (de lat/lon a lat/lon, en grados)."""
    def v(lat, lon):
        la, lo = math.radians(lat), math.radians(lon)
        return [math.cos(la) * math.sin(lo), math.sin(la), math.cos(la) * math.cos(lo)]
    a, b = v(lat1, lon1), v(lat2, lon2)
    pts = []
    for i in range(n + 1):
        u = i / n
        p = [a[k] * (1 - u) + b[k] * u for k in range(3)]
        m = math.sqrt(sum(x * x for x in p)) or 1
        rr = r + alto * math.sin(math.pi * u)
        pts.append([round(x / m * rr, 3) for x in p])
    return pts


def cierre(texto, siguiente):
    return {"texto": texto, "mundo": "vacio", "tarjeta": {"tipo": "portada", "antetitulo": "PRÓXIMO VÍDEO", "titulo": siguiente, "subtitulo": "Suscríbete para no perdértelo"}}


VIDEOS = []

# ================================================================== 1. ChatGPT
VIDEOS.append(dict(
    titulo="¿Cómo funciona ChatGPT?", sub="La IA que escribe, explicada en 2 minutos",
    descripcion="Cómo funciona por dentro una IA como ChatGPT: tokens, predicción de la siguiente palabra, redes neuronales, entrenamiento, atención y alucinaciones.",
    fuentes=["Vaswani et al. (2017) – Attention Is All You Need https://arxiv.org/abs/1706.03762",
             "Brown et al. (2020) – Language Models are Few-Shot Learners (GPT-3, 175.000 millones de parámetros) https://arxiv.org/abs/2005.14165",
             "Ouyang et al. (2022) – Training language models to follow instructions with human feedback https://arxiv.org/abs/2203.02155"],
    escenas=[
        portada("Cada semana, cientos de millones de personas hablan con *ChatGPT*. Pero ¿qué pasa de verdad cuando le escribes algo?", 1, "¿Cómo funciona ChatGPT?", "La IA que escribe, explicada en 2 minutos"),
        esc("Lo primero: no lee palabras como tú. Trocea tu frase en *tokens*, que son trozos de palabra.",
            token("¿Qué", -3.2, aparece="@trocea") + token("es", -1.5, aparece="@trocea") + token("increí", 0.4, color=AMARILLO, aparece="@tokens") + token("ble", 2.3, color=AMARILLO, aparece="@tokens") + token("?", 3.6, aparece="@tokens"),
            cam((0, 1.6, 8), (0, 0.9, 0), 40, (0, 1.4, 7)), seccion=(1, "Los tokens")),
        esc("Y cada token se convierte en una lista de *números*, porque un ordenador solo sabe hacer cuentas con números.",
            token("increí", -2.5, color=AMARILLO) + [{"tipo": "flecha", "desde": [-1.2, 0.8, 0], "hasta": [0.3, 0.8, 0], "color": GRIS, "aparece": "@lista"},
                                                    letrero("[0.12, -0.83, 0.47, …]", 2.6, 0.8, ancho=4.6, color=AZUL, aparece="@números")],
            cam((0, 1.4, 7.5), (0, 0.8, 0), 40), seccion=(1, "Los tokens")),
        esc("Y aquí está el truco. El modelo, en el fondo, solo hace una cosa: _adivinar_ cuál es el *siguiente token*.",
            token("El", -3.6) + token("cielo", -2.0) + token("es", -0.4) + [{"tipo": "caja", "tam": [1.6, 0.8, 0.5], "color": "#ffffff", "redondo": True, "pos": [1.4, 0.8, 0], "late": [0.06, 5], "aparece": "@adivinar"},
                                                                         letrero("?", 1.4, 1.2, z=0.27, ancho=1.2, color=AZUL, aparece="@adivinar")],
            cam((0, 1.6, 8.5), (-0.6, 0.9, 0), 40), seccion=(2, "Adivinar")),
        esc("Calcula una probabilidad para cada opción. Por ejemplo: azul, muy probable. Gris, menos. Y elige una de las más probables.",
            [{"tipo": "caja", "tam": [1, 2.6, 0.6], "color": AZUL, "redondo": True, "pos": [-2.4, 0, 0], "aparece": "@azul"}, letrero("azul", -2.4, 0.3, z=0.45, ancho=1.0, color="#ffffff", aparece="@azul"),
             {"tipo": "caja", "tam": [1, 0.9, 0.6], "color": GRIS, "redondo": True, "pos": [0, 0, 0], "aparece": "@gris"}, letrero("gris", 0, 1.3, z=0.1, ancho=1.0, aparece="@gris"),
             {"tipo": "caja", "tam": [1, 0.5, 0.6], "color": GRIS, "redondo": True, "pos": [2.4, 0, 0], "aparece": "@menos"}, letrero("bonito", 2.4, 0.9, z=0.1, ancho=1.3, aparece="@menos")],
            cam((0, 1.8, 9), (0, 0.9, 0), 40), seccion=(2, "Adivinar"), rotulos=[{"texto": "ejemplo", "x": 0.5, "y": 0.14, "tam": 40, "fuente": "inter", "color": "#15171c", "fondo": "#ffffff", "t": 0.05}]),
        esc("Añade esa palabra a la frase y vuelve a empezar. Token a token, así escribe toda la respuesta.",
            token("El", -4.2) + token("cielo", -2.6) + token("es", -1.0) + token("azul", 0.6, color=AMARILLO, aparece=0.1) + token("y", 2.1, color=AMARILLO, aparece="@vuelve") + token("hoy", 3.5, color=AMARILLO, aparece="@token"),
            cam((0, 1.6, 9), (0, 0.9, 0), 40, (0.6, 1.6, 8.5)), seccion=(2, "Adivinar")),
        esc("Para adivinar usa una *red neuronal*: capas y capas de números conectados entre sí.",
            [{"tipo": "red", "capas": [4, 6, 6, 6, 3], "pos": [0, 1.4, 0], "color": AZUL, "lineas": "#9aa6bd"}],
            cam((0, 1.6, 11), (0, 1.3, 0), 40, (2.5, 1.8, 9.5), orbita=None), seccion=(3, "La red neuronal")),
        dato("GPT tres, de dos mil veinte, ya tenía *ciento setenta y cinco mil millones* de parámetros: los botones que se ajustan al aprender.",
             "175.000 M", "parámetros de GPT-3 (2020)", en="parámetros",
             objetos=[{"tipo": "red", "capas": [3, 5, 5, 3], "pos": [-0.5, 1.4, 0], "color": AZUL}], camara=cam((2.2, 1.6, 10), (2.4, 1.3, 0)), seccion=(3, "La red neuronal")),
        esc("¿Cómo aprendió? Leyendo una cantidad gigantesca de texto: webs, libros, código. Cada vez que fallaba al adivinar, se ajustaba un poquito.",
            [{"tipo": "caja", "tam": [0.9, 1.2, 0.25], "color": c, "redondo": True, "pos": [-4.2 + i * 0.35, 0, -0.4 + (i % 2) * 0.3], "rot": [0, 10 * i, 0]} for i, c in enumerate([ROJO, AZUL, VERDE, AMARILLO])] +
            [{"tipo": "flujo", "puntos": [[-3, 0.8, 0], [-1.2, 1.3, 0], [0.8, 1.3, 0]], "color": AMARILLO, "cuantas": 12, "velocidad": 0.5, "aparece": "@leyendo"},
             {"tipo": "red", "capas": [3, 4, 4, 2], "sep": 1.2, "pos": [2.6, 1.3, 0], "color": AZUL}],
            cam((0, 2, 9.5), (0, 1, 0), 40), seccion=(4, "El entrenamiento")),
        esc("Después, muchas personas puntuaron sus respuestas para enseñarle a ser útil. A eso se le llama aprendizaje con *opiniones humanas*.",
            [persona(-2.8, pose="explicar", rot=[0, 30, 0], camisa=VERDE), persona(-1.2, pose="senalar", rot=[0, 20, 0], camisa=ROJO),
             {"tipo": "caja", "tam": [2.6, 1.6, 0.2], "color": "#ffffff", "redondo": True, "pos": [2.2, 1.0, 0]},
             letrero("👍  👎", 2.2, 1.85, z=0.12, ancho=2.4, aparece="@puntuaron")],
            cam((0, 2, 9), (0, 1.1, 0), 40), seccion=(4, "El entrenamiento")),
        esc("La pieza clave se inventó en dos mil diecisiete y se llama *atención*: cada palabra mira a las demás para entender el contexto.",
            token("me", -4.0) + token("siento", -2.4) + token("en", -0.8) + token("el", 0.5) + token("banco", 2.2, color=AMARILLO) +
            [{"tipo": "cable", "puntos": [[2.2, 1.6, 0], [0, 3.0, 0], [-2.4, 1.6, 0]], "color": AMARILLO, "grosor": 0.05, "aparece": "@mira"}],
            cam((0, 2, 9.5), (-0.6, 1.2, 0), 40), seccion=(5, "La atención")),
        esc("Así sabe que este *banco* es para sentarse y no para guardar dinero: por las palabras de alrededor.",
            token("banco", 0, color=AMARILLO) + [{"tipo": "caja", "tam": [2.4, 0.15, 0.7], "color": "#8a6a45", "pos": [-3, 0.5, 0], "aparece": "@sentarse"},
                                                {"tipo": "cilindro", "radio": 0.08, "alto": 0.5, "color": "#5a4632", "pos": [-3.9, 0, 0], "aparece": "@sentarse"},
                                                {"tipo": "cilindro", "radio": 0.08, "alto": 0.5, "color": "#5a4632", "pos": [-2.1, 0, 0], "aparece": "@sentarse"},
                                                {"tipo": "edificio", "ancho": 1.6, "alto": 2.2, "fondo": 1.2, "color": "#c9ced6", "pos": [3, 0, -0.5], "aparece": "@dinero", "desaparece": 0.85},
                                                {"tipo": "texto3d", "texto": "✕", "color": ROJO, "ancho": 2.5, "tamLetra": 220, "pos": [3, 1.2, 0.4], "aparece": 0.8}],
            cam((0, 2, 9.5), (0, 0.9, 0), 40), seccion=(5, "La atención")),
        esc("Por eso a veces se inventa cosas con total seguridad: no busca la verdad, busca la frase más _probable_. Se llama *alucinación*.",
            [{"tipo": "caja", "tam": [4.2, 2.2, 0.2], "color": "#ffffff", "redondo": True, "pos": [0, 0.6, 0]},
             letrero("“La Luna es de queso”", 0, 1.9, z=0.12, ancho=3.9, color="#15171c", aparece=0.1),
             {"tipo": "texto3d", "texto": "⚠", "color": ROJO, "ancho": 2, "tamLetra": 220, "pos": [2.6, 3.1, 0.2], "aparece": "@alucinación", "late": [0.08, 6]}],
            cam((0, 2, 8), (0, 1.5, 0), 40), seccion=(6, "Alucinaciones")),
        esc("Y todo esto funciona en *centros de datos* gigantes, llenos de chips especiales llamados GPU.",
            [{"tipo": "servidor", "pos": [x, 0, z]} for x in (-3, -1.5, 0, 1.5, 3) for z in (-1.5, 1.5)],
            cam((7, 4, 9), (0, 1, 0), 40, (5, 3, 6)), seccion=(7, "Dónde vive")),
        lista("En resumen: trocea tu frase en tokens, adivina el siguiente una y otra vez, lo aprendió leyendo muchísimo, y por eso a veces se inventa cosas.",
              "EN RESUMEN", [("Trocea en tokens", "tokens"), ("Adivina el siguiente", "adivina"), ("Aprendió leyendo", "leyendo"), ("A veces se inventa cosas", "inventa")],
              objetos=[{"tipo": "red", "capas": [3, 5, 5, 3], "pos": [-0.5, 1.4, 0], "color": AZUL}], camara=cam((2.2, 1.6, 10), (2.4, 1.3, 0))),
        cierre("Así que, cuando te conteste, recuerda: está adivinando palabra a palabra, muy, muy bien. En el próximo vídeo: cómo sabe tu móvil dónde estás.", "¿Cómo sabe tu móvil dónde estás?"),
    ]))

# ================================================================== 2. GPS
SATS = [{"tipo": "satelite", "pos": [round(6 * math.cos(a), 2), round(2.5 * math.sin(a * 2), 2), round(6 * math.sin(a), 2)], "rot": [0, -math.degrees(a), 20], "esc": 0.6, "flota": 0.1, "fase": a}
        for a in [k * 2 * math.pi / 6 for k in range(6)]]
VIDEOS.append(dict(
    titulo="¿Cómo sabe tu móvil dónde estás?", sub="El GPS por dentro (y por qué necesita a Einstein)",
    descripcion="Cómo funciona el GPS: 31 satélites a unos 20.000 km, relojes atómicos, la distancia por el tiempo que tarda la señal, cuatro satélites y la corrección de la relatividad.",
    fuentes=["GPS.gov – Space segment https://www.gps.gov/systems/gps/space/",
             "GPS.gov – GPS accuracy https://www.gps.gov/systems/gps/performance/accuracy/",
             "Wikipedia – Global Positioning System (relatividad: 38 µs/día, ~10 km/día de error) https://en.wikipedia.org/wiki/Global_Positioning_System"],
    escenas=[
        portada("Abres el mapa y, en un segundo, sabe dónde estás. Incluso sin internet. ¿Cómo lo hace?", 2, "¿Cómo sabe tu móvil dónde estás?", "El GPS por dentro (y por qué necesita a Einstein)"),
        esc("Sobre tu cabeza giran unos *treinta y un* satélites GPS, a unos *veinte mil kilómetros* de altura.",
            [{"tipo": "planeta", "tierra": True, "radio": 3, "gira": 8, "atmosfera": "#7fc4ff"}] + SATS,
            cam((0, 4, 16), (0, 0, 0), 40, orbita=50), seccion=(1, "Los satélites"), mundo="espacio"),
        esc("Cada uno lleva *relojes atómicos* y emite sin parar el mismo mensaje: quién soy, y qué hora es exactamente.",
            [{"tipo": "satelite", "pos": [0, 1.2, 0], "rot": [10, 30, 10], "gira": 10, "etiqueta": "Reloj atómico", "etiquetaT": "@atómicos", "etiquetaClase": "acento", "etiquetaPos": [0, 1.2, 0]},
             {"tipo": "ondas", "pos": [0, 1.2, 0], "color": AMARILLO, "radio": 3.5, "aparece": "@emite"}],
            cam((0, 1.6, 6), (0, 1.2, 0), 40, (1.5, 1.8, 5)), seccion=(1, "Los satélites"), mundo="espacio"),
        esc("Tu móvil solo escucha. La señal viaja a la *velocidad de la luz*, así que el retraso le dice a qué distancia está cada satélite.",
            [{"tipo": "satelite", "pos": [-4, 3.5, -2], "rot": [10, 30, 10], "esc": 0.7}, {"tipo": "telefono", "pos": [3, 0.9, 0], "rot": [0, -30, 0]},
             {"tipo": "flujo", "puntos": [[-4, 3.3, -2], [3, 1.2, 0]], "color": AMARILLO, "cuantas": 10, "velocidad": 0.8, "carril": AMARILLO},
             letrero("distancia = tiempo × velocidad de la luz", 0, -0.3, ancho=7, color="#15171c", aparece="@retraso")],
            cam((0, 2, 11), (0, 1.4, 0), 40), seccion=(2, "Medir distancias")),
        esc("Con *un* satélite, solo sabes que estás en algún punto de una esfera. Con *dos*, en un círculo. Con *tres*, en un solo punto.",
            [{"tipo": "esfera", "radio": 2.4, "color": AZUL, "op": 0.22, "pos": [-1.2, 1.5, 0], "aparece": "@un"},
             {"tipo": "esfera", "radio": 2.4, "color": ROJO, "op": 0.22, "pos": [1.2, 1.5, 0], "aparece": "@dos"},
             {"tipo": "esfera", "radio": 2.4, "color": VERDE, "op": 0.22, "pos": [0, 3.3, -0.6], "aparece": "@tres"},
             {"tipo": "esfera", "radio": 0.18, "color": AMARILLO, "brillo": 1, "pos": [0, 1.25, 1.75], "aparece": "@punto", "late": [0.2, 8]}],
            cam((0, 3, 11), (0, 1.8, 0), 40, orbita=30), seccion=(3, "Trilateración")),
        dato("Pero hace falta un *cuarto* satélite: tu móvil no tiene reloj atómico, y ese cuarto sirve para corregir su hora.",
             "4", "satélites como mínimo", en="cuarto", objetos=SATS[:4] + [{"tipo": "telefono", "pos": [0, 0, 0], "rot": [-60, 0, 0], "esc": 1.3}],
             camara=cam((3, 5, 14), (3.4, 0.5, 0)), seccion=(3, "Trilateración"), mundo="espacio"),
        esc("Y aquí entra *Einstein*. Allí arriba la gravedad es menor y el tiempo pasa algo más rápido. Pero como van tan deprisa, también va algo más lento.",
            [{"tipo": "planeta", "tierra": True, "radio": 3, "gira": 8}, {"tipo": "satelite", "pos": [5, 2, 0], "esc": 0.7, "etiqueta": "+45 µs / día por la gravedad", "etiquetaT": "@rápido", "etiquetaClase": "acento", "etiquetaPos": [0, 1.4, 0]},
             {"tipo": "vacio", "pos": [5, 0.6, 0], "etiqueta": "−7 µs / día por la velocidad", "etiquetaT": "@lento", "etiquetaClase": "azul"}],
            cam((2, 2, 13), (2, 0.8, 0), 40), seccion=(4, "Einstein"), mundo="espacio"),
        dato("El resultado: sus relojes adelantan unos *treinta y ocho microsegundos* al día. Sin corregirlo, el GPS se equivocaría unos _diez kilómetros_ cada día.",
             "10 km/día", "de error sin la relatividad", en="kilómetros", icono="⏱️",
             objetos=[{"tipo": "planeta", "tierra": True, "radio": 2.6, "gira": 8, "pos": [-1, 0, 0]}], camara=cam((2.6, 1, 12), (3, 0, 0)), seccion=(4, "Einstein"), mundo="espacio"),
        esc("Con todo eso, un móvil al aire libre suele situarte con un margen de unos *cinco metros*.",
            [persona(0, pose="telefono", camisa=AZUL), {"tipo": "toro", "radio": 2.2, "grosor": 0.05, "color": AMARILLO, "pos": [0, 0.05, 0], "rot": [90, 0, 0], "aparece": "@margen"}],
            cam((0, 6, 8), (0, 0.5, 0), 40, (0, 7, 6)), seccion=(5, "Precisión")),
        esc("Dentro de un edificio la señal llega muy débil. Por eso el móvil se ayuda del *wifi* y de las antenas de telefonía cercanas.",
            [{"tipo": "edificio", "ancho": 4, "alto": 4, "fondo": 4, "color": "#c9ced6", "pos": [0, 0, -1]}, {"tipo": "router", "pos": [3.4, 0.2, 1.4], "aparece": "@wifi"},
             {"tipo": "ondas", "pos": [3.4, 0.7, 1.4], "color": AZUL, "radio": 2.5, "aparece": "@wifi"}, {"tipo": "antena", "alto": 5, "pos": [-4, 0, 0], "aparece": "@antenas"}],
            cam((0, 3, 13), (0, 1.8, 0), 40), seccion=(5, "Precisión")),
        lista("En resumen: satélites que dicen la hora, distancias medidas con el tiempo, cuatro satélites, y Einstein corrigiendo los relojes.",
              "EN RESUMEN", [("Satélites que dan la hora", "satélites"), ("Tiempo = distancia", "distancias"), ("4 satélites", "cuatro"), ("Corrección de Einstein", "einstein")],
              objetos=[{"tipo": "planeta", "tierra": True, "radio": 2.6, "gira": 8, "pos": [-1, 0, 0]}] + SATS[:3], camara=cam((2.6, 1, 13), (3, 0, 0)), mundo="espacio"),
        cierre("Y todo eso pasa cada vez que abres el mapa. En el próximo vídeo: qué hace de verdad un microondas con tu comida.", "¿Cómo calienta un microondas?"),
    ]))

# ================================================================== 3. Microondas
AGUA = lambda x, y, z=0, **kw: {"tipo": "molecula", "pos": [x, y, z], "esc": 0.7, **kw}
VIDEOS.append(dict(
    titulo="¿Cómo calienta un microondas?", sub="Ondas, moléculas de agua y un dulce derretido",
    descripcion="Cómo funciona un microondas: el magnetrón, ondas de 2,45 GHz que hacen girar las moléculas de agua, el plato giratorio, la rejilla de la puerta y por qué no hace la comida radiactiva.",
    fuentes=["FDA – Microwave Oven Radiation https://www.fda.gov/radiation-emitting-products/resources-you-radiation-emitting-products/microwave-oven-radiation",
             "IEEE Spectrum – A History of the Microwave Oven https://spectrum.ieee.org/a-history-of-the-microwave-oven"],
    escenas=[
        portada("Calienta la sopa en dos minutos, sin fuego. Y el plato, casi frío. ¿Qué hace exactamente un *microondas*?", 3, "¿Cómo calienta un microondas?", "Ondas, moléculas de agua y un dulce derretido"),
        esc("Dentro hay una pieza llamada *magnetrón*, que fabrica ondas de radio muy potentes: las microondas.",
            [{"tipo": "microondas", "pos": [0, 0, 0], "op": 1}, {"tipo": "caja", "tam": [0.6, 0.6, 0.6], "color": "#c97a3a", "metal": 0.6, "pos": [1.05, 1.5, 1.2], "apoyado": False, "etiqueta": "Magnetrón", "etiquetaT": "@magnetrón", "etiquetaClase": "acento", "etiquetaPos": [0, 0.7, 0], "aparece": "@magnetrón"},
             {"tipo": "ondas", "pos": [1.05, 1.5, 1.4], "color": AMARILLO, "radio": 2, "aparece": "@ondas", "arco": 120}],
            cam((2.5, 3, 7), (0.3, 1, 0), 40, (1.5, 2.6, 5.5)), seccion=(1, "El magnetrón")),
        dato("Estas ondas oscilan unos *dos mil cuatrocientos cincuenta millones* de veces por segundo: dos coma cuatro cinco gigahercios.",
             "2,45 GHz", "2.450 millones de oscilaciones por segundo", en="millones", objetos=[{"tipo": "microondas", "pos": [-0.6, 0, 0]}], camara=cam((2.2, 2.4, 9), (2.6, 1, 0)), seccion=(1, "El magnetrón")),
        esc("Las moléculas de *agua* de la comida son como pequeños imanes eléctricos: un lado positivo y otro negativo.",
            [AGUA(0, 1.4, 0, esc=1.6, etiqueta="−", etiquetaT=0.4, etiquetaClase="azul", etiquetaPos=[0, 1.2, 0]),
             {"tipo": "vacio", "pos": [-0.8, 0.5, 0], "etiqueta": "+", "etiquetaT": "@positivo", "etiquetaClase": "rojo"}, {"tipo": "vacio", "pos": [0.8, 0.5, 0], "etiqueta": "+", "etiquetaT": "@positivo", "etiquetaClase": "rojo"}],
            cam((0, 1.6, 5), (0, 1.2, 0), 40, (0.6, 1.7, 4.5)), seccion=(2, "Moléculas que bailan")),
        esc("La onda las obliga a girar adelante y atrás miles de millones de veces por segundo. Ese meneo, al rozar unas con otras, es *calor*.",
            [AGUA(x, y, z, gira=900 + 37 * k) for k, (x, y, z) in enumerate([(-2, 0.8, 0), (-0.6, 1.6, -0.5), (0.8, 0.7, 0.3), (2.1, 1.5, -0.2), (-1.4, 2.4, 0.2), (0.6, 2.6, -0.4), (2.2, 2.6, 0.4)])] +
            [{"tipo": "ondas", "pos": [0, 1.6, -1.5], "color": ROJO, "radio": 4, "aparece": "@calor", "op": 0.5}],
            cam((0, 1.8, 7), (0, 1.6, 0), 40), seccion=(2, "Moléculas que bailan")),
        esc("Se descubrió por accidente: en mil novecientos cuarenta y cinco, el ingeniero *Percy Spencer* trabajaba con radares y notó que el dulce que llevaba en el bolsillo se había _derretido_.",
            [persona(-1, pose="sorpresa", camisa="#e9ebee"), {"tipo": "caja", "tam": [2, 1.6, 1.6], "color": "#7a8290", "metal": 0.4, "pos": [2.2, 0, -0.5], "etiqueta": "Radar", "etiquetaClase": "azul", "etiquetaPos": [0, 2.2, 0]},
             {"tipo": "caja", "tam": [0.5, 0.15, 0.25], "color": "#5a3b26", "pos": [-0.55, 1.15, 0.3], "apoyado": False, "aparece": "@dulce", "etiqueta": "¡Derretido!", "etiquetaClase": "rojo", "etiquetaT": "@derretido"}],
            cam((0.5, 1.8, 6.5), (0.4, 1.1, 0), 40), seccion=(3, "Un accidente")),
        esc("Dentro, las ondas rebotan en las paredes de metal y forman zonas que calientan mucho y zonas que casi no. Por eso el plato *gira*: para que la comida pase por todas.",
            [{"tipo": "cilindro", "radio": 1.6, "alto": 0.1, "color": "#e9ebee", "pos": [0, 0, 0], "gira": 40},
             {"tipo": "cilindro", "radio": 0.6, "alto": 0.5, "color": "#e2533a", "pos": [0.6, 0.1, 0], "gira": 40},
             {"tipo": "esfera", "radio": 0.35, "color": ROJO, "op": 0.6, "pos": [-0.9, 0.8, 0.6], "late": [0.2, 5]}, {"tipo": "esfera", "radio": 0.35, "color": AZUL, "op": 0.5, "pos": [0.9, 0.8, -0.6], "late": [0.2, 5]}],
            cam((0, 4, 5), (0, 0.3, 0), 40, orbita=30), seccion=(4, "El plato giratorio")),
        esc("¿Y por qué no se escapan? La puerta lleva una rejilla de metal con agujeros mucho más pequeños que la onda, que mide unos *doce centímetros*. La luz pasa; las microondas, no.",
            [{"tipo": "caja", "tam": [3, 2, 0.1], "color": "#20252c", "pos": [0, 0, 0]}] +
            [{"tipo": "esfera", "radio": 0.05, "color": "#5a6270", "pos": [round(-1.3 + i * 0.2, 2), round(0.2 + j * 0.2, 2), 0.06]} for i in range(14) for j in range(9)] +
            [{"tipo": "ondas", "pos": [0, 1, -0.5], "color": AMARILLO, "radio": 1.4, "aparece": "@onda", "plano": None},
             letrero("onda ≈ 12 cm", 0, 2.5, ancho=3, color="#15171c", aparece="@centímetros")],
            cam((0, 1.2, 4.5), (0, 1, 0), 40), seccion=(5, "La puerta")),
        esc("Los metales con puntas, como un tenedor, concentran la carga eléctrica y pueden hacer _chispas_. Por eso no se meten.",
            [{"tipo": "caja", "tam": [0.25, 0.08, 2.2], "color": "#c9ced6", "metal": 0.9, "rugoso": 0.2, "pos": [0, 0.3, 0], "rot": [0, 30, 0]},
             {"tipo": "esfera", "radio": 0.12, "color": AMARILLO, "brillo": 2, "pos": [0.55, 0.4, -0.95], "aparece": "@chispas", "late": [0.8, 25]},
             {"tipo": "esfera", "radio": 0.08, "color": "#ffffff", "brillo": 2, "pos": [0.45, 0.45, -0.85], "aparece": "@chispas", "late": [0.8, 31]}],
            cam((1.5, 1.8, 3.5), (0.2, 0.4, -0.3), 40), seccion=(6, "Ojo con el metal")),
        esc("Y no: no hace la comida _radiactiva_. Las microondas solo la calientan, y al apagarse no queda nada dentro.",
            [{"tipo": "microondas", "pos": [0, 0, 0]}, {"tipo": "texto3d", "texto": "☢ ✕", "color": ROJO, "ancho": 3, "tamLetra": 200, "pos": [0, 2.6, 1], "aparece": "@radiactiva"}],
            cam((0, 2.4, 7.5), (0, 1.2, 0), 40), seccion=(7, "Un mito")),
        lista("En resumen: el magnetrón crea las ondas, el agua de la comida gira y se calienta, el plato reparte el calor y la rejilla de la puerta las mantiene dentro.",
              "EN RESUMEN", [("El magnetrón crea las ondas", "magnetrón"), ("El agua gira y se calienta", "gira"), ("El plato reparte el calor", "plato"), ("La rejilla las encierra", "rejilla")],
              objetos=[{"tipo": "microondas", "pos": [-0.6, 0, 0]}]),
        cierre("Ahora ya sabes qué pasa en esos dos minutos. En el próximo vídeo: por dónde viaja internet de verdad. Spoiler: por el fondo del mar.", "¿Por dónde viaja internet?"),
    ]))

# ================================================================== 4. Internet bajo el mar
CABLES = [arco_esfera(*c, alto=0.0) for c in [(40, -74, 50, -5), (35, -120, 35, 140), (-23, -43, 38, -9), (1, 104, 22, 114), (51, 0, 40, -74), (-34, 151, 35, -120), (30, 32, 1, 104)]]
TIERRA_CABLES = [{"tipo": "planeta", "tierra": True, "radio": 3, "gira": 0}] + [{"tipo": "cable", "puntos": pts, "color": AMARILLO, "grosor": 0.025, "aparece": round(0.1 + i * 0.06, 2)} for i, pts in enumerate(CABLES)]
VIDEOS.append(dict(
    titulo="¿Por dónde viaja internet?", sub="Cables en el fondo del mar, luz y paquetes",
    descripcion="Cómo viaja internet entre continentes: cables submarinos de fibra óptica (más del 99 % del tráfico internacional), datos como pulsos de luz, paquetes, routers y centros de datos.",
    fuentes=["TeleGeography – Do submarine cables account for over 99% of intercontinental data traffic? https://blog.telegeography.com/2023-mythbusting-part-3",
             "Internet Society (2025) – Enhancing the resilience of submarine internet infrastructure https://www.internetsociety.org/resources/policybriefs/2025/enhancing-the-resilience-of-submarine-internet-infrastructure/",
             "TeleGeography – Submarine Cable Map https://www.submarinecablemap.com/"],
    escenas=[
        portada("Cuando ves un vídeo grabado en otro continente, ¿crees que te llega por satélite? Casi nunca. Viaja por el *fondo del mar*.", 4, "¿Por dónde viaja internet?", "Cables en el fondo del mar, luz y paquetes"),
        esc("Más del *noventa y nueve por ciento* de los datos que cruzan entre continentes viajan por cables submarinos.",
            TIERRA_CABLES, cam((0, 3, 11), (0, 0, 0), 40, orbita=70), seccion=(1, "Bajo el mar"), mundo="espacio"),
        dato("Hay unos *seiscientos* cables así en servicio, y juntos suman más de un millón de kilómetros.",
             "≈ 600", "cables submarinos en servicio", en="seiscientos", objetos=[dict(o, pos=[-1, 0, 0]) if o["tipo"] == "planeta" else o for o in TIERRA_CABLES[:1]] + [dict(c, puntos=[[p[0] - 1, p[1], p[2]] for p in c["puntos"]], aparece=0.1) for c in TIERRA_CABLES[1:]],
             camara=cam((2.6, 1, 12), (3, 0, 0)), seccion=(1, "Bajo el mar"), mundo="espacio"),
        esc("Por dentro son sorprendentemente finos: el corazón son fibras de *vidrio* del grosor de un pelo, protegidas por capas de cobre, acero y plástico.",
            [{"tipo": "cilindro", "radio": r, "alto": h, "color": c, "pos": [0, 0, 0], "rot": [0, 0, 90], "apoyado": False, "metal": m,
              "etiqueta": et, "etiquetaT": t, "etiquetaPos": [-(h / 2) + 0.3, r + 0.4, 0], "etiquetaClase": cl}
             for r, h, c, m, et, t, cl in [(1.2, 2.0, "#2a2d34", 0.1, "Plástico", "@plástico", ""), (0.95, 3.0, "#9aa1ab", 0.7, "Acero", "@acero", ""),
                                           (0.6, 4.0, "#c97a3a", 0.8, "Cobre", "@cobre", ""), (0.25, 5.0, "#bfe6ff", 0.1, "Fibras de vidrio", "@vidrio", "acento")]],
            cam((2, 2.2, 7), (-0.5, 0, 0), 40, (3, 1.6, 6)), seccion=(2, "Dentro del cable")),
        esc("Los datos viajan por esas fibras como pulsos de *luz*: luz es un uno, oscuridad es un cero.",
            [{"tipo": "cilindro", "radio": 0.3, "alto": 12, "color": "#bfe6ff", "op": 0.35, "rot": [0, 0, 90], "apoyado": False, "pos": [0, 1, 0]},
             {"tipo": "flujo", "puntos": [[-6, 1, 0], [6, 1, 0]], "color": "#ffffff", "cuantas": 9, "tam": 0.2, "brillo": 2, "velocidad": 0.35},
             letrero("1  0  1  1  0  1", 0, 2.4, ancho=5, color=AZUL, aparece="@uno")],
            cam((0, 1.6, 7), (0, 1, 0), 40), seccion=(3, "Luz")),
        dato("Dentro del vidrio, la luz avanza a unos *doscientos mil kilómetros por segundo*. Cruzar el Atlántico le cuesta unas milésimas.",
             "200.000 km/s", "la luz dentro de la fibra", en="kilómetros",
             objetos=[{"tipo": "flujo", "puntos": [[-5, 1, 0], [1, 1, 0]], "color": "#ffffff", "cuantas": 6, "tam": 0.2, "brillo": 2, "velocidad": 0.5, "carril": "#bfe6ff"}], seccion=(3, "Luz")),
        esc("Tu vídeo no viaja de una pieza: se trocea en *paquetes*, cada uno con la dirección de destino, como cartas.",
            [{"tipo": "caja", "tam": [0.8, 0.6, 0.6], "color": c, "redondo": True, "pos": [-4 + i * 1.1, 0, 0], "anim": [{"t": 0.45, "pos": [-4 + i * 1.1 + 5, 0, (i % 3 - 1) * 1.2], "dur": 0.4}], "aparece": round(0.1 + i * 0.05, 2)}
             for i, c in enumerate([AZUL, AMARILLO, ROJO, VERDE, AZUL])] + [letrero("→ 142.250.184.14", 0, 2.2, ancho=4.6, color="#15171c", aparece="@dirección")],
            cam((0, 3, 9), (0.5, 0.4, 0), 40), seccion=(4, "Paquetes")),
        esc("Los *routers* van leyendo esas direcciones y envían cada paquete por el mejor camino disponible.",
            [{"tipo": "router", "pos": p, "esc": 0.8} for p in [[-4, 0, 0], [-1, 0, -2], [-1, 0, 2], [2, 0, 0], [4.5, 0, -1]]] +
            [{"tipo": "flujo", "puntos": [[-4, 0.4, 0], [-1, 0.4, -2], [2, 0.4, 0], [4.5, 0.4, -1]], "color": AMARILLO, "cuantas": 6, "carril": GRIS, "aparece": "@routers"},
             {"tipo": "flujo", "puntos": [[-4, 0.4, 0], [-1, 0.4, 2], [2, 0.4, 0]], "color": ROJO, "cuantas": 4, "carril": GRIS, "aparece": "@camino"}],
            cam((0, 6, 9), (0.3, 0, 0), 40), seccion=(4, "Paquetes")),
        esc("Y al final del viaje hay un *centro de datos*: naves enormes llenas de ordenadores que guardan las webs y los vídeos.",
            [{"tipo": "servidor", "pos": [x, 0, z]} for x in (-3, -1.5, 0, 1.5, 3) for z in (-2, 0, 2)],
            cam((8, 4, 8), (0, 1, 0), 40, (6, 3, 5)), seccion=(5, "El destino")),
        esc("¿Y qué rompe estos cables? Casi siempre, _anclas_ de barcos y redes de pesca. Por eso existen barcos que se dedican solo a repararlos.",
            [{"tipo": "barco", "pos": [0, 2, 0], "esc": 0.8}, {"tipo": "cable", "puntos": [[0, 1.6, 0], [0.4, 0.2, 0], [0.2, -1.2, 0]], "color": "#555b66", "grosor": 0.04},
             {"tipo": "cable", "puntos": [[-6, -1.2, 0], [6, -1.2, 0]], "color": AMARILLO, "grosor": 0.08, "aparece": 0.05}],
            cam((0, 1, 10), (0, 0.2, 0), 40), seccion=(6, "Averías"), cielo="#5aa7d6", mundo="vacio", suelo=False),
        lista("En resumen: casi todo internet entre continentes va por cables bajo el mar, los datos viajan como luz, troceados en paquetes, hasta un centro de datos.",
              "EN RESUMEN", [("Cables bajo el mar (+99 %)", "cables"), ("Datos = pulsos de luz", "luz"), ("Troceados en paquetes", "paquetes"), ("Hasta un centro de datos", "centro")],
              objetos=TIERRA_CABLES[:1] + TIERRA_CABLES[1:4], camara=cam((2.6, 1, 12), (3, 0, 0)), mundo="espacio"),
        cierre("La próxima vez que veas un vídeo, piensa en ese viaje bajo el océano. En el próximo: cómo sabe tu pantalla dónde la tocas.", "¿Cómo sabe tu pantalla dónde la tocas?"),
    ]))

# ================================================================== 5. Pantalla táctil
REJILLA = [{"tipo": "caja", "tam": [0.03, 0.02, 3.0], "color": AZUL, "pos": [round(-0.66 + i * 0.165, 3), 0.06, 0], "op": 0.8} for i in range(9)] + \
          [{"tipo": "caja", "tam": [1.5, 0.02, 0.03], "color": ROJO, "pos": [0, 0.07, round(-1.4 + j * 0.2, 3)], "op": 0.8} for j in range(15)]
MOVIL_PLANO = [{"tipo": "caja", "tam": [1.6, 0.1, 3.1], "color": "#1d1d1f", "redondo": True, "pos": [0, 0, 0]}]
VIDEOS.append(dict(
    titulo="¿Cómo sabe tu pantalla dónde la tocas?", sub="La rejilla invisible bajo el cristal",
    descripcion="Cómo funciona una pantalla táctil capacitiva: una rejilla de conductores transparentes, tu dedo que altera la carga, el multitáctil y por qué no funciona con guantes.",
    fuentes=["Wikipedia – Touchscreen (capacitive sensing) https://en.wikipedia.org/wiki/Touchscreen",
             "Explain That Stuff – How touchscreens work https://www.explainthatstuff.com/touchscreens.html"],
    escenas=[
        portada("Tocas la pantalla y responde al instante, justo donde has puesto el dedo. Pero si es solo un *cristal*, ¿cómo lo sabe?", 5, "¿Cómo sabe tu pantalla dónde la tocas?", "La rejilla invisible bajo el cristal"),
        esc("Bajo el cristal hay una rejilla invisible de líneas conductoras transparentes, en *filas* y *columnas*.",
            MOVIL_PLANO + [dict(r, aparece="@filas" if r["color"] == ROJO else "@columnas") for r in REJILLA],
            cam((0, 4.5, 3), (0, 0, 0), 40, (0.5, 3.6, 2.4)), seccion=(1, "La rejilla")),
        esc("Por esa rejilla circula una pequeña carga eléctrica que el móvil vigila sin descanso.",
            MOVIL_PLANO + REJILLA + [{"tipo": "flujo", "puntos": [[-0.66, 0.1, -1.4], [-0.66, 0.1, 1.4]], "color": AMARILLO, "cuantas": 6, "tam": 0.05, "brillo": 1.5},
                                     {"tipo": "flujo", "puntos": [[-0.75, 0.1, 0.2], [0.75, 0.1, 0.2]], "color": AMARILLO, "cuantas": 5, "tam": 0.05, "brillo": 1.5}],
            cam((0, 4.5, 3), (0, 0, 0), 40), seccion=(1, "La rejilla")),
        esc("Tu cuerpo conduce la electricidad. Al acercar el dedo, *roba* un poquito de esa carga justo en un cruce de la rejilla.",
            MOVIL_PLANO + REJILLA + [{"tipo": "cilindro", "radio": 0.16, "alto": 1.6, "color": "#e8b48a", "pos": [0.17, 2.2, 0.2], "anim": [{"t": 0.3, "pos": [0.17, 0.12, 0.2], "dur": 0.2}]},
                                     {"tipo": "ondas", "pos": [0.17, 0.1, 0.2], "color": AMARILLO, "radio": 0.6, "plano": "suelo", "aparece": "@roba"}],
            cam((2.5, 2.6, 2.5), (0, 0.4, 0), 40), seccion=(2, "Tu dedo")),
        esc("El chip mira qué fila y qué columna han cambiado... y con eso sabe el punto exacto, como en el juego de los barcos.",
            MOVIL_PLANO + REJILLA + [{"tipo": "caja", "tam": [0.06, 0.03, 3.0], "color": AMARILLO, "brillo": 1, "pos": [0.17, 0.09, 0], "aparece": "@columna", "etiqueta": "X", "etiquetaT": "@columna", "etiquetaClase": "azul", "etiquetaPos": [0, 0.3, -1.6]},
                                     {"tipo": "caja", "tam": [1.5, 0.03, 0.06], "color": AMARILLO, "brillo": 1, "pos": [0, 0.09, 0.2], "aparece": "@fila", "etiqueta": "Y", "etiquetaT": "@fila", "etiquetaClase": "rojo", "etiquetaPos": [-0.95, 0.3, 0]},
                                     {"tipo": "esfera", "radio": 0.1, "color": AMARILLO, "brillo": 2, "pos": [0.17, 0.12, 0.2], "aparece": "@exacto", "late": [0.3, 8]}],
            cam((0, 4.5, 2.5), (0, 0, 0.1), 40), seccion=(2, "Tu dedo")),
        esc("Repite esta medición muchísimas veces por segundo. Por eso puede seguir tu dedo cuando lo *deslizas*.",
            MOVIL_PLANO + REJILLA + [{"tipo": "esfera", "radio": 0.14, "color": AMARILLO, "brillo": 2, "pos": [-0.5, 0.12, 1.2], "anim": [{"t": 0.2, "pos": [0.5, 0.12, -1.2], "dur": 0.7}]}],
            cam((0, 4.5, 2.5), (0, 0, 0), 40), seccion=(3, "Deslizar y zoom")),
        esc("Y como mide cada cruce por separado, nota *varios dedos* a la vez. Así funciona el zoom con dos dedos.",
            MOVIL_PLANO + REJILLA + [{"tipo": "esfera", "radio": 0.14, "color": AMARILLO, "brillo": 2, "pos": [-0.1, 0.12, 0.1], "anim": [{"t": 0.3, "pos": [-0.5, 0.12, 0.9], "dur": 0.5}]},
                                     {"tipo": "esfera", "radio": 0.14, "color": ROJO, "brillo": 2, "pos": [0.1, 0.12, -0.1], "anim": [{"t": 0.3, "pos": [0.5, 0.12, -0.9], "dur": 0.5}]}],
            cam((0, 4.5, 2.5), (0, 0, 0), 40), seccion=(3, "Deslizar y zoom")),
        esc("¿Y con guantes? La lana no conduce: tu dedo deja de robar carga y la pantalla no te nota. Los guantes táctiles llevan *hilo conductor* en la punta.",
            [persona(-1, pose="telefono", camisa=ROJO), {"tipo": "esfera", "radio": 0.11, "color": "#3a5fa8", "pos": [-1.18, 1.45, 0.35], "aparece": 0.05, "etiqueta": "lana = aislante", "etiquetaT": "@lana", "etiquetaClase": "rojo"},
             {"tipo": "texto3d", "texto": "🧤", "ancho": 2, "tamLetra": 200, "pos": [1.8, 1.2, 0], "aparece": "@conductor"}],
            cam((0, 1.6, 4.5), (0, 1.2, 0), 40), seccion=(4, "Guantes y agua")),
        esc("Las gotas de agua también conducen la electricidad. Por eso, con la pantalla *mojada*, el móvil se vuelve loco.",
            MOVIL_PLANO + REJILLA + [{"tipo": "esfera", "radio": 0.09, "color": "#7fc4ff", "op": 0.8, "pos": [x, 0.12, z], "aparece": 0.15} for x, z in [(-0.3, 0.6), (0.4, -0.2), (0.1, -1), (-0.5, -0.5), (0.5, 1.1)]],
            cam((0, 4.5, 2.5), (0, 0, 0), 40), seccion=(4, "Guantes y agua")),
        lista("En resumen: una rejilla de filas y columnas con carga eléctrica; tu dedo roba un poco en un cruce; el chip calcula dónde, cientos de veces por segundo.",
              "EN RESUMEN", [("Rejilla de filas y columnas", "rejilla"), ("Tu dedo roba carga", "roba"), ("El chip calcula el punto", "chip"), ("Muchas veces por segundo", "segundo")],
              objetos=MOVIL_PLANO + REJILLA, camara=cam((1.7, 4.5, 2.5), (1.9, 0, 0))),
        cierre("Cada toque, una pequeña medición eléctrica. En el próximo vídeo: qué hay dentro del chip que hace todas esas cuentas.", "¿Qué hay dentro de un chip?"),
    ]))

# ================================================================== 6. Chip
VIDEOS.append(dict(
    titulo="¿Qué hay dentro de un chip?", sub="Miles de millones de interruptores diminutos",
    descripcion="Qué hay dentro de un chip: transistores que funcionan como interruptores, binario, puertas lógicas, de 2.300 transistores en 1971 a más de 19.000 millones en un móvil, y cómo se fabrican con luz.",
    fuentes=["Intel – El Intel 4004 (1971), 2.300 transistores https://www.intel.com/content/www/us/en/history/museum-story-of-intel-4004.html",
             "Apple (2023) – A17 Pro, 19.000 millones de transistores https://www.apple.com/newsroom/2023/09/apple-unveils-iphone-15-pro-and-iphone-15-pro-max/",
             "Wikipedia – Extreme ultraviolet lithography https://en.wikipedia.org/wiki/Extreme_ultraviolet_lithography"],
    escenas=[
        portada("Tu móvil tiene un chip del tamaño de una uña que hace miles de millones de cuentas por segundo. ¿Qué hay *dentro*?", 6, "¿Qué hay dentro de un chip?", "Miles de millones de interruptores diminutos"),
        esc("Si pudieras abrir uno y hacer zoom, encontrarías miles de millones de piezas iguales: los *transistores*.",
            [{"tipo": "chip", "pos": [0, 0.3, 0], "gira": 15}], cam((0, 4, 6), (0, 0.2, 0), 40, (0, 1.6, 1.6), fov2=30), seccion=(1, "El transistor")),
        esc("Un transistor es un interruptor diminuto, sin partes que se muevan. O deja pasar la corriente... o no la deja.",
            [{"tipo": "caja", "tam": [1.4, 0.8, 1], "color": "#9aa1ab", "redondo": True, "pos": [-2, 0.3, 0]}, {"tipo": "caja", "tam": [1.4, 0.8, 1], "color": "#9aa1ab", "redondo": True, "pos": [2, 0.3, 0]},
             {"tipo": "caja", "tam": [2.6, 0.5, 1], "color": AMARILLO, "redondo": True, "pos": [0, 0.45, 0], "anim": [{"t": 0.6, "pos": [0, 1.8, 0], "dur": 0.15}], "etiqueta": "Puerta", "etiquetaClase": "acento"},
             {"tipo": "flujo", "puntos": [[-2.6, 1.0, 0.6], [2.6, 1.0, 0.6]], "color": AZUL, "cuantas": 8, "desaparece": "@deja"}],
            cam((0, 2.2, 7), (0, 0.8, 0), 40), seccion=(1, "El transistor")),
        esc("Pasa corriente: *uno*. No pasa: *cero*. Con unos y ceros, el sistema binario, se puede escribir cualquier cosa.",
            [letrero("1", -2, 1.4, color=AZUL, ancho=2.5, tam=220, aparece="@uno"), letrero("0", 2, 1.4, color=ROJO, ancho=2.5, tam=220, aparece="@cero"),
             letrero("01001000 01101111 01101100 01100001", 0, -0.2, ancho=8, color="#15171c", aparece="@binario")],
            cam((0, 1.2, 7), (0, 0.8, 0), 40), seccion=(2, "Unos y ceros")),
        esc("Juntando transistores se forman *puertas lógicas*: piezas que deciden cosas como: si esto y aquello, entonces sí.",
            [{"tipo": "caja", "tam": [1.6, 1.4, 0.8], "color": AZUL, "redondo": True, "pos": [0, 0.6, 0], "etiqueta": "Y", "etiquetaClase": "azul"},
             {"tipo": "flujo", "puntos": [[-3, 1.6, 0], [-0.8, 1.6, 0]], "color": AMARILLO, "cuantas": 4}, {"tipo": "flujo", "puntos": [[-3, 0.9, 0], [-0.8, 0.9, 0]], "color": AMARILLO, "cuantas": 4},
             {"tipo": "flujo", "puntos": [[0.8, 1.3, 0], [3, 1.3, 0]], "color": VERDE, "cuantas": 4, "aparece": "@entonces"}],
            cam((0, 2, 7), (0, 1.2, 0), 40), seccion=(3, "Puertas lógicas")),
        esc("Con puertas se suman números. Y con sumas, muchísimas y muy rápido, se hace todo lo demás: fotos, juegos, vídeos.",
            [{"tipo": "caja", "tam": [0.7, 0.7, 0.7], "color": c, "redondo": True, "pos": [x, 0.3 + y, 0], "aparece": round(0.05 + k * 0.04, 2), "flota": 0.06, "fase": k}
             for k, (x, y, c) in enumerate([(-2, 0, AZUL), (-1, 0, AZUL), (0, 0, AMARILLO), (1, 0, AZUL), (2, 0, ROJO), (-1.5, 0.8, VERDE), (-0.5, 0.8, AZUL), (0.5, 0.8, AMARILLO), (1.5, 0.8, AZUL), (-1, 1.6, ROJO), (0, 1.6, AZUL), (1, 1.6, VERDE)])],
            cam((0, 2, 7.5), (0, 1, 0), 40, orbita=40), seccion=(3, "Puertas lógicas")),
        dato("El primer microprocesador, de mil novecientos setenta y uno, tenía *dos mil trescientos* transistores. El chip de un móvil de dos mil veintitrés, más de *diecinueve mil millones*.",
             "19.000 M", "transistores (A17 Pro, 2023) vs 2.300 en 1971", en="diecinueve", objetos=[{"tipo": "chip", "pos": [-0.6, 0.3, 0], "gira": 15}], seccion=(4, "Cada vez más")),
        esc("Se fabrican sobre discos de silicio muy puro, dibujando los circuitos con luz *ultravioleta extrema*, capa a capa, como una fotografía.",
            [{"tipo": "cilindro", "radio": 2.4, "alto": 0.06, "color": "#b9c2d0", "metal": 0.8, "rugoso": 0.2, "pos": [0, 0, 0], "gira": 10}] +
            [{"tipo": "caja", "tam": [0.5, 0.02, 0.5], "color": "#6b7fa8", "metal": 0.6, "pos": [round(-1.8 + i * 0.6, 2), 0.07, round(-1.8 + j * 0.6, 2)]} for i in range(7) for j in range(7) if (-1.8 + i * 0.6) ** 2 + (-1.8 + j * 0.6) ** 2 < 4.4] +
            [{"tipo": "cono", "radio": 0.8, "alto": 3, "color": "#b77cff", "op": 0.35, "brillo": 1, "pos": [0, 0.1, 0], "aparece": "@ultravioleta"}],
            cam((0, 4, 6), (0, 0, 0), 40, orbita=40), seccion=(5, "Cómo se fabrica")),
        esc("Son tan pequeños que una mota de polvo puede arruinar un chip. Por eso se fabrican en salas *ultralimpias*, con trajes de cuerpo entero.",
            [persona(-1, pose="explicar", camisa="#f2f4f7", pantalon="#f2f4f7", pelo="no", gorra="#f2f4f7"), persona(1, pose="cargar", camisa="#f2f4f7", pelo="no", gorra="#f2f4f7"),
             {"tipo": "cilindro", "radio": 0.5, "alto": 0.03, "color": "#b9c2d0", "metal": 0.8, "pos": [1, 1.25, 0.45], "apoyado": False}],
            cam((0, 1.8, 6), (0, 1.1, 0), 40), seccion=(5, "Cómo se fabrica"), cielo="#e8f0ff"),
        esc("Y cuando oigas que un chip es de *tres nanómetros*, ojo: hoy es más un nombre comercial que una medida real de nada dentro del chip.",
            [{"tipo": "chip", "pos": [0, 0.3, 0], "gira": 15, "etiqueta": "\"3 nm\"", "etiquetaT": "@nanómetros", "etiquetaClase": "acento", "etiquetaPos": [0, 1, 0]}],
            cam((0, 3, 5), (0, 0.4, 0), 40), seccion=(6, "Los nanómetros")),
        lista("En resumen: transistores que hacen de interruptores, unos y ceros, puertas lógicas que suman, y miles de millones de ellos dibujados con luz.",
              "EN RESUMEN", [("Transistores = interruptores", "transistores"), ("Unos y ceros", "ceros"), ("Puertas lógicas que suman", "puertas"), ("Dibujados con luz", "luz")],
              objetos=[{"tipo": "chip", "pos": [-0.6, 0.3, 0], "gira": 15}]),
        cierre("Miles de millones de interruptores, en una uña. En el próximo vídeo: por qué la batería de tu móvil dura cada vez menos.", "¿Por qué se gasta tu batería?"),
    ]))

# ================================================================== 7. Batería
CAPAS_BAT = [{"tipo": "caja", "tam": [1.4, 2.6, 1.6], "color": "#3a3d44", "redondo": True, "pos": [-2.2, 0, 0], "etiqueta": "Ánodo (grafito)", "etiquetaT": "@ánodo", "etiquetaPos": [0, 3.1, 0]},
             {"tipo": "caja", "tam": [2.6, 2.4, 1.5], "color": "#bfe6ff", "op": 0.35, "pos": [0, 0.05, 0], "etiqueta": "Electrolito", "etiquetaT": "@electrolito", "etiquetaClase": "azul", "etiquetaPos": [0, 2.9, 0]},
             {"tipo": "caja", "tam": [1.4, 2.6, 1.6], "color": "#8a6fb3", "redondo": True, "pos": [2.2, 0, 0], "etiqueta": "Cátodo (óxido metálico)", "etiquetaT": "@cátodo", "etiquetaPos": [0, 3.1, 0]}]
IONES = lambda vuelta=False, **kw: {"tipo": "flujo", "puntos": [[2, 1.0, 0.3], [0, 1.5, 0.3], [-2, 1.0, 0.3]], "color": AMARILLO, "cuantas": 10, "tam": 0.13, "vuelta": vuelta, **kw}
VIDEOS.append(dict(
    titulo="¿Por qué se gasta tu batería?", sub="Iones de litio viajando de un lado a otro",
    descripcion="Cómo funciona una batería de iones de litio: ánodo, cátodo y electrolito, los iones que viajan al cargar y descargar, por qué pierde capacidad con los años y cómo cuidarla. Premio Nobel de Química 2019.",
    fuentes=["Premio Nobel de Química 2019 – Baterías de iones de litio https://www.nobelprize.org/prizes/chemistry/2019/popular-information/",
             "Battery University – How to prolong lithium-based batteries https://batteryuniversity.com/article/bu-808-how-to-prolong-lithium-based-batteries",
             "Apple – Baterías: maximizar su rendimiento https://www.apple.com/es/batteries/maximizing-performance/"],
    escenas=[
        portada("Tu móvil aguantaba todo el día... y ahora no llega ni a la tarde. ¿Qué le ha pasado a la *batería*?", 7, "¿Por qué se gasta tu batería?", "Iones de litio viajando de un lado a otro"),
        esc("Dentro hay dos capas: el *ánodo*, de grafito, y el *cátodo*, de un óxido metálico. Entre ellas, un líquido llamado *electrolito*.",
            CAPAS_BAT, cam((0, 2.6, 8), (0, 1.2, 0), 40, orbita=25), seccion=(1, "Por dentro")),
        esc("Al *cargar*, unas partículas llamadas iones de litio viajan del cátodo al ánodo y se quedan ahí guardadas, como agua en una presa.",
            CAPAS_BAT + [IONES(aparece="@cargar")], cam((0, 2.4, 8), (0, 1.2, 0), 40), seccion=(2, "Cargar")),
        esc("Al usar el móvil hacen el viaje de vuelta. Y los electrones, que no pueden cruzar el líquido, dan la vuelta por fuera, por el circuito... y eso alimenta tu móvil.",
            CAPAS_BAT + [IONES(vuelta=True), {"tipo": "cable", "puntos": [[-2.2, 2.6, 0], [-2, 3.8, 0], [2, 3.8, 0], [2.2, 2.6, 0]], "color": "#2a2d34", "grosor": 0.06},
                         {"tipo": "flujo", "puntos": [[-2.2, 2.6, 0.1], [-2, 3.8, 0.1], [2, 3.8, 0.1], [2.2, 2.6, 0.1]], "color": AZUL, "cuantas": 8, "tam": 0.1, "aparece": "@electrones"},
                         {"tipo": "telefono", "pos": [0, 3.8, 0.3], "esc": 0.5, "aparece": "@alimenta"}],
            cam((0, 2.8, 9), (0, 1.6, 0), 40), seccion=(3, "Usar el móvil")),
        esc("El problema: cada viaje desgasta un poco los materiales, y parte del litio se queda _atrapado_ y ya no vuelve. Por eso la capacidad baja con los años.",
            CAPAS_BAT + [IONES()] + [{"tipo": "esfera", "radio": 0.13, "color": GRIS, "pos": [-1.25, 0.4 + k * 0.45, 0.6], "aparece": "@atrapado"} for k in range(4)],
            cam((-1, 2, 6), (-1, 1, 0), 40), seccion=(4, "El desgaste")),
        dato("Y lo que más la desgasta es el *calor*. Dejarla al sol o jugar mientras carga es de lo peor que puedes hacerle.",
             "🔥", "el calor es su peor enemigo", en="calor", objetos=[{"tipo": "bateria", "pos": [-0.5, 1, 0], "gira": 20}], seccion=(4, "El desgaste")),
        lista("Para cuidarla: evita el calor, no la tengas muchas horas al *cien* por cien y no la apures hasta el *cero*. Por eso muchos móviles traen carga optimizada.",
              "CÓMO CUIDARLA", [("Evita el calor", "calor"), ("No muchas horas al 100 %", "cien"), ("No la apures al 0 %", "cero"), ("Usa la carga optimizada", "optimizada")],
              color="rojo", objetos=[{"tipo": "bateria", "pos": [-0.5, 1, 0], "gira": 20}], seccion=(5, "Cómo cuidarla")),
        dato("Por cierto: este invento valió el *Premio Nobel de Química* de dos mil diecinueve.",
             "NOBEL 2019", "Química: baterías de iones de litio", en="nobel", icono="🏅", objetos=[{"tipo": "bateria", "pos": [-0.5, 1, 0], "gira": 20}]),
        lista("En resumen: iones de litio que van y vienen entre dos capas, electrones que te dan energía, desgaste en cada ciclo, y el calor como peor enemigo.",
              "EN RESUMEN", [("Iones que van y vienen", "iones"), ("Electrones = energía", "electrones"), ("Desgaste en cada ciclo", "desgaste"), ("El calor, su enemigo", "calor")],
              objetos=[{"tipo": "bateria", "pos": [-0.5, 1, 0], "gira": 20}]),
        cierre("Ahora ya sabes por qué tu batería envejece. En el próximo vídeo: cómo es posible que vuele un avión de cientos de toneladas.", "¿Cómo vuela un avión?"),
    ]))

# ================================================================== 8. Avión
AIRE = lambda y, curva=0.6, **kw: {"tipo": "flujo", "puntos": [[-6, y, 0.7], [-2.2, y + curva * 0.4, 0.7], [0, y + curva * 0.2, 0.7], [2.5, y - curva, 0.7], [6, y - curva * 1.8, 0.7]], "color": "#ffffff", "cuantas": 8, "tam": 0.07, "brillo": 1, "carril": "#cfe3ff", **kw}
VIDEOS.append(dict(
    titulo="¿Cómo vuela un avión?", sub="Cientos de toneladas sostenidas por el aire",
    descripcion="Por qué vuela un avión: las cuatro fuerzas, cómo el ala desvía el aire hacia abajo (Newton) y crea una diferencia de presión, el falso mito del 'mismo tiempo de tránsito', y la velocidad necesaria.",
    fuentes=["NASA Glenn – Incorrect Lift Theory (equal transit) https://www.grc.nasa.gov/www/k-12/airplane/wrong1.html",
             "NASA Glenn – What is Lift? https://www.grc.nasa.gov/www/k-12/airplane/lift1.html",
             "NASA Glenn – Four Forces on an Airplane https://www.grc.nasa.gov/www/k-12/airplane/forces.html"],
    escenas=[
        portada("Un avión de pasajeros puede pesar *cientos de toneladas*. Y, aun así, se sostiene en el aire durante horas. ¿Cómo?", 8, "¿Cómo vuela un avión?", "Cientos de toneladas sostenidas por el aire"),
        esc("Sobre un avión actúan cuatro fuerzas: el *peso*, que tira hacia abajo; la *sustentación*, hacia arriba; el *empuje* de los motores, y la *resistencia* del aire.",
            [{"tipo": "avion", "pos": [0, 1.5, 0], "rot": [0, -20, 0]},
             {"tipo": "flecha", "desde": [0, 1.2, 0], "hasta": [0, -0.8, 0], "color": ROJO, "aparece": "@peso", "etiqueta": "Peso", "etiquetaClase": "rojo", "etiquetaPos": [0, -2.5, 0]},
             {"tipo": "flecha", "desde": [0, 1.8, 0], "hasta": [0, 4.2, 0], "color": VERDE, "aparece": "@sustentación", "etiqueta": "Sustentación", "etiquetaPos": [0, 3.2, 0]},
             {"tipo": "flecha", "desde": [3, 1.5, 0], "hasta": [5.4, 1.5, 0], "color": AZUL, "aparece": "@empuje", "etiqueta": "Empuje", "etiquetaClase": "azul", "etiquetaPos": [4.4, 0.6, 0]},
             {"tipo": "flecha", "desde": [-3, 1.5, 0], "hasta": [-5.4, 1.5, 0], "color": AMARILLO, "aparece": "@resistencia", "etiqueta": "Resistencia", "etiquetaClase": "acento", "etiquetaPos": [-4.4, 0.6, 0]}],
            cam((0, 3, 13), (0, 1.6, 0), 40), seccion=(1, "Cuatro fuerzas"), cielo="#bfe0f7", mundo="vacio", suelo=False),
        esc("Todo el secreto está en el *ala*. Su forma, y sobre todo su inclinación, hacen que el aire que pasa salga desviado hacia *abajo*.",
            [{"tipo": "ala", "pos": [0, 1.5, 0], "rot": [0, 0, -6]}, AIRE(2.6, 0.5), AIRE(1.9, 0.8), AIRE(1.0, 0.7, aparece="@abajo"), AIRE(0.3, 0.4, aparece="@abajo")],
            cam((0, 1.6, 8), (0, 1.3, 0), 40), seccion=(2, "El ala"), cielo="#bfe0f7", mundo="vacio", suelo=False),
        esc("Y si el ala empuja aire hacia abajo, el aire empuja el ala hacia *arriba*. Es la tercera ley de Newton: acción y reacción.",
            [{"tipo": "ala", "pos": [0, 1.5, 0], "rot": [0, 0, -6]}, AIRE(1.9, 0.8), AIRE(1.0, 0.7),
             {"tipo": "flecha", "desde": [0, 1.9, 0.7], "hasta": [0, 3.8, 0.7], "color": VERDE, "aparece": "@arriba"}, {"tipo": "flecha", "desde": [2.6, 0.7, 0.7], "hasta": [3.6, -0.6, 0.7], "color": AZUL, "aparece": "@abajo"}],
            cam((0, 1.6, 8), (0, 1.3, 0), 40), seccion=(2, "El ala"), cielo="#bfe0f7", mundo="vacio", suelo=False),
        esc("Además, encima del ala el aire va más rápido y su *presión* baja. Debajo, la presión es mayor. Esa diferencia también la empuja hacia arriba.",
            [{"tipo": "ala", "pos": [0, 1.5, 0], "rot": [0, 0, -6]}, AIRE(2.3, 0.6, velocidad=0.5), AIRE(0.8, 0.5, velocidad=0.25),
             {"tipo": "vacio", "pos": [0, 2.6, 0.7], "etiqueta": "presión baja", "etiquetaT": "@baja", "etiquetaClase": "azul"},
             {"tipo": "vacio", "pos": [0, 0.3, 0.7], "etiqueta": "presión alta", "etiquetaT": "@mayor", "etiquetaClase": "rojo"}],
            cam((0, 1.6, 8), (0, 1.3, 0), 40), seccion=(3, "La presión"), cielo="#bfe0f7", mundo="vacio", suelo=False),
        dato("Ojo con un mito muy repetido: que el aire de arriba va más rápido porque tiene que llegar _a la vez_ que el de abajo. Es falso: de hecho, llega *antes*.",
             "MITO", "el aire de arriba NO tiene que llegar a la vez", en="falso", icono="❌",
             objetos=[{"tipo": "ala", "pos": [-0.8, 1.5, 0], "rot": [0, 0, -6], "esc": 0.8}], camara=cam((2.2, 1.6, 8), (2.4, 1.3, 0)), seccion=(4, "Un mito"), cielo="#bfe0f7", mundo="vacio", suelo=False),
        esc("Por eso un avión necesita *velocidad*: cuanto más rápido pasa el aire por las alas, más sustentación. Un avión grande despega a más de doscientos cincuenta kilómetros por hora.",
            [{"tipo": "avion", "pos": [-6, 0.9, 0], "rot": [0, 0, 0], "anim": [{"t": 0.1, "pos": [2, 0.9, 0], "dur": 0.5}, {"t": 0.6, "pos": [8, 3.5, 0], "rot": [0, 0, 10], "dur": 0.4}]},
             {"tipo": "caja", "tam": [30, 0.05, 4], "color": "#4a4f57", "pos": [0, 0, 0]}],
            cam((0, 2.5, 16), (0, 1.5, 0), 40, (3, 3, 15)), seccion=(5, "Velocidad"), cielo="#bfe0f7"),
        esc("Y vuela a unos *diez kilómetros* de altura, donde el aire es más fino: hay menos resistencia y gasta menos combustible.",
            [{"tipo": "avion", "pos": [0, 3, 0], "rot": [0, -30, 0], "flota": 0.1}] + [{"tipo": "nube", "pos": [x, y, z], "esc": e} for x, y, z, e in [(-4, 0.5, -3, 1.3), (3, 0, -5, 1.6), (5, 1, 2, 1), (-6, 1.5, 2, 0.9)]],
            cam((0, 4.5, 12), (0, 2.5, 0), 40, orbita=40), seccion=(5, "Velocidad"), cielo="#7fb6e8", mundo="vacio", suelo=False),
        lista("En resumen: cuatro fuerzas; el ala desvía el aire hacia abajo y crea una diferencia de presión; y hace falta velocidad para que funcione.",
              "EN RESUMEN", [("Cuatro fuerzas", "fuerzas"), ("El ala empuja el aire abajo", "ala"), ("Diferencia de presión", "presión"), ("Necesita velocidad", "velocidad")],
              objetos=[{"tipo": "avion", "pos": [-1, 1.5, 0], "rot": [0, -30, 0], "esc": 0.8}], cielo="#bfe0f7", mundo="vacio", suelo=False),
        cierre("La próxima vez que despegues, ya sabes quién te sostiene: el aire. En el próximo vídeo: qué es de verdad el wifi.", "¿Qué es el wifi?"),
    ]))

# ================================================================== 9. Wifi
CASA = [{"tipo": "caja", "tam": [9, 0.1, 6], "color": "#d9c7a8", "pos": [0, 0, 0]},
        {"tipo": "caja", "tam": [0.2, 2.4, 6], "color": "#e9e3d8", "pos": [0, 0, 0]}, {"tipo": "caja", "tam": [9, 2.4, 0.2], "color": "#e9e3d8", "pos": [0, 0, -3]}]
VIDEOS.append(dict(
    titulo="¿Qué es el wifi?", sub="Ondas de radio invisibles que atraviesan paredes",
    descripcion="Qué es el wifi: ondas de radio en las bandas de 2,4, 5 y 6 GHz, cómo se codifican los datos, por qué el microondas a veces lo interfiere, qué lo bloquea y dónde poner el router.",
    fuentes=["Wi-Fi Alliance – Discover Wi-Fi https://www.wi-fi.org/discover-wi-fi",
             "Wikipedia – Wi-Fi (bandas 2,4 / 5 / 6 GHz, IEEE 802.11) https://en.wikipedia.org/wiki/Wi-Fi",
             "FDA – Microwave ovens operate at 2.45 GHz https://www.fda.gov/radiation-emitting-products/resources-you-radiation-emitting-products/microwave-oven-radiation"],
    escenas=[
        portada("Atraviesa paredes, no se ve, y te trae vídeos en alta resolución. Pero ¿qué es exactamente el *wifi*?", 9, "¿Qué es el wifi?", "Ondas de radio invisibles que atraviesan paredes"),
        esc("El wifi son *ondas de radio*. Las mismas que usa la radio del coche, pero con una frecuencia mucho más alta.",
            [{"tipo": "router", "pos": [0, 0.2, 0]}, {"tipo": "ondas", "pos": [0, 1.2, 0], "color": AZUL, "radio": 4, "cuantas": 5, "aparece": "@radio"}],
            cam((0, 2.2, 7), (0, 1, 0), 40, orbita=30), seccion=(1, "Ondas de radio")),
        dato("Usa sobre todo dos bandas: *dos coma cuatro* y *cinco* gigahercios. Y las redes más nuevas, también la de *seis*.",
             "2,4 · 5 · 6", "gigahercios (GHz)", en="cinco", objetos=[{"tipo": "router", "pos": [-0.5, 0.6, 0]}, {"tipo": "ondas", "pos": [-0.5, 1.5, 0], "color": AZUL, "radio": 3}], seccion=(1, "Ondas de radio")),
        esc("Para enviar datos, el router modifica la onda con muchísima precisión: su *fuerza* y su *fase*. Cada pequeño cambio significa un grupo de unos y ceros.",
            [{"tipo": "router", "pos": [-3.5, 0.2, 0]}, {"tipo": "telefono", "pos": [3.5, 1.2, 0], "rot": [0, -20, 0]},
             {"tipo": "flujo", "puntos": [[-3, 1.2, 0], [-1.5, 1.8, 0], [0, 0.8, 0], [1.5, 1.8, 0], [3, 1.2, 0]], "color": AMARILLO, "cuantas": 14, "carril": AZUL},
             letrero("1011 0010 1110", 0, 2.8, ancho=4, color=AZUL, aparece="@ceros")],
            cam((0, 2, 9), (0, 1.3, 0), 40), seccion=(2, "Datos en la onda")),
        esc("¿Te suena lo de dos coma cuatro gigahercios? Es casi la misma frecuencia que el *microondas*. Por eso, a veces, el wifi va peor mientras calientas la comida.",
            [{"tipo": "microondas", "pos": [-2.2, 0, 0], "esc": 0.8}, {"tipo": "router", "pos": [2.6, 0.2, 0]},
             {"tipo": "ondas", "pos": [-2.2, 0.9, 0], "color": ROJO, "radio": 3, "aparece": "@microondas"}, {"tipo": "ondas", "pos": [2.6, 1, 0], "color": AZUL, "radio": 3}],
            cam((0, 2.4, 9), (0, 1, 0), 40), seccion=(3, "Interferencias")),
        esc("Las paredes gruesas, el *metal* y el *agua* absorben o rebotan la señal. Un espejo grande o un acuario pueden crear una zona sin cobertura.",
            CASA + [{"tipo": "router", "pos": [-3, 0.1, 0]}, {"tipo": "ondas", "pos": [-3, 0.6, 0], "color": AZUL, "radio": 3.2, "plano": "suelo"},
                    {"tipo": "caja", "tam": [1.4, 0.9, 0.6], "color": "#7fc4ff", "op": 0.6, "pos": [2.5, 0.1, 0], "aparece": "@agua", "etiqueta": "Acuario", "etiquetaT": "@acuario", "etiquetaClase": "azul"},
                    {"tipo": "caja", "tam": [0.1, 1.6, 1.4], "color": "#d9e2ec", "metal": 0.95, "rugoso": 0.05, "pos": [3.8, 0.1, -1.5], "aparece": "@metal", "etiqueta": "Espejo", "etiquetaT": "@espejo"}],
            cam((0, 7, 8), (0, 0, 0), 40), seccion=(4, "Qué la bloquea")),
        esc("La banda de *dos coma cuatro* llega más lejos y atraviesa mejor las paredes. La de *cinco* es más rápida, pero tiene menos alcance.",
            [{"tipo": "router", "pos": [0, 0.1, 0]}, {"tipo": "toro", "radio": 4.2, "grosor": 0.06, "color": AMARILLO, "rot": [90, 0, 0], "pos": [0, 0.1, 0], "aparece": "@dos", "etiqueta": "2,4 GHz: más alcance", "etiquetaT": "@lejos", "etiquetaClase": "acento", "etiquetaPos": [3, 0.6, 2.9]},
             {"tipo": "toro", "radio": 2.4, "grosor": 0.06, "color": AZUL, "rot": [90, 0, 0], "pos": [0, 0.1, 0], "aparece": "@cinco", "etiqueta": "5 GHz: más rápida", "etiquetaT": "@rápida", "etiquetaClase": "azul", "etiquetaPos": [-1.7, 0.6, 1.7]}],
            cam((0, 9, 7), (0, 0, 0), 40), seccion=(5, "2,4 contra 5")),
        lista("Truco: pon el router en *alto*, en el *centro* de la casa, y lejos del microondas, de espejos y de muebles de metal.",
              "DÓNDE PONER EL ROUTER", [("En alto", "alto"), ("En el centro de la casa", "centro"), ("Lejos del microondas", "microondas"), ("Lejos de espejos y metal", "espejos")],
              color="rojo", objetos=[{"tipo": "router", "pos": [-0.5, 0.6, 0]}, {"tipo": "ondas", "pos": [-0.5, 1.5, 0], "color": AZUL, "radio": 3}], seccion=(6, "Un truco")),
        lista("En resumen: ondas de radio de alta frecuencia, datos escondidos en cómo cambia la onda, y obstáculos como el agua y el metal.",
              "EN RESUMEN", [("Ondas de radio", "ondas"), ("Datos en la forma de la onda", "datos"), ("El agua y el metal la frenan", "agua")],
              objetos=[{"tipo": "router", "pos": [-0.5, 0.6, 0]}]),
        cierre("Invisible, pero ahí está. En el próximo vídeo: cómo se carga tu móvil sin cables, con un truco de mil ochocientos treinta y uno.", "¿Cómo se carga el móvil sin cables?"),
    ]))

# ================================================================== 10. Carga inalámbrica
BASE = [{"tipo": "cilindro", "radio": 1.6, "alto": 0.25, "color": "#e9ebee", "pos": [0, 0, 0]}, {"tipo": "bobina", "radio": 1.2, "pos": [0, 0.28, 0], "color": "#c97a3a"}]
MOVIL_ARRIBA = lambda y=1.4, **kw: [{"tipo": "caja", "tam": [1.6, 0.1, 3.1], "color": "#1d1d1f", "redondo": True, "pos": [0, y, 0], "apoyado": False, **kw},
                                    {"tipo": "bobina", "radio": 0.6, "pos": [0, y - 0.07, 0], "color": "#d4af37", **kw}]
VIDEOS.append(dict(
    titulo="¿Cómo se carga el móvil sin cables?", sub="La inducción: un truco de 1831",
    descripcion="Cómo funciona la carga inalámbrica: la inducción electromagnética que descubrió Faraday en 1831, dos bobinas, el campo magnético que cambia, por qué hay que alinearlas, el calor y el estándar Qi.",
    fuentes=["Britannica – Michael Faraday (inducción, 1831) https://www.britannica.com/biography/Michael-Faraday", "MacTutor (St Andrews) – Biografía de Faraday https://mathshistory.st-andrews.ac.uk/Biographies/Faraday/",
             "Wireless Power Consortium – Qi https://www.wirelesspowerconsortium.com/qi/"],
    escenas=[
        portada("Dejas el móvil encima de una base y se carga. Sin cables, sin tocar nada. ¿Magia? No: un truco de *mil ochocientos treinta y uno*.", 10, "¿Cómo se carga el móvil sin cables?", "La inducción: un truco de 1831"),
        esc("En mil ochocientos treinta y uno, *Michael Faraday* descubrió que al mover un imán dentro de una bobina de cable aparece electricidad. Se llama *inducción*.",
            [{"tipo": "bobina", "radio": 1, "vueltas": 8, "pos": [0, 1, 0], "rot": [0, 0, 90], "color": "#c97a3a"},
             {"tipo": "iman", "largo": 2, "pos": [-3, 1, 0], "anim": [{"t": 0.25, "pos": [0, 1, 0], "dur": 0.2}, {"t": 0.5, "pos": [-3, 1, 0], "dur": 0.2}, {"t": 0.75, "pos": [0, 1, 0], "dur": 0.2}]},
             {"tipo": "esfera", "radio": 0.2, "color": AMARILLO, "brillo": 2, "pos": [2.5, 1, 0], "late": [0.5, 10], "aparece": "@electricidad", "etiqueta": "¡Corriente!", "etiquetaClase": "acento"}],
            cam((0, 2.2, 7), (0, 1, 0), 40), seccion=(1, "Faraday")),
        esc("La base del cargador tiene una *bobina* por la que pasa corriente alterna, que cambia de sentido muchas veces por segundo.",
            BASE + [{"tipo": "flujo", "puntos": [[1.2, 0.3, 0], [0, 0.3, 1.2], [-1.2, 0.3, 0], [0, 0.3, -1.2], [1.2, 0.3, 0]], "color": AZUL, "cuantas": 10, "tam": 0.08, "velocidad": 0.6, "aparece": "@corriente"}],
            cam((0, 3.5, 4.5), (0, 0.2, 0), 40, orbita=30), seccion=(2, "Dos bobinas")),
        esc("Esa corriente crea un *campo magnético* que también cambia sin parar.",
            BASE + [{"tipo": "ondas", "pos": [0, 0.3, 0], "color": "#b77cff", "radio": 1.8, "plano": "suelo", "cuantas": 5, "aparece": "@campo"},
                    {"tipo": "toro", "radio": 0.9, "grosor": 0.03, "color": "#b77cff", "pos": [0, 1.0, 0], "rot": [90, 0, 0], "late": [0.25, 6], "aparece": "@magnético"}],
            cam((0, 2.5, 4.5), (0, 0.5, 0), 40), seccion=(2, "Dos bobinas")),
        esc("Dentro de tu móvil hay *otra bobina*. El campo que cambia genera corriente en ella... y esa corriente carga la batería.",
            BASE + MOVIL_ARRIBA(1.5) + [{"tipo": "toro", "radio": 0.8, "grosor": 0.03, "color": "#b77cff", "pos": [0, 0.8, 0], "rot": [90, 0, 0], "late": [0.25, 6]},
                                        {"tipo": "flujo", "puntos": [[0.6, 1.45, 0], [0, 1.45, 0.6], [-0.6, 1.45, 0], [0, 1.45, -0.6], [0.6, 1.45, 0]], "color": AMARILLO, "cuantas": 8, "tam": 0.06, "aparece": "@corriente"}],
            cam((2.5, 2.2, 3.5), (0, 0.8, 0), 40), seccion=(3, "Tu móvil")),
        esc("Por eso hay que colocarlo bien: si las dos bobinas no están alineadas, se pierde energía. Algunos móviles usan *imanes* para encajarlo justo encima.",
            BASE + MOVIL_ARRIBA(0.4, anim=[{"t": 0.3, "pos": [0, 0.4, 0], "dur": 0.3}]) + [{"tipo": "esfera", "radio": 0.08, "color": "#9aa1ab", "metal": 0.8, "pos": [round(math.cos(a) * 0.9, 2), 0.3, round(math.sin(a) * 0.9, 2)], "aparece": "@imanes"} for a in [k * math.pi / 6 for k in range(12)]],
            cam((0, 4, 4), (0, 0.2, 0), 40), seccion=(4, "Alinearlo")),
        dato("Parte de la energía se pierde como *calor*. Por eso la carga inalámbrica suele ser algo más lenta, y el móvil se templa.",
             "🔥", "parte de la energía se va en calor", en="calor", objetos=BASE[:1] + [dict(o, pos=[o["pos"][0] - 0.6, o["pos"][1], o["pos"][2]]) for o in BASE[1:]], seccion=(5, "El precio")),
        dato("El estándar que usan casi todos se llama *Qi*, como la palabra china para la energía que fluye.",
             "Qi", "el estándar de carga inalámbrica", en="qi", objetos=[{"tipo": "cilindro", "radio": 1.6, "alto": 0.25, "color": "#e9ebee", "pos": [-0.8, 0, 0]}], seccion=(6, "El estándar")),
        esc("Y no es nuevo: los *cepillos de dientes eléctricos* llevan décadas cargándose así, sin contactos de metal que se oxiden con el agua.",
            [{"tipo": "cilindro", "radio": 0.6, "alto": 0.6, "color": "#f2f4f7", "pos": [0, 0, 0]}, {"tipo": "cilindro", "radio": 0.22, "alto": 2.6, "color": "#ffffff", "pos": [0, 0.6, 0]},
             {"tipo": "cilindro", "radio": 0.1, "alto": 0.6, "color": AZUL, "pos": [0, 3.2, 0]}, {"tipo": "ondas", "pos": [0, 0.45, 0], "color": "#b77cff", "radio": 1.2, "plano": "suelo"}],
            cam((0, 2.4, 6), (0, 1.5, 0), 40, orbita=40), seccion=(7, "No es nuevo")),
        lista("En resumen: corriente que cambia en una bobina, un campo magnético que cambia, y otra bobina en tu móvil que lo convierte otra vez en corriente.",
              "EN RESUMEN", [("Bobina en la base", "bobina"), ("Campo magnético que cambia", "campo"), ("Bobina en el móvil", "móvil"), ("Corriente que carga la batería", "corriente")],
              objetos=BASE[:1] + [dict(o, pos=[o["pos"][0] - 0.6, o["pos"][1], o["pos"][2]]) for o in BASE[1:]]),
        cierre("Y con esto termina la serie. ¿Qué cosa quieres que expliquemos por dentro? Déjalo en los comentarios.", "¿Qué explicamos ahora?"),
    ]))


# ------------------------------------------------------------------ escenas extra (para llegar a ~2 minutos)
# ================================================================== 11. Nevera
NEV = [{"tipo": "caja", "tam": [2.2, 3.6, 1.8], "color": "#dfe5ec", "op": 0.5, "pos": [0, 0, 0]},
       {"tipo": "caja", "tam": [2.0, 0.06, 1.6], "color": "#cfd6df", "op": 0.5, "pos": [0, 1.2, 0.05], "apoyado": False},
       {"tipo": "caja", "tam": [2.0, 0.06, 1.6], "color": "#cfd6df", "op": 0.5, "pos": [0, 2.3, 0.05], "apoyado": False}]
COMPRESOR = {"tipo": "cilindro", "radio": 0.32, "alto": 0.55, "color": "#2b2f36", "metal": 0.5, "pos": [0.55, 0, -1.3], "etiqueta": "Compresor", "etiquetaClase": "acento", "etiquetaPos": [0, 0.9, 0]}
ZIG_FUERA = [[0.55, 0.5, -1.3], [-0.8, 0.9, -1.2], [0.8, 1.4, -1.2], [-0.8, 1.9, -1.2], [0.8, 2.4, -1.2], [-0.8, 2.9, -1.2], [0.6, 3.3, -1.2]]
CAPILAR = [[0.6, 3.3, -1.2], [0.75, 3.45, -0.95], [0.75, 3.3, -0.7]]
ZIG_DENTRO = [[0.75, 3.3, -0.7], [-0.75, 3.15, -0.7], [0.75, 3.0, -0.7], [-0.75, 2.85, -0.7], [-0.85, 1.5, -0.75], [-0.6, 0.4, -1.1], [0.55, 0.3, -1.3]]
CIRCUITO = [{"tipo": "flujo", "puntos": ZIG_FUERA, "color": ROJO, "cuantas": 14, "velocidad": 0.18, "carril": ROJO},
            {"tipo": "flujo", "puntos": CAPILAR, "color": AMARILLO, "cuantas": 4, "velocidad": 0.5, "carril": AMARILLO, "tam": 0.06},
            {"tipo": "flujo", "puntos": ZIG_DENTRO, "color": AZUL, "cuantas": 12, "velocidad": 0.18, "carril": AZUL}]
VIDEOS.append(dict(
    titulo="¿Cómo enfría una nevera?", sub="No fabrica frío: saca el calor y lo tira por detrás",
    miniatura="¿POR QUÉ *CALIENTA* DETRÁS?", hashtags=["#nevera", "#tecnologia", "#ciencia", "#comofunciona"],
    descripcion="Cómo funciona una nevera: el refrigerante que hierve a temperaturas bajo cero, el evaporador, el compresor, el condensador de la parte de atrás y el tubo capilar. Por qué la parte trasera está caliente, a qué temperatura ponerla (4 °C y -18 °C en el congelador) y qué pasó con los CFC y la capa de ozono.",
    fuentes=["U.S. FDA – Refrigerator Thermometers: Cold Facts about Food Safety (4 °C y -18 °C) https://www.fda.gov/food/buy-store-serve-safe-food/refrigerator-thermometers-cold-facts-about-food-safety",
             "Penn State EGEE 102 – Refrigerators (ciclo de compresión de vapor) https://courses.ems.psu.edu/egee102/book/export/html/2402",
             "iFixit – How a Refrigerator Works https://www.ifixit.com/Wiki/How_a_Refrigerator_Works",
             "UNEP Ozone Secretariat – The Montreal Protocol https://ozone.unep.org/treaties/montreal-protocol",
             "PubChem – Isobutane (punto de ebullición -11,7 °C) https://pubchem.ncbi.nlm.nih.gov/compound/Isobutane"],
    escenas=[
        portada("Abre la nevera: dentro hace frío. Ahora toca la parte de atrás: está _caliente_. Una nevera no fabrica frío. Hace algo mucho más curioso.", 11, "¿Cómo enfría una nevera?", "No fabrica frío: saca el calor y lo tira por detrás"),
        esc("La regla de oro: el frío no existe como tal. Solo hay más o menos *calor*. Enfriar algo es sacarle calor y llevarlo a otra parte.",
            NEV + [{"tipo": "ondas", "pos": [0, 1.8, -1.4], "color": ROJO, "radio": 2.5, "aparece": "@calor", "op": 0.6}],
            cam((4.5, 2.6, 6.5), (0, 1.6, 0), 40, (5.5, 2.8, 4)), seccion=(1, "El truco")),
        esc("Para eso usa un líquido especial, el *refrigerante*, que viaja sin parar por un circuito de tubos cerrado: dentro, fuera, y otra vez dentro.",
            NEV + [COMPRESOR] + CIRCUITO, cam((5.5, 2.4, 3.5), (0, 1.6, -0.6), 42, orbita=40), seccion=(1, "El truco")),
        dato("En muchas neveras modernas es isobutano, un gas que hierve a unos *doce grados bajo cero*. Es decir: dentro de tu nevera, hierve.",
             "-12 °C", "temperatura a la que hierve el isobutano", en="bajo", objetos=NEV, seccion=(2, "Hervir para enfriar")),
        esc("Ese es el corazón del invento. Para *hervir*, un líquido necesita calor, y se lo roba a lo que tiene alrededor: la leche, la fruta, el aire. Igual que el sudor te refresca al evaporarse.",
            NEV + [{"tipo": "flujo", "puntos": ZIG_DENTRO[:4], "color": AZUL, "cuantas": 10, "velocidad": 0.25, "carril": AZUL, "etiqueta": "Evaporador", "etiquetaClase": "azul", "etiquetaPos": [0, 3.6, -0.7]},
                   {"tipo": "flujo", "puntos": [[-0.6, 1.6, 0.6], [-0.2, 2.4, 0], [0.2, 3.0, -0.6]], "color": ROJO, "cuantas": 6, "velocidad": 0.4, "aparece": "@roba"}],
            cam((2.6, 2.6, 4.5), (0, 2.6, -0.6), 40), seccion=(2, "Hervir para enfriar")),
        esc("El refrigerante, ya convertido en gas y cargado de calor, baja hasta el *compresor*: el motor que oyes zumbar. Lo aprieta, y al comprimirlo se calienta todavía más.",
            NEV + [COMPRESOR, {"tipo": "flujo", "puntos": ZIG_DENTRO[3:], "color": AZUL, "cuantas": 8, "velocidad": 0.3, "carril": AZUL},
                   {"tipo": "esfera", "radio": 0.42, "color": ROJO, "op": 0.45, "pos": [0.55, 0.3, -1.3], "late": [0.15, 4], "aparece": "@aprieta"}],
            cam((3.2, 1.4, -3.5), (0.4, 0.5, -1.2), 40), seccion=(3, "El compresor")),
        esc("Ese gas caliente sube por la rejilla de tubos negros de la parte de atrás, el *condensador*. Ahí suelta el calor al aire de tu cocina y vuelve a ser líquido.",
            NEV + [COMPRESOR, CIRCUITO[0], {"tipo": "ondas", "pos": [0, 1.9, -1.5], "color": ROJO, "radio": 2, "op": 0.6, "aparece": "@suelta"},
                   {"tipo": "vacio", "pos": [-1.1, 3.2, -1.3], "etiqueta": "Condensador", "etiquetaClase": "rojo", "etiquetaT": "@condensador"}],
            cam((2.5, 2.2, -6.5), (0, 1.8, -1.2), 40), seccion=(4, "La parte de atrás")),
        esc("Por eso la parte trasera está *caliente*, y por eso hay que dejarle unos centímetros de hueco a la pared: si el calor no puede escapar, la nevera trabaja más y gasta más.",
            NEV + [COMPRESOR, CIRCUITO[0], {"tipo": "caja", "tam": [3.4, 4.2, 0.15], "color": "#c8ccd2", "pos": [0, 0, -1.9]},
                   letrero("hueco", 1.3, 2.6, -1.55, color="#15171c", ancho=1.5, aparece="@hueco")],
            cam((6, 4.6, 3.5), (0, 1.6, -1.5), 42), seccion=(4, "La parte de atrás")),
        esc("Queda un paso: el líquido pasa por un tubo finísimo, el *tubo capilar*. Al salir de golpe a un espacio más ancho, su presión cae, se enfría muchísimo y entra otra vez en la nevera, listo para hervir.",
            NEV + [{**CIRCUITO[1], "etiqueta": "Tubo capilar", "etiquetaClase": "acento", "etiquetaPos": [0.75, 3.75, -0.9]}, CIRCUITO[2]],
            cam((3.2, 4.4, 3.2), (0.3, 3.0, -0.8), 40), seccion=(5, "El tubo capilar")),
        lista("El ciclo completo: el refrigerante hierve dentro y roba calor, el compresor lo aprieta, el condensador lo tira fuera y el capilar lo enfría para volver a empezar.",
              "EL CICLO", [("Hierve dentro y roba calor", "hierve"), ("El compresor lo aprieta", "compresor"), ("Atrás suelta el calor", "condensador"), ("El capilar lo enfría", "capilar")],
              objetos=NEV + [COMPRESOR] + CIRCUITO, camara=cam((4, 2.6, 7), (1.6, 1.6, 0)), seccion=(6, "Resumen")),
        esc("El compresor no está siempre en marcha. Un *termostato* mide la temperatura de dentro: cuando sube, lo enciende; cuando baja lo suficiente, lo apaga. Por eso a ratos oyes el zumbido y a ratos no.",
            NEV + [COMPRESOR, {"tipo": "esfera", "radio": 0.42, "color": VERDE, "op": 0.45, "pos": [0.55, 0.3, -1.3], "late": [0.15, 2], "aparece": "@enciende"}],
            cam((4, 2, -4.5), (0.3, 1, -1), 40), seccion=(7, "Usarla bien")),
        esc("Y cada vez que dejas la puerta abierta entra aire *caliente* y húmedo de la cocina. Todo ese calor extra lo tiene que sacar el compresor, así que trabaja más y gasta más luz.",
            NEV + [{"tipo": "flujo", "puntos": [[3, 1.8, 2.5], [1.2, 1.8, 1.2], [0, 1.8, 0.2]], "color": ROJO, "cuantas": 10, "velocidad": 0.4, "aparece": "@caliente"}],
            cam((4.5, 2.6, 6.5), (0, 1.6, 0), 40), seccion=(7, "Usarla bien")),
        dato("¿Y a qué temperatura ponerla? La agencia de alimentos de Estados Unidos recomienda la nevera a *cuatro grados* o menos, y el congelador a dieciocho bajo cero.",
             "4 °C", "nevera · y -18 °C el congelador", en="cuatro", objetos=NEV, seccion=(7, "Usarla bien")),
        esc("Un detalle de historia: las neveras antiguas usaban gases llamados CFC, que destruían la *capa de ozono*. En mil novecientos ochenta y siete, casi todos los países firmaron el Protocolo de Montreal para eliminarlos. Por eso hoy se usan gases como el isobutano, que no dañan el ozono.",
            [{"tipo": "planeta", "tierra": True, "radio": 2.4, "gira": 8}, {"tipo": "esfera", "radio": 2.75, "color": AZUL, "op": 0.18, "pos": [0, 0, 0]}],
            cam((0, 1, 9), (0, 0, 0), 40), seccion=(8, "El ozono"), mundo="espacio"),
        cierre("Así que tu nevera no fabrica frío: es una bomba que saca el calor de dentro y lo tira por detrás. ¿Qué otro aparato de casa quieres ver por dentro? Dímelo en comentarios.", "¿Qué aparato quieres ver por dentro?"),
    ]))

EXTRAS = {
    1: [(2, esc("En inglés, un token es de media unas tres cuartas partes de una palabra. En español suelen hacer falta algunos más.",
               token("tok", -1.2, color=AMARILLO) + token("ens", 0.6, color=AMARILLO), cam((0, 1.4, 6), (0, 0.8, 0), 40), seccion=(1, "Los tokens"))),
        (7, esc("Cada conexión tiene un *peso*: un número que dice cuánto importa. Aprender consiste en ir afinando esos pesos, poquito a poco.",
               [{"tipo": "red", "capas": [3, 4, 3], "sep": 2.6, "pos": [0, 1.4, 0], "color": AZUL}], cam((0, 1.6, 7), (0, 1.3, 0), 40, orbita=30), seccion=(3, "La red neuronal"))),
        (13, esc("Por eso conviene comprobar los datos importantes: es un gran redactor, pero no una enciclopedia que nunca se equivoca.",
                [persona(0, pose="pensar", camisa=VERDE), {"tipo": "texto3d", "texto": "✔?", "color": VERDE, "ancho": 2, "tamLetra": 200, "pos": [1.6, 2.4, 0], "aparece": "@comprobar"}],
                cam((0, 1.6, 5), (0, 1.2, 0), 40), seccion=(6, "Alucinaciones"))),
        (14, esc("Contestar una sola pregunta supone miles de millones de operaciones, que esos chips hacen en paralelo, todas a la vez.",
                [{"tipo": "chip", "pos": [0, 0.3, 0], "gira": 25}, {"tipo": "flujo", "puntos": [[-3, 0.6, 0], [0, 0.6, 0], [3, 0.6, 0]], "color": AMARILLO, "cuantas": 16, "velocidad": 0.9}],
                cam((0, 3, 5), (0, 0.4, 0), 40), seccion=(7, "Dónde vive")))],
    2: [(1, esc("Cada satélite da *dos vueltas* a la Tierra al día, y están repartidos para que, desde casi cualquier sitio, veas al menos cuatro.",
               [{"tipo": "planeta", "tierra": True, "radio": 3, "gira": 8, "atmosfera": "#7fc4ff"}] + SATS, cam((0, 9, 12), (0, 0, 0), 40, orbita=60), seccion=(1, "Los satélites"), mundo="espacio")),
        (2, esc("El GPS es de Estados Unidos y es gratis para todo el mundo. Europa tiene el suyo, *Galileo*, y tu móvil seguramente usa los dos.",
               [{"tipo": "planeta", "tierra": True, "radio": 3, "gira": 8}] + [dict(sat, etiqueta="GPS" if k % 2 else "Galileo", etiquetaClase="azul" if k % 2 else "acento", etiquetaPos=[0, 1, 0]) for k, sat in enumerate(SATS[:4])],
               cam((0, 4, 15), (0, 0, 0), 40, orbita=40), seccion=(1, "Los satélites"), mundo="espacio")),
        (10, esc("Y fíjate: tu móvil no envía nada a los satélites, solo escucha. Por eso ellos no saben dónde estás.",
                [{"tipo": "telefono", "pos": [0, 1, 0], "rot": [0, 20, 0], "gira": 15}, {"tipo": "texto3d", "texto": "👂", "ancho": 1.6, "tamLetra": 200, "pos": [1.4, 2.3, 0], "aparece": "@escucha"}],
                cam((0, 1.6, 5), (0, 1.1, 0), 40), seccion=(5, "Precisión"))),
        (11, esc("Además, aviones, barcos, bancos y hasta las redes eléctricas usan la hora exacta del GPS para ponerse de acuerdo.",
                [{"tipo": "avion", "pos": [-3, 2.5, 0], "esc": 0.5, "rot": [0, -20, 0]}, {"tipo": "barco", "pos": [3, 0, 0], "esc": 0.5}, {"tipo": "antena", "alto": 4, "pos": [0, 0, -2]}],
                cam((0, 3, 12), (0, 1.5, 0), 40), seccion=(5, "Precisión")))],
    3: [(2, esc("El magnetrón se inventó para los *radares* de la Segunda Guerra Mundial. Luego alguien pensó en usarlo para cocinar.",
               [{"tipo": "antena", "alto": 4, "pos": [-2, 0, 0]}, {"tipo": "ondas", "pos": [-2, 4, 0], "color": AMARILLO, "radio": 3}, {"tipo": "microondas", "pos": [2, 0, 0], "esc": 0.6, "aparece": "@cocinar"}],
               cam((0, 2.6, 9), (0, 1.6, 0), 40), seccion=(1, "El magnetrón"))),
        (5, esc("Por eso calienta tan rápido lo que tiene agua y tan poco un plato seco: el plato se calienta, sobre todo, al tocar la comida.",
               [{"tipo": "cilindro", "radio": 1.4, "alto": 0.12, "color": "#ffffff", "pos": [0, 0, 0]}, {"tipo": "cilindro", "radio": 0.9, "alto": 0.4, "color": "#e2533a", "pos": [0, 0.12, 0], "late": [0.04, 4]},
                AGUA(-0.3, 1.0, 0, gira=800), AGUA(0.4, 1.2, 0.2, gira=950)], cam((0, 2.6, 5), (0, 0.6, 0), 40), seccion=(2, "Moléculas que bailan"))),
        (8, esc("Y a veces el centro queda frío porque las microondas solo penetran unos centímetros: el resto se calienta de fuera hacia dentro. Truco: deja reposar la comida un minuto.",
               [{"tipo": "cilindro", "radio": 1.2, "alto": 1, "color": "#e2533a", "pos": [0, 0, 0]}, {"tipo": "cilindro", "radio": 0.6, "alto": 1.02, "color": AZUL, "pos": [0, 0, 0], "aparece": "@frío"}],
               cam((0, 3.4, 4), (0, 0.5, 0), 40), seccion=(4, "El plato giratorio")))],
    4: [(1, esc("No es un invento nuevo: el primer cable telegráfico cruzó el Atlántico en *mil ochocientos cincuenta y ocho*, y solo funcionó unas semanas.",
               [{"tipo": "barco", "pos": [-2, 0, 0], "esc": 0.7}, {"tipo": "cable", "puntos": [[-1, 0.3, 0], [0, -0.6, 0], [4, -0.8, 0]], "color": "#5a4632", "grosor": 0.06}],
               cam((0, 1.2, 9), (0.5, 0.2, 0), 40), seccion=(1, "Bajo el mar"), cielo="#c9b28a", mundo="vacio", suelo=False)),
        (4, esc("Cerca de la costa van enterrados y blindados con acero. Pero en el fondo del océano, donde nadie los toca, son tan finos como una *manguera* de jardín.",
               [{"tipo": "cilindro", "radio": 0.12, "alto": 10, "color": "#2a2d34", "rot": [0, 0, 90], "apoyado": False, "pos": [0, 0.5, 0]}, {"tipo": "roca", "tam": 0.8, "pos": [-2, 0, -1]}, {"tipo": "roca", "tam": 0.5, "pos": [2.5, 0, -0.8]}],
               cam((0, 1.4, 5), (0, 0.5, 0), 40), seccion=(2, "Dentro del cable"), cielo="#1d4f7a", colorSuelo="#c2a878")),
        (5, esc("Cada cierto número de kilómetros llevan *repetidores*, que le devuelven la fuerza a la luz, porque se va debilitando con la distancia.",
               [{"tipo": "cilindro", "radio": 0.15, "alto": 12, "color": "#2a2d34", "rot": [0, 0, 90], "apoyado": False, "pos": [0, 0.5, 0]},
                {"tipo": "cilindro", "radio": 0.5, "alto": 1.4, "color": "#9aa1ab", "metal": 0.6, "rot": [0, 0, 90], "apoyado": False, "pos": [0, 0.5, 0], "etiqueta": "Repetidor", "etiquetaClase": "acento", "etiquetaPos": [0, 0.9, 0]},
                {"tipo": "flujo", "puntos": [[-6, 0.5, 0.2], [6, 0.5, 0.2]], "color": "#ffffff", "cuantas": 8, "tam": 0.1, "brillo": 2}], cam((0, 1.4, 6), (0, 0.6, 0), 40), seccion=(3, "Luz"))),
        (10, esc("Muchos de los cables nuevos los pagan gigantes como Google, Meta, Microsoft o Amazon. Y si se corta uno, el tráfico se desvía por otros: por eso internet casi nunca se cae del todo.",
                TIERRA_CABLES, cam((0, 3, 11), (0, 0, 0), 40, orbita=60), seccion=(6, "Averías"), mundo="espacio"))],
    5: [(1, esc("Esas líneas son de un material curioso: conduce la electricidad y, aun así, es transparente. Normalmente, *óxido de indio y estaño*.",
               MOVIL_PLANO + REJILLA, cam((2, 2.6, 2.4), (0, 0, 0), 40, orbita=40), seccion=(1, "La rejilla"))),
        (7, esc("Funciona hasta con una *salchicha*: lo importante es que conduzca la electricidad, no que sea un dedo. Por eso los lápices táctiles llevan la punta de goma conductora.",
               MOVIL_PLANO + REJILLA + [{"tipo": "capsula" if False else "cilindro", "radio": 0.16, "alto": 1.4, "color": "#c0583a", "pos": [0.1, 1.6, 0.1], "rot": [0, 0, 15], "anim": [{"t": 0.3, "pos": [0.1, 0.15, 0.1], "dur": 0.2}]}],
               cam((2.5, 2.6, 2.5), (0, 0.4, 0), 40), seccion=(4, "Guantes y agua"))),
        (9, esc("Las pantallas antiguas, las *resistivas*, funcionaban por presión: dos láminas que se tocaban al apretar. Por eso se usaban con un punzón.",
               [{"tipo": "caja", "tam": [2.4, 0.04, 1.6], "color": "#cfd6e0", "pos": [0, 0.2, 0], "anim": [{"t": 0.4, "pos": [0, 0.1, 0], "dur": 0.1}]}, {"tipo": "caja", "tam": [2.4, 0.04, 1.6], "color": "#9aa1ab", "pos": [0, 0, 0]},
                {"tipo": "cilindro", "radio": 0.04, "radio2": 0.01, "alto": 1.2, "color": "#2a2d34", "pos": [0.3, 1.5, 0.2], "anim": [{"t": 0.35, "pos": [0.3, 0.25, 0.2], "dur": 0.1}]}],
               cam((0, 2, 3.4), (0, 0.3, 0), 40), seccion=(5, "Antes"))),
        (10, esc("Y un detalle listo: si la mancha que detecta es muy grande, como la palma de tu mano, el móvil entiende que es un roce sin querer y la ignora.",
                MOVIL_PLANO + REJILLA + [{"tipo": "esfera", "radio": 0.5, "color": "#e8b48a", "op": 0.7, "pos": [0.4, 0.15, 0.8], "esc": [1, 0.2, 1.3], "aparece": "@palma"}],
                cam((0, 4.5, 2.5), (0, 0, 0), 40), seccion=(5, "Antes")))],
    6: [(2, esc("Uno moderno es tan pequeño que, en el grosor de un pelo, cabrían *más de mil* en fila.",
               [{"tipo": "cilindro", "radio": 1.2, "alto": 8, "color": "#3a2516", "rot": [0, 0, 90], "apoyado": False, "pos": [0, 1.4, -1.5]}] +
               [{"tipo": "caja", "tam": [0.12, 0.12, 0.12], "color": AMARILLO, "pos": [round(-1.4 + i * 0.16, 2), 1.4, 0]} for i in range(18)],
               cam((0, 1.6, 4.5), (0, 1.3, 0), 40), seccion=(1, "El transistor"))),
        (7, esc("Es la famosa *ley de Moore*: desde los años setenta, el número de transistores en un chip se ha duplicado, más o menos, cada dos años.",
               [{"tipo": "caja", "tam": [0.6, h, 0.6], "color": AZUL if k < 6 else AMARILLO, "redondo": True, "pos": [-3 + k * 0.75, 0, 0], "aparece": round(0.1 + k * 0.08, 2)} for k, h in enumerate([0.1, 0.2, 0.4, 0.8, 1.2, 1.7, 2.3, 3.1, 4])],
               cam((0, 2.4, 9), (0, 1.6, 0), 40), seccion=(4, "Cada vez más"))),
        (9, esc("Los chips más avanzados se fabrican sobre todo en *Taiwán*. Y las máquinas que dibujan con esa luz solo las fabrica una empresa, la neerlandesa *ASML*: cada una cuesta cientos de millones.",
               [{"tipo": "caja", "tam": [3, 2.2, 2], "color": "#e9ebee", "redondo": True, "pos": [0, 0, 0]}, {"tipo": "cilindro", "radio": 0.5, "alto": 1, "color": "#b77cff", "brillo": 0.6, "pos": [0, 2.2, 0], "aparece": "@luz"}],
               cam((3, 3, 6), (0, 1.2, 0), 40, orbita=40), seccion=(5, "Cómo se fabrica")))],
    7: [(2, esc("Los iones de litio son átomos de litio a los que les falta un electrón; por eso tienen carga y se pueden mover empujados por la electricidad.",
               [{"tipo": "esfera", "radio": 0.6, "color": AMARILLO, "pos": [0, 1.2, 0], "etiqueta": "Li⁺", "etiquetaClase": "acento", "etiquetaPos": [0, 0.9, 0]},
                {"tipo": "esfera", "radio": 0.15, "color": AZUL, "brillo": 1, "pos": [1.6, 1.2, 0], "anim": [{"t": 0.3, "pos": [3.5, 1.8, 0], "dur": 0.4}], "etiqueta": "e⁻", "etiquetaClase": "azul"}],
               cam((0.8, 1.6, 5), (0.8, 1.2, 0), 40), seccion=(2, "Cargar"))),
        (3, esc("El grafito del ánodo es como un hotel de muchas plantas: los iones se meten entre sus capas y se quedan ahí, esperando.",
               [{"tipo": "caja", "tam": [3, 0.12, 1.6], "color": "#3a3d44", "pos": [0, k * 0.45, 0]} for k in range(6)] +
               [{"tipo": "esfera", "radio": 0.13, "color": AMARILLO, "pos": [round(-1.2 + (k % 4) * 0.8, 2), round(0.3 + (k // 4) * 0.45, 2), 0.3], "aparece": round(0.2 + k * 0.05, 2)} for k in range(12)],
               cam((1.5, 2, 5), (0, 1.1, 0), 40), seccion=(2, "Cargar"))),
        (5, esc("Un *ciclo* de carga es gastar el cien por cien de la capacidad, aunque sea en varias veces. Y los fabricantes diseñan las baterías para conservar alrededor del ochenta por ciento tras cientos de ciclos.",
               [{"tipo": "bateria", "pos": [0, 1, 0], "gira": 20}], cam((0, 1.6, 6), (0, 1, 0), 40), seccion=(4, "El desgaste"))),
        (8, esc("Y si ves que tu batería se _hincha_, deja de usar el aparato y llévalo a reparar: una batería abombada es peligrosa.",
               [{"tipo": "telefono", "pos": [0, 1, 0], "rot": [-20, 20, 0], "esc": 1.4}, {"tipo": "texto3d", "texto": "⚠", "color": ROJO, "ancho": 1.8, "tamLetra": 220, "pos": [1.5, 2.4, 0.3], "aparece": "@hincha", "late": [0.08, 6]}],
               cam((0, 1.6, 5), (0, 1.1, 0), 40), seccion=(5, "Cómo cuidarla")))],
    8: [(3, esc("Cuanto más se inclina el ala, más aire desvía... hasta un límite: si se pasa, el aire se despega de ella y el ala entra en _pérdida_.",
               [{"tipo": "ala", "pos": [0, 1.5, 0], "rot": [0, 0, -6], "anim": [{"t": 0.3, "rot": [0, 0, -24], "dur": 0.4}]}, AIRE(2.2, 0.4), AIRE(1.0, 0.7)],
               cam((0, 1.6, 8), (0, 1.3, 0), 40), seccion=(2, "El ala"), cielo="#bfe0f7", mundo="vacio", suelo=False)),
        (6, esc("Por eso, al despegar y aterrizar, los aviones sacan los *flaps*: piezas que agrandan y curvan el ala para poder volar más despacio sin caer.",
               [{"tipo": "ala", "pos": [0, 1.5, 0], "rot": [0, 0, -6]}, {"tipo": "caja", "tam": [1.2, 0.1, 1.2], "color": "#c9ced6", "pos": [2.4, 1.35, 0], "rot": [0, 0, -5], "apoyado": False, "anim": [{"t": 0.3, "pos": [2.7, 1.05, 0], "rot": [0, 0, -30], "dur": 0.3}], "etiqueta": "Flap", "etiquetaClase": "acento"}],
               cam((0, 1.6, 8), (0.6, 1.3, 0), 40), seccion=(5, "Velocidad"), cielo="#bfe0f7", mundo="vacio", suelo=False)),
        (8, esc("Para hacerte una idea: un Airbus *A380* puede pesar al despegar más de quinientas setenta toneladas. Y sus motores tragan aire, lo comprimen, lo calientan quemando combustible y lo expulsan a enorme velocidad.",
               [{"tipo": "avion", "pos": [0, 1.5, 0], "rot": [0, -35, 0], "esc": 1.2, "flota": 0.08}], cam((0, 3, 12), (0, 1.5, 0), 40, orbita=50), seccion=(5, "Velocidad"), cielo="#bfe0f7", mundo="vacio", suelo=False))],
    9: [(1, esc("Wifi es solo un nombre comercial. Por detrás hay unas normas técnicas con un nombre mucho menos bonito: *IEEE ochocientos dos once*.",
               [{"tipo": "router", "pos": [0, 0.2, 0]}, letrero("IEEE 802.11", 0, 2.2, ancho=4.5, color=AZUL, aparece="@ieee")], cam((0, 2, 6), (0, 1, 0), 40), seccion=(1, "Ondas de radio"))),
        (3, esc("Los routers modernos no lanzan la señal a lo loco: con varias antenas la *dirigen* hacia tu móvil. Esa técnica se llama beamforming.",
               [{"tipo": "router", "pos": [-3, 0.2, 0]}, {"tipo": "telefono", "pos": [3, 1.2, 0]}, {"tipo": "ondas", "pos": [-2.4, 1, 0], "color": AZUL, "radio": 5, "arco": 40, "aparece": "@dirigen"}],
               cam((0, 2.4, 9), (0, 1, 0), 40), seccion=(2, "Datos en la onda"))),
        (7, esc("Y tranquilo: son ondas de muy poca energía. No tienen fuerza para romper moléculas ni dañar el ADN, como sí hacen los rayos X. Un router emite con menos potencia que una bombilla.",
               [{"tipo": "router", "pos": [-1.5, 0.2, 0]}, {"tipo": "ondas", "pos": [-1.5, 1, 0], "color": AZUL, "radio": 3}, {"tipo": "esfera", "radio": 0.5, "color": "#fff3b0", "brillo": 1.2, "pos": [2, 1.4, 0]}],
               cam((0, 2, 7), (0, 1, 0), 40), seccion=(6, "Un truco")))],
    10: [(1, esc("Faraday era hijo de un herrero y apenas fue a la escuela. Aprendió ciencia leyendo los libros que encuadernaba cuando era aprendiz.",
                [persona(0, pose="pensar", camisa="#5a4632"), {"tipo": "caja", "tam": [0.5, 0.7, 0.15], "color": ROJO, "redondo": True, "pos": [0.35, 1.0, 0.35], "apoyado": False}],
                cam((0, 1.6, 4.5), (0, 1.2, 0), 40), seccion=(1, "Faraday"))),
         (2, esc("Su descubrimiento también es la base de los generadores: casi toda la electricidad que llega a tu enchufe se produce por inducción.",
                [{"tipo": "bobina", "radio": 1, "vueltas": 8, "pos": [0, 1, 0], "rot": [0, 0, 90]}, {"tipo": "iman", "largo": 1.6, "pos": [0, 1, 0], "rot": [0, 0, 0], "gira": 180}],
                cam((0, 2, 6), (0, 1, 0), 40), seccion=(1, "Faraday"))),
         (6, esc("Las dos bobinas tienen que estar muy cerca, a pocos milímetros. Por eso una funda gruesa, o con piezas de metal, puede impedir la carga.",
                BASE + MOVIL_ARRIBA(0.7), cam((3, 1.2, 3), (0, 0.4, 0), 40), seccion=(4, "Alinearlo"))),
         (9, esc("Y las cocinas de inducción usan el mismo truco, pero calentando directamente el metal de la sartén.",
                [{"tipo": "caja", "tam": [3, 0.2, 3], "color": "#1d1d1f", "pos": [0, 0, 0]}, {"tipo": "cilindro", "radio": 1, "alto": 0.3, "color": "#9aa1ab", "metal": 0.7, "pos": [0, 0.2, 0]},
                 {"tipo": "ondas", "pos": [0, 0.15, 0], "color": "#ff7a1a", "radio": 1.2, "plano": "suelo"}], cam((0, 3, 4), (0, 0.3, 0), 40), seccion=(7, "No es nuevo")))],
}
for n, extras in EXTRAS.items():
    for despues, escena in sorted(extras, key=lambda x: -x[0]):
        VIDEOS[n - 1]["escenas"].insert(despues + 1, escena)

# ------------------------------------------------------------------ escribir
for n, v in enumerate(VIDEOS, 1):
    carpeta = RAIZ / f"tecnologia-por-dentro-{n}"
    carpeta.mkdir(exist_ok=True)
    for i, sc in enumerate(v["escenas"]):
        sc.setdefault("id", f"e{i}")
    guion = {"estilo": "explicativo", "marca": MARCA, "escenas": v["escenas"]}
    (carpeta / "guion3d.json").write_text(json.dumps(guion, ensure_ascii=False, indent=1), encoding="utf-8")
    info = {"carpeta": "ciencia", "serie": "Tecnología por dentro", "episodio": n, "tema": f"Tecnologia por dentro {n}",
            "titulo": f"{v['titulo']} | Tecnología por dentro #{n}", "descripcion": v["descripcion"] + " Animación 3D explicativa.", "fuentes": v["fuentes"]}
    for k in ("miniatura", "hashtags", "gancho"):
        if k in v:
            info[k] = v[k]
    ruta_info = carpeta / "info.json"
    if ruta_info.exists():  # conserva lo añadido a mano (miniatura, hashtags…)
        info = {**json.loads(ruta_info.read_text(encoding="utf-8")), **info}
    ruta_info.write_text(json.dumps(info, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    palabras = sum(len(sc["texto"].split()) for sc in v["escenas"])
    print(f"{carpeta.name}: {len(v['escenas'])} escenas, {palabras} palabras (~{palabras / 2.7:.0f} s)")
