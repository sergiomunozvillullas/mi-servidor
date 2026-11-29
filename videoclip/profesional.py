"""Modo «editor profesional»: vídeo real (clips de stock elegidos por la IA según cada frase), montado al ritmo.

1. La letra se junta en frases y una IA de texto decide, para cada una, qué plano buscaría un editor
   («rain on a car window at night», «girl walking alone neon street»…).
2. Se buscan esos planos en Pexels (vídeo vertical, gratis) y se bajan varios por frase, a la vez.
3. Los cortes caen en los beats (más seguidos cuando la canción tiene más energía) y cada corte usa un plano
   de la frase que suena en ese momento. El montaje, el color y los subtítulos los hace estetico.py (pro=True).
"""
import os
import random
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import requests

import estetico
import ia_texto
import objetos

SISTEMA = (
    "You are a professional music video editor. For each line of a Spanish song, write the search query you "
    "would type in a stock video site (Pexels) to find a beautiful, cinematic, REAL footage shot that matches "
    "what the line says or feels. 3 to 6 English words, concrete and visual (place, light, action, mood). "
    "Avoid text, logos and close-ups of faces talking. Prefer vertical-friendly shots.")
EJEMPLOS = [("Me ahogo en tu recuerdo", "underwater light rays slow motion"),
            ("Las luces de la ciudad no me dejan dormir", "city lights night window bokeh"),
            ("Tú y yo bailando bajo la lluvia", "couple dancing in the rain night")]
RESERVA_CHICAS = ["woman neon lights portrait", "goth girl dark", "model posing club lights", "girl pink hair neon",
                  "woman dancing strobe lights", "beautiful woman face colored lights"]
RESERVA = ["neon city night rain", "sunset clouds timelapse", "girl walking alone street night",
           "ocean waves slow motion", "car driving night highway lights", "smoke dark aesthetic",
           "candle flame dark", "forest fog morning"]


def _buscar(clave, q, rng, cuantos=3):
    r = requests.get("https://api.pexels.com/videos/search", headers={"Authorization": clave}, timeout=30,
                     params={"query": q, "orientation": "portrait", "per_page": 12, "size": "medium"})
    if r.status_code != 200:
        print(f"[pro] Pexels «{q}»: HTTP {r.status_code}", flush=True)
        return []
    salida = []
    for v in r.json().get("videos", []):
        archivos = [f for f in v.get("video_files", []) if f.get("width") and f.get("height")
                    and f["height"] > f["width"] and f["height"] >= 1280]
        if archivos and v.get("duration", 0) >= 3:
            mejor = min(archivos, key=lambda f: f["height"])  # el más ligero que da 1280 de alto: baja rápido
            salida.append((v["id"], mejor["link"]))
    rng.shuffle(salida)
    return salida[:cuantos]


SISTEMA_CINE = (
    "You are the editor of a cinematic music video. For each line of a Spanish song, write the search query for a "
    "REAL stock video shot that looks like a MOVIE scene and matches what the line says or feels: dynamic camera "
    "movement, action, dramatic light, slow motion or fast motion (e.g. 'car drifting night city', 'running in rain "
    "slow motion', 'drone flying over cliffs', 'neon street walking camera'). Pinterest aesthetic: most shots should "
    "show a WOMAN whose attitude fits the song's mood (sad: 'sad woman crying by window rain', 'lonely girl walking "
    "night street'; sexy: 'woman dancing neon club night', 'confident woman red light portrait'; romantic: 'couple "
    "hugging sunset golden hour'), mixed with atmospheric shots (city lights, rain, car at night). 3 to 6 English "
    "words. No text, no logos.")
SISTEMA_CHICAS = (
    "You are the editor of a hyperpop / goth / Pinterest aesthetic music video. For each line of a Spanish song, write "
    "the search query for a REAL stock video shot: mostly BEAUTIFUL YOUNG WOMEN (fashion model, goth girl in black, "
    "alt girl, e-girl, woman with pink hair, model posing under neon, woman dancing with strobe lights, girl in club "
    "lasers, close-up beautiful face colored lights), matching the feeling of the line. Strong lights, night, neon, "
    "club, dark aesthetic. 3 to 6 English words. No text, no logos.")
LITERAL = (" MOST IMPORTANT RULE: if the line names something concrete (an object, animal, place, body part, colour, "
           "action, weather, vehicle, drink, money, fire, demons, angels, a scar, pink hair, the moon…), the shot MUST "
           "show exactly that thing (e.g. 'tiene el pelo rosa' -> 'woman with pink hair', 'una cicatriz' -> 'close up "
           "scar skin', 'veo demonios' -> 'dark figure red light demon', 'champán' -> 'champagne glass toast'). Only "
           "when the line is abstract use the default style.")
SISTEMA_ANIMO = ("Read the lyrics of a Spanish song and answer with ONE word describing its mood: "
                 "triste, sexy, fiesta or romantica.")


def _buscar_mixkit(q, rng, cuantos=3):
    """Mixkit: vídeos reales gratis y sin clave (lo mismo que usa el canal de noticias)."""
    import sys
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "youtube"))
    import mixkit
    _, clips = mixkit.buscar(q, maximo=max(8, cuantos + 2))
    if not clips and len(q.split()) > 2:  # búsqueda más corta si no hay nada
        _, clips = mixkit.buscar(" ".join(q.split()[:2]), maximo=max(8, cuantos + 2))
    salida = [(f"mk{vid}", url.replace("-1080.mp4", "-720.mp4")) for vid, _, url in clips]
    rng.shuffle(salida)
    return salida[:cuantos]


