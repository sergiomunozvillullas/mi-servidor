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
    "chat": "💬 Chat de móvil", "notificaciones": "🔔 Notificaciones en la pantalla de bloqueo",
    "notas": "📝 Se escribe en una nota del móvil", "buscador": "🔍 Se escribe en un buscador",
    "reproductor": "🎧 Letra de reproductor de música", "postits": "🟨 Pósits que se pegan",
    "polaroid": "📸 Polaroids con la frase escrita", "ventanas": "🪟 Ventanas retro Y2K",
    "neon": "💡 Letrero de neón", "maquina": "⌨️ Máquina de escribir",
    "pantalla": "🔠 Pantalla completa palabra a palabra", "camara": "🎥 La cámara viaja entre frases"}
LETRAS = {"mezcla": "🔀 Mezcla: cambia de estilo cada 2-3 frases", **ESTILOS_LETRA,
          "aleatorio": "🎲 Un estilo distinto en cada vídeo", "clasica": "Subtítulos normales"}
ESCENARIOS = {"sorpresa": "🎲 Sorpresa (uno distinto cada vez)",
              "clips": "👩 Clips aesthetic de chicas (Pexels o tus clips)",
              "lago": "🌙 Lago: la letra se refleja en el agua", "paisaje": "🏔️ Paisaje al atardecer",
              "lluvia": "🌧️ Lluvia en la ventana y luces de ciudad", "galaxia": "🌌 Viaje por la galaxia",
              "visualizador": "🎵 Visualizador de música"}
FILTROS = {"calido": "Cálido (película)", "suave": "Suave rosado", "noche": "Frío / noche", "bn": "Blanco y negro"}
POR_DEFECTO = {"hashtags": "#musica #cantante #nuevamusica #parati #fyp", "paleta": "neon",
               "modo": "directo", "privacidad": "PUBLIC_TO_EVERYONE", "publicar": True, "titulo": "",
               "estilo": "estetico", "tematica": "chica aesthetic", "filtro": "calido",
               "letra_animada": "mezcla", "modos_mezcla": [], "escena": "sorpresa"}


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


def _subir(ruta, contenido, mensaje):
    r = _gh("PUT", f"/contents/{ruta}", json={"message": mensaje, "branch": RAMA,
                                               "content": base64.b64encode(contenido).decode()})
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
    _apuntar_progreso(nombre, pct=2, texto="En cola: esperando a que GitHub empiece…", fin=False, ok=None)


def _resultado(c):
    if c in _resultados:
        return _resultados[c]
    rr = _gh("GET", f"/contents/canciones/{c}/resultado.json?ref={RAMA}",
             headers={"Accept": "application/vnd.github.raw"})
    res = rr.json() if rr.status_code == 200 else None
    if res and res.get("ok"):
        _resultados[c] = res
    return res


def _canciones(limite=20):
    r = _gh("GET", f"/contents/canciones?ref={RAMA}")
    if r.status_code != 200:
        return []
    carpetas = sorted((x["name"] for x in r.json() if x["type"] == "dir"), reverse=True)[:limite]
    with ThreadPoolExecutor(8) as ex:
        return list(zip(carpetas, ex.map(_resultado, carpetas)))


def _ajustes():
    try:
        return {**POR_DEFECTO, **json.load(open(AJUSTES, encoding="utf-8"))}
    except (OSError, ValueError):
        return dict(POR_DEFECTO)


def _guardar_ajustes(a):
    os.makedirs(comun.CONFIG, exist_ok=True)
    with open(AJUSTES, "w", encoding="utf-8") as f:
        json.dump(a, f, ensure_ascii=False, indent=1)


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


