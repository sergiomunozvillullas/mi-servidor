"""Cinemáticas de GTA 6 (estilo de las cinemáticas de referencia del dueño): planos de cine de una ciudad tropical
ORIGINAL en 3D (noche, neones, persecuciones con sirenas, cámaras bajas y aéreas), bandas negras, color de película y
desenfoque de movimiento. Nada de Rockstar: ni imágenes, ni música, ni personajes; solo se HABLA del juego (datos).

    python palitos/_series/gta6_cine.py   -> palitos/<slug>/{guion3d,info}.json

Planos disponibles (cada uno = una frase de la voz):
  aereo(texto)          ciudad de noche desde arriba, la cámara avanza despacio
  persecucion(texto)    deportivo perseguido por 2 patrullas con sirenas; cámara baja que les sigue
  pasada(texto)         cámara a ras de suelo: los coches pasan rozándola (con «whoosh»)
  atardecer(texto)      avenida de palmeras al atardecer, travelling lento
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gta6 import AMARILLO, CIELO, CIELO_NOCHE, FUENTES_BASE, ROSA, TURQUESA, cam, coche, esc  # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent
NEON = ["#ff3fa4", "#2ee6ff", "#b44dff", "#ffcc33"]


def _ciudad(noche=True):
    objs = [{"tipo": "palmera", "pos": [x, 0, z], "alto": 4.4 + (k % 3) * 0.7} for k, x in enumerate(range(-28, 60, 7)) for z in (-3.8, 3.8)]
    if noche:
        objs += [{"tipo": "farola", "pos": [x, 0, 3.3], "rot": [0, 90, 0], "encendida": True, "intensidad": 28, "luz": NEON[i % 4]}
                 for i, x in enumerate(range(-24, 60, 12))]
    return objs


def _escena(texto, objs, camara, noche=True, **kw):
    return esc(texto, _ciudad(noche) + objs, camara, mundo="ciudad", cielo=CIELO_NOCHE if noche else CIELO,
               luz="noche" if noche else "atardecer", estrellas=noche, **kw)


def aereo(texto, vertical=True):
    c = cam((-30, 26, 18), (10, 0, 0), 58 if vertical else 40, (-18, 20, 10))
    return _escena(texto, [coche(-20, -1.4, ROSA, hasta=40, faros=True), coche(50, 1.4, TURQUESA, hasta=-10, rot=180, faros=True)], c)


def persecucion(texto, vertical=True):
    objs = [coche(-6, 0, AMARILLO, hasta=60, faros=True),
            coche(-16, -1.3, "#15171c", hasta=50, faros=True, policia=True),
            coche(-24, 1.3, "#15171c", hasta=42, faros=True, policia=True)]
    c = cam((-26, 1.1, 3.2), (-8, 1.0, 0), 64 if vertical else 46, (14, 1.1, 3.0), (30, 1.0, 0))
    return _escena(texto, objs, c)


def pasada(texto, vertical=True):
    objs = [coche(-30, 0.6, AMARILLO, hasta=40, faros=True), coche(-42, -0.8, "#15171c", hasta=30, faros=True, policia=True)]
    c = cam((4, 0.45, 2.6), (-6, 0.8, 0), 70 if vertical else 50, (4, 0.5, 2.4), (10, 0.8, 0))
    return _escena(texto, objs, c)


def atardecer(texto, vertical=True):
    objs = [coche(30, -1.4, ROSA, hasta=-5, rot=180), coche(-10, 1.4, TURQUESA, hasta=36)]
    c = cam((-22, 1.6, 0.6), (14, 3.4, 0), 62 if vertical else 44, (-12, 1.8, -0.2))
    return _escena(texto, objs, c, noche=False)


VIDEOS = [dict(
    slug="gta6-cinematica-asi-es-leonida", formato="vertical", titulo_cine="Leonida",
    titulo="Así es Leonida, el mundo de GTA 6 🌴", miniatura="ASÍ ES *LEONIDA*",
    hashtags=["#gta6", "#gtavi", "#videojuegos", "#cinematica"],
    descripcion="GTA 6 transcurre en Leonida, un estado inspirado en Florida cuya gran ciudad es Vice City. "
                "Sus protagonistas son Lucía y Jason. Salió el 19 de noviembre de 2026 en PS5 y Xbox Series X|S.",
    fuentes=FUENTES_BASE,
    escenas=[
        aereo("Esto es *Leonida*, el estado inspirado en Florida donde transcurre GTA seis."),
        persecucion("Su gran ciudad es *Vice City*: neones, playas, autopistas… y mucha policía."),
        pasada("Los protagonistas son *Lucía y Jason*, una pareja que acaba metida en el mundo del crimen."),
        atardecer("Y desde el *diecinueve de noviembre*, ya se puede jugar en PS5 y Xbox Series."),
        persecucion("¿Ya estás recorriendo Leonida? Te leo en los *comentarios*."),
    ])]

if __name__ == "__main__":
    for v in VIDEOS:
        carpeta = RAIZ / v["slug"]
        carpeta.mkdir(exist_ok=True)
        for i, sc in enumerate(v["escenas"]):
            sc.setdefault("id", f"e{i}")
        guion = {"estilo": "explicativo", "formato": v["formato"], "cine": True, "titulo": v["titulo_cine"], "escenas": v["escenas"]}
        (carpeta / "guion3d.json").write_text(json.dumps(guion, ensure_ascii=False, indent=1), encoding="utf-8")
        info = {"carpeta": "videojuegos", "serie": "GTA 6", "tema": v["slug"].replace("-", " "), "titulo": v["titulo"],
                "descripcion": v["descripcion"] + " Cinemática 3D original: no son imágenes del juego ni de Rockstar Games.",
                "fuentes": v["fuentes"], "hashtags": v["hashtags"], "miniatura": v["miniatura"], "estilo": "cine",
                "ambiente_forzado": "synthwave"}
        (carpeta / "info.json").write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")
        print(carpeta.name, len(v["escenas"]), "escenas")
