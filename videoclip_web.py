"""Página /videoclip: subes un trozo de tu canción y GitHub Actions crea el vídeo y lo sube a TikTok.

- La canción se guarda en la rama "canciones" del repositorio (carpeta canciones/<id>/).
- Luego se lanza el workflow .github/workflows/videoclip.yml, que deja ahí el vídeo y el resultado.
- /videoclip/tiktok sirve para conectar tu cuenta de TikTok una vez (te da el TIKTOK_REFRESH_TOKEN).
"""
import base64
import hmac
import html
import json
import os
import re
import secrets
import shutil
import subprocess
import threading
import time
import unicodedata
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from urllib.parse import urlencode

import requests
from flask import Blueprint, jsonify, redirect, request, send_file, session

import almacen
import comun

bp = Blueprint("videoclip", __name__)
API = "https://api.github.com"
RAMA = "canciones"
WORKFLOW = "videoclip.yml"
AJUSTES = os.path.join(comun.CONFIG, "videoclip.json")
TT_KEY = os.environ.get("TIKTOK_CLIENT_KEY", "")
TT_SECRET = os.environ.get("TIKTOK_CLIENT_SECRET", "")
PALETAS = ["neon", "atardecer", "oceano", "fuego", "verde", "rosa"]
TEMATICAS = ["chica aesthetic", "noche y ciudad", "verano y playa", "romántico", "triste"]
ESTILOS_LETRA = {
    "pro": "✨ Subtítulos de editor (palabra a palabra)",
    "urbano": "🖤 Lyric urbano (cursiva de color, notas largas estiradas)",
    "app": "📱 App de música en 3D (tarjetas, chat, reproductor)",
    "letras3d": "🧊 Letras 3D que entran girando y deslizándose", "chat": "💬 Chat de móvil", "notificaciones": "🔔 Notificaciones en la pantalla de bloqueo",
    "notas": "📝 Se escribe en una nota del móvil", "buscador": "🔍 Se escribe en un buscador",
    "reproductor": "🎧 Letra de reproductor de música", "postits": "🟨 Pósits que se pegan",
    "polaroid": "📸 Polaroids con la frase escrita", "ventanas": "🪟 Ventanas retro Y2K",
    "neon": "💡 Letrero de neón", "maquina": "⌨️ Máquina de escribir",
    "pantalla": "🔠 Pantalla completa palabra a palabra", "camara": "🎥 La cámara viaja entre frases"}
LETRAS = {"mezcla": "🔀 Mezcla: cambia de estilo cada 2-3 frases", **ESTILOS_LETRA,
          "aleatorio": "🎲 Un estilo distinto en cada vídeo", "clasica": "Subtítulos normales"}
ESCENARIOS = {"realista": "🎥 Realista: vídeos reales según tu letra (como las noticias)",
              "chicas": "💖 Chicas: hyperpop, gótico, Pinterest y focos (vídeo real)",
              "urbano": "🖤 Lyric urbano (palabras grandes y pequeñas, final en cursiva de color)",
              "rojo": "🔴 Rojo y negro (palabra gigante letra a letra, esfera roja, ojo de pez)",
              "pro": "🎬 Editor profesional: vídeos reales según tu letra",
              "app": "📱 App de música en 3D (reproductor, tarjeta Lyrics, chat…)",
              "poster": "🟩 Póster verde (letras gigantes de revista, duotono, cortes rápidos)",
              "tipografia": "📝 Notas tipográficas (serif en fondo blanco, palabra a palabra)",
              "mundo3d": "🧊 Mundo 3D animado según tu letra (sin fotos)",
              "historia": "🎨 Imágenes de tu letra (IA)",
              "sorpresa": "🎲 Sorpresa (uno distinto cada vez)",
              "clips": "👩 Clips aesthetic de chicas (Pexels o tus clips)",
              "lago": "🌙 Lago: la letra se refleja en el agua", "paisaje": "🏔️ Paisaje al atardecer",
              "lluvia": "🌧️ Lluvia en la ventana y luces de ciudad", "galaxia": "🌌 Viaje por la galaxia",
              "visualizador": "🎵 Visualizador de música",
              "juegos": "🎮 Juegos aleatorios (un juego distinto cada vez)",
              "carrera": "🏎️ Juego: carrera de karts",
              "corredor": "🏃 Juego: corredor de 3 carriles",
              "plataformas": "🍄 Juego: plataformas y monedas",
              "naves": "🚀 Juego: naves espaciales",
              "gemas": "💎 Juego: tablero de gemas",
              "gameplay": "🎮 Vídeo de un juego de fondo (sube tu grabación)"}
FILTROS = {"calido": "Cálido (película)", "suave": "Suave rosado", "noche": "Frío / noche", "bn": "Blanco y negro"}
POR_DEFECTO = {"hashtags": "#musica #cantante #nuevamusica #parati #fyp", "paleta": "neon",
               "modo": "directo", "privacidad": "PUBLIC_TO_EVERYONE", "publicar": True, "titulo": "",
               "estilo": "estetico", "tematica": "chica aesthetic", "filtro": "calido",
               "letra_animada": "pro", "modos_mezcla": [], "escena": "pro", "version": 4}


# --- GitHub ------------------------------------------------------------------

def _gh(metodo, ruta, **kw):
    kw.setdefault("timeout", 60)
    cab = {"Authorization": f"Bearer {almacen.TOKEN}", "Accept": "application/vnd.github+json",
           **kw.pop("headers", {})}
    return requests.request(metodo, f"{API}/repos/{almacen.REPO}{ruta}", headers=cab, **kw)


def _rama_principal():
    return _gh("GET", "").json().get("default_branch", "main")


def _asegurar_rama():
    if _gh("GET", f"/git/ref/heads/{RAMA}").status_code == 200:
        return
    sha = _gh("GET", f"/git/ref/heads/{_rama_principal()}").json()["object"]["sha"]
    r = _gh("POST", "/git/refs", json={"ref": f"refs/heads/{RAMA}", "sha": sha})
    if r.status_code not in (201, 422):
        raise RuntimeError(f"No pude crear la rama {RAMA}: {r.text[:200]}")


def _subir(ruta, contenido, mensaje, reemplazar=False):
    datos = {"message": mensaje, "branch": RAMA, "content": base64.b64encode(contenido).decode()}
    if reemplazar:  # el archivo ya existe: GitHub pide su «sha» para sobrescribirlo
        r = _gh("GET", f"/contents/{ruta}?ref={RAMA}")
        if r.status_code == 200:
            datos["sha"] = r.json().get("sha")
    r = _gh("PUT", f"/contents/{ruta}", json=datos)
    if r.status_code not in (200, 201):
        raise RuntimeError(f"GitHub no aceptó {ruta}: {r.status_code} {r.text[:200]}")


def _lanzar(carpeta):
    """No hace falta hacer nada: al guardar config.json en la rama "canciones", GitHub Actions
    arranca solo (.github/workflows/videoclip.yml). Así el token no necesita permiso de Actions."""
    return carpeta


# --- Barra de progreso -----------------------------------------------------------
# GitHub Actions avisa de cómo va (videoclip/progreso.py) a /videoclip/progreso/<carpeta> con una clave
# distinta para cada vídeo. Las claves se guardan en tu carpeta; el progreso, en /tmp (es temporal).

CLAVES = os.path.join(comun.CONFIG, "videoclip_claves.json")
PROGRESO = "/tmp/videoclip-progreso.json"
CACHE = "/tmp/videoclip-cache"
_lock = threading.Lock()
_resultados = {}  # resultados ya terminados bien (no cambian): así la lista carga rápido


