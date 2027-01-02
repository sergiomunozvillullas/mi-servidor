"""Vídeos especiales de GTA 6 (lanzamiento: 19 de noviembre de 2026). 3D explicativo con escenas ORIGINALES
(ciudad tropical al atardecer, palmeras, coches, mapa esquemático): nada de imágenes ni música de Rockstar.

    python palitos/_series/gta6.py   -> palitos/gta6-<slug>/{guion3d,info}.json

Cada vídeo: dict con slug, formato (vertical = Short, horizontal = largo), titulo, miniatura, hashtags,
descripcion, fuentes y escenas. Los datos están comprobados (ver «fuentes»); lo que es rumor se dice como rumor.
"""
import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
MARCA = "GTA 6 · CUENTA ATRÁS"
ROSA, NARANJA, AMARILLO, AZUL, TURQUESA, MORADO, GRIS = "#ff4f8b", "#ff8a3d", "#ffc81f", "#2f7fe0", "#1fc7c1", "#7a4fd8", "#9aa1ab"
CIELO = "#f6a77f"          # atardecer tropical
CIELO_NOCHE = "#2a2350"

FUENTES_BASE = [
    "Rockstar Newswire – Grand Theft Auto VI llega el 19 de noviembre de 2026 https://www.rockstargames.com/newswire",
    "Rockstar Games – Grand Theft Auto VI (web oficial: Leonida, Jason y Lucía) https://www.rockstargames.com/VI",
]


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


def portada(texto, ante, titulo, sub):
    return {"texto": texto, "mundo": "vacio", "tarjeta": {"tipo": "portada", "antetitulo": ante, "titulo": titulo, "subtitulo": sub}}


def dato(texto, grande, pequeno, icono=None, **kw):
    tj = {"tipo": "dato", "grande": grande, "pequeno": pequeno}
    if icono:
        tj["icono"] = icono
    tj["encima"] = True
    return dict(calle(texto, noche=kw.pop("noche", False), vertical=kw.pop("vertical", False), camara=FONDO_TARJETA), tarjeta=tj, **kw)


def lista(texto, titulo, items, color="rojo", **kw):
    tj = {"tipo": "lista", "titulo": titulo, "color": color, "encima": True, "items": [{"texto": t, "en": e} for t, e in items]}
    return dict(calle(texto, noche=kw.pop("noche", False), camara=FONDO_TARJETA), tarjeta=tj, **kw)


def final(texto, pregunta, aviso="TE LEO EN LOS COMENTARIOS"):
    return {"texto": texto, "mundo": "vacio", "tarjeta": {"tipo": "final", "titulo": "GTA 6", "pregunta": pregunta, "aviso": aviso}}


def letrero(txt, x, y, z=0, color="#ffffff", ancho=3, aparece=None, **kw):
    d = {"tipo": "texto3d", "texto": txt, "color": color, "ancho": ancho, "alto": 0.6, "pos": [x, y, z], **kw}
    if aparece is not None:
        d["aparece"] = aparece
    return d


def palmeras(xs, z=2.2, alto=4.5):
    return [{"tipo": "palmera", "pos": [x, 0, z + (i % 2) * 0.6], "alto": alto + (i % 3) * 0.6} for i, x in enumerate(xs)]


def coche(x, z, color, hasta=None, rot=0, **kw):
    d = {"tipo": "coche", "pos": [x, 0, z], "color": color, "rot": [0, rot, 0], **kw}
    if hasta is not None:
        d["anim"] = [{"t": 0, "pos": [hasta, 0, z], "dur": 1}]
    return d


def calle(texto, extra=None, camara=None, noche=False, vertical=False, seccion=None, **kw):
    """Avenida tropical al atardecer (o de noche), vista a lo largo de la calle: edificios a los lados, palmeras y coches."""
    objs = [{"tipo": "palmera", "pos": [x, 0, z], "alto": 4.4 + (k % 3) * 0.7} for k, x in enumerate(range(-14, 30, 7)) for z in (-3.6, 3.6)]
    objs += [coche(34, -1.4, ROSA, hasta=0, rot=180, faros=noche), coche(-6, 1.4, TURQUESA, hasta=40, faros=noche), coche(16, 1.4, AMARILLO, hasta=50, faros=noche)]
    if noche:
        objs += [{"tipo": "farola", "pos": [x, 0, 3.2], "rot": [0, 90, 0], "encendida": True, "intensidad": 25} for x in (-8, 6, 20)]
    c = camara or (cam((-22, 2.2, 0.4), (12, 4.5, 0), 62, (-18, 2.6, -0.4)) if vertical else cam((-22, 2.4, 0.5), (14, 3.2, 0), 44, (-17, 2.6, -0.3)))
    return esc(texto, objs + (extra or []), c, seccion, mundo="ciudad", cielo=CIELO_NOCHE if noche else CIELO,
               luz="noche" if noche else "atardecer", estrellas=noche, **kw)