def _estado_html(res):
    if res is None:
        return "<span class=muted>⏳ Creando el vídeo… (tarda unos minutos)</span>"
    if not res.get("ok"):
        return f"<span class=err>❌ {html.escape(res.get('error', 'Falló'))}</span>"
    tt = res.get("tiktok")
    if not tt:
        t = "✅ Vídeo listo (sin subir a TikTok)"
    elif tt.get("error"):
        t = f"✅ Vídeo listo · <span class=err>TikTok: {html.escape(tt['error'])}</span>"
    elif tt.get("modo") == "borrador":
        t = "✅ Vídeo listo · 📥 En tus borradores de TikTok: ábrelo y publícalo"
    else:
        t = f"✅ Vídeo listo · 📤 Subido a TikTok ({html.escape(str(tt.get('privacidad')))})"
    return f"<span class=ok>{t}</span>"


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
            cfg = {
                "titulo": f.get("titulo", "").strip(),
                "letra": f.get("letra", "").strip(),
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
                "publicar": f.get("publicar") == "1",
                "modo": "borrador" if f.get("modo") == "borrador" else "directo",
                "privacidad": f.get("privacidad") if f.get("privacidad") in (
                    "PUBLIC_TO_EVERYONE", "MUTUAL_FOLLOW_FRIENDS", "FOLLOWER_OF_CREATOR", "SELF_ONLY")
                else "PUBLIC_TO_EVERYONE",
            }
            _guardar_ajustes({k: cfg[k] for k in ("hashtags", "paleta", "modo", "privacidad", "publicar", "titulo", "estilo", "tematica", "filtro", "letra_animada", "modos_mezcla", "escena")})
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
            for n, c in enumerate(request.files.getlist("clips")[:20]):
                cext = os.path.splitext(c.filename or "")[1].lower()
                if cext in (".mp4", ".mov", ".webm", ".m4v", ".jpg", ".jpeg", ".png", ".webp"):
                    _subir(f"{base}/clips/{n:02d}{cext}", c.read(), f"Clip: {nombre}")
            _preparar_progreso(cfg, nombre)
            _subir(f"{base}/config.json", json.dumps(cfg, ensure_ascii=False, indent=1).encode(),
                   f"Ajustes: {nombre}")
            _lanzar(nombre)
            session["vc_aviso"] = "✅ ¡Recibido! Mira abajo la barra: se está creando tu vídeo."
        except Exception as e:  # noqa: BLE001 - lo enseñamos en la página
            session["vc_error"] = str(e)
        return redirect("/videoclip")  # así recargar la página no vuelve a enviar el formulario

    def opc(valor, texto, actual):
        return f"<option value='{valor}'{' selected' if valor == actual else ''}>{texto}</option>"

    otro_esc = "".join(opc(k, v, "sorpresa") for k, v in ESCENARIOS.items())
    otra_letra = opc("sorpresa", "🎲 Letra sorpresa", "sorpresa") + "".join(
        opc(k, v, "") for k, v in LETRAS.items() if k != "aleatorio")

    progresos = _progresos()
    ahora = time.time()

    def barra(c, p, clase=""):
        pct = float(p.get("pct", 0))
        return (f"<div class='prog {clase}' data-c='{c}'><div class=barra><div class=relleno style='width:{pct:.0f}%'>"
                f"</div></div><div class=fila style='justify-content:space-between'>"
                f"<span class='ptexto muted'>{html.escape(p.get('texto', ''))}</span>"
                f"<b class=ppct>{pct:.0f}%</b></div></div>")

    def fila(c, res):
        p = progresos.get(c)
        if p and not p.get("fin"):  # todavía se está haciendo
            parado = ahora - p.get("hora", ahora) > 20 * 60
            aviso_p = ("<span class=err>No da señales desde hace más de 20 min: mira la pestaña Actions de GitHub."
                       "</span>" if parado else "")
            return (f"<tr><td><b>{html.escape(c)}</b>{barra(c, p, 'atascado' if parado else '')}{aviso_p}"
                    "</td></tr>")
        if res is None and p and p.get("fin"):
            if p.get("ok"):  # terminado, falta que GitHub guarde el resultado
                return f"<tr><td><b>{html.escape(c)}</b>{barra(c, {**p, 'texto': '¡Listo! Guardando el vídeo…'}, 'esperando')}</td></tr>"
            return (f"<tr><td><b>{html.escape(c)}</b>{barra(c, p, 'mal')}"
                    f"<span class=err>❌ {html.escape(p.get('texto', ''))}</span></td></tr>")
        ok = bool(res and res.get("ok"))
        de = res.get("video_de", c) if ok else c
        detalle = (f" <span class=muted>· {html.escape(ESCENARIOS.get(res.get('escena'), res.get('escena', '')))}"
                   f" · {html.escape(LETRAS.get(res.get('letra_animada'), ''))}</span>"
                   if ok and res.get("escena") else "")
        h = f"<tr><td><b>{html.escape(c)}</b>{detalle}<br>{_estado_html(res)}"
        if ok:
            h += (f"<video class=clip controls playsinline preload=none src='/videoclip/archivo/{de}/video.mp4'"
                  f" poster='/videoclip/archivo/{de}/miniatura.jpg'></video>"
                  f"<div class=fila><a class=btn href='/videoclip/archivo/{de}/video.mp4?descargar=1'>⬇️ Descargar</a>"
                  f"<a class='btn sec' href='/videoclip/archivo/{de}/letra.srt?descargar=1'>Subtítulos</a>"
                  f"<a class='btn sec' href='/videoclip/archivo/{c}/descripcion.txt'>Texto del post</a></div>"
                  f"<form method=post action='/videoclip/otro/{c}' class=fila style='margin-top:8px'>"
                  f"<select name=escena>{otro_esc}</select>"
                  f"<select name=letra_animada>{otra_letra}</select>"
                  f"<button class='btn sec'>🎲 Generar otro estilo</button></form>"
                  f"<a class='btn sec' style='display:block;text-align:center;margin-top:6px' "
                  f"href='/videoclip/editar/{c}'>✏️ Editar subtítulos</a>")
            if not (res.get("tiktok") or {}).get("publish_id"):
                h += (f"<form method=post action='/videoclip/publicar/{c}' style='margin-top:6px'>"
                      f"<button>📤 Subir este a TikTok</button></form>")
        if res and res.get("letra"):
            h += (f"<details><summary class=muted>Letra</summary><pre style='white-space:pre-wrap'>"
                  f"{html.escape(res['letra'])}</pre></details>")
        return h + "</td></tr>"

    try:
        filas = "".join(fila(c, res) for c, res in _canciones()) or \
            "<tr><td class=muted>Aún no hay ninguna.</td></tr>"
    except Exception as e:  # noqa: BLE001
        filas = f"<tr><td class=err>No pude leer la lista: {html.escape(str(e))}</td></tr>"

    tt_ok = "✅ conectado" if TT_KEY else "⚠️ sin configurar"
    paletas = "".join(opc(p, p.capitalize(), aj["paleta"]) for p in PALETAS)
    tematicas = "".join(opc(t, t.capitalize(), aj["tematica"]) for t in TEMATICAS)
    filtros = "".join(opc(k, v, aj["filtro"]) for k, v in FILTROS.items())
    animaciones = "".join(opc(k, v, aj["letra_animada"]) for k, v in LETRAS.items())
    escenarios = "".join(opc(k, v, aj.get("escena", "sorpresa")) for k, v in ESCENARIOS.items())
    marcados = aj.get("modos_mezcla") or list(ESTILOS_LETRA)
    casillas = "".join(f"<label style='margin:4px 0'><input type=checkbox name=modos_mezcla value={k}"
                       f"{' checked' if k in marcados else ''}> {v}</label>" for k, v in ESTILOS_LETRA.items())
    libre = "" if aj["tematica"] in TEMATICAS else aj["tematica"]
    cuerpo = f"""<p class=ok>{html.escape(aviso)}</p><p class=err>{html.escape(error)}</p>
<div class=card id=videos><h2>Tus vídeos</h2><table>{filas}</table></div>
<form method=post enctype=multipart/form-data class=card>
<h2>Nueva canción</h2>
<label>Trozo de la canción (mp3, wav, m4a…)<input type=file name=audio accept="audio/*,video/*" required></label>
<label>Escenario<select name=escena>{escenarios}</select></label>
<label>Cómo se mueve la letra<select name=letra_animada>{animaciones}</select></label>
<details style="margin-top:8px"><summary class=muted>Qué estilos entran en la mezcla</summary>{casillas}</details>
<div class=dos><label>Temática (escenario de clips)<select name=tematica>{tematicas}</select></label>
<label>Filtro<select name=filtro>{filtros}</select></label></div>
<label>…o escribe tu temática en inglés (opcional)<input name=tematica_libre value="{html.escape(libre)}"
placeholder="woman red dress, girl paris, couple car night"></label>
<label>Tus propios clips o fotos (opcional; si subes, se usan en vez de los de Pexels)
<input type=file name=clips accept="video/*,image/*" multiple></label>
<label>Portada (solo visualizador; sale girando en el centro)<input type=file name=portada accept="image/*"></label>
<label>Texto de arriba del vídeo<input name=titulo value="{html.escape(aj['titulo'])}" placeholder="Tu nombre — Canción"></label>
<label>Letra (opcional). Si la pegas, sale exactamente así, sin faltas; si no, se saca sola del audio.
<textarea name=letra rows=6 placeholder="Una línea por frase, como quieras que salga"></textarea></label>
<div class=dos><label>Empieza en (segundos)<input name=inicio inputmode=decimal placeholder="0"></label>
<label>Duración (segundos, 0 = todo)<input name=duracion inputmode=decimal placeholder="0"></label></div>
<label>Colores (solo visualizador)<select name=paleta>{paletas}</select></label>
<label>Texto del post<input name=descripcion placeholder="Nuevo tema 🔥 ¿qué os parece?"></label>
<label>Hashtags<input name=hashtags value="{html.escape(aj['hashtags'])}"></label>
<label><input type=checkbox name=publicar value=1 {'checked' if aj['publicar'] else ''}> Subir a TikTok automáticamente</label>
<div class=dos><label>Cómo<select name=modo>{opc('directo', 'Publicar directamente', aj['modo'])}
{opc('borrador', 'A borradores (publico yo)', aj['modo'])}</select></label>
<label>Quién lo ve<select name=privacidad>{opc('PUBLIC_TO_EVERYONE', 'Todo el mundo', aj['privacidad'])}
{opc('FOLLOWER_OF_CREATOR', 'Seguidores', aj['privacidad'])}{opc('MUTUAL_FOLLOW_FRIENDS', 'Amigos', aj['privacidad'])}
{opc('SELF_ONLY', 'Solo yo', aj['privacidad'])}</select></label></div>
<button style="margin-top:16px;width:100%">🎬 Crear vídeo</button>
<p class=muted>TikTok: {tt_ok} · <a href="/videoclip/tiktok">Conectar / instrucciones</a></p></form>
<script>
const enCurso = [...document.querySelectorAll('.prog:not(.mal)')];
if (document.querySelector('.prog.esperando')) setTimeout(() => location.reload(), 12000);
if (enCurso.length) setInterval(async () => {{
  try {{
    const d = await (await fetch('/videoclip/estado.json', {{cache: 'no-store'}})).json();
    let recargar = false;
    for (const el of enCurso) {{
      const p = d[el.dataset.c];
      if (!p) continue;
      el.querySelector('.relleno').style.width = p.pct + '%';
      el.querySelector('.ppct').textContent = Math.round(p.pct) + '%';
      el.querySelector('.ptexto').textContent = p.texto;
      if (p.fin && !el.classList.contains('esperando')) recargar = true;
    }}
    if (recargar) setTimeout(() => location.reload(), 4000);
  }} catch (e) {{}}
}}, 3000);
</script>"""
    return _pagina(cuerpo)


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