def _leer_json(ruta):
    try:
        return json.load(open(ruta, encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _escribir_json(ruta, datos):
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    tmp = f"{ruta}.{uuid.uuid4().hex}.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(datos, f, ensure_ascii=False)
    os.replace(tmp, ruta)


def _apuntar_progreso(carpeta, **datos):
    with _lock:
        todo = _leer_json(PROGRESO)
        todo[carpeta] = {**todo.get(carpeta, {}), **datos, "hora": time.time()}
        todo = {k: v for k, v in todo.items() if time.time() - v.get("hora", 0) < 3 * 86400}
        _escribir_json(PROGRESO, todo)


def _progresos():
    with _lock:
        return _leer_json(PROGRESO)


def _preparar_progreso(cfg, nombre):
    """Da al vídeo su clave y la dirección a la que GitHub tiene que avisar."""
    clave = secrets.token_urlsafe(18)
    with _lock:
        claves = _leer_json(CLAVES)
        claves[nombre] = clave
        _escribir_json(CLAVES, dict(sorted(claves.items())[-80:]))
    base = request.host_url.rstrip("/")
    if os.environ.get("RENDER"):
        base = base.replace("http://", "https://")
    cfg["clave_progreso"] = clave
    cfg["url_progreso"] = f"{base}/videoclip/progreso/{nombre}"
    _apuntar_progreso(nombre, pct=2, texto="En cola: esperando a que GitHub empiece…", fin=False, ok=None,
                      archivo=cfg.get("archivo") or "", origen=cfg.get("origen") or "")


def _resultado(c):
    if c in _resultados:
        return _resultados[c]
    rr = _gh("GET", f"/contents/canciones/{c}/resultado.json?ref={RAMA}",
             headers={"Accept": "application/vnd.github.raw"})
    res = rr.json() if rr.status_code == 200 else None
    if res and res.get("ok") and "origen" not in res and c.endswith(tuple(s for s, _ in SUFIJOS)):
        try:  # vídeos de antes: de qué canción salen (para meterlos en su carpeta)
            res["origen"] = _leer_config(c).get("origen", "")
        except Exception:  # noqa: BLE001
            pass
    if res and res.get("ok") and res.get("fase") != "letra":
        _resultados[c] = res
    return res


def _archivos_rama():
    """Todas las rutas de archivos de la rama «canciones» (una sola petición)."""
    r = _gh("GET", f"/git/trees/{RAMA}?recursive=1")
    if r.status_code != 200:
        return []
    return [x["path"] for x in r.json().get("tree", []) if x.get("type") == "blob"]


def _canciones(limite=20):
    rutas = _archivos_rama()
    carpetas, ocultas = set(), set()
    for ruta in rutas:
        partes = ruta.split("/")
        if len(partes) >= 3 and partes[0] == "canciones":
            carpetas.add(partes[1])
            if partes[2] == "oculto":
                ocultas.add(partes[1])
    carpetas = sorted(carpetas - ocultas, reverse=True)[:limite]
    with ThreadPoolExecutor(8) as ex:
        return list(zip(carpetas, ex.map(_resultado, carpetas)))


def _borrar(carpetas):
    """Borra carpetas de la rama «canciones» en un solo cambio. Si otra versión usa el audio de una de ellas,
    de esa se borra solo el vídeo y se oculta (el audio sigue ahí para las demás versiones)."""
    carpetas = set(carpetas)
    progresos = _progresos()
    lista = _canciones(400)
    usadas = {((res or {}).get("origen") or (progresos.get(c) or {}).get("origen")) for c, res in lista
              if c not in carpetas}
    for intento in range(3):
        ref = _gh("GET", f"/git/ref/heads/{RAMA}").json()["object"]["sha"]
        arbol_base = _gh("GET", f"/git/commits/{ref}").json()["tree"]["sha"]
        rutas = _archivos_rama()
        cambios = []
        for c in carpetas:
            suyos = [r for r in rutas if r.startswith(f"canciones/{c}/")]
            if c in usadas:
                suyos = [r for r in suyos if r.rsplit("/", 1)[-1] in ("video.mp4", "miniatura.jpg")]
                cambios.append({"path": f"canciones/{c}/oculto", "mode": "100644", "type": "blob",
                                "content": "Borrado desde la web (el audio lo usan otras versiones)\n"})
            cambios += [{"path": r, "mode": "100644", "type": "blob", "sha": None} for r in suyos]
        if not cambios:
            return
        arbol = _gh("POST", "/git/trees", json={"base_tree": arbol_base, "tree": cambios})
        if arbol.status_code != 201:
            raise RuntimeError(f"GitHub no dejó borrar: {arbol.text[:200]}")
        commit = _gh("POST", "/git/commits", json={"message": "Borrar: " + ", ".join(sorted(carpetas)),
                                                   "tree": arbol.json()["sha"], "parents": [ref]})
        r = _gh("PATCH", f"/git/refs/heads/{RAMA}", json={"sha": commit.json()["sha"]})
        if r.status_code == 200:
            break
        time.sleep(1.5)  # alguien guardó a la vez: se reintenta
    else:
        raise RuntimeError("GitHub estaba ocupado; inténtalo otra vez.")
    with _lock:
        todo = _leer_json(PROGRESO)
        for c in carpetas:
            todo.pop(c, None)
        _escribir_json(PROGRESO, todo)
    for c in carpetas:
        _resultados.pop(c, None)
        shutil.rmtree(os.path.join(CACHE, c), ignore_errors=True)


def _ajustes():
    try:
        a = {**POR_DEFECTO, **json.load(open(AJUSTES, encoding="utf-8"))}
    except (OSError, ValueError):
        return dict(POR_DEFECTO)
    if a.get("version", 1) < 2:  # novedad: las imágenes de la letra pasan a ser lo normal
        a.update(escena="historia", version=2)
    if a.get("version", 1) < 3:  # novedad: animación 3D según la letra en vez de fotos
        a.update(escena="mundo3d", version=3)
    if a.get("version", 1) < 4:  # novedad: montaje de editor profesional con vídeo real
        a.update(escena="pro", letra_animada="pro", version=4)
    return a


def _guardar_ajustes(a):
    os.makedirs(comun.CONFIG, exist_ok=True)
    with open(AJUSTES, "w", encoding="utf-8") as f:
        json.dump(a, f, ensure_ascii=False, indent=1)


def _leer_letra(datos, nombre=""):
    """Saca solo el texto de una letra subida (.txt, .srt, .vtt, .lrc): sin números, tiempos ni etiquetas."""
    if datos[:2] in (b"\xff\xfe", b"\xfe\xff"):
        texto = datos.decode("utf-16", errors="replace")
    else:
        try:
            texto = datos.decode("utf-8-sig")
        except UnicodeDecodeError:
            texto = datos.decode("cp1252", errors="replace")  # .txt guardado con el Bloc de notas antiguo
    lineas = []
    for l in texto.replace("\r", "").split("\n"):
        l = re.sub(r"<[^>]+>", "", l)                       # <i>…</i> de los .srt
        l = re.sub(r"\[\d{1,2}:\d{2}(?:[.:]\d{1,3})?\]", "", l)  # [00:12.34] de los .lrc
        l = l.strip()
        if (not l or l.isdigit() or "-->" in l or l.upper().startswith("WEBVTT")
                or re.fullmatch(r"\[[a-z]+:.*\]", l, re.I)):  # [ar:artista] de los .lrc
            continue
        lineas.append(l)
    return "\n".join(lineas)[:20000]


def _slug(texto):
    t = unicodedata.normalize("NFD", texto.lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")[:40] or "cancion"


# --- Páginas -------------------------------------------------------------------

def _pagina(cuerpo, titulo="Videoclips"):
    return f"""<!doctype html><html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>{titulo}</title>{comun.ESTILO}
<style>textarea,select{{font:inherit;padding:9px 12px;border-radius:8px;border:1px solid var(--line);background:#000;
color:var(--fg);width:100%}}label{{display:block;margin-top:12px}}label input:not([type=checkbox]){{width:100%}}
.dos{{display:grid;grid-template-columns:1fr 1fr;gap:10px}}
.barra{{height:14px;background:#000;border:1px solid var(--line);border-radius:99px;overflow:hidden;margin:8px 0 4px}}
.relleno{{height:100%;background:linear-gradient(90deg,#16a34a,#4ade80);border-radius:99px;transition:width 1s ease}}
.prog.atascado .relleno{{background:#a16207}}.prog.mal .relleno{{background:var(--err)}}
video.clip{{width:100%;max-width:300px;aspect-ratio:9/16;border-radius:12px;background:#000;display:block;margin:10px 0}}
#videos table{{table-layout:fixed}}#videos td{{overflow-wrap:anywhere;padding:14px 0}}
#videos select{{width:100%;max-width:100%}}#videos form.fila>*{{flex:1 1 100%}}
.titulo-v{{font-weight:600}}.det{{font-size:13px}}
</style></head>
<body><main><div class="fila" style="justify-content:space-between"><h1>🎬 {titulo}</h1>
<a href="/panel" class="muted">← Panel</a></div>{cuerpo}</main></body></html>"""


# --- Estilo tipo Apple (la página de vídeos y la de cada vídeo) -------------------------------

ESTILO_IOS = """<style>
:root{--bg:#05040a;--s1:#16151c;--s2:#24232b;--s3:#34333c;--sep:rgba(84,84,88,.6);--t1:#fff;--t2:rgba(235,235,245,.62);
--t3:rgba(235,235,245,.32);--acc:#8b5cf6;--rosa:#ff2d78;--rojo:#ff453a;--verde:#30d158;--naranja:#ff9f0a;
--grad:linear-gradient(110deg,#a78bfa 0%,#ff2d78 45%,#fb923c 70%,#a78bfa 100%);
--abajo:env(safe-area-inset-bottom,0px)}
*{box-sizing:border-box;-webkit-tap-highlight-color:transparent}
:root{color-scheme:dark}
[hidden]{display:none!important}
select option{background:#2c2c2e;color:#fff}
html{background:var(--bg)}
html,body{margin:0;color:var(--t1);
font:17px/1.35 -apple-system,BlinkMacSystemFont,"SF Pro Text","Inter",system-ui,sans-serif;-webkit-font-smoothing:antialiased}
a{color:var(--acc);text-decoration:none}
.t2{color:var(--t2)}.t3{color:var(--t3)}
.nav{position:sticky;top:0;z-index:5;display:flex;justify-content:space-between;align-items:center;
padding:calc(10px + env(safe-area-inset-top,0px)) 16px 10px;background:rgba(0,0,0,.72);
backdrop-filter:blur(20px) saturate(180%);-webkit-backdrop-filter:blur(20px) saturate(180%)}
.nav .titulo{font-weight:600;font-size:17px;position:absolute;left:50%;transform:translateX(-50%);max-width:55%;
overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.atras{font-size:17px}.navbtn{font-size:15px;padding:6px 12px;border-radius:99px;background:var(--s1)}
.cabecera{padding:4px 16px 14px;max-width:980px;margin:0 auto}
.cabecera h1{font-size:34px;font-weight:700;letter-spacing:.2px;margin:0}
.cabecera p{margin:2px 0 0;font-size:15px}
/* rejilla de vídeos */
.rejilla{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:18px 12px;padding:4px 16px;max-width:980px;
margin:0 auto;padding-bottom:calc(150px + var(--abajo))}
@media(min-width:700px){.rejilla{grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:22px 18px}}
.tile{color:var(--t1);display:block;min-width:0}
.thumb{position:relative;aspect-ratio:3/4;border-radius:16px;overflow:hidden;background:var(--s1);
box-shadow:0 1px 0 rgba(255,255,255,.06) inset;transition:transform .15s}
.tile:active .thumb{transform:scale(.96)}
.thumb img{width:100%;height:100%;object-fit:cover;display:block}
.thumb .marca{position:absolute;left:6px;bottom:6px;font-size:11px;font-weight:600;padding:2px 7px;border-radius:99px;
background:rgba(0,0,0,.55);backdrop-filter:blur(8px);-webkit-backdrop-filter:blur(8px)}
.tname{font-size:13px;font-weight:600;margin-top:7px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.tsub{font-size:12px;color:var(--t2);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.tile.haciendo .thumb,.tile.guardando .thumb{background:linear-gradient(160deg,#2a2342,#12101c 60%,#1b2a3a);
display:grid;place-items:center}
.anillo{width:58%;aspect-ratio:1;border-radius:50%;display:grid;place-items:center;
background:conic-gradient(var(--acc) calc(var(--p,0)*1%),rgba(255,255,255,.12) 0)}
.anillo::before{content:"";grid-area:1/1;width:84%;aspect-ratio:1;border-radius:50%;background:#16141f}
.anillo .pct{grid-area:1/1;position:relative;font-size:15px;font-weight:700;font-variant-numeric:tabular-nums}
.tile.mal .thumb{display:grid;place-items:center;font-size:30px;background:#1c1416}
.vacio{grid-column:1/-1;text-align:center;padding:60px 20px}
.vacio-icono{font-size:44px;width:84px;height:84px;margin:0 auto 10px;border-radius:24px;display:grid;place-items:center;
background:var(--s1)}
.vacio p{margin:4px 0}
/* caja de abajo para crear */
.compositor{position:fixed;left:12px;right:12px;bottom:calc(12px + var(--abajo));z-index:6;max-width:640px;margin:0 auto;
background:rgba(28,28,30,.82);backdrop-filter:blur(28px) saturate(180%);-webkit-backdrop-filter:blur(28px) saturate(180%);
border:1px solid rgba(255,255,255,.14);border-radius:26px;padding:10px;box-shadow:0 18px 50px rgba(0,0,0,.6);
max-height:calc(100vh - 90px);overflow-y:auto}
.principal{display:flex;gap:10px;align-items:center}
.elegir{flex:1;min-width:0;display:flex;align-items:center;gap:12px;padding:10px 12px;border-radius:18px;background:var(--s2);
cursor:pointer}
.elegir input{position:absolute;width:1px;height:1px;opacity:0}
.elegir .icono{flex:none;width:40px;height:40px;border-radius:12px;display:grid;place-items:center;font-size:20px;
background:linear-gradient(135deg,#ff375f,#bf5af2)}
.elegir-txt{display:flex;flex-direction:column;min-width:0}
.elegir-txt b{font-size:16px;font-weight:600;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.elegir-txt small{font-size:13px;color:var(--t2)}
.crear{flex:none;border:0;border-radius:18px;padding:0 22px;height:60px;font-weight:700;font-size:17px;font-family:inherit;
background:var(--acc);color:#fff;cursor:pointer}
.crear:disabled{background:var(--s3);color:var(--t3)}
.quitar{flex:none;width:44px;height:44px;border-radius:50%;border:0;background:var(--s3);color:var(--t2);font-size:17px;
cursor:pointer;transition:background .15s,color .15s}
.quitar:hover{background:rgba(255,69,58,.2);color:var(--rojo)}
.subiendo{padding:10px 4px 2px}.subiendo small{color:var(--t2);font-size:13px}
.pbar{height:6px;border-radius:99px;background:var(--s3);overflow:hidden;margin-bottom:6px}
.pbar div{height:100%;width:0;background:var(--acc);border-radius:99px;transition:width .3s}
.opciones summary{list-style:none;cursor:pointer;color:#b9a2ff;font-size:15px;padding:10px 6px 2px}
.opciones summary::-webkit-details-marker{display:none}
.opciones summary small{font-size:12px}
.grupo{background:var(--s2);border-radius:14px;margin:10px 0;overflow:hidden}
.grupo>.fila,.grupo>.bloque{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:11px 14px;
border-top:.5px solid var(--sep);font-size:15px}
.grupo>:first-child{border-top:0}
.grupo>.bloque{flex-direction:column;align-items:stretch;gap:6px}
.grupo select,.grupo input:not([type=checkbox]):not([type=file]),.grupo textarea{font:inherit;font-size:15px;color:var(--t1);
background:transparent;border:0;text-align:right;min-width:0;max-width:60%;outline:none}
.grupo .bloque input:not([type=file]),.grupo textarea{text-align:left;max-width:100%;background:var(--s3);border-radius:10px;
padding:9px 11px}
.grupo select{color:var(--t2);appearance:none;-webkit-appearance:none;padding-right:2px}
.grupo input[type=file]{font-size:13px;color:var(--t2)}
.doble{display:flex;gap:8px}.doble input{width:84px;text-align:right}
.interruptor{appearance:none;-webkit-appearance:none;width:51px;height:31px;border-radius:99px;background:var(--s3);position:relative;
cursor:pointer;transition:background .2s;flex:none;margin:0}
.interruptor::after{content:"";position:absolute;top:2px;left:2px;width:27px;height:27px;border-radius:50%;background:#fff;
transition:transform .2s;box-shadow:0 2px 4px rgba(0,0,0,.3)}
.interruptor:checked{background:var(--verde)}.interruptor:checked::after{transform:translateX(20px)}
.toast{position:fixed;top:calc(12px + env(safe-area-inset-top,0px));left:50%;transform:translateX(-50%);z-index:9;
background:rgba(44,44,46,.92);backdrop-filter:blur(20px);-webkit-backdrop-filter:blur(20px);padding:10px 18px;
border-radius:99px;font-size:15px;max-width:92vw;transition:opacity .4s,transform .4s}
.toast.mal{color:var(--rojo)}.toast.fuera{opacity:0;transform:translate(-50%,-20px);pointer-events:none}
/* pantalla de cada vídeo */
.detalle{max-width:560px;margin:0 auto;padding:6px 16px calc(40px + var(--abajo))}
.detalle video,.detalle .espera{display:block;width:100%;max-height:68vh;aspect-ratio:9/16;object-fit:contain;
background:#000;border-radius:22px;margin:0 auto}
.detalle .espera{display:grid;place-items:center;align-content:center;gap:14px;
background:linear-gradient(160deg,#2a2342,#12101c 60%,#1b2a3a);max-width:330px}
.detalle .espera .anillo{width:120px}.detalle .espera .anillo .pct{font-size:24px}
.detalle .espera p{margin:0;color:var(--t2);font-size:15px;text-align:center;padding:0 20px}
.detalle h2{font-size:24px;margin:16px 0 2px}
.detalle .meta{color:var(--t2);font-size:15px;margin:0 0 14px}
.acciones{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin:14px 0}
.accion{display:flex;flex-direction:column;align-items:center;justify-content:center;gap:4px;padding:14px 8px;border-radius:16px;
background:var(--s1);color:var(--t1);font-size:14px;font-weight:600;border:0;font-family:inherit;cursor:pointer;width:100%}
.accion span{font-size:24px}.accion.azul{background:var(--acc)}
.acciones form{margin:0}
.seccion{color:var(--t2);font-size:13px;text-transform:uppercase;letter-spacing:.3px;margin:22px 4px 6px}
.texto-letra{background:var(--s1);border-radius:14px;padding:14px;white-space:pre-wrap;font-family:inherit;font-size:15px;
line-height:1.6;margin:0}
.grupo .boton{width:100%;border:0;background:transparent;color:var(--acc);font:inherit;font-size:15px;padding:12px;cursor:pointer;
border-top:.5px solid var(--sep)}
.rojo{color:var(--rojo)}.verde{color:var(--verde)}
a{color:#b9a2ff}
/* ===== fondo vivo ===== */
.aurora{position:fixed;inset:0;z-index:-3;overflow:hidden;pointer-events:none;background:var(--bg)}
.aurora i{position:absolute;width:80vmax;height:80vmax;border-radius:50%;opacity:.5;
animation:flota 26s ease-in-out infinite alternate;will-change:transform}
.aurora i:nth-child(1){background:radial-gradient(circle,rgba(124,58,237,.55),transparent 62%);top:-36vmax;left:-28vmax}
.aurora i:nth-child(2){background:radial-gradient(circle,rgba(255,45,120,.38),transparent 62%);top:-2vmax;right:-40vmax;
animation-duration:32s;animation-delay:-8s}
.aurora i:nth-child(3){background:radial-gradient(circle,rgba(8,145,178,.32),transparent 62%);bottom:-44vmax;left:-4vmax;
animation-duration:38s;animation-delay:-14s}
@keyframes flota{0%{transform:translate(0,0) scale(1)}50%{transform:translate(9vmax,7vmax) scale(1.18)}
100%{transform:translate(-7vmax,11vmax) scale(.9)}}
body{background:transparent;min-height:100vh}
#escena3d{position:fixed;inset:0;width:100vw;height:100vh;z-index:-2;opacity:0;transition:opacity 1.6s ease;pointer-events:none}
#escena3d.listo{opacity:1}
body[data-escena=interior] #escena3d.listo{opacity:.5}
.grano{position:fixed;inset:-100%;z-index:-1;pointer-events:none;opacity:.18;mix-blend-mode:overlay;animation:grano 1.2s steps(4) infinite;
background-image:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='160' height='160'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='.9' numOctaves='3' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E")}
@keyframes grano{0%{transform:translate(0,0)}25%{transform:translate(-3%,2%)}50%{transform:translate(2%,-3%)}75%{transform:translate(-2%,-1%)}}
.foco{position:fixed;inset:0;z-index:-1;pointer-events:none;
background:radial-gradient(650px circle at var(--mx,50%) var(--my,20%),rgba(139,92,246,.13),transparent 60%)}
.revela{opacity:0;transform:translateY(26px);transition:opacity .9s cubic-bezier(.2,.7,.2,1),transform .9s cubic-bezier(.2,.7,.2,1);
transition-delay:calc(var(--i,0)*60ms)}
.revela.visto{opacity:1;transform:none}
/* ===== portada ===== */
.nav.marca-nav{background:rgba(5,4,10,.55)}
.logo{font-weight:800;letter-spacing:-.02em;font-size:17px;color:var(--t1);display:flex;align-items:center;gap:8px}
.logo b{display:inline-grid;place-items:center;width:28px;height:28px;border-radius:9px;background:var(--grad);
background-size:200% 100%;animation:brilla 6s linear infinite;font-size:14px}
.nav-links{display:flex;gap:8px;align-items:center}
.hero{position:relative;max-width:1000px;margin:0 auto;padding:clamp(36px,9vh,110px) 20px clamp(30px,6vh,70px);text-align:center}
.hero::before{content:"";position:absolute;inset:6% 4%;z-index:-1;border-radius:50%;filter:blur(40px);
background:radial-gradient(ellipse at center,rgba(5,4,10,.78),rgba(5,4,10,.35) 55%,transparent 72%)}
.pildora{display:inline-flex;align-items:center;gap:8px;padding:7px 14px;border-radius:99px;font-size:13px;font-weight:600;
color:#e9e3ff;background:rgba(139,92,246,.14);border:1px solid rgba(167,139,250,.35);backdrop-filter:blur(10px)}
.pildora .punto{width:7px;height:7px;border-radius:50%;background:#a78bfa;box-shadow:0 0 0 0 rgba(167,139,250,.7);
animation:late 2s infinite}
@keyframes late{70%{box-shadow:0 0 0 9px rgba(167,139,250,0)}100%{box-shadow:0 0 0 0 rgba(167,139,250,0)}}
.hero h1{font-size:clamp(42px,8.4vw,96px);line-height:.98;letter-spacing:-.045em;font-weight:800;margin:20px 0 18px}
.degradado{background:var(--grad);background-size:200% 100%;-webkit-background-clip:text;background-clip:text;color:transparent;
animation:brilla 7s linear infinite}
@keyframes brilla{to{background-position:200% 0}}
.hero-sub{font-size:clamp(16px,2.1vw,20px);color:var(--t2);max-width:620px;margin:0 auto 30px;line-height:1.5}
.hero-botones{display:flex;gap:12px;justify-content:center;flex-wrap:wrap}
.btn-brillo{position:relative;overflow:hidden;border:0;border-radius:99px;padding:16px 28px;font-weight:700;font-size:16px;
line-height:1;font-family:inherit;color:#fff;cursor:pointer;background:var(--grad);background-size:200% 100%;animation:brilla 6s linear infinite;
box-shadow:0 12px 40px -8px rgba(255,45,120,.55),inset 0 1px 0 rgba(255,255,255,.35);transition:transform .2s,box-shadow .2s}
.btn-brillo::after{content:"";position:absolute;inset:0;background:linear-gradient(105deg,transparent 35%,rgba(255,255,255,.45) 50%,transparent 65%);
transform:translateX(-120%);transition:transform .8s}
.btn-brillo:hover{transform:translateY(-2px);box-shadow:0 18px 50px -8px rgba(255,45,120,.7)}
.btn-brillo:hover::after{transform:translateX(120%)}
.btn-cristal{display:inline-flex;align-items:center;gap:8px;border-radius:99px;padding:15px 24px;font-weight:600;font-size:16px;
color:var(--t1);background:rgba(255,255,255,.06);border:1px solid rgba(255,255,255,.14);backdrop-filter:blur(12px);
transition:background .2s,transform .2s}
.btn-cristal:hover{background:rgba(255,255,255,.11);transform:translateY(-2px)}
.hero-datos{display:flex;gap:clamp(18px,5vw,48px);justify-content:center;margin-top:38px;color:var(--t2);font-size:14px;flex-wrap:wrap}
.hero-datos b{display:block;font-size:28px;color:var(--t1);letter-spacing:-.03em}
/* cinta que no para */
.cinta{overflow:hidden;border-block:1px solid rgba(255,255,255,.07);padding:16px 0;
-webkit-mask:linear-gradient(90deg,transparent,#000 12%,#000 88%,transparent);mask:linear-gradient(90deg,transparent,#000 12%,#000 88%,transparent)}
.cinta-dentro{display:flex;gap:42px;width:max-content;animation:cinta 38s linear infinite;
font-size:clamp(26px,4.6vw,56px);font-weight:800;letter-spacing:-.03em;text-transform:uppercase;white-space:nowrap}
.cinta-dentro span{color:transparent;-webkit-text-stroke:1px rgba(255,255,255,.28)}
.cinta-dentro span:nth-child(3n+1){color:transparent;-webkit-text-stroke:0;background:var(--grad);-webkit-background-clip:text;background-clip:text}
.cinta-dentro i{font-style:normal;color:#a78bfa}
@keyframes cinta{to{transform:translateX(-50%)}}
.cinta:hover .cinta-dentro{animation-play-state:paused}
/* secciones */
.seccion-titulo{max-width:980px;margin:56px auto 16px;padding:0 16px;display:flex;align-items:end;justify-content:space-between;gap:12px}
.seccion-titulo h2{font-size:clamp(28px,4vw,40px);letter-spacing:-.035em;margin:0}
.seccion-titulo p{margin:0;font-size:14px}
.tile .thumb{transition:transform .45s cubic-bezier(.2,.7,.2,1),box-shadow .45s}
.tile .thumb img{transition:transform .8s cubic-bezier(.2,.7,.2,1)}
@media(hover:hover){.tile:hover .thumb{transform:translateY(-5px);box-shadow:0 24px 44px -14px rgba(139,92,246,.6),
0 0 0 1px rgba(167,139,250,.35)}.tile:hover .thumb img{transform:scale(1.06)}}
.como{max-width:980px;margin:30px auto 0;padding:0 16px calc(170px + var(--abajo))}
.tarjetas{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px}
@media(max-width:760px){.tarjetas{grid-template-columns:1fr}}
.tarjeta{position:relative;overflow:hidden;border-radius:24px;padding:26px 22px;background:rgba(255,255,255,.035);
border:1px solid rgba(255,255,255,.08);backdrop-filter:blur(14px);transition:transform .35s,border-color .35s}
.tarjeta::before{content:"";position:absolute;inset:0;pointer-events:none;opacity:0;transition:opacity .35s;
background:radial-gradient(360px circle at var(--x,50%) var(--y,0%),rgba(167,139,250,.18),transparent 60%)}
.tarjeta:hover{transform:translateY(-4px);border-color:rgba(167,139,250,.4)}.tarjeta:hover::before{opacity:1}
.tarjeta .num{font-size:13px;font-weight:700;color:#a78bfa;letter-spacing:.08em}
.tarjeta h3{font-size:22px;letter-spacing:-.02em;margin:10px 0 8px}
.tarjeta p{margin:0;color:var(--t2);font-size:15px;line-height:1.5}
.tarjeta .emoji{font-size:30px;display:block;margin-bottom:6px}
/* la caja de crear con borde de colores que gira */
@property --ang{syntax:"<angle>";inherits:false;initial-value:0deg}
.compositor{border:1px solid transparent!important;background:linear-gradient(rgba(22,21,28,.86),rgba(22,21,28,.86)) padding-box,
conic-gradient(from var(--ang),rgba(167,139,250,.7),rgba(255,45,120,.6),rgba(34,211,238,.5),rgba(167,139,250,.7)) border-box!important;
animation:gira 7s linear infinite}
@keyframes gira{to{--ang:360deg}}
.crear{background:var(--grad);background-size:200% 100%;animation:brilla 6s linear infinite;box-shadow:0 8px 26px -8px rgba(255,45,120,.6)}
.crear:disabled{animation:none;box-shadow:none}
@media(hover:none),(max-width:820px){
  /* sin desenfoques en vivo ni mezclas: es lo que más tironea en el móvil */
  .grano{display:none}
  .nav,.nav.marca-nav{backdrop-filter:none;-webkit-backdrop-filter:none;background:rgba(5,4,10,.92)}
  .compositor{backdrop-filter:none!important;-webkit-backdrop-filter:none!important;animation:none;
    background:linear-gradient(#17161d,#17161d) padding-box,linear-gradient(120deg,rgba(167,139,250,.7),rgba(255,45,120,.6),rgba(34,211,238,.5)) border-box!important}
  .pildora,.tarjeta,.btn-cristal,.thumb .marca,.cuenta,.papelera,.toast,.alerta{backdrop-filter:none;-webkit-backdrop-filter:none}
  .tarjeta{background:#121118}.btn-cristal{background:#1a1922}.thumb .marca,.cuenta,.papelera{background:rgba(0,0,0,.72)}
  .degradado,.btn-brillo,.crear,.logo b{animation:none}
  .aurora i{animation-duration:60s}
  .tile .thumb,.tile .thumb img{transition:none}
}
@media(prefers-reduced-motion:reduce){*,*::before,*::after{animation:none!important;transition:none!important}
.revela{opacity:1;transform:none}}
/* cerrar las opciones */
.asa{display:block;width:44px;height:5px;border-radius:99px;background:var(--s3);border:0;margin:0 auto 9px;padding:0;
cursor:pointer}
.asa::before{content:"";display:block;margin:-12px -20px;height:29px}
.opciones summary{position:sticky;top:-10px;z-index:2;background:rgba(22,21,28,.97);margin:0 -10px;padding:10px 16px 6px}
.flecha{display:inline-block;transition:transform .2s;font-weight:700}
.opciones[open] .flecha{transform:rotate(180deg)}
.listo{display:block;width:100%;margin:6px 0 2px;border:0;border-radius:14px;padding:13px;background:var(--s2);color:#b9a2ff;
font-weight:600;font-size:16px;font-family:inherit;cursor:pointer}
.compositor.abierto{border-color:rgba(255,255,255,.22)}
.velo{position:fixed;inset:0;z-index:5;background:rgba(0,0,0,.5);opacity:0;pointer-events:none;transition:opacity .25s}
.velo.visible{opacity:1;pointer-events:auto}
/* carpetas por canción */
.mosaico{display:grid;grid-template-columns:1fr 1fr;grid-template-rows:1fr 1fr;gap:3px;padding:3px;background:var(--s2)}
.mosaico img,.mosaico .mini{width:100%;height:100%;object-fit:cover;border-radius:12px;display:block;min-height:0}
.mosaico .mini{display:grid;place-items:center;background:linear-gradient(160deg,#2a2342,#12101c)}
.mosaico .mini .anillo{width:60%}.mosaico .mini .anillo::before{background:#17151f}
.mosaico .mini.mal{background:#1c1416;font-size:18px}
.tile.carpeta{position:relative}
.cuenta{position:absolute;top:6px;right:6px;min-width:22px;height:22px;padding:0 6px;border-radius:99px;font-size:12px;
font-weight:700;display:grid;place-items:center;background:rgba(0,0,0,.6);backdrop-filter:blur(8px);-webkit-backdrop-filter:blur(8px)}
.h1-carpeta{font-size:28px!important;overflow-wrap:anywhere}
.rejilla.sin-caja{padding-bottom:calc(40px + var(--abajo))}
/* recortar */
.recorte{margin:12px auto 0;max-width:420px;background:var(--s1);border-radius:16px;padding:12px}
.recorte-cab{display:flex;justify-content:space-between;align-items:baseline;font-size:14px;margin-bottom:8px}
.recorte-cab .t3{font-size:12px;font-variant-numeric:tabular-nums}
.pista-rec{position:relative;height:56px;border-radius:10px;overflow:hidden;cursor:pointer;touch-action:none;
background:linear-gradient(90deg,#2a2342,#3b1d3a,#1b2a3a)}
.tira{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;opacity:.85}
.fuera-i,.fuera-d{position:absolute;top:0;bottom:0;background:rgba(0,0,0,.62);pointer-events:none}.fuera-i{left:0}
.sel-rec{position:absolute;top:0;bottom:0;border:3px solid #facc15;border-radius:10px;box-sizing:border-box;pointer-events:none}
.asa-rec{position:absolute;top:-3px;bottom:-3px;width:22px;background:#facc15;pointer-events:auto;cursor:ew-resize;touch-action:none;
display:grid;place-items:center}
.asa-rec::after{content:"";width:3px;height:18px;border-radius:2px;background:rgba(0,0,0,.55)}
.asa-rec.i{left:-3px;border-radius:9px 0 0 9px}.asa-rec.d{right:-3px;border-radius:0 9px 9px 0}
.cab-rec{position:absolute;top:0;bottom:0;width:2px;background:#fff;box-shadow:0 0 6px #fff;pointer-events:none;left:0}
.rec-campos{display:flex;gap:8px;align-items:end;margin-top:10px;flex-wrap:wrap}
.rec-campos label{display:flex;flex-direction:column;font-size:12px;color:var(--t2);gap:3px}
.rec-campos input{width:78px;font:inherit;font-size:15px;color:var(--t1);background:var(--s2);border:0;border-radius:9px;padding:8px 9px}
.rec-btn{border:0;border-radius:9px;padding:9px 12px;background:var(--s2);color:#b9a2ff;font:inherit;font-size:14px;cursor:pointer}
#rec-oir{margin-left:auto}
/* ventana de exportar */
.alerta.hoja{width:min(420px,100%);text-align:left}
.hoja-cab{padding:16px 16px 6px;display:flex;flex-direction:column;gap:2px}.hoja-cab b{font-size:18px}.hoja-cab .t2{font-size:13px}
.formatos{padding:6px 12px 10px;display:grid;gap:8px}
.formato{display:flex;gap:12px;align-items:center;padding:11px 12px;border-radius:12px;background:rgba(255,255,255,.05);cursor:pointer;
border:1.5px solid transparent}
.formato input{position:absolute;opacity:0}.formato:has(input:checked){border-color:#a78bfa;background:rgba(139,92,246,.16)}
.f-ico{font-size:22px}.f-txt{display:flex;flex-direction:column}.f-txt b{font-size:15px}.f-txt small{font-size:12px;color:var(--t2)}
.exp-prog{padding:4px 16px 12px}.exp-prog small{color:var(--t2);font-size:13px}
/* tablet: vídeo y botones lado a lado, la letra debajo */
@media(min-width:620px) and (max-width:959px){
  .detalle:has(.tres){max-width:920px;padding:10px 24px 40px}
  .tres{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:0 26px;align-items:start;
  grid-template-areas:"video acciones" "video archivos" "letra letra"}
  .c-video{grid-area:video;position:sticky;top:64px}.c-acciones{grid-area:acciones}.c-archivos{grid-area:archivos}
  .c-letra{grid-area:letra}.c-video video{max-height:72vh}
}
/* pantalla de un vídeo en el ordenador: letra | vídeo | botones */
.editar-mini{float:right;text-transform:none;letter-spacing:0;font-size:13px}
@media(min-width:960px){
  .detalle:has(.tres){max-width:1280px;padding:10px 28px 40px}
  .tres{display:grid;grid-template-columns:minmax(0,1fr) minmax(320px,400px) minmax(0,1fr);gap:0 36px;
  grid-template-areas:"letra video acciones" "letra video archivos";grid-template-rows:auto 1fr;align-items:start}
  .c-video{grid-area:video;position:sticky;top:70px}
  .c-acciones{grid-area:acciones}.c-archivos{grid-area:archivos}
  .c-letra{grid-area:letra;position:sticky;top:70px}
  .c-letra .texto-letra{max-height:calc(100vh - 150px);overflow-y:auto}
  .c-video video{max-height:calc(100vh - 230px);width:auto;max-width:100%}
  .c-acciones .seccion:first-of-type,.c-letra .seccion{margin-top:14px}
  .c-acciones .acciones{margin-top:14px}
}
/* papelera y aviso de borrar */
.papelera{position:absolute;right:6px;bottom:6px;width:30px;height:30px;border-radius:50%;display:grid;place-items:center;
color:#fff;background:rgba(0,0,0,.55);backdrop-filter:blur(8px);-webkit-backdrop-filter:blur(8px);cursor:pointer;
transition:background .15s,transform .15s}
.papelera:hover{background:var(--rojo)}.papelera:active{transform:scale(.9)}
@media(hover:hover){.tile .papelera{opacity:0}.tile:hover .papelera,.papelera:focus{opacity:1}}
.tile.borrando{opacity:.35;pointer-events:none}
.borrar-fila{cursor:pointer}
.alerta-fondo{position:fixed;inset:0;z-index:20;display:grid;place-items:center;background:rgba(0,0,0,.45);opacity:0;
transition:opacity .18s;padding:20px}
.alerta-fondo.visible{opacity:1}
.alerta{width:min(290px,100%);border-radius:16px;overflow:hidden;background:rgba(44,44,46,.96);
backdrop-filter:blur(30px);-webkit-backdrop-filter:blur(30px);text-align:center;transform:scale(1.08);transition:transform .18s}
.alerta-fondo.visible .alerta{transform:scale(1)}
.alerta-txt{padding:18px 16px 14px}.alerta-txt b{font-size:17px;display:block}
.alerta-txt p{margin:4px 0 0;font-size:13px;color:var(--t2)}
.alerta button{display:block;width:100%;border:0;border-top:.5px solid var(--sep);background:transparent;font:inherit;
font-size:17px;padding:12px;cursor:pointer}
.alerta-si{color:var(--rojo);font-weight:600}.alerta-no{color:var(--acc)}
.editor-letra{display:block;width:100%;min-height:200px;resize:none;border:1px solid transparent;color:var(--t1);
outline:none;transition:border-color .2s;overflow:hidden}
.editor-letra:focus{border-color:rgba(167,139,250,.55)}
.ayuda-letra{font-size:13px;color:var(--t2);margin:8px 4px 0;line-height:1.45}
.dos-botones{display:flex;gap:6px;flex-wrap:wrap;justify-content:flex-end}
.dos-botones .boton-archivo{max-width:none;padding:7px 12px;font-size:14px;color:#b9a2ff;background:rgba(139,92,246,.16)}
.sincronizar{width:100%;border:0;background:transparent;color:#b9a2ff;font:inherit;font-size:15px;cursor:pointer;text-align:left}
.sincronizar.activo{background:rgba(139,92,246,.18);color:#fff;font-weight:600}
.sincronizar.activo .t3{color:#d8cbff}
.boton-archivo{position:relative;flex:none;display:inline-flex;align-items:center;gap:7px;padding:8px 14px;border-radius:99px;
background:rgba(10,132,255,.16);color:var(--acc);font-size:15px;font-weight:600;cursor:pointer;max-width:58%;
transition:background .15s}
.boton-archivo:hover{background:rgba(10,132,255,.26)}
.boton-archivo input{position:absolute;inset:0;opacity:0;width:100%;cursor:pointer}
.boton-archivo span:last-child{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.boton-archivo.lleno{background:rgba(48,209,88,.16);color:var(--verde)}
.ba-icono{font-size:15px}
.grupo>.fila-mini{padding:0 14px 10px;border-top:0;text-align:right}
.enlace{background:none;border:0;color:var(--acc);font:inherit;font-size:13px;cursor:pointer;padding:0}
#tt-extra>.fila,#tt-extra>.bloque{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:11px 14px;
border-top:.5px solid var(--sep);font-size:15px}
#tt-extra>.bloque{flex-direction:column;align-items:stretch;gap:6px}
#tt-extra input:not([type=checkbox]){font:inherit;font-size:15px;color:var(--t1);border:0;outline:none;background:var(--s3);
border-radius:10px;padding:9px 11px}
#tt-extra select{font:inherit;font-size:15px;color:var(--t2);background:transparent;border:0;appearance:none;-webkit-appearance:none;
text-align:right;max-width:60%}
.mas-version{margin-top:12px;max-width:200px}.mas-version .accion{flex-direction:row;gap:8px;padding:11px 16px}
.mas-version .accion span{font-size:18px}
</style>"""


JS_BORRAR = """<div class=alerta-fondo id=alerta hidden><div class=alerta role=alertdialog aria-modal=true>
<div class=alerta-txt><b id=alerta-titulo></b><p id=alerta-msg></p></div>
<button class=alerta-si id=alerta-si>Borrar</button><button class=alerta-no id=alerta-no>Cancelar</button></div></div>
<script>
function preguntar(titulo, msg) {
  const a = document.getElementById("alerta");
  document.getElementById("alerta-titulo").textContent = titulo;
  document.getElementById("alerta-msg").textContent = msg;
  a.hidden = false;
  requestAnimationFrame(() => a.classList.add("visible"));
  return new Promise((ok) => {
    const fin = (v) => { a.classList.remove("visible"); setTimeout(() => a.hidden = true, 180); ok(v); };
    document.getElementById("alerta-si").onclick = () => fin(true);
    document.getElementById("alerta-no").onclick = () => fin(false);
    a.onclick = (e) => { if (e.target === a) fin(false); };
    document.getElementById("alerta-no").focus();
  });
}
async function pedirBorrar(el) {
  const que = el.dataset.que || "esto";
  if (!await preguntar(`¿Seguro que quieres borrar ${que}?`, "Se borrará para siempre. No se puede deshacer.")) return;
  const tile = el.closest(".tile");
  if (tile) tile.classList.add("borrando");
  try {
    const d = await (await fetch(el.dataset.borrar, {method: "POST"})).json();
    if (!d.ok) throw new Error(d.error || "No se pudo borrar");
    if (el.dataset.ir) location.href = el.dataset.ir; else location.reload();
  } catch (e) { if (tile) tile.classList.remove("borrando"); alert(e.message); }
}
document.addEventListener("click", (e) => {
  const el = e.target.closest("[data-borrar]");
  if (!el) return;
  e.preventDefault(); e.stopPropagation();
  pedirBorrar(el);
}, true);
document.addEventListener("keydown", (e) => {
  const el = e.target.closest && e.target.closest("[data-borrar]");
  if (el && (e.key === "Enter" || e.key === " ")) { e.preventDefault(); pedirBorrar(el); }
});
</script>"""


JS_3D = """<link rel="modulepreload" href="/videoclip/static/three.module.min.js">
<script type="module">
// Escena 3D de fondo: un vinilo que gira, un nudo iridiscente, gemas flotando, luces de colores y estrellas.
import * as THREE from "/videoclip/static/three.module.min.js";  // Three.js r160 (MIT), servido desde aquí
const lienzo = document.getElementById("escena3d");
const movil = matchMedia("(max-width: 700px)").matches;
const tactil = matchMedia("(hover: none)").matches || movil;
const quieto = matchMedia("(prefers-reduced-motion: reduce)").matches;
const portada = document.body.dataset.escena === "portada";
let render;
try {
  render = new THREE.WebGLRenderer({canvas: lienzo, antialias: !movil, alpha: true, powerPreference: "low-power"});
} catch (e) { throw e; }  // sin WebGL: se quedan las luces de fondo normales
render.setPixelRatio(tactil ? 1 : Math.min(devicePixelRatio, 1.6));
render.outputColorSpace = THREE.SRGBColorSpace;
render.setClearColor(0x000000, 0);
const escena = new THREE.Scene();

const camara = new THREE.PerspectiveCamera(45, innerWidth / innerHeight, 0.1, 100);
camara.position.set(0, 0, 14);
escena.add(new THREE.AmbientLight(0xffffff, 0.35));
const luces = [[0x8b5cf6, 90], [0xff2d78, 70], [0x22d3ee, 55]].map(([c, i]) => {
  const l = new THREE.PointLight(c, i, 45, 1.7); escena.add(l); return l;
});

// --- vinilo ---
const vinilo = new THREE.Group();
const disco = new THREE.Group();
disco.add(new THREE.Mesh(new THREE.CylinderGeometry(3, 3, 0.1, 96),
  new THREE.MeshPhysicalMaterial({color: 0x0c0b12, roughness: 0.3, metalness: 0.55, clearcoat: 1, clearcoatRoughness: 0.2})));
const surco = new THREE.MeshBasicMaterial({color: 0x34323f, transparent: true, opacity: 0.7});
for (let r = 1.25; r < 2.95; r += 0.11) {
  const anillo = new THREE.Mesh(new THREE.TorusGeometry(r, 0.006, 3, 120), surco);
  anillo.rotation.x = Math.PI / 2; anillo.position.y = 0.055; disco.add(anillo);
}
const lienzoEtiqueta = document.createElement("canvas"); lienzoEtiqueta.width = lienzoEtiqueta.height = 256;
const g = lienzoEtiqueta.getContext("2d"), gr = g.createLinearGradient(0, 0, 256, 256);
gr.addColorStop(0, "#a78bfa"); gr.addColorStop(0.55, "#ff2d78"); gr.addColorStop(1, "#fb923c");
g.fillStyle = gr; g.fillRect(0, 0, 256, 256);
g.fillStyle = "#05040a"; g.beginPath(); g.arc(128, 128, 14, 0, 7); g.fill();
const etiqueta = new THREE.Mesh(new THREE.CylinderGeometry(1.05, 1.05, 0.12, 64),
  new THREE.MeshStandardMaterial({map: new THREE.CanvasTexture(lienzoEtiqueta), roughness: 0.5}));
disco.add(etiqueta);
vinilo.add(disco);
vinilo.rotation.set(1.05, 0, -0.35);
if (portada) { vinilo.position.set(movil ? 2.2 : 6.4, movil ? 4.6 : 0.6, movil ? -4 : -1.5); vinilo.scale.setScalar(movil ? 0.7 : 1); }
else { vinilo.position.set(movil ? 2.2 : 6.2, movil ? 4 : 2.2, -5); vinilo.scale.setScalar(0.8); }
escena.add(vinilo);

// --- nudo iridiscente ---
const nudo = new THREE.Mesh(new THREE.TorusKnotGeometry(1.1, 0.33, movil ? 140 : 240, movil ? 20 : 32),
  tactil ? new THREE.MeshStandardMaterial({color: 0xf5d0fe, metalness: 0.35, roughness: 0.18})
         : new THREE.MeshPhysicalMaterial({color: 0xffffff, metalness: 0.2, roughness: 0.1, clearcoat: 1,
             iridescence: 1, iridescenceIOR: 1.7, sheen: 1, sheenColor: new THREE.Color(0xff2d78)}));
nudo.position.set(movil ? -2.6 : -7, movil ? -5 : -2.8, -3);
nudo.scale.setScalar(movil ? 0.7 : 1);
escena.add(nudo);

// --- gemas y formas flotando ---
const formas = [new THREE.IcosahedronGeometry(0.6, 0), new THREE.OctahedronGeometry(0.55, 0),
  new THREE.TorusGeometry(0.45, 0.16, 16, 48), new THREE.SphereGeometry(0.4, 32, 16), new THREE.DodecahedronGeometry(0.5, 0)];
const colores = [0x8b5cf6, 0xff2d78, 0x22d3ee, 0xfb923c, 0xa78bfa];
const flotan = [];
for (let i = 0; i < (movil ? 6 : tactil ? 10 : 18); i++) {
  const alambre = i % 3 === 0;
  const mat = alambre
    ? new THREE.MeshBasicMaterial({color: colores[i % 5], wireframe: true, transparent: true, opacity: 0.55})
    : new (tactil ? THREE.MeshStandardMaterial : THREE.MeshPhysicalMaterial)({color: colores[i % 5], roughness: 0.15,
        metalness: 0.3, emissive: colores[i % 5], emissiveIntensity: 0.12, ...(tactil ? {} : {clearcoat: 1})});
  const m = new THREE.Mesh(formas[i % formas.length], mat);
  // a los lados, no detrás del texto del centro
  const lado = i % 2 ? 1 : -1, ancho = movil ? 4.5 : 10;
  m.position.set(lado * (ancho * 0.45 + Math.random() * ancho * 0.6), (Math.random() - 0.5) * 13, -Math.random() * 12 - 1);
  m.scale.setScalar(0.6 + Math.random() * 0.9);
  m.userData = {v: 0.2 + Math.random() * 0.5, f: Math.random() * 6, y: m.position.y};
  escena.add(m); flotan.push(m);
}

// --- estrellas ---
const n = movil ? 250 : tactil ? 500 : 1400, pos = new Float32Array(n * 3);
for (let i = 0; i < n * 3; i += 3) {
  pos[i] = (Math.random() - 0.5) * 40; pos[i + 1] = (Math.random() - 0.5) * 26; pos[i + 2] = -Math.random() * 25;
}
const geo = new THREE.BufferGeometry(); geo.setAttribute("position", new THREE.BufferAttribute(pos, 3));
const estrellas = new THREE.Points(geo, new THREE.PointsMaterial({color: 0xc4b5fd, size: 0.045, transparent: true, opacity: 0.75}));
escena.add(estrellas);

// --- ratón, scroll y tamaño ---
let mx = 0, my = 0, sy = scrollY, ultimoScroll = 0;
addEventListener("pointermove", (e) => { mx = e.clientX / innerWidth - 0.5; my = e.clientY / innerHeight - 0.5; }, {passive: true});
addEventListener("scroll", () => { sy = scrollY; ultimoScroll = performance.now(); }, {passive: true});
const tam = () => { render.setSize(innerWidth, innerHeight, false); camara.aspect = innerWidth / innerHeight; camara.updateProjectionMatrix(); };
addEventListener("resize", tam); tam();

const reloj = new THREE.Clock();
let andando = false, ultimoCuadro = 0;
function cuadro(ahora = 0) {
  andando = !quieto && !document.hidden;
  // en táctiles: 30 fotogramas por segundo y pausa mientras haces scroll (así el scroll va fino)
  if (tactil && andando && (ahora - ultimoCuadro < 33 || ahora - ultimoScroll < 160)) { requestAnimationFrame(cuadro); return; }
  ultimoCuadro = ahora;
  const t = reloj.getElapsedTime();
  disco.rotation.y = t * 0.9;
  vinilo.position.y += Math.sin(t * 0.8) * 0.002;
  nudo.rotation.x = t * 0.16; nudo.rotation.y = t * 0.24;
  for (const m of flotan) {
    m.rotation.x += 0.003 * m.userData.v * 3; m.rotation.y += 0.004 * m.userData.v * 3;
    m.position.y = m.userData.y + Math.sin(t * m.userData.v + m.userData.f) * 0.45;
  }
  luces.forEach((l, i) => l.position.set(Math.cos(t * 0.3 + i * 2.1) * 8, Math.sin(t * 0.4 + i) * 5, 5 + Math.sin(t * 0.25 + i) * 2));
  estrellas.rotation.y = t * 0.015;
  const baja = sy * 0.0035;
  camara.position.x += (mx * 1.8 - camara.position.x) * 0.04;
  camara.position.y += (-my * 1.1 - baja - camara.position.y) * 0.04;
  camara.lookAt(0, -baja, 0);
  render.render(escena, camara);
  if (andando) requestAnimationFrame(cuadro);
}
document.addEventListener("visibilitychange", () => { if (!document.hidden && !andando && !quieto) requestAnimationFrame(cuadro); });
// arranca cuando la página ya está pintada (no retrasa lo importante)
const empezar = () => { cuadro(); requestAnimationFrame(() => lienzo.classList.add("listo")); };
if ("requestIdleCallback" in window) requestIdleCallback(empezar, {timeout: 1200}); else setTimeout(empezar, 300);
</script>"""


JS_VIDA = """<script>
// un formulario solo se envía una vez (dos toques seguidos no crean dos vídeos)
document.addEventListener("submit", (e) => {
  const f = e.target;
  if (e.defaultPrevented) return;
  if (f.dataset.enviado) { e.preventDefault(); return; }
  f.dataset.enviado = "1";
  f.querySelectorAll("button").forEach((b) => { b.disabled = true; b.style.opacity = ".55"; });
});
addEventListener("pageshow", (e) => { if (e.persisted) document.querySelectorAll("form[data-enviado]").forEach((f) => {
  delete f.dataset.enviado; f.querySelectorAll("button").forEach((b) => { b.disabled = false; b.style.opacity = ""; }); }); });
// aparecer al hacer scroll
const vigia = new IntersectionObserver((es) => es.forEach((e) => {
  if (e.isIntersecting) { e.target.classList.add("visto"); vigia.unobserve(e.target); }
}), {threshold: 0.12, rootMargin: "0px 0px -6% 0px"});
document.querySelectorAll(".revela").forEach((el) => vigia.observe(el));
document.querySelectorAll(".rejilla .tile").forEach((el, i) => {
  el.classList.add("revela"); el.style.setProperty("--i", i % 12); vigia.observe(el);
});
// luz que sigue al ratón (y dentro de las tarjetas)
if (matchMedia("(hover: hover)").matches) {
  addEventListener("pointermove", (e) => {
    document.body.style.setProperty("--mx", e.clientX + "px");
    document.body.style.setProperty("--my", e.clientY + "px");
    const t = e.target.closest && e.target.closest(".tarjeta");
    if (t) { const r = t.getBoundingClientRect();
      t.style.setProperty("--x", (e.clientX - r.left) + "px"); t.style.setProperty("--y", (e.clientY - r.top) + "px"); }
  }, {passive: true});
}
</script>"""


JS_LETRA = """<script>
(() => {
  const ed = document.getElementById("editor-letra");
  if (!ed) return;
  const limpio = (t) => t.split("\\n").map((l) => l.trim().replace(/\\s+/g, " ")).filter(Boolean).join("\\n");
  const original = limpio(ed.value);
  const crecer = () => { ed.style.height = "auto"; ed.style.height = ed.scrollHeight + 4 + "px"; };
  const marcar = () => {
    const cambiado = limpio(ed.value) !== original;
    document.getElementById("sinc-estado").textContent = cambiado ? "con tus cambios" : (document.getElementById("form-letra").dataset.siempre ? "letra tal cual" : "sin cambios");
    document.getElementById("sincronizar").classList.toggle("activo", cambiado);
    document.getElementById("estado-letra").textContent = cambiado ? "● cambios sin sincronizar" : "una frase por línea";
    return cambiado;
  };
  ed.addEventListener("input", () => { crecer(); marcar(); });
  crecer();
  // subir un .srt / .txt / .lrc: se queda solo el texto y se pone en el editor
  document.getElementById("subir-srt").addEventListener("change", async (e) => {
    const f = e.target.files[0]; if (!f) return;
    const texto = (await f.text()).replace(/\\r/g, "").split("\\n")
      .map((l) => l.replace(/<[^>]+>/g, "").replace(/\\[\\d{1,2}:\\d{2}(?:[.:]\\d{1,3})?\\]/g, "").trim())
      .filter((l) => l && !/^\\d+$/.test(l) && !l.includes("-->") && !/^WEBVTT/i.test(l) && !/^\\[[a-z]+:.*\\]$/i.test(l))
      .join("\\n");
    if (!texto) { alert("No he encontrado texto en ese archivo."); return; }
    ed.value = texto; crecer(); marcar();
    ed.scrollIntoView({behavior: "smooth", block: "center"});
    e.target.value = "";
  });
  document.getElementById("form-letra").addEventListener("submit", (e) => {
    if (!marcar() && !e.target.dataset.siempre) {
      e.preventDefault();
      const s = document.getElementById("sinc-estado");
      s.textContent = "no hay cambios: no hago nada"; setTimeout(marcar, 2500);
      return;
    }
    const b = document.getElementById("sincronizar"); b.disabled = true;
    document.getElementById("sinc-estado").textContent = document.getElementById("form-letra").dataset.siempre ? "enviando…" : "sincronizando…";
  });
})();
</script>"""


def _ventana_exportar():
    opciones = "".join(
        f"<label class=formato><input type=radio name=formato value={k}{' checked' if k == 'mp4' else ''}>"
        f"<span class=f-ico>{ico}</span><span class=f-txt><b>{tit}</b><small>{sub}</small></span></label>"
        for k, (ico, tit, sub, _, _) in FORMATOS.items())
    return f"""<div class=alerta-fondo id=exportar hidden><div class="alerta hoja" role=dialog aria-modal=true>
<div class=hoja-cab><b>Exportar</b><span class=t2 id=exp-trozo></span></div>
<div class=formatos>{opciones}</div>
<div class=exp-prog id=exp-prog hidden><div class=pbar><div id=exp-barra></div></div><small id=exp-txt>Preparando…</small></div>
<button class=alerta-si id=exp-ir style="color:#b9a2ff">Exportar</button><button class=alerta-no id=exp-no>Cancelar</button>
</div></div>{JS_RECORTE}"""


JS_RECORTE = """<script>
(() => {
  const v = document.getElementById("video-main"), box = document.getElementById("recorte");
  if (!v || !box) return;
  const $ = (id) => document.getElementById(id);
  const pista = $("pista-rec");
  let dur = parseFloat(box.dataset.dur) || 0, ini = 0, fin = dur;
  const fmt = (t) => { const m = Math.floor(t / 60), s = t - m * 60; return m + ":" + s.toFixed(1).padStart(4, "0"); };
  function pintar() {
    if (!dur) return;
    const a = ini / dur * 100, b = fin / dur * 100;
    $("sel-rec").style.left = a + "%"; $("sel-rec").style.width = (b - a) + "%";
    $("fuera-i").style.width = a + "%"; $("fuera-d").style.left = b + "%"; $("fuera-d").style.width = (100 - b) + "%";
    if (document.activeElement !== $("rec-ini")) $("rec-ini").value = ini.toFixed(1);
    if (document.activeElement !== $("rec-fin")) $("rec-fin").value = fin.toFixed(1);
    $("rec-dur").textContent = `${fmt(ini)} → ${fmt(fin)} · ${(fin - ini).toFixed(1)} s`;
  }
  function fijar(nuevoIni, nuevoFin) {
    ini = Math.max(0, Math.min(nuevoIni, dur - 0.3)); fin = Math.max(ini + 0.3, Math.min(nuevoFin, dur)); pintar();
  }
  v.addEventListener("loadedmetadata", () => {
    if (isFinite(v.duration)) { const era = fin >= dur - 0.01; dur = v.duration; if (era || !fin) fin = dur; }
    pintar(); tira();
  });
  if (v.readyState >= 1) v.dispatchEvent(new Event("loadedmetadata"));
  // cabezal de reproducción
  const cabezal = () => { if (dur) $("cab-rec").style.left = (v.currentTime / dur * 100) + "%";
    if (!v.paused && v.dataset.trozo && v.currentTime >= fin) { v.pause(); delete v.dataset.trozo; }
    if (!v.paused) requestAnimationFrame(cabezal); };
  v.addEventListener("play", () => requestAnimationFrame(cabezal));
  v.addEventListener("seeked", cabezal); v.addEventListener("timeupdate", cabezal);
  // arrastrar asas (o tocar la barra para mover el cabezal)
  const tiempoEn = (x) => { const r = pista.getBoundingClientRect(); return Math.max(0, Math.min(1, (x - r.left) / r.width)) * dur; };
  function arrastrar(asa, cual) {
    asa.addEventListener("pointerdown", (e) => {
      e.preventDefault(); e.stopPropagation(); asa.setPointerCapture(e.pointerId);
      const mover = (ev) => { const t = tiempoEn(ev.clientX); if (cual === "i") fijar(t, fin); else fijar(ini, t);
        v.currentTime = cual === "i" ? ini : fin; };
      const soltar = () => { asa.removeEventListener("pointermove", mover); asa.removeEventListener("pointerup", soltar); };
      asa.addEventListener("pointermove", mover); asa.addEventListener("pointerup", soltar);
    });
  }
  arrastrar($("asa-i"), "i"); arrastrar($("asa-d"), "d");
  pista.addEventListener("pointerdown", (e) => { if (!e.target.classList.contains("asa-rec")) v.currentTime = tiempoEn(e.clientX); });
  $("rec-ini").addEventListener("change", (e) => fijar(parseFloat(e.target.value) || 0, fin));
  $("rec-fin").addEventListener("change", (e) => fijar(ini, parseFloat(e.target.value) || dur));
  $("rec-oir").onclick = () => { v.currentTime = ini; v.dataset.trozo = "1"; v.play(); };
  $("rec-todo").onclick = () => fijar(0, dur);
  // tira de fotogramas (se dibuja con un vídeo aparte; si el móvil no deja, se queda el degradado)
  function tira() {
    const c = $("tira"), ctx = c.getContext("2d"), n = 10, otro = document.createElement("video");
    otro.muted = true; otro.playsInline = true; otro.preload = "auto"; otro.src = v.currentSrc || v.src;
    let k = 0;
    const siguiente = () => { if (k >= n) { otro.removeAttribute("src"); otro.load(); return; }
      otro.currentTime = Math.min(dur - 0.05, (k + 0.5) * dur / n); };
    otro.addEventListener("seeked", () => {
      try { ctx.drawImage(otro, k * c.width / n, 0, c.width / n, c.height); } catch (_) { k = n; }
      k++; siguiente(); });
    otro.addEventListener("loadeddata", siguiente, {once: true});
  }
  // ventana de exportar
  const ventana = $("exportar");
  const abrir = () => { $("exp-trozo").textContent = `${fmt(ini)} → ${fmt(fin)} (${(fin - ini).toFixed(1)} s)`;
    $("exp-prog").hidden = true; $("exp-ir").disabled = false; $("exp-ir").textContent = "Exportar";
    ventana.hidden = false; requestAnimationFrame(() => ventana.classList.add("visible")); };
  const cerrar = () => { ventana.classList.remove("visible"); setTimeout(() => ventana.hidden = true, 180); };
  $("abrir-exportar").onclick = abrir; $("exp-no").onclick = cerrar;
  ventana.addEventListener("click", (e) => { if (e.target === ventana) cerrar(); });
  $("exp-ir").onclick = async () => {
    const formato = ventana.querySelector("input[name=formato]:checked").value;
    $("exp-ir").disabled = true; $("exp-ir").textContent = "Exportando…"; $("exp-prog").hidden = false;
    try {
      const r = await (await fetch("/videoclip/exportar/" + box.dataset.carpeta, {method: "POST",
        headers: {"Content-Type": "application/json"}, body: JSON.stringify({inicio: ini, fin, formato})})).json();
      if (!r.ok) throw new Error(r.error || "No se pudo exportar");
      for (;;) {
        await new Promise((ok) => setTimeout(ok, 700));
        const e = await (await fetch("/videoclip/exportar/estado/" + r.clave, {cache: "no-store"})).json();
        $("exp-barra").style.width = (e.pct || 0) + "%";
        $("exp-txt").textContent = e.estado === "listo" ? "¡Listo! Descargando…" : `Preparando… ${e.pct || 0} %`;
        if (e.estado === "error") throw new Error(e.error || "Falló");
        if (e.estado === "listo") { location.href = "/videoclip/exportar/descargar/" + r.clave; setTimeout(cerrar, 1500); break; }
      }
    } catch (err) { $("exp-txt").textContent = "❌ " + err.message; $("exp-ir").disabled = false; $("exp-ir").textContent = "Reintentar"; }
  };
})();
</script>"""


def _pagina_ios(cuerpo, titulo, escena="interior"):
    return f"""<!doctype html><html lang="es" data-escena="{escena}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="theme-color" content="#000000"><meta name="apple-mobile-web-app-capable" content="yes">
<title>{html.escape(titulo)}</title>{ESTILO_IOS}</head><body data-escena="{escena}">
<div class=aurora aria-hidden=true><i></i><i></i><i></i></div><canvas id=escena3d aria-hidden=true></canvas>
<div class=grano aria-hidden=true></div><div class=foco aria-hidden=true></div>
{cuerpo}{JS_BORRAR}{JS_VIDA}{JS_3D}</body></html>"""


PAPELERA_SVG = ("<svg viewBox='0 0 24 24' width='16' height='16' fill='none' stroke='currentColor' stroke-width='2'"
                " stroke-linecap='round' stroke-linejoin='round' aria-hidden='true'><path d='M3 6h18M8 6V4h8v2"
                "M19 6l-1 14H6L5 6M10 11v6M14 11v6'/></svg>")


def _papelera(url, que, ir=""):
    return (f"<span class=papelera role=button tabindex=0 aria-label='Borrar' title='Borrar' data-borrar='{url}' "
            f"data-que='{html.escape(que, quote=True)}' data-ir='{ir}'>{PAPELERA_SVG}</span>")


SUFIJOS = (("-editado", "editado"), ("-otro", "otro estilo"), ("-tiktok", "subida a TikTok"))


def _nombre_bonito(c, res=None, prog=None):
    """(nombre del archivo que subiste, de qué tipo es esta versión)."""
    base = re.sub(r"^\d{8}-\d{6}-", "", c)
    tipo = ""
    for suf, txt in SUFIJOS:
        if base.endswith(suf):
            base, tipo = base[: -len(suf)], txt
            break
    nombre = (res or {}).get("archivo") or (prog or {}).get("archivo") or base
    return nombre, tipo


def _vigente(res, p):
    """El progreso solo cuenta si es más nuevo que el último resultado (por si quedó uno viejo a medias)."""
    if not p or not res or not res.get("terminado"):
        return p
    try:
        terminado = datetime.fromisoformat(res["terminado"]).timestamp()
    except ValueError:
        return p
    return p if p.get("hora", 0) > terminado else None


def _tile(c, res, p, en_carpeta=False):
    p = _vigente(res, p)
    nombre, tipo = _nombre_bonito(c, res, p)
    if en_carpeta:  # dentro de la carpeta todos son la misma canción: se nombran por versión y hora
        m = re.match(r"\d{8}-(\d{2})(\d{2})", c)
        nombre = f"{(tipo or 'original').capitalize()}" + (f" · {m.group(1)}:{m.group(2)}" if m else "")
    enlace = f"/videoclip/v/{c}"
    nom = f"<div class=tname>{html.escape(nombre)}</div>"
    if p and not p.get("fin"):
        pct = float(p.get("pct", 0))
        return (f"<a class='tile haciendo' href='{enlace}' data-c='{c}' style='--p:{pct:.0f}'>"
                f"<div class=thumb><div class=anillo><span class=pct>{pct:.0f}%</span></div></div>{nom}"
                f"<div class=tsub>{html.escape(p.get('texto', ''))}</div></a>")
    if res is None and p and p.get("fin") and p.get("ok"):
        return (f"<a class='tile guardando' href='{enlace}' style='--p:100'><div class=thumb><div class=anillo>"
                f"<span class=pct>✓</span></div></div>{nom}<div class=tsub>Guardando…</div></a>")
    borrar = _papelera(f"/videoclip/borrar/{c}", "este vídeo")
    if res is None and p and p.get("fin"):
        return (f"<a class='tile mal' href='{enlace}'><div class=thumb>⚠️{borrar}</div>{nom}"
                f"<div class='tsub rojo'>{html.escape(p.get('texto', 'Falló'))}</div></a>")
    if res is None:
        return (f"<a class='tile haciendo' href='{enlace}' data-c='{c}' style='--p:3'><div class=thumb><div class=anillo>"
                f"<span class=pct>…</span></div></div>{nom}<div class=tsub>Creándose…</div></a>")
    if not res.get("ok"):
        return (f"<a class='tile mal' href='{enlace}'><div class=thumb>⚠️{borrar}</div>{nom}"
                f"<div class='tsub rojo'>No se pudo crear</div></a>")
    if res.get("fase") == "letra":
        return (f"<a class='tile letra-lista' href='{enlace}'><div class=thumb><span style='font-size:44px'>📝</span>"
                f"<span class=marca>Letra lista</span>{borrar}</div>{nom}<div class=tsub>Revísala y crea el vídeo</div></a>")
    de = res.get("video_de") or c
    tt = res.get("tiktok") or {}
    marca = "<span class=marca>TikTok ✓</span>" if tt.get("publish_id") else (
        f"<span class=marca>{html.escape(tipo)}</span>" if tipo else "")
    sub = ESCENARIOS.get(res.get("escena"), "").split(" ", 1)[-1] or "Listo"
    return (f"<a class=tile href='{enlace}'><div class=thumb><img loading=lazy alt='' "
            f"src='/videoclip/archivo/{de}/miniatura.jpg'>{marca}{borrar}</div>{nom}"
            f"<div class=tsub>{html.escape(sub)}</div></a>")


def _agrupar(lista, progresos):
    """Junta los vídeos que salen del mismo audio. Devuelve [(clave, nombre, [(carpeta, res), ...]), ...]
    en orden del más reciente al más antiguo."""
    info = {c: (res or {}) for c, res in lista}

    def raiz(c, vueltas=0):
        origen = info.get(c, {}).get("origen") or (progresos.get(c) or {}).get("origen")
        if origen and origen in info and origen != c and vueltas < 6:
            return raiz(origen, vueltas + 1)
        return c

    grupos = {}
    for c, res in lista:
        r = raiz(c)
        nombre, _ = _nombre_bonito(r, info.get(r), progresos.get(r))
        clave = _slug(os.path.splitext(nombre)[0])
        grupos.setdefault(clave, [nombre, []])[1].append((c, res))
    return [(k, v[0], v[1]) for k, v in grupos.items()]


def _mini(c, res, p):
    """Una de las fotitos del mosaico de una carpeta."""
    p = _vigente(res, p)
    if p and not p.get("fin") or (res is None and not (p and p.get("fin"))):
        return f"<div class=mini style='--p:{float((p or {}).get('pct', 3)):.0f}'><div class=anillo></div></div>"
    if not (res and res.get("ok")):
        return "<div class='mini mal'>⚠️</div>"
    if res.get("fase") == "letra":
        return "<div class=mini style='display:grid;place-items:center;font-size:28px'>📝</div>"
    return f"<img loading=lazy alt='' src='/videoclip/archivo/{res.get('video_de') or c}/miniatura.jpg'>"


def _tile_carpeta(clave, nombre, items, progresos):
    haciendo = [(c, _vigente(r, progresos.get(c))) for c, r in items]
    haciendo = [(c, p) for c, p in haciendo if p and not p.get("fin")]
    fotos = "".join(_mini(c, r, progresos.get(c)) for c, r in items[:4])
    n = len(items)
    if haciendo:
        c, p = haciendo[0]
        pct = float(p.get("pct", 0))
        return (f"<a class='tile carpeta haciendo' href='/videoclip/c/{clave}' data-c='{c}' style='--p:{pct:.0f}'>"
                f"<div class='thumb mosaico'>{fotos}</div><span class=cuenta>{n}</span>"
                f"<div class=tname>📁 {html.escape(nombre)}</div>"
                f"<div class=tsub>Creando una versión… <span class=pct>{pct:.0f}%</span></div></a>")
    borrar = _papelera(f"/videoclip/borrar-carpeta/{clave}", f"la carpeta «{nombre}» y sus {n} vídeos")
    return (f"<a class='tile carpeta' href='/videoclip/c/{clave}'><div class='thumb mosaico'>{fotos}{borrar}</div>"
            f"<span class=cuenta>{n}</span><div class=tname>📁 {html.escape(nombre)}</div>"
            f"<div class=tsub>{n} vídeos</div></a>")


def _js_progreso():
    """Hace que los cuadrados que se están creando se actualicen solos."""
    return """<script>
const enCurso = [...document.querySelectorAll(".tile.haciendo")];
if (enCurso.length) setInterval(async () => {
  try {
    const d = await (await fetch("/videoclip/estado.json", {cache: "no-store"})).json();
    let recargar = false;
    for (const t of enCurso) {
      const p = d[t.dataset.c];
      if (!p) continue;
      t.style.setProperty("--p", p.pct);
      t.querySelectorAll(".pct").forEach(e => e.textContent = Math.round(p.pct) + "%");
      const sub = t.querySelector(".tsub");
      if (!t.classList.contains("carpeta")) sub.textContent = p.texto;
      if (p.fin) recargar = true;
    }
    if (recargar) setTimeout(() => location.reload(), 4000);
  } catch (_) {}
}, 3000);
if (document.querySelector(".tile.guardando")) setTimeout(() => location.reload(), 12000);
setTimeout(() => document.getElementById("toast")?.classList.add("fuera"), 4000);
</script>"""


@bp.route("/videoclip/borrar/<carpeta>", methods=["POST"])
@comun.requiere_login
def borrar(carpeta):
    if not re.fullmatch(r"[\w.-]+", carpeta):
        return jsonify(ok=False, error="No válido"), 400
    try:
        _borrar([carpeta])
    except Exception as e:  # noqa: BLE001
        return jsonify(ok=False, error=str(e))
    return jsonify(ok=True)


@bp.route("/videoclip/borrar-carpeta/<clave>", methods=["POST"])
@comun.requiere_login
def borrar_carpeta(clave):
    if not re.fullmatch(r"[\w.-]+", clave):
        return jsonify(ok=False, error="No válido"), 400
    try:
        progresos = _progresos()
        grupo = next((g for g in _agrupar(_canciones(200), progresos) if g[0] == clave), None)
        if not grupo:
            return jsonify(ok=False, error="No encuentro esa carpeta")
        _borrar([c for c, _ in grupo[2]])
    except Exception as e:  # noqa: BLE001
        return jsonify(ok=False, error=str(e))
    return jsonify(ok=True)


@bp.route("/videoclip/c/<clave>")
@comun.requiere_login
def carpeta_audio(clave):
    """Carpeta con todos los vídeos de la misma canción."""
    if not re.fullmatch(r"[\w.-]+", clave):
        return "No", 404
    progresos = _progresos()
    grupo = next((g for g in _agrupar(_canciones(60), progresos) if g[0] == clave), None)
    if not grupo:
        return redirect("/videoclip")
    _, nombre, items = grupo
    tiles = "".join(_tile(c, res, progresos.get(c), en_carpeta=True) for c, res in items)
    base = next((c for c, r in items if r and r.get("ok")), None)
    otra = (f"<form method=post action='/videoclip/otro/{base}' class=mas-version>"
            f"<input type=hidden name=escena value=sorpresa><input type=hidden name=letra_animada value=sorpresa>"
            f"<button class=accion><span>🎲</span>Otra versión</button></form>") if base else ""
    aviso, error = session.pop("vc_aviso", ""), session.pop("vc_error", "")
    toast = f"<div class='toast{' mal' if error else ''}' id=toast>{html.escape(error or aviso)}</div>" if (aviso or error) else ""
    return _pagina_ios(f"""{toast}<nav class=nav><a href="/videoclip" class=atras>‹ Videoclips</a><span></span></nav>
<header class=cabecera><h1 class=h1-carpeta>📁 {html.escape(nombre)}</h1>
<p class=t2>{len(items)} {'versión' if len(items) == 1 else 'versiones'} de esta canción</p>{otra}</header>
<main class='rejilla sin-caja'>{tiles}</main>{_js_progreso()}""", nombre)


@bp.route("/videoclip/v/<carpeta>")
@comun.requiere_login
def ver(carpeta):
    """La «app» de cada vídeo: verlo, descargarlo, editar la letra, otro estilo o subirlo a TikTok."""
    if not re.fullmatch(r"[\w.-]+", carpeta):
        return "No", 404
    res = _resultado(carpeta)
    progresos = _progresos()
    p = _vigente(res, progresos.get(carpeta))
    nombre, tipo = _nombre_bonito(carpeta, res, p)
    volver, texto_volver = "/videoclip", "‹ Videoclips"
    try:  # si está en una carpeta: «atrás» vuelve a ella y se usa el nombre de la canción
        for clave, nom_g, items in _agrupar(_canciones(60), progresos):
            if any(c == carpeta for c, _ in items):
                nombre = nom_g
                if len(items) > 1:
                    volver, texto_volver = f"/videoclip/c/{clave}", f"‹ {nom_g}"
    except Exception:  # noqa: BLE001
        pass
    aviso, error = session.pop("vc_aviso", ""), session.pop("vc_error", "")
    toast = f"<div class='toast{' mal' if error else ''}' id=toast>{html.escape(error or aviso)}</div>" if (aviso or error) else ""

    def opc(valor, texto, actual=""):
        return f"<option value='{valor}'{' selected' if valor == actual else ''}>{texto}</option>"

    en_marcha = (p and not p.get("fin")) or (res is None and not (p and p.get("fin") and not p.get("ok")))
    if en_marcha:
        pct = float((p or {}).get("pct", 3))
        texto = (p or {}).get("texto", "Creándose…")
        cuerpo = f"""<div class=espera style='--p:{pct:.0f}'><div class=anillo><span class=pct id=pct>{pct:.0f}%</span></div>
<p id=ptexto>{html.escape(texto)}</p></div>
<h2>{html.escape(nombre)}</h2><p class=meta>Se está creando. Puedes salir de aquí: seguirá solo.</p>
<script>
setInterval(async () => {{
  try {{
    const d = (await (await fetch("/videoclip/estado.json", {{cache: "no-store"}})).json())["{carpeta}"];
    if (!d) return;
    document.querySelector(".espera").style.setProperty("--p", d.pct);
    document.getElementById("pct").textContent = Math.round(d.pct) + "%";
    document.getElementById("ptexto").textContent = d.texto;
    if (d.fin) setTimeout(() => location.reload(), 6000);
  }} catch (_) {{}}
}}, 3000);
</script>"""
    elif res and res.get("ok") and res.get("fase") == "letra":
        escenas = "".join(opc(k, v, _ajustes().get("escena", "mundo3d")) for k, v in ESCENARIOS.items())
        letras = "".join(opc(k, v, _ajustes().get("letra_animada", "mezcla")) for k, v in LETRAS.items())
        audio_src = f"/videoclip/archivo/{carpeta}/fragmento.mp3"
        cuerpo = f"""<div class=tres>
<section class=c-video>
<div class=espera><div style='font-size:56px'>📝</div><p><b>Paso 1 de 2: revisa la letra</b></p></div>
<h2>{html.escape(nombre)}</h2>
<p class=meta>La IA ya ha sacado la letra{f" ({float(res.get('duracion') or 0):.0f} s)" if res.get('duracion') else ""}.
Corrige lo que esté mal (una frase por línea) y pulsa <b>🎬 Crear el vídeo</b>. Si no cambias nada, se usa tal cual.</p>
<audio controls preload=none src='{audio_src}' style='width:100%;margin-top:10px'></audio>
</section>
<section class=c-acciones>
<p class=seccion>Paso 2: el estilo del vídeo</p>
<div class=grupo>
  <label class=fila><span>Escenario</span><select name=escena form=form-letra>{escenas}</select></label>
  <label class=fila><span>Letra animada</span><select name=letra_animada form=form-letra>{letras}</select></label>
</div>
<div class=grupo><button type=submit form=form-letra class='fila sincronizar activo' id=sincronizar>
  <span>🎬 Crear el vídeo</span><span class=t3 id=sinc-estado>letra tal cual</span></button></div>
</section>
<section class=c-letra>
<p class=seccion>Letra <span class=editar-mini id=estado-letra>una frase por línea</span></p>
<form id=form-letra method=post action='/videoclip/crear-video/{carpeta}' data-siempre=1>
<textarea name=letra id=editor-letra class='texto-letra editor-letra' spellcheck=false
  aria-label="Letra de la canción">{html.escape(res.get('letra') or '')}</textarea>
</form>
</section>
<section class=c-archivos>
<p class=seccion>Archivos</p>
<div class=grupo>
  <div class=fila><span>Letra (.srt)</span><span class=dos-botones>
    <a class=boton-archivo href='/videoclip/archivo/{carpeta}/letra.srt?descargar=1'><span>⬇️</span><span>Descargar</span></a>
    <label class=boton-archivo><input type=file id=subir-srt accept=".srt,.txt,.lrc,.vtt,text/plain">
      <span>⬆️</span><span>Subir</span></label></span></div>
</div>
<div class=grupo><span class='fila rojo borrar-fila' role=button tabindex=0 data-borrar='/videoclip/borrar/{carpeta}'
  data-que='esta canción' data-ir='{volver}'><span>Borrar</span>{PAPELERA_SVG}</span></div>
</section>
</div>"""
    elif not (res and res.get("ok")):
        motivo = (res or {}).get("error") or (p or {}).get("texto") or "Falló"
        cuerpo = (f"<div class=espera><div style='font-size:48px'>⚠️</div><p>No se pudo crear este vídeo.</p></div>"
                  f"<h2>{html.escape(nombre)}</h2><p class='meta rojo'>{html.escape(motivo)}</p>"
                  f"<p class=meta>Puedes subir la canción otra vez desde la pantalla de vídeos.</p>")
    else:
        de = res.get("video_de") or carpeta
        tt = res.get("tiktok") or {}
        if tt.get("publish_id"):
            estado_tt = f"<span class=verde>Subido a TikTok ({html.escape(str(tt.get('privacidad') or 'borradores'))})</span>"
        elif tt.get("error"):
            estado_tt = f"<span class=rojo>TikTok: {html.escape(tt['error'])}</span>"
        else:
            estado_tt = "Sin subir a TikTok"
        detalles = " · ".join(x for x in (tipo.capitalize(), ESCENARIOS.get(res.get("escena"), ""),
                                           LETRAS.get(res.get("letra_animada"), "")) if x)
        vistos = []
        for o in res.get("objetos") or []:
            if o.get("objeto") and o["objeto"] not in vistos:
                vistos.append(o["objeto"])
        if vistos:
            detalles += " · 🧊 La IA animó: " + ", ".join(vistos[:6])
        escenas = "".join(opc(k, v, "sorpresa") for k, v in ESCENARIOS.items())
        letras = opc("sorpresa", "🎲 Sorpresa", "sorpresa") + "".join(
            opc(k, v) for k, v in LETRAS.items() if k != "aleatorio")
        subir = "" if tt.get("publish_id") else (
            f"<form method=post action='/videoclip/publicar/{carpeta}'>"
            f"<button class=accion><span>📤</span>Subir a TikTok</button></form>")
        cuerpo = f"""<div class=tres>
<section class=c-video>
<video id=video-main controls playsinline preload=metadata poster='/videoclip/archivo/{de}/miniatura.jpg'
src='/videoclip/archivo/{de}/video.mp4'></video>
<div class=recorte id=recorte data-dur="{float(res.get('duracion') or 0)}" data-carpeta="{carpeta}">
  <div class=recorte-cab><b>✂️ Recortar</b><span class=t3 id=rec-dur></span></div>
  <div class=pista-rec id=pista-rec>
    <canvas class=tira id=tira width=640 height=72></canvas>
    <div class=fuera-i id=fuera-i></div><div class=fuera-d id=fuera-d></div>
    <div class=sel-rec id=sel-rec><span class="asa-rec i" id=asa-i aria-label="Inicio"></span>
      <span class="asa-rec d" id=asa-d aria-label="Final"></span></div>
    <div class=cab-rec id=cab-rec></div>
  </div>
  <div class=rec-campos>
    <label>Inicio<input id=rec-ini type=number step=0.1 min=0 inputmode=decimal></label>
    <label>Fin<input id=rec-fin type=number step=0.1 min=0 inputmode=decimal></label>
    <button type=button class=rec-btn id=rec-oir>▶ Trozo</button>
    <button type=button class=rec-btn id=rec-todo>Todo</button>
  </div>
</div>
<h2>{html.escape(nombre)}</h2><p class=meta>{html.escape(detalles)}<br>{estado_tt}</p>
</section>
<section class=c-acciones>
<div class=acciones>
  <button type=button class='accion azul' id=abrir-exportar><span>⬇️</span>Exportar</button>
  <a class=accion href='/videoclip/editar/{carpeta}'><span>✏️</span>Editor de vídeo</a>
  <form method=post action='/videoclip/otro/{carpeta}'><input type=hidden name=escena value=sorpresa>
    <input type=hidden name=letra_animada value=sorpresa>
    <button class=accion><span>🎲</span>Otro estilo</button></form>
  {subir or "<a class=accion href='/videoclip/tiktok'><span>✓</span>Ya en TikTok</a>"}
</div>
<p class=seccion>Elegir el estilo</p>
<form class=grupo method=post action='/videoclip/otro/{carpeta}'>
  <label class=fila><span>Escenario</span><select name=escena>{escenas}</select></label>
  <label class=fila><span>Letra animada</span><select name=letra_animada>{letras}</select></label>
  <button class=boton>Crear otra versión así</button>
</form>
</section>
<section class=c-letra>
<p class=seccion>Letra <span class=editar-mini id=estado-letra>una frase por línea</span></p>
<form id=form-letra method=post action='/videoclip/sincronizar/{carpeta}'>
<textarea name=letra id=editor-letra class='texto-letra editor-letra' spellcheck=false
  aria-label="Letra de la canción">{html.escape(res.get('letra') or '')}</textarea>
</form>
<p class=ayuda-letra>Corrige lo que quieras aquí y pulsa <b>🔄 Sincronizar letra</b>: se ajusta a tu voz y se crea
el vídeo otra vez con el mismo estilo.</p>
</section>
<section class=c-archivos>
<p class=seccion>Archivos</p>
<div class=grupo>
  <div class=fila><span>Subtítulos (.srt)</span><span class=dos-botones>
    <a class=boton-archivo href='/videoclip/archivo/{de}/letra.srt?descargar=1'><span>⬇️</span><span>Descargar</span></a>
    <label class=boton-archivo><input type=file id=subir-srt accept=".srt,.txt,.lrc,.vtt,text/plain">
      <span>⬆️</span><span>Subir</span></label></span></div>
  <a class=fila href='/videoclip/archivo/{carpeta}/descripcion.txt'><span>Texto del post</span><span class=t3>›</span></a>
</div>
<div class=grupo><button type=submit form=form-letra class='fila sincronizar' id=sincronizar>
  <span>🔄 Sincronizar letra</span><span class=t3 id=sinc-estado>sin cambios</span></button></div>
<div class=grupo><span class='fila rojo borrar-fila' role=button tabindex=0 data-borrar='/videoclip/borrar/{carpeta}'
  data-que='este vídeo' data-ir='{volver}'><span>Borrar vídeo</span>{PAPELERA_SVG}</span></div>
</section>
</div>"""
    return _pagina_ios(f"""{toast}<nav class=nav><a href="{volver}" class=atras>{html.escape(texto_volver[:28])}</a>
<span></span></nav>
<main class=detalle>{cuerpo}</main>
<script>setTimeout(() => document.getElementById("toast")?.classList.add("fuera"), 4000);</script>{JS_LETRA}
{_ventana_exportar() if res and res.get("ok") else ""}""", nombre)


@bp.route("/videoclip", methods=["GET", "POST"])
@comun.requiere_login
def inicio():
    if not (almacen.TOKEN and almacen.REPO):
        return _pagina("<p class=err>Falta GITHUB_TOKEN en Render (Environment).</p>")
    aviso, error = session.pop("vc_aviso", ""), session.pop("vc_error", "")
    aj = _ajustes()
    if request.method == "POST":
        try:
            audio = request.files.get("audio")
            if not audio or not audio.filename:
                raise RuntimeError("Elige el archivo de audio.")
            datos_audio = audio.read()
            if len(datos_audio) > 50 * 1024 * 1024:
                raise RuntimeError("El audio pesa más de 50 MB: sube solo el trozo que quieras.")
            f = request.form
            letra_txt = f.get("letra", "").strip()
            archivo_letra = request.files.get("letra_archivo")
            if archivo_letra and archivo_letra.filename:
                letra_txt = _leer_letra(archivo_letra.read(), archivo_letra.filename) or letra_txt
            cfg = {
                "archivo": audio.filename,
                "titulo": f.get("titulo", "").strip() or os.path.splitext(audio.filename)[0],
                "letra": letra_txt,
                "descripcion": f.get("descripcion", "").strip(),
                "hashtags": f.get("hashtags", "").strip(),
                "inicio": float(f.get("inicio") or 0), "duracion": float(f.get("duracion") or 0),
                "paleta": f.get("paleta") if f.get("paleta") in PALETAS else "neon",
                "escena": f.get("escena") if f.get("escena") in ESCENARIOS else "sorpresa",
                "estilo": "musica" if f.get("escena") == "visualizador" else "estetico",
                "tematica": f.get("tematica_libre", "").strip() or (
                    f.get("tematica") if f.get("tematica") in TEMATICAS else "chica aesthetic"),
                "filtro": f.get("filtro") if f.get("filtro") in FILTROS else "calido",
                "letra_animada": f.get("letra_animada") if f.get("letra_animada") in LETRAS else "mezcla",
                "modos_mezcla": [m for m in f.getlist("modos_mezcla") if m in ESTILOS_LETRA],
                "idioma": "es", "modelo": "large-v3", "separar_voz": True,
                "solo_letra": f.get("revisar_letra") == "1",
                "publicar": f.get("publicar") == "1",
                "modo": "borrador" if f.get("modo") == "borrador" else "directo",
                "privacidad": f.get("privacidad") if f.get("privacidad") in (
                    "PUBLIC_TO_EVERYONE", "MUTUAL_FOLLOW_FRIENDS", "FOLLOWER_OF_CREATOR", "SELF_ONLY")
                else "PUBLIC_TO_EVERYONE",
            }
            if cfg["escena"] == "gameplay" and not (request.files.get("fondo_video") and request.files["fondo_video"].filename):
                raise RuntimeError("Para «vídeo de un juego de fondo» sube tu grabación del juego en Opciones.")
            _guardar_ajustes({k: cfg[k] for k in ("hashtags", "paleta", "modo", "privacidad", "publicar", "estilo", "tematica", "filtro", "letra_animada", "modos_mezcla", "escena")}
                             | {"version": 4, "revisar_letra": cfg["solo_letra"]})
            aj = _ajustes()
            ahora = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
            nombre = f"{ahora}-{_slug(cfg['titulo'] or os.path.splitext(audio.filename)[0])}"
            ext = os.path.splitext(audio.filename)[1].lower() or ".mp3"
            _asegurar_rama()
            base = f"canciones/{nombre}"
            _subir(f"{base}/audio{ext}", datos_audio, f"Nueva canción: {nombre}")
            portada = request.files.get("portada")
            if portada and portada.filename:
                pext = os.path.splitext(portada.filename)[1].lower()
                if pext in (".jpg", ".jpeg", ".png", ".webp"):
                    _subir(f"{base}/portada{pext}", portada.read(), f"Portada: {nombre}")
            fondo = request.files.get("fondo_video")
            if fondo and fondo.filename:  # vídeo de un juego (o lo que sea) que va de fondo todo el rato
                fext = os.path.splitext(fondo.filename)[1].lower()
                if fext not in (".mp4", ".mov", ".webm", ".m4v", ".mkv"):
                    raise RuntimeError("El vídeo de fondo tiene que ser mp4, mov, webm o mkv.")
                datos_fondo = fondo.read()
                if len(datos_fondo) > 90 * 1024 * 1024:
                    raise RuntimeError("El vídeo de fondo pesa más de 90 MB: sube un trozo más corto.")
                _subir(f"{base}/fondo{fext}", datos_fondo, f"Vídeo de fondo: {nombre}")
            elif cfg["escena"] == "gameplay":
                raise RuntimeError("Para «vídeo de un juego de fondo» sube tu grabación del juego en Opciones.")
            for n, c in enumerate(request.files.getlist("clips")[:20]):
                cext = os.path.splitext(c.filename or "")[1].lower()
                if cext in (".mp4", ".mov", ".webm", ".m4v", ".jpg", ".jpeg", ".png", ".webp"):
                    _subir(f"{base}/clips/{n:02d}{cext}", c.read(), f"Clip: {nombre}")
            _preparar_progreso(cfg, nombre)
            _subir(f"{base}/config.json", json.dumps(cfg, ensure_ascii=False, indent=1).encode(),
                   f"Ajustes: {nombre}")
            _lanzar(nombre)
            session["vc_aviso"] = ("¡Recibido! Sacando la letra 📝 (luego la revisas y creas el vídeo)"
                                   if cfg["solo_letra"] else "¡Recibido! Tu vídeo se está creando ✨")
        except Exception as e:  # noqa: BLE001 - lo enseñamos en la página
            if request.headers.get("X-Requested-With") == "fetch":
                return jsonify(ok=False, error=str(e))
            session["vc_error"] = str(e)
        if request.headers.get("X-Requested-With") == "fetch":
            return jsonify(ok=True)
        return redirect("/videoclip")  # así recargar la página no vuelve a enviar el formulario

    def opc(valor, texto, actual):
        return f"<option value='{valor}'{' selected' if valor == actual else ''}>{texto}</option>"

    progresos = _progresos()
    try:
        lista = _canciones(40)
    except Exception as e:  # noqa: BLE001
        lista, error = [], f"No pude leer tus vídeos: {e}"

    tiles = "".join(_tile(items[0][0], items[0][1], progresos.get(items[0][0])) if len(items) == 1
                    else _tile_carpeta(clave, nombre, items, progresos)
                    for clave, nombre, items in _agrupar(lista, progresos))
    if not tiles:
        tiles = ("<div class=vacio><div class=vacio-icono>♪</div><p>Aún no tienes vídeos.</p>"
                 "<p class=t2>Elige una canción abajo y dale a <b>Crear</b>.</p></div>")

    escenarios = "".join(opc(k, v, aj.get("escena", "sorpresa")) for k, v in ESCENARIOS.items())
    animaciones = "".join(opc(k, v, aj["letra_animada"]) for k, v in LETRAS.items())
    tematicas = "".join(opc(t, t.capitalize(), aj["tematica"]) for t in TEMATICAS)
    filtros = "".join(opc(k, v, aj["filtro"]) for k, v in FILTROS.items())
    privacidades = "".join(opc(k, v, aj["privacidad"]) for k, v in (
        ("PUBLIC_TO_EVERYONE", "Todo el mundo"), ("FOLLOWER_OF_CREATOR", "Seguidores"),
        ("MUTUAL_FOLLOW_FRIENDS", "Amigos"), ("SELF_ONLY", "Solo yo")))
    n = len(lista)  # vídeos en total
    toast = ""
    if aviso or error:
        toast = f"<div class='toast{' mal' if error else ''}' id=toast>{html.escape(error or aviso)}</div>"

    CINTA = "".join(f"<span>{t}</span><i>✦</i>" for t in (
        "Letra automática", "Imágenes de tu letra", "Al ritmo de tu música", "12 estilos animados",
        "Listo para TikTok", "Edita los subtítulos"))
    cuerpo = f"""{toast}
<nav class="nav marca-nav"><a href="/panel" class=logo><b>✦</b>Editor TikTok</a>
<span class=nav-links><a href="#mis-videos" class=navbtn>Mis vídeos</a>
<a href="/videoclip/ia" class=navbtn>IA ✦</a>
<a href="/videoclip/tiktok" class=navbtn>TikTok {'✓' if TT_KEY else ''}</a></span></nav>

<section class=hero>
  <div class="pildora revela"><span class=punto></span>Videoclips con IA para TikTok</div>
  <h1 class=revela style="--i:1">Tu canción,<br><span class=degradado>hecha videoclip.</span></h1>
  <p class="hero-sub revela" style="--i:2">Sube un audio. La IA escucha tu letra, pinta lo que cantas
  y lo anima todo al ritmo de la música.</p>
  <div class="hero-botones revela" style="--i:3">
    <button type=button class=btn-brillo id=hero-crear>Crear un vídeo</button>
    <a class=btn-cristal href="#mis-videos">Ver mis vídeos ↓</a></div>
  <div class="hero-datos revela" style="--i:4"><span><b>{n}</b>vídeos tuyos</span><span><b>12</b>estilos de letra</span>
  <span><b>8</b>escenarios</span><span><b>IA</b>letra e imágenes</span></div>
</section>

<div class=cinta aria-hidden=true><div class=cinta-dentro>{CINTA}{CINTA}</div></div>

<div class="seccion-titulo revela" id=mis-videos><h2>Tus vídeos</h2>
<p class=t2>{n} vídeo{'s' if n != 1 else ''} · toca uno para abrirlo</p></div>
<main class=rejilla id=rejilla style="padding-bottom:20px">{tiles}</main>

<section class=como>
  <div class="seccion-titulo revela" style="margin-top:40px;padding:0"><h2>Cómo funciona</h2></div>
  <div class=tarjetas>
    <div class="tarjeta revela"><span class=emoji>🎧</span><span class=num>01 · ESCUCHA</span><h3>Tu letra, sola</h3>
    <p>Separa tu voz de la música y escribe la letra con el tiempo exacto de cada palabra. O sube tu .txt y sale perfecta.</p></div>
    <div class="tarjeta revela" style="--i:1"><span class=emoji>🎨</span><span class=num>02 · IMAGINA</span><h3>Lo que cantas, en imágenes</h3>
    <p>Cada frase se convierte en una imagen: si cantas «un hada y un cuervo en mi hombro», los verás en el vídeo.</p></div>
    <div class="tarjeta revela" style="--i:2"><span class=emoji>⚡</span><span class=num>03 · ANIMA</span><h3>Al ritmo, listo para subir</h3>
    <p>12 estilos de letra animada, cortes en cada golpe y formato vertical. Descárgalo o súbelo directo a TikTok.</p></div>
  </div>
</section>

<div class=velo id=velo></div>
<form class=compositor id=compositor method=post enctype=multipart/form-data>
  <button type=button class=asa id=asa aria-label="Abrir o cerrar opciones"></button>
  <div class=principal>
    <label class=elegir>
      <input type=file name=audio id=audio accept="audio/*,video/*" required>
      <span class=icono>♪</span>
      <span class=elegir-txt><b id=nombre-audio>Elige tu canción</b><small id=sub-audio>mp3, wav, m4a…</small></span>
    </label>
    <button type=button class=quitar id=quitar hidden aria-label="Quitar la canción" title="Quitar la canción">✕</button>
    <button class=crear id=crear type=submit disabled>Crear</button>
  </div>
  <div class=subiendo id=subiendo hidden><div class=pbar><div id=pbar></div></div><small id=ptxt>Subiendo…</small></div>
  <details class=opciones id=opciones>
    <summary><span class=flecha>⌃</span> Opciones <small class=t3>(ya vienen puestas)</small></summary>
    <div class=grupo>
      <label class=fila><span>Escenario</span><select name=escena id=sel-escena>{escenarios}</select></label>
      <div class=fila id=fila-fondo hidden><span>Tu vídeo del juego <small class=t3>(hasta 90 MB)</small></span>
        <label class=boton-archivo><input type=file name=fondo_video id=fondo-video accept="video/*">
          <span class=ba-icono>🎮</span><span id=fondo-nombre>Elegir vídeo</span></label></div>
      <label class=fila><span>Letra animada</span><select name=letra_animada>{animaciones}</select></label>
    </div>
    <script>(() => {{
      const s = document.getElementById("sel-escena"), f = document.getElementById("fila-fondo");
      const v = document.getElementById("fondo-video"), n = document.getElementById("fondo-nombre");
      const ver = () => {{ f.hidden = s.value !== "gameplay"; }};
      s.addEventListener("change", ver); ver();
      v.addEventListener("change", () => {{ n.textContent = v.files[0] ? v.files[0].name.slice(0, 22) : "Elegir vídeo"; }});
    }})();</script>
    <div class=grupo>
      <div class=fila><span>Trozo de la canción <small class=t3>(segundos)</small></span>
        <span class=doble><input name=inicio inputmode=decimal placeholder="desde 0">
        <input name=duracion inputmode=decimal placeholder="toda"></span></div>
      <label class=fila><span>Texto de arriba</span><input name=titulo id=titulo placeholder="nombre de la canción"></label>
      <div class=fila><span>Letra <small class=t3>(si la subes, sale exacta)</small></span>
        <label class=boton-archivo><input type=file name=letra_archivo id=letra-archivo accept=".txt,.srt,.lrc,.vtt,text/plain">
          <span class=ba-icono>📄</span><span id=letra-nombre>Subir letra</span></label></div>
      <div class=fila-mini><button type=button class=enlace id=escribir-letra>o escríbela aquí</button></div>
      <label class=bloque id=caja-letra hidden><textarea name=letra rows=4 placeholder="Una frase por línea"></textarea></label>
    </div>
    <div class=grupo>
      <label class=fila><span>Revisar la letra antes de crear el vídeo <small class=t3>(recomendado)</small></span>
        <input type=checkbox class=interruptor name=revisar_letra value=1 {'checked' if aj.get('revisar_letra', True) else ''}></label>
    </div>
    <div class=grupo>
      <label class=fila><span>Subir a TikTok al terminar</span>
        <input type=checkbox class=interruptor name=publicar value=1 id=publicar {'checked' if aj['publicar'] else ''}></label>
      <div id=tt-extra {'' if aj['publicar'] else 'hidden'}>
        <label class=fila><span>Quién lo ve</span><select name=privacidad>{privacidades}</select></label>
        <label class=fila><span>Cómo</span><select name=modo>{opc('directo', 'Publicar directamente', aj['modo'])}
          {opc('borrador', 'A borradores', aj['modo'])}</select></label>
        <label class=bloque><span>Texto del post</span><input name=descripcion placeholder="Nuevo tema 🔥"></label>
        <label class=bloque><span>Hashtags</span><input name=hashtags value="{html.escape(aj['hashtags'])}"></label>
      </div>
    </div>
    <div class=grupo>
      <div class=fila><span>Tus clips o fotos <small class=t3>(opcional)</small></span>
        <label class=boton-archivo><input type=file name=clips id=clips accept="video/*,image/*" multiple>
          <span class=ba-icono>🎞️</span><span id=clips-nombre>Elegir</span></label></div>
      <label class=fila><span>Temática</span><select name=tematica>{tematicas}</select></label>
      <label class=fila><span>Filtro</span><select name=filtro>{filtros}</select></label>
    </div>
    <button type=button class=listo id=listo>Listo</button>
  </details>
</form>

<script>
const $ = (id) => document.getElementById(id);
const audio = $("audio");
let tituloTocado = false;
$("titulo").addEventListener("input", () => {{ tituloTocado = true; }});
audio.addEventListener("change", () => {{
  const f = audio.files[0];
  $("nombre-audio").textContent = f ? f.name : "Elige tu canción";
  $("sub-audio").textContent = f ? (f.size / 1048576).toFixed(1) + " MB · listo para crear" : "mp3, wav, m4a…";
  $("crear").disabled = !f;
  $("quitar").hidden = !f;
  $("compositor").classList.toggle("con-cancion", !!f);
  if (!f && !tituloTocado) $("titulo").value = "";
  if (f && !tituloTocado) $("titulo").value = f.name.replace(/\\.[^.]+$/, "");  // sin .mp3 / .wav
}});
$("hero-crear").addEventListener("click", () => {{
  if (audio.files[0]) $("compositor").scrollIntoView({{behavior: "smooth", block: "end"}});
  else audio.click();
}});
$("quitar").addEventListener("click", () => {{
  audio.value = "";
  audio.dispatchEvent(new Event("change"));
}});
$("publicar").addEventListener("change", (e) => {{ $("tt-extra").hidden = !e.target.checked; }});
$("escribir-letra").addEventListener("click", () => {{
  const c = $("caja-letra"); c.hidden = !c.hidden;
  $("escribir-letra").textContent = c.hidden ? "o escríbela aquí" : "ocultar";
  if (!c.hidden) c.querySelector("textarea").focus();
}});
$("letra-archivo").addEventListener("change", (e) => {{
  const f = e.target.files[0];
  $("letra-nombre").textContent = f ? f.name : "Subir letra";
  e.target.closest(".boton-archivo").classList.toggle("lleno", !!f);
}});
$("clips").addEventListener("change", (e) => {{
  const n = e.target.files.length;
  $("clips-nombre").textContent = n ? `${{n}} archivo${{n > 1 ? "s" : ""}}` : "Elegir";
  e.target.closest(".boton-archivo").classList.toggle("lleno", n > 0);
}});
$("compositor").addEventListener("submit", (e) => {{
  e.preventDefault();
  const f = audio.files[0];
  if (!f) return;
  if (f.size > 50 * 1048576) {{ alert("El audio pesa más de 50 MB: sube solo el trozo que quieras."); return; }}
  $("crear").disabled = true; $("crear").textContent = "…";
  $("subiendo").hidden = false; $("opciones").open = false;
  const xhr = new XMLHttpRequest();
  xhr.open("POST", "/videoclip");
  xhr.setRequestHeader("X-Requested-With", "fetch");
  xhr.upload.onprogress = (ev) => {{
    if (!ev.lengthComputable) return;
    const p = Math.round(100 * ev.loaded / ev.total);
    $("pbar").style.width = p + "%";
    $("ptxt").textContent = p < 100 ? `Subiendo tu canción… ${{p}} %` : "Guardando en GitHub…";
  }};
  xhr.onload = () => {{
    let d = {{}};
    try {{ d = JSON.parse(xhr.responseText); }} catch (_) {{}}
    if (d.ok) location.reload();
    else {{ alert(d.error || "No se pudo subir"); $("crear").disabled = false; $("crear").textContent = "Crear"; $("subiendo").hidden = true; }}
  }};
  xhr.onerror = () => {{ alert("Se cortó la conexión. Inténtalo otra vez."); $("crear").disabled = false; $("crear").textContent = "Crear"; $("subiendo").hidden = true; }};
  xhr.send(new FormData($("compositor")));
}});
// cerrar las opciones: con «Listo», con el asa de arriba, tocando fuera o con Esc
const opc = $("opciones");
const cerrar = () => {{ opc.open = false; }};
$("listo").onclick = cerrar;
$("asa").onclick = () => {{ opc.open = !opc.open; }};
$("velo").onclick = cerrar;
document.addEventListener("keydown", (e) => {{ if (e.key === "Escape") cerrar(); }});
opc.addEventListener("toggle", () => {{
  $("compositor").classList.toggle("abierto", opc.open);
  $("velo").classList.toggle("visible", opc.open);
  if (!opc.open) $("compositor").scrollTop = 0;
}});
</script>""" + _js_progreso()
    return _pagina_ios(cuerpo, "Videoclips", escena="portada")


def _leer_config(carpeta):
    r = _gh("GET", f"/contents/canciones/{carpeta}/config.json?ref={RAMA}",
            headers={"Accept": "application/vnd.github.raw"})
    if r.status_code != 200:
        raise RuntimeError("No encuentro esa canción.")
    return json.loads(r.content)


def _variante(carpeta, cambios, sufijo, archivos=None):
    """Crea una carpeta nueva que reutiliza el audio/letra/clips de otra y lanza el workflow.
    archivos: {nombre: bytes} que se guardan en la carpeta nueva antes que config.json."""
    cfg = _leer_config(carpeta)
    origen = cfg.get("origen") or carpeta
    cfg.update({"origen": origen, "reusar_letra": True, **cambios})
    ahora = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    nombre = f"{ahora}-{_slug(cfg.get('titulo') or 'cancion')}-{sufijo}"
    _preparar_progreso(cfg, nombre)
    for archivo_n, contenido in (archivos or {}).items():
        _subir(f"canciones/{nombre}/{archivo_n}", contenido, f"{sufijo}: {nombre}")
    _subir(f"canciones/{nombre}/config.json", json.dumps(cfg, ensure_ascii=False, indent=1).encode(),
           f"{sufijo}: {nombre}")
    _lanzar(nombre)
    return nombre


@bp.route("/videoclip/otro/<carpeta>", methods=["POST"])
@comun.requiere_login
def otro_estilo(carpeta):
    if not re.fullmatch(r"[\w.-]+", carpeta):
        return "No", 404
    import random as _r
    escena = request.form.get("escena") if request.form.get("escena") in ESCENARIOS else "sorpresa"
    letra_anim = request.form.get("letra_animada")
    if letra_anim not in LETRAS:
        letra_anim = _r.choice(["mezcla", "mezcla", *ESTILOS_LETRA])
    try:
        try:  # la letra de ESTE vídeo (por si la habías editado)
            archivos = {"letra.json": json.dumps(_letra_de(carpeta), ensure_ascii=False).encode()}
        except Exception:  # noqa: BLE001
            archivos = None
        _variante(carpeta, {"escena": escena, "estilo": "musica" if escena == "visualizador" else "estetico",
                            "letra_animada": letra_anim, "publicar": False, "solo_publicar": False,
                            "semilla": None}, "otro", archivos)
        session["vc_aviso"] = "✅ Generando otra versión con otro estilo: mira la barra en «Tus vídeos»."
    except Exception as e:  # noqa: BLE001
        session["vc_error"] = str(e)
    return redirect("/videoclip")


@bp.route("/videoclip/publicar/<carpeta>", methods=["POST"])
@comun.requiere_login
def publicar(carpeta):
    if not re.fullmatch(r"[\w.-]+", carpeta):
        return "No", 404
    if not TT_KEY:
        session["vc_error"] = "Primero conecta TikTok (botón «TikTok» arriba): sin eso no se puede subir."
        return redirect(f"/videoclip/v/{carpeta}")
    try:
        _variante(carpeta, {"solo_publicar": carpeta, "publicar": True}, "tiktok")
        session["vc_aviso"] = "✅ Subiendo este vídeo a TikTok: mira la barra en «Tus vídeos»."
    except Exception as e:  # noqa: BLE001
        session["vc_error"] = str(e)
    return redirect("/videoclip")


# --- Mini editor de subtítulos -------------------------------------------------------

EDITOR_HTML = os.path.join(os.path.dirname(os.path.abspath(__file__)), "paginas", "editor_subtitulos.html")


def _letra_de(carpeta):
    r = _gh("GET", f"/contents/canciones/{carpeta}/letra.json?ref={RAMA}",
            headers={"Accept": "application/vnd.github.raw"})
    if r.status_code != 200:
        raise RuntimeError("Este vídeo todavía no tiene la letra guardada.")
    return json.loads(r.content)


def _palabras_linea(linea):
    """Tiempos de cada palabra de una línea editada. Si el texto no cambió, se conservan los de Whisper
    (estirados al nuevo inicio/fin); si cambió, se reparten según lo larga que es cada palabra."""
    ini, fin = float(linea["inicio"]), float(linea["fin"])
    textos = str(linea.get("texto", "")).split()
    orig = linea.get("palabras") or []
    if orig and [str(w.get("texto")) for w in orig] == textos:
        o0, o1 = float(orig[0]["inicio"]), float(orig[-1]["fin"])
        k = (fin - ini) / max(o1 - o0, 1e-3)
        return [{"texto": w["texto"], "inicio": round(ini + (float(w["inicio"]) - o0) * k, 3),
                 "fin": round(ini + (float(w["fin"]) - o0) * k, 3)} for w in orig]
    total = sum(len(w) + 1 for w in textos) or 1
    t, salida = ini, []
    for w in textos:
        d = (fin - ini) * (len(w) + 1) / total
        salida.append({"texto": w, "inicio": round(t, 3), "fin": round(t + d * 0.92, 3)})
        t += d
    return salida


@bp.route("/videoclip/editar/<carpeta>")
@comun.requiere_login
def editor(carpeta):
    if not re.fullmatch(r"[\w.-]+", carpeta):
        return "No", 404
    try:
        res = _resultado(carpeta) or {}
        de = res.get("video_de") or carpeta
        lineas = [{"inicio": l[0]["inicio"], "fin": l[-1]["fin"], "texto": " ".join(w["texto"] for w in l),
                   "palabras": l} for l in _letra_de(de) if l]
    except Exception as e:  # noqa: BLE001
        session["vc_error"] = f"No pude abrir el editor: {e}"
        return redirect("/videoclip")
    datos = {"carpeta": carpeta, "video": f"/videoclip/archivo/{de}/video.mp4",
             "poster": f"/videoclip/archivo/{de}/miniatura.jpg", "lineas": lineas,
             "duracion": res.get("duracion") or (max((l["fin"] for l in lineas), default=10) + 2),
             "escena": res.get("escena", ""), "letra_animada": res.get("letra_animada", ""),
             "escenarios": ESCENARIOS, "letras": {k: v for k, v in LETRAS.items() if k != "aleatorio"}}
    pagina = open(EDITOR_HTML, encoding="utf-8").read()
    return pagina.replace("__DATOS__", json.dumps(datos, ensure_ascii=False).replace("</", "<\\/"))


def _mod_letra():
    """El mismo código que usa GitHub para alinear la letra con la voz (videoclip/letra.py)."""
    import sys
    ruta = os.path.join(os.path.dirname(os.path.abspath(__file__)), "videoclip")
    if ruta not in sys.path:
        sys.path.insert(0, ruta)
    import letra as mod_letra
    return mod_letra


def _texto_limpio(t):
    return "\n".join(re.sub(r"\s+", " ", l).strip() for l in str(t).splitlines() if l.strip())


@bp.route("/videoclip/sincronizar/<carpeta>", methods=["POST"])
@comun.requiere_login
def sincronizar(carpeta):
    """Ajusta la letra escrita a mano a los tiempos de la voz y vuelve a crear el vídeo (si hay cambios)."""
    if not re.fullmatch(r"[\w.-]+", carpeta):
        return "No", 404
    nueva = _texto_limpio(request.form.get("letra", ""))[:20000]
    volver = f"/videoclip/v/{carpeta}"
    try:
        res = _resultado(carpeta) or {}
        de = res.get("video_de") or carpeta
        actual = _letra_de(de)
        antes = _texto_limpio("\n".join(" ".join(w["texto"] for w in l) for l in actual))
        if not nueva:
            raise ValueError("La letra está vacía.")
        if nueva == antes or nueva == _texto_limpio(res.get("letra", "")):
            session["vc_aviso"] = "No hay cambios en la letra: no he hecho nada."
            return redirect(volver)
        mod = _mod_letra()
        palabras = [mod.Palabra(w["texto"], float(w["inicio"]), float(w["fin"])) for l in actual for w in l]
        duracion = float(res.get("duracion") or (palabras[-1].fin + 1 if palabras else 30))
        lineas = mod.alinear_con_letra(nueva, palabras, duracion)
        semilla = res.get("semilla") or sum(map(ord, f"datos/canciones/{carpeta}"))
        escena = res.get("escena") or "sorpresa"
        nombre = _variante(carpeta, {
            "escena": escena, "estilo": "musica" if escena == "visualizador" else "estetico",
            "letra_animada": res.get("letra_animada") or "mezcla", "semilla": semilla, "reusar_letra": True,
            "letra": nueva, "publicar": False, "solo_publicar": False},
            "editado", {"letra.json": json.dumps(mod.a_json(lineas), ensure_ascii=False, indent=1).encode()})
        session["vc_aviso"] = "🔄 Letra sincronizada: se está creando el vídeo nuevo."
        return redirect(f"/videoclip/v/{nombre}")
    except Exception as e:  # noqa: BLE001
        session["vc_error"] = f"No pude sincronizar: {e}"
        return redirect(volver)


@bp.route("/videoclip/crear-video/<carpeta>", methods=["POST"])
@comun.requiere_login
def crear_video(carpeta):
    """Paso 2: con la letra revisada (y corregida si hace falta) se crea el vídeo en la misma carpeta."""
    if not re.fullmatch(r"[\w.-]+", carpeta):
        return "No", 404
    volver = f"/videoclip/v/{carpeta}"
    try:
        res = _resultado(carpeta) or {}
        if res.get("fase") != "letra":
            raise ValueError("Este vídeo ya está creado.")
        nueva = _texto_limpio(request.form.get("letra", ""))[:20000]
        if not nueva:
            raise ValueError("La letra está vacía.")
        actual = _letra_de(carpeta)
        cfg = _leer_config(carpeta)
        antes = _texto_limpio("\n".join(" ".join(w["texto"] for w in l) for l in actual))
        if nueva != antes:  # la has corregido: se ajusta a los tiempos de tu voz
            mod = _mod_letra()
            palabras = [mod.Palabra(w["texto"], float(w["inicio"]), float(w["fin"])) for l in actual for w in l]
            duracion = float(res.get("duracion") or (palabras[-1].fin + 1 if palabras else 30))
            lineas = mod.alinear_con_letra(nueva, palabras, duracion)
            _subir(f"canciones/{carpeta}/letra.json", json.dumps(mod.a_json(lineas), ensure_ascii=False,
                                                                  indent=1).encode(), f"Letra revisada: {carpeta}",
                   reemplazar=True)
            cfg["letra"] = nueva
        escena = request.form.get("escena") if request.form.get("escena") in ESCENARIOS else cfg.get("escena", "sorpresa")
        letra_anim = request.form.get("letra_animada") if request.form.get("letra_animada") in LETRAS else \
            cfg.get("letra_animada", "mezcla")
        cfg.update(solo_letra=False, reusar_letra=True, escena=escena, letra_animada=letra_anim,
                   estilo="musica" if escena == "visualizador" else "estetico")
        _preparar_progreso(cfg, carpeta)
        _resultados.pop(carpeta, None)
        shutil.rmtree(os.path.join(CACHE, carpeta), ignore_errors=True)  # la letra.srt guardada ya no vale
        _subir(f"canciones/{carpeta}/config.json", json.dumps(cfg, ensure_ascii=False, indent=1).encode(),
               f"Crear el vídeo: {carpeta}", reemplazar=True)
        session["vc_aviso"] = "🎬 ¡Vamos! Se está creando el vídeo con tu letra."
    except Exception as e:  # noqa: BLE001
        session["vc_error"] = f"No pude crear el vídeo: {e}"
    return redirect(volver)


@bp.route("/videoclip/editar/<carpeta>", methods=["POST"])
@comun.requiere_login
def guardar_edicion(carpeta):
    if not re.fullmatch(r"[\w.-]+", carpeta):
        return jsonify(ok=False, error="Carpeta no válida"), 400
    datos = request.get_json(silent=True) or {}
    try:
        limpias = []
        for l in (datos.get("lineas") or [])[:600]:
            ini, fin, texto = float(l.get("inicio", 0)), float(l.get("fin", 0)), str(l.get("texto", "")).strip()
            if not texto:
                continue
            if fin <= ini:
                fin = ini + 0.5
            limpias.append({**l, "inicio": max(0.0, ini), "fin": fin, "texto": texto[:300]})
        if not limpias:
            raise ValueError("No hay ninguna línea con texto.")
        limpias.sort(key=lambda l: l["inicio"])
        letra_json = [_palabras_linea(l) for l in limpias]
        res = _resultado(carpeta) or {}
        try:  # ¿ha cambiado algo de verdad (texto o tiempos)?
            actual = _letra_de(res.get("video_de") or carpeta)
            firma = lambda ls: [(w["texto"], round(float(w["inicio"]), 2), round(float(w["fin"]), 2))
                                for l in ls for w in l]
            sin_cambios = firma(actual) == firma(letra_json)
        except Exception:  # noqa: BLE001
            sin_cambios = False
        escena_pedida = datos.get("escena") in ESCENARIOS and datos.get("escena") != res.get("escena")
        letra_pedida = datos.get("letra_animada") in LETRAS and datos.get("letra_animada") != res.get("letra_animada")
        if sin_cambios and not escena_pedida and not letra_pedida:
            return jsonify(ok=False, sin_cambios=True, error="No has cambiado nada: no se crea ningún vídeo.")
        escena = datos.get("escena") if datos.get("escena") in ESCENARIOS else (res.get("escena") or "sorpresa")
        letra_anim = datos.get("letra_animada") if datos.get("letra_animada") in LETRAS else (
            res.get("letra_animada") or "mezcla")
        semilla = res.get("semilla") or sum(map(ord, f"datos/canciones/{carpeta}"))
        cambios = {"escena": escena, "estilo": "musica" if escena == "visualizador" else "estetico",
                   "letra_animada": letra_anim, "semilla": semilla, "reusar_letra": True,
                   "letra": "\n".join(l["texto"] for l in limpias), "publicar": False, "solo_publicar": False}
        nombre = _variante(carpeta, cambios, "editado",
                           {"letra.json": json.dumps(letra_json, ensure_ascii=False, indent=1).encode()})
    except Exception as e:  # noqa: BLE001
        return jsonify(ok=False, error=str(e)), 400
    session["vc_aviso"] = "✅ Guardado. Se está creando el vídeo con tus subtítulos: mira la barra."
    return jsonify(ok=True, carpeta=nombre)


@bp.route("/videoclip/progreso/<carpeta>", methods=["POST"])
def recibir_progreso(carpeta):
    """GitHub Actions avisa aquí de cómo va (sin contraseña, pero con la clave de ese vídeo)."""
    datos = request.get_json(silent=True) or {}
    clave = _leer_json(CLAVES).get(carpeta)
    if not clave or not hmac.compare_digest(str(datos.get("clave", "")), clave):
        return jsonify(ok=False), 403
    fin = bool(datos.get("fin"))
    _apuntar_progreso(carpeta, pct=max(0.0, min(100.0, float(datos.get("pct") or 0))),
                      texto=str(datos.get("texto", ""))[:300], fin=fin, ok=datos.get("ok"))
    if fin:  # el vídeo ha cambiado: olvidar lo que tuviéramos guardado de él
        _resultados.pop(carpeta, None)
        shutil.rmtree(os.path.join(CACHE, carpeta), ignore_errors=True)
    return jsonify(ok=True)


ESTATICOS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "paginas", "static")


@bp.route("/videoclip/static/<nombre>")
def estatico(nombre):
    """Archivos fijos de la app (Three.js para la escena 3D). Se guardan en caché un día."""
    if nombre not in ("three.module.min.js", "three.LICENSE.txt"):
        return "No", 404
    return send_file(os.path.join(ESTATICOS, nombre), max_age=86400,
                     mimetype="text/javascript" if nombre.endswith(".js") else "text/plain")


@bp.route("/videoclip/estado.json")
@comun.requiere_login
def estado_json():
    return jsonify(_progresos())


ARCHIVOS = {"video.mp4": "video/mp4", "miniatura.jpg": "image/jpeg",
            "letra.srt": "text/plain; charset=utf-8", "descripcion.txt": "text/plain; charset=utf-8",
            "fragmento.mp3": "audio/mpeg"}


def _limpiar_cache(max_mb=600):
    """Borra los vídeos más antiguos de la caché si ocupa demasiado."""
    try:
        carpetas = [os.path.join(CACHE, d) for d in os.listdir(CACHE)]
    except OSError:
        return
    tam = {d: sum(os.path.getsize(os.path.join(d, f)) for f in os.listdir(d)) for d in carpetas}
    total = sum(tam.values())
    for d in sorted(carpetas, key=os.path.getmtime):
        if total < max_mb * 1024 * 1024:
            break
        total -= tam[d]
        shutil.rmtree(d, ignore_errors=True)


def _en_cache(carpeta, nombre):
    """Copia local de un archivo de la canción (la baja de GitHub la primera vez). None si aún no existe."""
    ruta = os.path.join(CACHE, carpeta, nombre)
    if not os.path.exists(ruta):
        r = _gh("GET", f"/contents/canciones/{carpeta}/{nombre}?ref={RAMA}",
                headers={"Accept": "application/vnd.github.raw"}, stream=True, timeout=180)
        if r.status_code != 200:
            return None
        os.makedirs(os.path.dirname(ruta), exist_ok=True)
        tmp = f"{ruta}.{uuid.uuid4().hex}.part"
        with open(tmp, "wb") as f:
            for trozo in r.iter_content(1 << 20):
                f.write(trozo)
        os.replace(tmp, ruta)
        _limpiar_cache()
    return ruta


# --- Recortar y exportar ---------------------------------------------------------------------

EXPORTAR = "/tmp/videoclip-export"
FORMATOS = {
    "mp4": ("🎬", "Vídeo MP4", "Calidad original · TikTok, Instagram, YouTube", "mp4", "video/mp4"),
    "mp4_ligero": ("📱", "MP4 ligero", "720p · pesa mucho menos · WhatsApp", "mp4", "video/mp4"),
    "gif": ("🌀", "GIF", "Animación sin sonido · hasta 15 s", "gif", "image/gif"),
    "mp3": ("🎵", "MP3", "Solo el audio", "mp3", "audio/mpeg"),
}
_exportaciones = {}


def _ffmpeg():
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:  # noqa: BLE001
        return shutil.which("ffmpeg") or "ffmpeg"


def _exportar_hilo(clave, origen, inicio, duracion, formato):
    trabajo = _exportaciones[clave]
    ext = FORMATOS[formato][3]
    salida = os.path.join(EXPORTAR, f"{clave}.{ext}")
    corte = ["-ss", f"{inicio:.3f}", "-i", origen, "-t", f"{duracion:.3f}"]
    if formato == "mp4":  # sin recomprimir: instantáneo y con la calidad original
        args = [*corte, "-c", "copy", "-avoid_negative_ts", "make_zero", "-movflags", "+faststart"]
    elif formato == "mp4_ligero":
        args = [*corte, "-vf", "scale=720:-2", "-c:v", "libx264", "-preset", "veryfast", "-crf", "26",
                "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart"]
    elif formato == "gif":
        args = [*corte, "-vf", "fps=12,scale=360:-2:flags=lanczos,split[a][b];[a]palettegen=max_colors=128[p];"
                               "[b][p]paletteuse=dither=bayer:bayer_scale=4", "-loop", "0"]
    else:  # mp3
        args = [*corte, "-vn", "-c:a", "libmp3lame", "-q:a", "2"]
    cmd = [_ffmpeg(), "-y", "-loglevel", "error", "-nostats", "-progress", "pipe:1", *args, salida]
    try:
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        for linea in proc.stdout:
            if linea.startswith("out_time_us=") and linea.strip()[12:].isdigit():
                trabajo["pct"] = min(99, int(int(linea.strip()[12:]) / 1e6 / max(duracion, 0.1) * 100))
        error = proc.stderr.read()
        if proc.wait() != 0 or not os.path.exists(salida):
            raise RuntimeError(error.strip()[-300:] or "ffmpeg falló")
        trabajo.update(estado="listo", pct=100, ruta=salida, peso=os.path.getsize(salida))
    except Exception as e:  # noqa: BLE001
        trabajo.update(estado="error", error=str(e))


@bp.route("/videoclip/exportar/<carpeta>", methods=["POST"])
@comun.requiere_login
def exportar(carpeta):
    """Prepara el trozo elegido en el formato elegido (en segundo plano). Devuelve una clave para seguirlo."""
    if not re.fullmatch(r"[\w.-]+", carpeta):
        return jsonify(ok=False, error="No válido"), 400
    datos = request.get_json(silent=True) or {}
    formato = datos.get("formato") if datos.get("formato") in FORMATOS else "mp4"
    res = _resultado(carpeta) or {}
    de = res.get("video_de") or carpeta
    origen = _en_cache(de, "video.mp4")
    if not origen:
        return jsonify(ok=False, error="Este vídeo todavía no está listo.")
    total = float(res.get("duracion") or 0) or 600
    try:
        inicio = max(0.0, min(float(datos.get("inicio", 0)), total))
        fin = max(inicio + 0.3, min(float(datos.get("fin", total)), total))
    except (TypeError, ValueError):
        return jsonify(ok=False, error="Tiempos no válidos")
    if formato == "gif":
        fin = min(fin, inicio + 15)
    os.makedirs(EXPORTAR, exist_ok=True)
    ahora = time.time()
    for k, t in list(_exportaciones.items()):  # limpiar lo de hace más de una hora
        if ahora - t["hora"] > 3600:
            if t.get("ruta"):
                try:
                    os.remove(t["ruta"])
                except OSError:
                    pass
            _exportaciones.pop(k, None)
    clave = uuid.uuid4().hex[:16]
    nombre, _ = _nombre_bonito(carpeta, res)
    base = re.sub(r"[^\w.-]+", "_", os.path.splitext(nombre)[0]).strip("_") or "videoclip"
    _exportaciones[clave] = {"estado": "haciendo", "pct": 0, "hora": ahora, "formato": formato,
                             "nombre": f"{base}_{inicio:.1f}-{fin:.1f}s{'_720p' if formato == 'mp4_ligero' else ''}"
                                       f".{FORMATOS[formato][3]}"}
    threading.Thread(target=_exportar_hilo, args=(clave, origen, inicio, fin - inicio, formato), daemon=True).start()
    return jsonify(ok=True, clave=clave)


@bp.route("/videoclip/exportar/estado/<clave>")
@comun.requiere_login
def exportar_estado(clave):
    t = _exportaciones.get(clave)
    if not t:
        return jsonify(estado="error", error="No encuentro esa exportación (¿el servidor se reinició?)")
    return jsonify({k: t[k] for k in ("estado", "pct", "nombre") if k in t} | {"error": t.get("error"),
                                                                              "peso": t.get("peso")})


@bp.route("/videoclip/exportar/descargar/<clave>")
@comun.requiere_login
def exportar_descargar(clave):
    t = _exportaciones.get(clave)
    if not t or t.get("estado") != "listo":
        return "No está listo", 404
    return send_file(t["ruta"], mimetype=FORMATOS[t["formato"]][4], as_attachment=True, download_name=t["nombre"])


@bp.route("/videoclip/archivo/<carpeta>/<nombre>")
@comun.requiere_login
def archivo(carpeta, nombre):
    """Sirve el vídeo (se guarda una copia en el servidor para poder verlo y avanzar/retroceder)."""
    if not re.fullmatch(r"[\w.-]+", carpeta) or nombre not in ARCHIVOS:
        return "No", 404
    ruta = _en_cache(carpeta, nombre)
    if not ruta:
        return "Aún no está", 404
    return send_file(ruta, mimetype=ARCHIVOS[nombre], conditional=True, max_age=600,
                     as_attachment=bool(request.args.get("descargar")), download_name=f"{carpeta}-{nombre}")


# --- Conectar TikTok (una sola vez) ----------------------------------------------

def _redirect_uri():
    return request.host_url.replace("http://", "https://").rstrip("/") + "/videoclip/tiktok/callback"


@bp.route("/videoclip/tiktok")
@comun.requiere_login
def tiktok():
    if not (TT_KEY and TT_SECRET):
        boton = "<p class=err>Primero pon TIKTOK_CLIENT_KEY y TIKTOK_CLIENT_SECRET en Render → Environment.</p>"
    else:
        estado = secrets.token_urlsafe(16)
        session["tt_estado"] = estado
        url = "https://www.tiktok.com/v2/auth/authorize/?" + urlencode({
            "client_key": TT_KEY, "response_type": "code", "redirect_uri": _redirect_uri(), "state": estado,
            "scope": "user.info.basic,video.publish,video.upload"})
        boton = f"<a class=btn href='{html.escape(url)}'>Conectar mi TikTok</a>"
    return _pagina(f"""<div class=card><h2>1. Crea tu app de TikTok</h2><ol>
<li>Entra en <a href="https://developers.tiktok.com" target=_blank>developers.tiktok.com</a> con tu cuenta y crea una app.</li>
<li>Añade los productos <b>Login Kit</b> y <b>Content Posting API</b> (activa “Direct Post”).</li>
<li>Permisos: <code>user.info.basic</code>, <code>video.publish</code>, <code>video.upload</code>.</li>
<li>Redirect URI: <code>{html.escape(_redirect_uri())}</code></li>
<li>Copia el <b>Client key</b> y el <b>Client secret</b> y ponlos en Render → Environment como
<code>TIKTOK_CLIENT_KEY</code> y <code>TIKTOK_CLIENT_SECRET</code>.</li></ol></div>
<div class=card><h2>2. Conecta tu cuenta</h2>{boton}</div>
<div class=card><h2>3. Guarda los secretos en GitHub</h2><p>En GitHub → tu repositorio → Settings → Secrets and variables →
Actions, crea <code>TIKTOK_CLIENT_KEY</code>, <code>TIKTOK_CLIENT_SECRET</code> y <code>TIKTOK_REFRESH_TOKEN</code>
(este último te lo da el paso 2).</p>
<p><b>Imágenes de tu letra con más calidad (opcional, gratis):</b> crea una cuenta en
<a href="https://huggingface.co/join" target=_blank>huggingface.co</a>, ve a
<a href="https://huggingface.co/settings/tokens" target=_blank>Settings → Access Tokens</a>, crea un token
«Fine-grained» con el permiso <i>Make calls to Inference Providers</i> y guárdalo en GitHub como secreto
<code>HF_TOKEN</code>. Con él, las imágenes salen con FLUX (sin marca de agua y más rápidas) y una IA más
grande entiende mejor tu letra. Sin él también funciona, con IAs gratuitas más sencillas.</p>
<p>Para los clips aesthetic: crea una clave gratis en <a href="https://www.pexels.com/api/" target=_blank>pexels.com/api</a>
y guárdala también en GitHub como secreto <code>PEXELS_API_KEY</code>.</p>
<p class=muted>Hasta que TikTok revise y apruebe tu app, los vídeos subidos en modo directo solo pueden ser
<b>privados</b> (“Solo yo”). Puedes usar el modo “A borradores” y publicarlos tú con un toque.</p></div>""",
                   "Conectar TikTok")


HF_CREAR = ("https://huggingface.co/settings/tokens/new?tokenType=fineGrained"
            "&ownUserPermissions=inference.serverless.write&name=editor-tiktok")


def _estado_hf():
    """¿Hay HF_TOKEN guardado en los secretos de GitHub? (True, fecha) · (False, None) · (None, motivo)."""
    try:
        r = _gh("GET", "/actions/secrets/HF_TOKEN", timeout=20)
    except requests.RequestException as e:
        return None, str(e)
    if r.status_code == 200:
        return True, (r.json().get("updated_at") or "")[:10]
    if r.status_code == 404:
        return False, None
    return None, f"GitHub respondió {r.status_code}"


def _guardar_secreto(nombre, valor):
    from nacl import encoding, public
    r = _gh("GET", "/actions/secrets/public-key", timeout=20)
    if r.status_code != 200:
        return f"GitHub no deja leer la clave de cifrado ({r.status_code}): el GITHUB_TOKEN de Render necesita permiso para «Secrets»."
    clave = r.json()
    cifrado = public.SealedBox(public.PublicKey(clave["key"].encode(), encoding.Base64Encoder())).encrypt(valor.encode())
    r = _gh("PUT", f"/actions/secrets/{nombre}", timeout=20,
            json={"encrypted_value": base64.b64encode(cifrado).decode(), "key_id": clave["key_id"]})
    if r.status_code not in (201, 204):
        return f"GitHub no dejó guardar el secreto ({r.status_code}): el GITHUB_TOKEN de Render necesita permiso para «Secrets»."
    return None


@bp.route("/videoclip/ia", methods=["GET", "POST"])
@comun.requiere_login
def conectar_ia():
    aviso = error = ""
    if request.method == "POST":
        if request.form.get("accion") == "quitar":
            r = _gh("DELETE", "/actions/secrets/HF_TOKEN", timeout=20)
            aviso = "Desconectado." if r.status_code in (204, 404) else ""
            error = "" if aviso else f"GitHub respondió {r.status_code}"
        elif request.form.get("accion") == "quitar_pexels":
            r = _gh("DELETE", "/actions/secrets/PEXELS_API_KEY", timeout=20)
            aviso = "Pexels desconectado." if r.status_code in (204, 404) else ""
            error = "" if aviso else f"GitHub respondió {r.status_code}"
        elif request.form.get("accion") == "pexels":
            clave = (request.form.get("pexels") or "").strip()
            try:
                r = requests.get("https://api.pexels.com/videos/search", headers={"Authorization": clave},
                                 params={"query": "city night", "per_page": 1}, timeout=20)
            except requests.RequestException as e:
                r, error = None, f"No pude comprobar la clave: {e}"
            if r is not None and r.status_code != 200:
                error = "Pexels dice que esa clave no es válida (¿la copiaste entera?)."
            elif r is not None:
                error = _guardar_secreto("PEXELS_API_KEY", clave) or ""
                if not error:
                    aviso = "¡Pexels conectado! Los vídeos del editor profesional usarán planos de vídeo reales."
        else:
            token = (request.form.get("token") or "").strip()
            if not re.fullmatch(r"hf_[A-Za-z0-9]{20,}", token):
                error = "Eso no parece una clave de Hugging Face (empieza por «hf_»)."
            else:
                try:
                    r = requests.get("https://huggingface.co/api/whoami-v2", timeout=20,
                                     headers={"Authorization": f"Bearer {token}"})
                except requests.RequestException as e:
                    r, error = None, f"No pude comprobar la clave: {e}"
                if r is not None and r.status_code != 200:
                    error = "Hugging Face dice que esa clave no es válida (¿la copiaste entera?)."
                elif r is not None:
                    error = _guardar_secreto("HF_TOKEN", token) or ""
                    if not error:
                        aviso = f"¡Conectado como {r.json().get('name', 'tu cuenta')}! Los próximos vídeos usarán la IA buena."
    ok, info = _estado_hf()
    try:
        pexels_ok = _gh("GET", "/actions/secrets/PEXELS_API_KEY", timeout=20).status_code == 200
    except requests.RequestException:
        pexels_ok = False
    if pexels_ok:
        bloque_pexels = ("<p class=verde style='font-size:18px'>✅ Pexels conectado</p>"
                         "<form method=post><input type=hidden name=accion value=quitar_pexels>"
                         "<button class=btn style='background:#333'>Desconectar</button></form>")
    else:
        bloque_pexels = """<ol><li><a class=btn href="https://www.pexels.com/api/new/" target=_blank rel=noopener>Pedir mi clave
de Pexels</a><br><span class=muted>Regístrate gratis, rellena el formulario (en «para qué»: <i>videoclips para mis canciones</i>)
y copia la clave que te da.</span></li>
<li>Pégala aquí:<form method=post style="margin-top:10px"><input type=hidden name=accion value=pexels>
<input name=pexels type=password autocomplete=off required placeholder="clave de Pexels"
style="width:100%;padding:12px;border-radius:10px;border:1px solid var(--line);background:#000;color:var(--fg)">
<button class=btn style="margin-top:10px">Conectar Pexels</button></form></li></ol>"""
    if ok:
        estado = (f"<p class=verde style='font-size:18px'>✅ IA conectada"
                  f"{' (desde ' + html.escape(info) + ')' if info else ''}</p>"
                  "<p>La letra la entiende Qwen 72B y los objetos los pinta FLUX: mejor y más rápido.</p>"
                  "<form method=post><input type=hidden name=accion value=quitar>"
                  "<button class=btn style='background:#333'>Desconectar</button></form>")
    elif ok is False:
        estado = "<p>Ahora mismo se usan IAs gratuitas más sencillas (funciona, pero tarda más y acierta menos).</p>"
    else:
        estado = f"<p class=err>No pude mirar el estado en GitHub: {html.escape(info or '')}</p>"
    msg = (f"<p class=verde>{html.escape(aviso)}</p>" if aviso else "") + \
          (f"<p class=err>{html.escape(error)}</p>" if error else "")
    return _pagina(f"""<div class=card><h2>✦ Conectar la IA buena (gratis)</h2>{msg}{estado}</div>
<div class=card><h2>🎬 Vídeos reales para el editor profesional (gratis)</h2>
<p>Con Pexels, cada frase de tu canción lleva planos de vídeo reales (ciudad de noche, lluvia, mar…) que elige la IA.
Sin Pexels, el editor profesional usa fotos realistas hechas por IA con movimiento de cámara.</p>{bloque_pexels}</div>
<div class=card><h2>Solo 2 pasos (1 minuto)</h2><ol>
<li>Pulsa aquí: <a class=btn href="{HF_CREAR}" target=_blank rel=noopener>Crear mi clave en Hugging Face</a><br>
<span class=muted>Si no tienes cuenta, te pedirá registrarte (gratis, con tu correo). Luego baja del todo y pulsa
<b>Create token</b> y después <b>Copy</b>.</span></li>
<li>Pégala aquí y pulsa Conectar:
<form method=post style="margin-top:10px"><input name=token type=password autocomplete=off placeholder="hf_..." required
style="width:100%;padding:12px;border-radius:10px;border:1px solid var(--line);background:#000;color:var(--fg)">
<button class=btn style="margin-top:10px">Conectar</button></form></li></ol>
<p class=muted>La clave no se guarda en este servidor: se comprueba con Hugging Face y se guarda cifrada en los
secretos de tu GitHub, que es donde se crean los vídeos. La cuenta gratis trae un pequeño saldo mensual de IA;
si se gasta, los vídeos siguen saliendo con las IAs gratuitas sencillas.</p></div>""", "Conectar IA")


@bp.route("/videoclip/tiktok/callback")
@comun.requiere_login
def tiktok_callback():
    if request.args.get("error"):
        return _pagina(f"<p class=err>TikTok dijo: {html.escape(request.args.get('error_description', ''))}</p>")
    if not request.args.get("state") or request.args.get("state") != session.pop("tt_estado", None):
        return _pagina("<p class=err>El enlace ha caducado. Vuelve a <a href='/videoclip/tiktok'>conectar</a>.</p>")
    r = requests.post("https://open.tiktokapis.com/v2/oauth/token/", timeout=30, data={
        "client_key": TT_KEY, "client_secret": TT_SECRET, "code": request.args.get("code", ""),
        "grant_type": "authorization_code", "redirect_uri": _redirect_uri()})
    datos = r.json()
    if "refresh_token" not in datos:
        return _pagina(f"<p class=err>No funcionó: {html.escape(str(datos))}</p>")
    return _pagina(f"""<div class=card><h2>✅ TikTok conectado</h2>
<p>Copia esto y guárdalo en GitHub como secreto <code>TIKTOK_REFRESH_TOKEN</code> (no se lo enseñes a nadie):</p>
<textarea rows=3 readonly onclick="this.select()">{html.escape(datos['refresh_token'])}</textarea>
<p class=muted>Dura unos {int(datos.get('refresh_expires_in', 0)) // 86400} días; después vuelve a conectar.</p>
<a class=btn href="/videoclip">Ir a crear vídeos</a></div>""", "TikTok conectado")