def playa(texto, extra=None, camara=None, vertical=False, seccion=None):
    objs = [{"tipo": "palmera", "pos": [-3, 0.2, -2], "alto": 4.6}, {"tipo": "palmera", "pos": [3.5, 0.2, -4], "alto": 5.2},
            {"tipo": "esfera", "radio": 2.2, "color": "#ffcf6b", "brillo": 1.2, "pos": [0, 4, -40]}]
    c = camara or (cam((0, 2.6, 14), (0, 2.2, 0), 46) if vertical else cam((0, 2, 9), (0, 1.6, 0), 40, (1, 2.1, 8.4)))
    return esc(texto, objs + (extra or []), c, seccion, mundo="playa", cielo=CIELO, luz="atardecer", colorMar="#2aa6c9")


def mapa(texto, resaltar=None, camara=None, seccion=None, vertical=False):
    """Mapa ESQUEMÁTICO y original de un estado tropical (no es el mapa del juego): regiones como bloques de color."""
    regiones = [  # (nombre, x, z, ancho, fondo, color)
        ("Mount Kalaga", -2.4, -4.2, 3.2, 2.2, "#4f8a4a"), ("Port Gellhorn", 1.4, -4.6, 2.6, 1.6, "#9aa1ab"),
        ("Ambrosia", 0.2, -1.9, 2.8, 1.8, "#c9a24a"), ("Grassrivers", -0.6, 0.6, 3.0, 2.0, "#5fa36a"),
        ("Vice City", 1.9, 2.6, 2.2, 2.0, ROSA), ("Leonida Keys", -0.4, 4.6, 3.4, 0.6, TURQUESA)]
    objs = [{"tipo": "caja", "tam": [60, 0.05, 60], "color": "#2a86c9", "pos": [0, -0.05, 0]}]
    for k, (n, x, z, w, f, col) in enumerate(regiones):
        on = resaltar is None or n in resaltar
        objs.append({"tipo": "caja", "tam": [w, 0.35 if on else 0.2, f], "color": col if on else "#c9c3b5", "redondo": True, "pos": [x, 0, z],
                     "aparece": round(0.05 + k * 0.06, 2) if resaltar is None else 0,
                     **({"etiqueta": n, "etiquetaClase": "acento" if resaltar and n in resaltar else "", "etiquetaPos": [0, 0.6, 0]} if on else {})})
    c = camara or (cam((0, 18, 9), (0, 0, 0.3), 46) if vertical else cam((0, 11.5, 10.5), (0, 0, 1.3), 42, (0.5, 10.5, 9.6)))
    return esc(texto, objs, c, seccion, mundo="vacio", cielo="#1b4f7a", suelo=False)


def dos(texto, seccion=None, vertical=False):
    objs = [{"tipo": "persona", "pos": [-1, 0, 0], "camisa": ROSA, "pantalon": "#2d3446", "peloLargo": True, "pose": "de_pie", "rot": [0, 16, 0],
             "etiqueta": "Lucía", "etiquetaClase": "acento", "etiquetaPos": [0, 2.3, 0]},
            {"tipo": "persona", "pos": [1, 0, 0], "camisa": "#3a4a5c", "pantalon": "#2d3446", "pose": "de_pie", "rot": [0, -20, 0],
             "etiqueta": "Jason", "etiquetaClase": "azul", "etiquetaPos": [0, 2.3, 0]},
            coche(0, -3, ROSA, rot=10)] + palmeras([-4, 4], z=-4)
    c = cam((0, 1.8, 9), (0, 1.3, 0), 40) if vertical else cam((0, 1.6, 6.5), (0, 1.2, 0), 40, (0.6, 1.5, 6))
    return esc(texto, objs, c, seccion, mundo="estudio", cielo=CIELO, colorSuelo="#e9c9a8", luz="atardecer")


# fondo para las tarjetas: la avenida vista algo de lado, para que la tarjeta no tape lo importante
FONDO_TARJETA = cam((-20, 2.0, -1.6), (14, 4.2, 1.2), 50, (-16, 2.3, -1.2))