def _bajar(url, ruta):
    with requests.get(url, stream=True, timeout=120) as r:
        r.raise_for_status()
        with open(ruta, "wb") as f:
            for trozo in r.iter_content(1 << 20):
                f.write(trozo)
    return ruta


def material(lineas, analisis, destino, semilla=0, tematica="", cine=False, estetica=""):
    """Devuelve (clips, puntos, efectos): un clip por cada corte del montaje, el segundo en que empieza cada corte
    y el «look» de cada plano (vhs, neon, luces, pinterest) según el ánimo de la canción (solo con cine=True)."""
    clave = os.environ.get("PEXELS_API_KEY")
    cuantos = 6 if cine else 3  # de película: muchos planos distintos (cortes cada 1-2 beats)
    buscar = (lambda c, q, r: _buscar(c, q, r, cuantos)) if clave else (lambda c, q, r: _buscar_mixkit(q, r, cuantos))
    print(f"[pro] Vídeos de {'Pexels' if clave else 'Mixkit (gratis, sin clave)'}", flush=True)
    rng = random.Random(semilla)
    grupos = objetos._agrupar(lineas, analisis.duracion, min_dur=1.8 if cine else 3.0,
                              max_grupos=20 if cine else 14) if lineas else []
    textos = [" ".join(l.texto for l in g) for g in grupos]
    sistema = (SISTEMA_CHICAS if estetica == "chicas" else SISTEMA_CINE if cine else SISTEMA) + LITERAL
    consultas = ia_texto.por_linea(textos, sistema, EJEMPLOS, aviso="La IA está eligiendo los planos",
                                   local=bool(clave)) if textos else None
    reserva = RESERVA_CHICAS if estetica == "chicas" else RESERVA
    consultas = [c or reserva[k % len(reserva)] for k, c in enumerate(consultas or [None] * len(grupos))]
    if not grupos:
        consultas = reserva[:4]
    if tematica:
        print(f"[pro] Temática pedida: {tematica}", flush=True)
    os.makedirs(destino, exist_ok=True)
    vistos, por_grupo, descargas = set(), [], []
    for k, q in enumerate(consultas):
        lista = [(i, u) for i, u in buscar(clave, q, rng) if i not in vistos]
        if not lista:
            lista = [(i, u) for i, u in buscar(clave, reserva[(k + semilla) % len(reserva)], rng) if i not in vistos]
        vistos.update(i for i, _ in lista)
        rutas = [os.path.join(destino, f"clip-{i}.mp4") for i, _ in lista]
        descargas += [(u, r) for (_, u), r in zip(lista, rutas)]
        por_grupo.append(rutas)
        print(f"[pro] «{textos[k][:40] if k < len(textos) else ''}» → {q} ({len(rutas)} planos)", flush=True)
    with ThreadPoolExecutor(6) as ex:  # se bajan todos a la vez
        hechos = set()
        for ruta in ex.map(lambda d: _intentar(*d), descargas):
            if ruta:
                hechos.add(ruta)
    por_grupo = [[r for r in g if r in hechos] for g in por_grupo]
    if not any(por_grupo):
        return None, None, None
    efecto_grupo = [None] * len(por_grupo)
    if cine:  # ánimo de la canción → qué efectos se mezclan (una misma frase lleva el mismo efecto)
        import efectos_cine
        if estetica in efectos_cine.POR_ANIMO:
            animo = estetica
        else:
            animo = (ia_texto.por_linea([" / ".join(textos)[:3000]], SISTEMA_ANIMO, [], local=False) or ["triste"])[0]
            animo = next((a for a in efectos_cine.POR_ANIMO if a in (animo or "").lower()), "triste")
        print(f"[pro] Ánimo de la canción: {animo}", flush=True)
        efecto_grupo = [rng.choice(efectos_cine.POR_ANIMO[animo]) for _ in por_grupo]
    # cortes al ritmo: más seguidos si la canción tiene energía
    energia = float(np.mean(analisis.energia)) if len(analisis.energia) else 0.5
    objetivo = (0.7 if energia > 0.5 else 1.1) if cine else (1.7 if energia > 0.55 else 2.3)
    puntos = estetico.cortes(analisis, objetivo=objetivo)[:-1]
    inicios = [g[0].inicio for g in grupos] if grupos else [0.0]
    clips, uso, efectos = [], {}, []
    for t in puntos:
        k = max([j for j, ini in enumerate(inicios) if ini - 0.3 <= t] or [0])
        # si esa frase se quedó sin planos, se usa la más cercana que sí tenga
        candidatos = sorted(range(len(por_grupo)), key=lambda j: (abs(j - k), j))
        k = next(j for j in candidatos if por_grupo[j])
        n = uso.get(k, 0)
        uso[k] = n + 1
        clips.append(por_grupo[k][n % len(por_grupo[k])])
        efectos.append(efecto_grupo[k])
    return clips, puntos, efectos


def _intentar(url, ruta):
    try:
        return _bajar(url, ruta)
    except Exception as e:  # noqa: BLE001
        print(f"[pro] No se pudo bajar {url}: {e}", flush=True)
        return None