@bp.route("/videoclip/estado.json")
@comun.requiere_login
def estado_json():
    return jsonify(_progresos())


ARCHIVOS = {"video.mp4": "video/mp4", "miniatura.jpg": "image/jpeg",
            "letra.srt": "text/plain; charset=utf-8", "descripcion.txt": "text/plain; charset=utf-8"}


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


@bp.route("/videoclip/archivo/<carpeta>/<nombre>")
@comun.requiere_login
def archivo(carpeta, nombre):
    """Sirve el vídeo (se guarda una copia en el servidor para poder verlo y avanzar/retroceder)."""
    if not re.fullmatch(r"[\w.-]+", carpeta) or nombre not in ARCHIVOS:
        return "No", 404
    ruta = os.path.join(CACHE, carpeta, nombre)
    if not os.path.exists(ruta):
        r = _gh("GET", f"/contents/canciones/{carpeta}/{nombre}?ref={RAMA}",
                headers={"Accept": "application/vnd.github.raw"}, stream=True, timeout=180)
        if r.status_code != 200:
            return "Aún no está", 404
        os.makedirs(os.path.dirname(ruta), exist_ok=True)
        tmp = f"{ruta}.{uuid.uuid4().hex}.part"
        with open(tmp, "wb") as f:
            for trozo in r.iter_content(1 << 20):
                f.write(trozo)
        os.replace(tmp, ruta)
        _limpiar_cache()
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
<p>Para los clips aesthetic: crea una clave gratis en <a href="https://www.pexels.com/api/" target=_blank>pexels.com/api</a>
y guárdala también en GitHub como secreto <code>PEXELS_API_KEY</code>.</p>
<p class=muted>Hasta que TikTok revise y apruebe tu app, los vídeos subidos en modo directo solo pueden ser
<b>privados</b> (“Solo yo”). Puedes usar el modo “A borradores” y publicarlos tú con un toque.</p></div>""",
                   "Conectar TikTok")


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