VIDEOS = []

# ================================================================== SHORT 1 · hora en España
VIDEOS.append(dict(
    slug="gta6-a-que-hora-sale-en-espana", formato="vertical",
    titulo="¿A qué hora sale GTA 6 en España? 🕛", miniatura="GTA 6: ¿A QUÉ *HORA* SALE?",
    hashtags=["#gta6", "#gtavi", "#videojuegos", "#ps5", "#xbox"],
    descripcion="GTA 6 sale el jueves 19 de noviembre de 2026 en PS5 y Xbox Series X|S. Se desbloquea a medianoche de cada país: "
                "00:00 del jueves 19 en la España peninsular y 23:00 del miércoles 18 en Canarias. Nueva Zelanda juega unas 12 horas antes. "
                "Varios medios hablan de una descarga de más de 200 GB (cifra no confirmada por Rockstar).",
    fuentes=FUENTES_BASE + ["eldiario.es – Horarios de lanzamiento de GTA 6 por países https://www.eldiario.es/spin/horarios-lanzamiento-gta-6-paises-hora-empieza-jugarse-pm_1_13654645.html",
                            "3DJuegos – ¿A qué hora se podrá jugar GTA 6? https://www.3djuegos.com/juegos/grand-theft-auto-vi/guias-y-trucos/a-que-hora-se-podra-jugar-gta-6-estos-todos-horarios-clasificados-paises"],
    escenas=[
        calle("GTA seis sale *este jueves*. Pero ¿a qué hora exacta vas a poder jugar en España?", vertical=True,
              rotulos=[{"texto": "JUEVES 19 NOV", "x": 0.5, "y": 0.16, "tam": 110, "fuente": "anton", "color": "#ffc81f", "fondo": "rgba(0,0,0,.55)", "t": 0.25}]),
        dato("En la península se desbloquea a las *doce de la noche*, justo cuando el miércoles pasa a jueves diecinueve.", "00:00", "jueves 19 · España peninsular", icono="🕛"),
        dato("En Canarias, una hora antes: a las *once de la noche* del miércoles.", "23:00", "miércoles 18 · Canarias", icono="🏝️"),
        calle("Rockstar lo lanza a medianoche de cada país. Así que los primeros en jugar serán los de *Nueva Zelanda*, unas doce horas antes que tú.", noche=True, vertical=True),
        dato("Solo en PS5 y Xbox Series. Y ve haciendo sitio: varios medios hablan de *más de doscientos gigas* de descarga.", "+200 GB", "según varios medios (sin confirmar)", icono="💾"),
        final("¿Vas a jugar esa misma noche o esperas al día siguiente? Te leo en los *comentarios*.", "¿JUGARÁS ESA NOCHE?"),
    ]))

# ================================================================== SHORT 2 · récords del tráiler
VIDEOS.append(dict(
    slug="gta6-el-trailer-que-rompio-records", formato="vertical",
    titulo="El tráiler de GTA 6 que rompió 3 récords Guinness 🏆", miniatura="90 MILLONES *EN 24 H*",
    hashtags=["#gta6", "#gtavi", "#récord", "#videojuegos", "#rockstar"],
    descripcion="El primer tráiler de GTA 6 (diciembre de 2023) logró 90,4 millones de visualizaciones en YouTube en 24 horas y Guinness le reconoció "
                "tres récords, entre ellos la revelación de un videojuego más vista en 24 horas y el tráiler de videojuego con más «me gusta» (8,9 millones). "
                "Del segundo tráiler (mayo de 2025), Rockstar dijo que sumó más de 475 millones de visualizaciones en 24 horas contando todas las plataformas.",
    fuentes=["Push Square – GTA 6 trailer pulls 90 million views in 24 hours, sets new world records https://www.pushsquare.com/news/2023/12/gta-6-trailer-pulls-90-million-views-in-24-hours-sets-new-world-records",
             "TechCrunch – GTA VI trailer breaks MrBeast's record for most YouTube views in 24 hours https://techcrunch.com/2023/12/05/grand-theft-auto-vi-trailer-breaks-mrbeasts-record-for-most-youtube-views-in-24-hours/",
             "TweakTown – GTA 6 Trailer 2 fails to beat the world record set by Trailer 1 (475 M en todas las plataformas según Rockstar) https://www.tweaktown.com/news/105101/grand-theft-auto-6-trailer-2-fails-to-beat-the-world-record-set-by-1/index.html"],
    escenas=[
        calle("Diciembre de dos mil veintitrés. Rockstar publica el primer tráiler de GTA seis... y pasa algo *nunca visto*.", noche=True, vertical=True),
        dato("En solo veinticuatro horas: *noventa millones* de visualizaciones en YouTube.", "90 M", "visualizaciones en 24 h (YouTube)", icono="▶️"),
        lista("Guinness le dio *tres récords*: la revelación de un videojuego más vista en un día, el tráiler con más me gusta, casi nueve millones, y le quitó el récord de un día a *MrBeast*.",
              "3 RÉCORDS GUINNESS", [("Revelación de videojuego más vista en 24 h", "revelación"), ("Tráiler con más «me gusta»: 8,9 M", "gusta"), ("Superó el récord de MrBeast", "MrBeast")]),
        dato("Y del segundo tráiler, en mayo de dos mil veinticinco, Rockstar dijo que sumó *cuatrocientos setenta y cinco millones* de visitas en un día, contando todas las plataformas.", "475 M", "en 24 h, todas las plataformas (Rockstar)", icono="🔥"),
        final("Ahora que el juego ya está a la venta, ¿batirá también el récord de *ventas*? Te leo.", "¿BATIRÁ EL RÉCORD DE VENTAS?"),
    ]))

