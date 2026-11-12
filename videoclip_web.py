"""Página /videoclip: subes un trozo de tu canción y GitHub Actions crea el vídeo y lo sube a TikTok.

- La canción se guarda en la rama "canciones" del repositorio (carpeta canciones/<id>/).
- Luego se lanza el workflow .github/workflows/videoclip.yml, que deja ahí el vídeo y el resultado.
- /videoclip/tiktok sirve para conectar tu cuenta de TikTok una vez (te da el TIKTOK_REFRESH_TOKEN).
"""
import base64
import html
import json
import os
import re
import secrets
import unicodedata
from datetime import datetime, timezone
from urllib.parse import urlencode

import requests
from flask import Blueprint, Response, request, session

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
    r = _gh("POST", f"/actions/workflows/{WORKFLOW}/dispatches",
            json={"ref": _rama_principal(), "inputs": {"carpeta": carpeta}})
    if r.status_code != 204:
        raise RuntimeError(
            f"La canción está guardada, pero no pude lanzar el workflow ({r.status_code}). Tu GITHUB_TOKEN "
            f"necesita el permiso 'Actions: Read and write'. Mientras tanto lánzalo a mano en GitHub > Actions > "
            f"'Videoclip para TikTok' con la carpeta {carpeta}.")


def _canciones(limite=12):
    r = _gh("GET", f"/contents/canciones?ref={RAMA}")
    if r.status_code != 200:
        return []
    carpetas = sorted((x["name"] for x in r.json() if x["type"] == "dir"), reverse=True)[:limite]
    lista = []
    for c in carpetas:
        rr = _gh("GET", f"/contents/canciones/{c}/resultado.json?ref={RAMA}",
                 headers={"Accept": "application/vnd.github.raw"})
        lista.append((c, rr.json() if rr.status_code == 200 else None))
    return lista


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
.dos{{display:grid;grid-template-columns:1fr 1fr;gap:10px}}</style></head>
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
    aviso, error = "", ""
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
            _subir(f"{base}/config.json", json.dumps(cfg, ensure_ascii=False, indent=1).encode(),
                   f"Ajustes: {nombre}")
            _lanzar(nombre)
            aviso = "✅ ¡Recibido! Se está creando el vídeo. Recarga esta página en unos minutos."
        except Exception as e:  # noqa: BLE001 - lo enseñamos en la página
            error = str(e)

    def opc(valor, texto, actual):
        return f"<option value='{valor}'{' selected' if valor == actual else ''}>{texto}</option>"

    otro_esc = "".join(opc(k, v, "sorpresa") for k, v in ESCENARIOS.items())
    otra_letra = opc("sorpresa", "🎲 Letra sorpresa", "sorpresa") + "".join(
        opc(k, v, "") for k, v in LETRAS.items() if k != "aleatorio")

    def fila(c, res):
        ok = bool(res and res.get("ok"))
        de = res.get("video_de", c) if ok else c
        detalle = (f" <span class=muted>· {html.escape(ESCENARIOS.get(res.get('escena'), res.get('escena', '')))}"
                   f" · {html.escape(LETRAS.get(res.get('letra_animada'), ''))}</span>"
                   if ok and res.get("escena") else "")
        h = f"<tr><td><b>{html.escape(c)}</b>{detalle}<br>{_estado_html(res)}"
        if ok:
            h += (f"<br><a href='/videoclip/archivo/{de}/video.mp4'>⬇️ Vídeo</a> · "
                  f"<a href='/videoclip/archivo/{de}/letra.srt'>Subtítulos</a> · "
                  f"<a href='/videoclip/archivo/{c}/descripcion.txt'>Texto del post</a>"
                  f"<form method=post action='/videoclip/otro/{c}' class=fila style='margin-top:8px'>"
                  f"<select name=escena style='width:auto'>{otro_esc}</select>"
                  f"<select name=letra_animada style='width:auto'>{otra_letra}</select>"
                  f"<button class='btn sec'>🎲 Generar otro estilo</button></form>")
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
<div class=card><h2>Tus vídeos</h2><table>{filas}</table></div>"""
    return _pagina(cuerpo)


def _leer_config(carpeta):
    r = _gh("GET", f"/contents/canciones/{carpeta}/config.json?ref={RAMA}",
            headers={"Accept": "application/vnd.github.raw"})
    if r.status_code != 200:
        raise RuntimeError("No encuentro esa canción.")
    return json.loads(r.content)


def _variante(carpeta, cambios, sufijo):
    """Crea una carpeta nueva que reutiliza el audio/letra/clips de otra y lanza el workflow."""
    cfg = _leer_config(carpeta)
    origen = cfg.get("origen") or carpeta
    cfg.update(origen=origen, reusar_letra=True, **cambios)
    ahora = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    nombre = f"{ahora}-{_slug(cfg.get('titulo') or 'cancion')}-{sufijo}"
    _subir(f"canciones/{nombre}/config.json", json.dumps(cfg, ensure_ascii=False, indent=1).encode(),
           f"{sufijo}: {nombre}")
    _lanzar(nombre)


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
        _variante(carpeta, {"escena": escena, "estilo": "musica" if escena == "visualizador" else "estetico",
                            "letra_animada": letra_anim, "publicar": False, "solo_publicar": False}, "otro")
        aviso = "✅ Generando otra versión con otro estilo. Aparecerá arriba en unos minutos."
    except Exception as e:  # noqa: BLE001
        aviso = f"❌ {e}"
    return _pagina(f"<p>{html.escape(aviso)}</p><a class=btn href='/videoclip'>Volver</a>")


@bp.route("/videoclip/publicar/<carpeta>", methods=["POST"])
@comun.requiere_login
def publicar(carpeta):
    if not re.fullmatch(r"[\w.-]+", carpeta):
        return "No", 404
    try:
        _variante(carpeta, {"solo_publicar": carpeta, "publicar": True}, "tiktok")
        aviso = "✅ Subiendo este vídeo a TikTok. Recarga la lista en un par de minutos."
    except Exception as e:  # noqa: BLE001
        aviso = f"❌ {e}"
    return _pagina(f"<p>{html.escape(aviso)}</p><a class=btn href='/videoclip'>Volver</a>")


@bp.route("/videoclip/archivo/<carpeta>/<nombre>")
@comun.requiere_login
def archivo(carpeta, nombre):
    if not re.fullmatch(r"[\w.-]+", carpeta) or nombre not in ("video.mp4", "letra.srt", "descripcion.txt"):
        return "No", 404
    r = _gh("GET", f"/contents/canciones/{carpeta}/{nombre}?ref={RAMA}",
            headers={"Accept": "application/vnd.github.raw"}, stream=True, timeout=120)
    if r.status_code != 200:
        return "Aún no está", 404
    tipo = {"video.mp4": "video/mp4", "letra.srt": "text/plain; charset=utf-8"}.get(nombre, "text/plain; charset=utf-8")
    return Response(r.iter_content(256 * 1024), mimetype=tipo,
                    headers={"Content-Disposition": f'inline; filename="{carpeta}-{nombre}"'})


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