# ================================================================== SHORT 3 · 13 años
VIDEOS.append(dict(
    slug="gta6-13-anos-esperando", formato="vertical",
    titulo="13 años esperando GTA 6 ⏳ (y dos retrasos)", miniatura="*13 AÑOS* ESPERANDO",
    hashtags=["#gta6", "#gtav", "#gtavi", "#videojuegos", "#gaming"],
    descripcion="GTA V salió en septiembre de 2013 y ha vendido más de 200 millones de copias. GTA VI se confirmó en febrero de 2022, iba a salir en otoño de 2025, "
                "se retrasó al 26 de mayo de 2026 y después al 19 de noviembre de 2026.",
    fuentes=FUENTES_BASE + ["Take-Two Interactive – resultados trimestrales (ventas de GTA V) https://www.take2games.com/ir",
                            "Endgame Tools – GTA 6 release date: November 19, 2026, not delayed again https://endgametools.com/en/gta-6/news/gta-6-release-date-latest-news"],
    escenas=[
        playa("GTA cinco salió en *septiembre de dos mil trece*. Si entonces tenías doce años, hoy tienes veinticinco.", vertical=True),
        dato("Desde entonces ha vendido *más de doscientos millones* de copias. Uno de los juegos más vendidos de la historia.", "+200 M", "copias vendidas de GTA V", icono="💰"),
        lista("Y la espera de GTA seis ha sido larga: confirmado en dos mil veintidós, primer tráiler en dos mil veintitrés, y dos retrasos en dos mil veinticinco.",
              "EL CAMINO", [("2022 · Rockstar lo confirma", "confirmado"), ("2023 · primer tráiler", "tráiler"), ("2025 · dos retrasos", "retrasos")], color="azul"),
        dato("Iba a salir en otoño de dos mil veinticinco. Luego, el veintiséis de mayo. Y al final, el *diecinueve de noviembre*.", "19 NOV", "la fecha definitiva (2026)", icono="📅"),
        final("Trece años después, por fin está aquí. ¿Ya lo estás *jugando*?", "¿YA LO ESTÁS JUGANDO?"),
    ]))

# ================================================================== LARGO 1 · todo lo que debes saber
VIDEOS.append(dict(
    slug="gta6-todo-lo-que-debes-saber", formato="horizontal",
    titulo="GTA 6: todo lo que debes saber antes del lanzamiento", miniatura="GTA 6: *TODO* LO QUE DEBES SABER",
    hashtags=["#gta6", "#gtavi", "#videojuegos", "#ps5", "#xboxseriesx"],
    descripcion="Guía rápida antes del 19 de noviembre de 2026: fecha y hora en España, plataformas, precio de referencia, descarga, protagonistas (Jason y Lucía), "
                "el estado de Leonida y sus regiones, y qué es oficial y qué es rumor. Imágenes 3D originales (no son del juego).",
    fuentes=FUENTES_BASE + ["Vandal – Guía de reserva de GTA 6: precio, ediciones y novedades https://vandal.elespanol.com/noticia/1350791112/guia-de-reserva-de-gta-6-precio-hora-ediciones-y-todas-las-novedades-confirmadas-por-rockstar/",
                            "eldiario.es – Horarios de lanzamiento de GTA 6 por países https://www.eldiario.es/spin/horarios-lanzamiento-gta-6-paises-hora-empieza-jugarse-pm_1_13654645.html",
                            "TechCrunch – GTA VI trailer breaks YouTube records https://techcrunch.com/2023/12/05/grand-theft-auto-vi-trailer-breaks-mrbeasts-record-for-most-youtube-views-in-24-hours/"],
    escenas=[
        portada("Faltan horas para el juego más esperado de la década. Esto es *todo lo que tienes que saber* de GTA seis antes de que salga.", MARCA, "GTA 6: todo lo que debes saber", "Fecha, precio, protagonistas, mapa… y qué es rumor"),
        calle("Empecemos por lo importante: sale el *jueves diecinueve de noviembre* de dos mil veintiséis.", seccion=(1, "La fecha")),
        dato("En la España peninsular se desbloquea a las *doce de la noche*, al pasar del miércoles al jueves. En Canarias, a las once del miércoles.", "00:00", "jueves 19 · península (23:00 en Canarias)", icono="🕛", seccion={"n": "1", "t": "La fecha"}),
        calle("Rockstar lo lanza a la medianoche de cada país, así que va *por husos horarios*: Nueva Zelanda juega unas doce horas antes que España, y Estados Unidos, varias horas después.", noche=True, seccion=(1, "La fecha")),
        lista("Las plataformas: solo *PlayStation cinco* y *Xbox Series*. No sale en PS cuatro ni en Xbox One. ¿Y en PC? Rockstar no ha dado fecha.",
              "PLATAFORMAS", [("PlayStation 5", "PlayStation"), ("Xbox Series X|S", "Xbox"), ("PC: sin fecha anunciada", "PC")], color="azul"),
        lista("El precio de referencia en España es de *setenta y nueve con noventa y nueve* euros la edición normal, y noventa y nueve con noventa y nueve la Ultimate. Algunas tiendas lo venden más caro, así que compara.",
              "PRECIO (REFERENCIA)", [("Edición estándar: 79,99 €", "setenta"), ("Edición Ultimate: 99,99 €", "Ultimate"), ("Compara tiendas", "compara")]),
        dato("Y prepara la consola: varios medios hablan de una descarga de *más de doscientos gigas*. Rockstar no lo ha confirmado, pero mejor deja espacio de sobra.", "+200 GB", "según varios medios (sin confirmar)", icono="💾"),
        dos("Ahora, la historia. Por primera vez en la saga moderna hay *dos protagonistas* en pareja: *Lucía Caminos* y *Jason Duval*.", seccion=(2, "Los protagonistas")),
        dos("El primer tráiler empieza con Lucía en la *cárcel*. Jason tiene pasado militar. Juntos, y al estilo de Bonnie y Clyde, se meten en algo que se les va de las manos.", seccion=(2, "Los protagonistas")),
        mapa("La acción ocurre en *Leonida*, un estado inventado inspirado en *Florida*. Y su gran ciudad es la mítica *Vice City*.", resaltar=["Vice City"], seccion=(3, "Leonida")),
        mapa("Rockstar ha enseñado seis zonas: Vice City, los cayos de Leonida Keys, los pantanos de Grassrivers, Port Gellhorn, Ambrosia y la montaña de *Mount Kalaga*.", seccion=(3, "Leonida")),
        playa("De los tráilers se sabe que habrá playas, pantanos con *caimanes*, fiestas, y muchísimos vídeos al estilo de las *redes sociales*, que se burlan de la vida en Florida.", seccion=(4, "Lo que se ha visto")),
        lista("Y ojo con lo que circula por internet: el tamaño exacto del mapa, la duración de la historia o el GTA Online nuevo, por ahora, son *rumores*.",
              "RUMORES (SIN CONFIRMAR)", [("Tamaño exacto del mapa", "mapa"), ("Duración de la historia", "duración"), ("El nuevo GTA Online", "Online")], color="azul", seccion={"n": "5", "t": "Rumores"}),
        dato("Para que te hagas una idea de la expectación: el primer tráiler hizo *noventa millones* de visitas en YouTube en un solo día. Récord Guinness.", "90 M", "visitas en 24 h · récord Guinness", icono="🏆"),
        lista("En resumen: jueves diecinueve a medianoche, PS cinco y Xbox Series, unos ochenta euros, Lucía y Jason, y el estado de Leonida.",
              "EN RESUMEN", [("Jueves 19 · 00:00", "jueves"), ("PS5 y Xbox Series", "Xbox"), ("~80 € la edición normal", "euros"), ("Lucía, Jason y Leonida", "Leonida")]),
        final("Y tú, ¿qué es lo primero que vas a hacer cuando lo tengas? Te leo en los *comentarios*, y suscríbete: esta semana subimos todo sobre GTA seis.", "¿QUÉ HARÁS PRIMERO?", "SUSCRÍBETE: TODO SOBRE GTA 6 ESTA SEMANA"),
    ]))

# ================================================================== LARGO 2 · Leonida
VIDEOS.append(dict(
    slug="gta6-leonida-el-mapa-explicado", formato="horizontal",
    titulo="El mapa de GTA 6 explicado: así es Leonida 🌴", miniatura="ASÍ ES *LEONIDA*",
    hashtags=["#gta6", "#leonida", "#vicecity", "#gtavi", "#videojuegos"],
    descripcion="Repaso a las seis zonas que Rockstar ha enseñado del estado de Leonida (inspirado en Florida): Vice City, Leonida Keys, Grassrivers, "
                "Port Gellhorn, Ambrosia y Mount Kalaga, y a qué lugares reales recuerdan. El mapa del vídeo es un esquema original, no el del juego.",
    fuentes=FUENTES_BASE + ["Beebom – GTA 6 map: every confirmed location in Leonida https://beebom.com/gta-6-map/",
                            "Allthings.how – GTA 6 map locations: every confirmed region in Leonida https://allthings.how/gta-6-map-locations-every-confirmed-region-in-leonida/"],
    escenas=[
        portada("En GTA seis no vas a recorrer solo una ciudad, sino todo un *estado*. Se llama Leonida, y hoy te lo explico zona por zona.", MARCA, "Así es Leonida", "El mapa de GTA 6, zona por zona"),
        mapa("Leonida es la versión de Rockstar de *Florida*: playas, pantanos, ciudades costeras y mucho calor. Ojo: este mapa es un *esquema* hecho por nosotros, no el del juego.", seccion=(1, "Leonida")),
        mapa("Rockstar ha enseñado *seis zonas*. Vamos con ellas, empezando por la más famosa.", seccion=(1, "Leonida")),
        calle("*Vice City*. La gran ciudad, con rascacielos, neones, playas y fiesta. Es la versión de *Miami* y vuelve a la saga por primera vez desde dos mil seis.", noche=True, seccion=(2, "Vice City")),
        calle("Vice City ya fue el escenario de GTA Vice City, en dos mil dos, ambientado en los años ochenta. Ahora vuelve en la época actual, y mucho más grande.", seccion=(2, "Vice City")),
        calle("En los tráilers ya se ven su paseo marítimo lleno de gente, sus clubes, los coches deportivos y las luces de *neón* por la noche.", noche=True, seccion=(2, "Vice City")),
        playa("Al sur, *Leonida Keys*: una cadena de islas con barcos, aguas turquesa y pequeños pueblos. Recuerda a los *Cayos de Florida*.", seccion=(3, "Leonida Keys")),
        playa("Islas unidas por puentes larguísimos sobre el mar, como la famosa *carretera de los cayos* de Florida. Ideal para lanchas y motos de agua.", seccion=(3, "Leonida Keys")),
        mapa("Justo encima, *Grassrivers*: humedales y pantanos. La versión de los *Everglades*, y sí, con caimanes.", resaltar=["Grassrivers"], seccion=(4, "Grassrivers")),
        mapa("En la Florida real, los Everglades son uno de los humedales más grandes de Estados Unidos, y allí viven *caimanes* de verdad. Rockstar lo ha llevado al juego.", resaltar=["Grassrivers"], seccion=(4, "Grassrivers")),
        mapa("En el norte, *Port Gellhorn*: una ciudad portuaria de costa, con su mejor época ya pasada. Moteles, carreteras y gente que se busca la vida.", resaltar=["Port Gellhorn"], seccion=(5, "Port Gellhorn")),
        mapa("En el interior, *Ambrosia*: una zona más industrial, con refinería y ambiente de pueblo, donde se han visto bandas de moteros.", resaltar=["Ambrosia"], seccion=(6, "Ambrosia")),
        mapa("Y *Mount Kalaga*: montaña, bosques y naturaleza, un parque perfecto para salir de la ciudad.", resaltar=["Mount Kalaga"], seccion=(7, "Mount Kalaga")),
        calle("¿Y por qué Florida? Porque en internet es famosa por sus noticias más locas, el llamado *Florida Man*. Y GTA siempre ha sido una *sátira* de Estados Unidos: el primer tráiler está lleno de vídeos virales que se burlan de eso.", seccion=(8, "¿Por qué Florida?")),
        lista("¿Y cuánto mide todo esto? Aquí cuidado: Rockstar *no ha dado cifras*. Lo que leas sobre que es dos o tres veces Los Santos son estimaciones de fans.",
              "¿CUÁNTO MIDE?", [("Rockstar no ha dado cifras", "cifras"), ("Lo demás son estimaciones", "estimaciones")], color="azul", seccion={"n": "8", "t": "El tamaño"}),
        lista("En resumen, seis zonas: Vice City, Leonida Keys, Grassrivers, Port Gellhorn, Ambrosia y Mount Kalaga.",
              "LAS 6 ZONAS", [("Vice City", "Vice"), ("Leonida Keys", "Keys"), ("Grassrivers", "Grassrivers"), ("Port Gellhorn", "Gellhorn"), ("Ambrosia", "Ambrosia"), ("Mount Kalaga", "Kalaga")]),
        final("¿Qué zona vas a explorar primero? Te leo en los *comentarios*, y suscríbete para el resto de vídeos de GTA seis.", "¿QUÉ ZONA EXPLORARÁS PRIMERO?", "SUSCRÍBETE: TODO SOBRE GTA 6"),
    ]))

# ================================================================== LARGO 3 · la historia del desarrollo
VIDEOS.append(dict(
    slug="gta6-de-la-filtracion-al-lanzamiento", formato="horizontal",
    titulo="GTA 6: de la mayor filtración de la historia al lanzamiento", miniatura="LA *FILTRACIÓN* QUE LO CAMBIÓ TODO",
    hashtags=["#gta6", "#rockstar", "#gtavi", "#videojuegos", "#historia"],
    descripcion="La historia de GTA 6 hasta su salida: la confirmación de 2022, la filtración de vídeos de desarrollo de septiembre de 2022, el primer tráiler "
                "adelantado por una filtración en diciembre de 2023, los dos retrasos de 2025 y el lanzamiento del 19 de noviembre de 2026.",
    fuentes=FUENTES_BASE + ["BBC – Grand Theft Auto VI: Rockstar confirms major leak of next game https://www.bbc.com/news/technology-62960854",
                            "BBC – Arion Kurtaj: Lapsus$ hacker sentenced to indefinite hospital order https://www.bbc.com/news/technology-67663128",
                            "TechCrunch – GTA VI trailer (publicado antes de tiempo tras filtrarse) https://techcrunch.com/2023/12/05/grand-theft-auto-vi-trailer-breaks-mrbeasts-record-for-most-youtube-views-in-24-hours/",
                            "Endgame Tools – fechas y retrasos de GTA 6 https://endgametools.com/en/gta-6/news/gta-6-release-date-latest-news"],
    escenas=[
        portada("Antes de salir, GTA seis ya había vivido de todo: la *mayor filtración* de la historia de los videojuegos, un tráiler adelantado y dos retrasos. Esta es su historia.", MARCA, "De la filtración al lanzamiento", "La historia de GTA 6 hasta el 19 de noviembre"),
        calle("Febrero de dos mil veintidós. Rockstar confirma por fin, en un comunicado, que el próximo GTA está *en desarrollo*. Sin imágenes, sin fecha. Solo eso.", seccion=(1, "2022")),
        calle("Pero en *septiembre* de ese mismo año pasa lo impensable: alguien publica en internet más de *noventa vídeos* de una versión temprana del juego.", noche=True, seccion=(1, "2022")),
        calle("Eran vídeos de pruebas, sin terminar, pero ya mostraban a una pareja de protagonistas, *un hombre y una mujer*, atracando una cafetería, y una ciudad que recordaba a Miami.", noche=True, seccion=(1, "2022")),
        dato("Rockstar lo confirmó: era real. Dijo estar *muy decepcionada*, pero aseguró que el desarrollo seguiría adelante.", "90+", "vídeos filtrados en septiembre de 2022", icono="🔓", seccion={"n": "1", "t": "2022"}),
        calle("El responsable era un joven británico de dieciocho años, de un grupo de hackers. En dos mil veintitrés, un tribunal ordenó su *internamiento indefinido* en un hospital de seguridad.", noche=True, seccion=(1, "2022")),
        calle("Noviembre de dos mil veintitrés. Rockstar anuncia que el primer tráiler llegará en *diciembre*, coincidiendo con sus veinticinco años.", seccion=(2, "El tráiler")),
        calle("Pero el día antes, el tráiler se *filtra* en redes. Rockstar reacciona y lo publica unas horas antes de lo previsto.", noche=True, seccion=(2, "El tráiler")),
        calle("En él se veía a Lucía, Vice City, playas abarrotadas y vídeos virales al estilo de las redes. Y terminaba con una sola cifra: *dos mil veinticinco*.", seccion=(2, "El tráiler")),
        dato("Y aun así fue histórico: *noventa millones* de visitas en YouTube en veinticuatro horas, y tres récords Guinness.", "90 M", "visitas en 24 h (YouTube)", icono="🏆", seccion={"n": "2", "t": "El tráiler"}),
        lista("Mayo de dos mil veinticinco: primer retraso. Del otoño de ese año pasa al *veintiséis de mayo de dos mil veintiséis*. Días después llega el segundo tráiler.",
              "PRIMER RETRASO", [("Iba a salir: otoño de 2025", "otoño"), ("Nueva fecha: 26 de mayo de 2026", "veintiséis"), ("6 de mayo de 2025: tráiler 2", "tráiler")], color="azul", seccion={"n": "3", "t": "Los retrasos"}),
        dato("Y en noviembre de dos mil veinticinco, el segundo: seis meses más, hasta el *diecinueve de noviembre* de dos mil veintiséis. Rockstar dijo que necesitaba tiempo para pulirlo.", "19 NOV 2026", "la fecha definitiva", icono="📅", seccion={"n": "3", "t": "Los retrasos"}),
        calle("Los retrasos no son raros en Rockstar: *Red Dead Redemption dos* también se retrasó dos veces antes de salir, en octubre de dos mil dieciocho. Y fue un éxito enorme.", seccion=(3, "Los retrasos")),
        playa("Desde entonces, la fecha se mantuvo. Take-Two la repitió en sus resultados, y las reservas se abrieron semanas antes.", seccion=(4, "La recta final")),
        calle("Y así llegamos al diecinueve de noviembre: a medianoche, más de doce años después de GTA cinco, GTA seis por fin salió a la venta.", noche=True, seccion=(4, "La recta final")),
        lista("En resumen: confirmado en dos mil veintidós, filtrado ese mismo año, tráiler récord en dos mil veintitrés, dos retrasos en dos mil veinticinco, y lanzamiento el diecinueve de noviembre.",
              "EN RESUMEN", [("2022 · confirmación y filtración", "filtrado"), ("2023 · tráiler récord", "récord"), ("2025 · dos retrasos", "retrasos"), ("19/11/2026 · lanzamiento", "lanzamiento")]),
        final("¿Ha merecido la pena tanta espera? Te leo en los *comentarios*.", "¿HA MERECIDO LA PENA?", "SUSCRÍBETE: TODO SOBRE GTA 6"),
    ]))

# ------------------------------------------------------------------ escribir
for n, v in enumerate(VIDEOS if __name__ == "__main__" else [], 1):
    carpeta = RAIZ / v["slug"]
    carpeta.mkdir(exist_ok=True)
    for i, sc in enumerate(v["escenas"]):
        sc.setdefault("id", f"e{i}")
    guion = {"estilo": "explicativo", "formato": v["formato"], "marca": MARCA, "escenas": v["escenas"]}
    (carpeta / "guion3d.json").write_text(json.dumps(guion, ensure_ascii=False, indent=1), encoding="utf-8")
    info = {"carpeta": "videojuegos", "serie": "GTA 6", "episodio": n, "tema": v["slug"].replace("-", " "),
            "titulo": v["titulo"], "descripcion": v["descripcion"] + " Imágenes 3D originales: no son del juego ni de Rockstar Games.",
            "fuentes": v["fuentes"], "hashtags": v["hashtags"], "miniatura": v["miniatura"], "estilo": "explicativo"}
    (carpeta / "info.json").write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")
    palabras = sum(len(sc["texto"].split()) for sc in v["escenas"])
    print(f"{carpeta.name}: {len(v['escenas'])} escenas, {palabras} palabras (~{palabras / 2.7:.0f} s)")
