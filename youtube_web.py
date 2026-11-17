"""Página «YouTube automático» (/youtube): conectar el canal una vez, ver la cola y pausar las subidas.

- Conectar: pegas el Client ID y el Client secret de tu proyecto de Google Cloud, autorizas con tu cuenta de
  YouTube y el permiso (refresh token) se guarda cifrado en los secretos de GitHub, que es donde se sube.
  Nada de eso se queda en este servidor.
- La subida la hace GitHub Actions (.github/workflows/youtube.yml + youtube/subir.py) con los vídeos de la rama
  «videos» (cola.json). Aquí solo se ve el estado y se puede pausar.
"""
import base64
import html
import json
import secrets
import threading
import time
from datetime import datetime
from urllib.parse import urlencode

import requests
from flask import Blueprint, redirect, request

import comun
import videoclip_web as vc

bp = Blueprint("youtube_web", __name__)
RAMA = "videos"
ALCANCE = "https://www.googleapis.com/auth/youtube.upload https://www.googleapis.com/auth/youtube.readonly"
_pendientes = {}  # estado -> (client_id, client_secret, caduca): solo vive en memoria unos minutos
_lock = threading.Lock()
ARCHIVO_CANAL = f"{comun.CONFIG}/youtube_canal.json"


def _redirect():
    return request.host_url.replace("http://", "https://").rstrip("/") + "/youtube/callback"


def _leer_rama(nombre):
    r = vc._gh("GET", f"/contents/{nombre}?ref={RAMA}", timeout=20, headers={"Accept": "application/vnd.github.raw"})
    return r.text if r.status_code == 200 else None


def _canal():
    try:
        with open(ARCHIVO_CANAL, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _secreto_existe(nombre):
    try:
        return vc._gh("GET", f"/actions/secrets/{nombre}", timeout=20).status_code == 200
    except requests.RequestException:
        return None


def _pausa(activar):
    r = vc._gh("GET", f"/contents/pausa?ref={RAMA}", timeout=20)
    if activar and r.status_code == 404:
        r = vc._gh("PUT", "/contents/pausa", timeout=20, json={"message": "Pausar subidas a YouTube", "branch": RAMA,
                                                             "content": base64.b64encode(b"pausado desde la web\n").decode()})
        return r.status_code in (200, 201)
    if not activar and r.status_code == 200:
        r = vc._gh("DELETE", "/contents/pausa", timeout=20, json={"message": "Reanudar subidas a YouTube", "branch": RAMA,
                                                                "sha": r.json()["sha"]})
        return r.status_code == 200
    return True


def _fecha(iso):
    try:
        d = datetime.fromisoformat(iso)
        return d.strftime("%d/%m %H:%M")
    except (TypeError, ValueError):
        return iso or ""


@bp.route("/youtube", methods=["GET", "POST"])
@comun.requiere_login
def youtube():
    aviso = error = ""
    if request.method == "POST":
        accion = request.form.get("accion")
        if accion == "conectar":
            cid, csec = request.form.get("client_id", "").strip(), request.form.get("client_secret", "").strip()
            if not cid.endswith(".apps.googleusercontent.com") or len(csec) < 10:
                error = "Revisa los datos: el Client ID termina en «.apps.googleusercontent.com»."
            else:
                estado = secrets.token_urlsafe(24)
                with _lock:
                    for k in [k for k, v in _pendientes.items() if v[2] < time.time()]:
                        _pendientes.pop(k, None)
                    _pendientes[estado] = (cid, csec, time.time() + 900)
                return redirect("https://accounts.google.com/o/oauth2/v2/auth?" + urlencode({
                    "client_id": cid, "redirect_uri": _redirect(), "response_type": "code", "scope": ALCANCE,
                    "access_type": "offline", "prompt": "consent", "include_granted_scopes": "true", "state": estado}))
        elif accion in ("pausar", "reanudar"):
            ok = _pausa(accion == "pausar")
            aviso = ("⏸ Subidas en pausa." if accion == "pausar" else "▶ Subidas reanudadas.") if ok else ""
            error = "" if ok else "GitHub no dejó cambiar la pausa."
        elif accion == "ahora":
            r = vc._gh("POST", "/actions/workflows/youtube.yml/dispatches", timeout=20, json={"ref": "main"})
            aviso = "▶ Lanzado: en 2-3 minutos estará programado." if r.status_code == 204 else ""
            error = "" if aviso else f"GitHub no dejó lanzarlo ({r.status_code}); se hará solo en la próxima pasada."

    conectado = _secreto_existe("YT_REFRESH_TOKEN")
    canal = _canal()
    pausado = _leer_rama("pausa") is not None
    try:
        cola = json.loads(_leer_rama("cola.json") or "null")
        pub = json.loads(_leer_rama("publicados.json") or "[]")
    except ValueError:
        cola, pub = None, []

    ahora = datetime.now().astimezone()
    proximos = sorted([p for p in pub if datetime.fromisoformat(p["publicar_local"]) > ahora], key=lambda p: p["publicar_local"])
    hechos = sorted([p for p in pub if datetime.fromisoformat(p["publicar_local"]) <= ahora], key=lambda p: p["publicar_local"], reverse=True)[:9]
    ya = {p["ruta"] for p in pub}
    franjas = ""
    if cola:
        for fr in cola["franjas"]:
            quedan = [v for v in fr["videos"] if v not in ya]
            dias = len(quedan)
            sig = html.escape(quedan[0].split("/")[-1].replace("-", " ")) if quedan else "—"
            color = "err" if dias <= 2 else ("" if dias > 5 else "muted")
            franjas += (f"<tr><td><b>{html.escape(fr.get('nombre', fr['id']))}</b> · {fr['hora']}</td>"
                        f"<td class={color}>{dias} en cola</td><td class=muted>{sig}</td></tr>")

    def fila(p):
        nombre = html.escape(p["ruta"].split("/")[-1].replace("-", " "))
        enlace = f"<a href='{html.escape(p['url'])}' target=_blank>ver</a>" if p.get("youtube") not in (None, "SIMULADO") else ""
        return f"<tr><td>{_fecha(p['publicar_local'])}</td><td>{nombre}</td><td>{enlace}</td></tr>"

    estado = ("<span class=ok>✅ Conectado</span>" + (f" · {html.escape(canal.get('titulo', ''))}" if canal.get("titulo") else "")
              if conectado else "<span class=err>Sin conectar</span>")
    return vc._pagina(f"""
<div class=fila style="justify-content:space-between"><h1>📺 YouTube automático</h1><a href="/panel" class=muted>Panel</a></div>
<p class=ok>{html.escape(aviso)}</p><p class=err>{html.escape(error)}</p>
<div class=card><h2>Estado</h2>
<table><tr><td>Canal</td><td>{estado}</td></tr>
<tr><td>Subidas</td><td>{"<span class=err>⏸ En pausa</span>" if pausado else "<span class=ok>▶ Activas</span>"} · se programan solas 2 veces al día</td></tr>
<tr><td>Borrado</td><td>El MP4 se borra de tu almacenamiento 3 días después de publicarse</td></tr></table>
<div class=fila style="margin-top:12px">
<form method=post><input type=hidden name=accion value="{'reanudar' if pausado else 'pausar'}"><button class="btn sec">{'▶ Reanudar' if pausado else '⏸ Pausar'}</button></form>
<form method=post><input type=hidden name=accion value=ahora><button class="btn sec">Programar ahora</button></form>
<a class="btn sec" href="/p/8300/" target=_blank>🍿 Ver vídeos (Cine)</a></div></div>

<div class=card><h2>Franjas y cola</h2>
<table>{franjas or "<tr><td class=muted>Aún no hay cola.</td></tr>"}</table>
<p class=muted>Cada vídeo en cola es un día de esa franja. La cola la rellena Claude con vídeos nuevos (datos comprobados).</p></div>

<div class=card><h2>Próximas publicaciones</h2><table>{"".join(fila(p) for p in proximos) or "<tr><td class=muted>Nada programado todavía.</td></tr>"}</table></div>
<div class=card><h2>Últimas publicadas</h2><table>{"".join(fila(p) for p in hechos) or "<tr><td class=muted>Todavía ninguna.</td></tr>"}</table></div>

<div class=card><h2>{"Volver a conectar" if conectado else "Conectar tu canal (una sola vez)"}</h2><ol>
<li>Entra en <a href="https://console.cloud.google.com/projectcreate" target=_blank>Google Cloud</a> con la cuenta de tu canal y crea
un proyecto (nombre: <i>universo-curioso</i>). Es gratis; <b>no pongas tarjeta</b>, no hace falta.</li>
<li>Activa la <a href="https://console.cloud.google.com/apis/library/youtube.googleapis.com" target=_blank>YouTube Data API v3</a>.</li>
<li>En <a href="https://console.cloud.google.com/auth/overview" target=_blank>Google Auth Platform</a>: tipo <b>Externo</b>, pon tu correo
y, en «Público», pulsa <b>Publicar app</b> (si se queda «en pruebas», el permiso caduca cada 7 días).</li>
<li>En <a href="https://console.cloud.google.com/auth/clients" target=_blank>Clientes</a> → Crear cliente → <b>Aplicación web</b>.
En «URI de redireccionamiento autorizados» añade:<br><code>{html.escape(_redirect())}</code></li>
<li>Copia el <b>ID de cliente</b> y el <b>Secreto del cliente</b> aquí:</li></ol>
<form method=post><input type=hidden name=accion value=conectar>
<label>ID de cliente<input name=client_id placeholder="123…apps.googleusercontent.com" autocomplete=off></label>
<label>Secreto del cliente<input name=client_secret type=password autocomplete=off></label>
<button class=btn style="margin-top:12px">Conectar con YouTube</button></form>
<p class=muted>Google te avisará de que la app «no está verificada»: es tu propia app, pulsa <i>Configuración avanzada → Ir a…</i>.
Las claves se guardan cifradas en los secretos de tu GitHub, no en este servidor.</p></div>""", "YouTube automático")


@bp.route("/youtube/callback")
@comun.requiere_login
def callback():
    if request.args.get("error"):
        return vc._pagina(f"<p class=err>Google dijo: {html.escape(request.args.get('error', ''))}</p><a href='/youtube'>Volver</a>", "YouTube")
    with _lock:
        datos = _pendientes.pop(request.args.get("state", ""), None)
    if not datos or datos[2] < time.time():
        return vc._pagina("<p class=err>El enlace ha caducado. Vuelve a <a href='/youtube'>conectar</a>.</p>", "YouTube")
    cid, csec, _ = datos
    r = requests.post("https://oauth2.googleapis.com/token", timeout=30, data={
        "code": request.args.get("code", ""), "client_id": cid, "client_secret": csec,
        "redirect_uri": _redirect(), "grant_type": "authorization_code"})
    tok = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
    if "refresh_token" not in tok:
        return vc._pagina(f"<p class=err>No funcionó ({r.status_code}): {html.escape(str(tok)[:300])}</p><a href='/youtube'>Volver</a>", "YouTube")
    titulo = ""
    try:
        c = requests.get("https://www.googleapis.com/youtube/v3/channels?part=snippet&mine=true", timeout=20,
                         headers={"Authorization": f"Bearer {tok['access_token']}"}).json()
        titulo = c.get("items", [{}])[0].get("snippet", {}).get("title", "")
    except (requests.RequestException, ValueError, IndexError):
        pass
    valores = (("YT_CLIENT_ID", cid), ("YT_CLIENT_SECRET", csec), ("YT_REFRESH_TOKEN", tok["refresh_token"]))
    fallos = [n for n, v in valores if vc._guardar_secreto(n, v)]
    if fallos:
        # GitHub no dejó guardarlos solo: se enseñan para pegarlos a mano (solo los ve el dueño, con su contraseña)
        cajas = "".join(f"<label><b>{n}</b><textarea rows=2 readonly onclick='this.select()'>{html.escape(v)}</textarea></label>"
                        for n, v in valores)
        url = f"https://github.com/{html.escape(vc.almacen.REPO)}/settings/secrets/actions/new"
        return vc._pagina(f"""<div class=card><h2>✅ Google ha dado permiso{f" · Canal: {html.escape(titulo)}" if titulo else ""}</h2>
<p class=err>Pero GitHub no dejó guardar las claves automáticamente (la llave GITHUB_TOKEN de Render no tiene permiso
para «Secrets»).</p>
<p>Guárdalas tú en un minuto: abre <a href="{url}" target=_blank>GitHub → Settings → Secrets → New repository secret</a>
y crea estos tres secretos, uno a uno (nombre exacto y valor). No se los enseñes a nadie.</p>{cajas}
<p class=muted>Cuando estén los tres, vuelve a <a href="/youtube">YouTube automático</a> y pulsa «Programar ahora».</p></div>""",
                          "YouTube: guardar claves")
    try:
        import os
        os.makedirs(comun.CONFIG, exist_ok=True)
        with open(ARCHIVO_CANAL, "w", encoding="utf-8") as f:
            json.dump({"titulo": titulo, "conectado": datetime.now().isoformat(timespec="seconds")}, f, ensure_ascii=False)
    except OSError:
        pass
    return vc._pagina(f"""<div class=card><h2>✅ YouTube conectado</h2>
<p>Canal: <b>{html.escape(titulo or "(sin nombre)")}</b></p>
<p>Desde ahora se programan solos 3 vídeos al día. Puedes verlo y pausarlo en <a href="/youtube">YouTube automático</a>.</p></div>""",
                      "YouTube conectado")


# --- Páginas públicas que Google pide para publicar la app (sin contraseña) -----------------------------

def _publica(titulo, cuerpo):
    return f"""<!doctype html><html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>{titulo}</title>{comun.ESTILO}</head>
<body><main><div class=card>{cuerpo}</div></main></body></html>"""


@bp.route("/youtube/app")
def pagina_app():
    return _publica("Universo Curioso automático", """<h1>Universo Curioso automático</h1>
<p>Herramienta privada del canal de YouTube <b>Universo Curioso ES</b>. La usa únicamente el propietario del canal
para programar en su propio canal los vídeos de divulgación que prepara (voz y animación generadas con IA, marcadas
siempre como contenido generado con IA).</p>
<p>No es un servicio abierto al público: nadie más puede iniciar sesión ni usarla.</p>
<p><a href="/youtube/privacidad">Política de privacidad</a></p>""")


@bp.route("/youtube/privacidad")
def privacidad():
    return _publica("Política de privacidad", """<h1>Política de privacidad</h1>
<p><b>Universo Curioso automático</b> es una herramienta privada que usa solo el propietario del canal de YouTube
Universo Curioso ES.</p>
<h2>Qué datos usa</h2>
<ul><li>Un permiso de acceso de Google (token OAuth) con los ámbitos <code>youtube.upload</code> y
<code>youtube.readonly</code>, para subir y programar vídeos en el canal del propietario y leer el nombre del canal.</li></ul>
<h2>Cómo se guardan</h2>
<p>El permiso se guarda cifrado en los secretos privados del repositorio de GitHub del propietario. No se guarda en
ningún otro sitio, no se vende ni se comparte con terceros y no se usa para publicidad.</p>
<h2>Uso de los datos de Google</h2>
<p>El uso de la información recibida de las API de Google cumple la
<a href="https://developers.google.com/terms/api-services-user-data-policy" target=_blank>Política de datos de usuario de los servicios de API de Google</a>,
incluidos los requisitos de uso limitado. La herramienta usa también los
<a href="https://www.youtube.com/t/terms" target=_blank>Términos del servicio de YouTube</a>.</p>
<h2>Cómo revocar el acceso</h2>
<p>En cualquier momento desde <a href="https://myaccount.google.com/permissions" target=_blank>myaccount.google.com/permissions</a>.</p>
<h2>Contacto</h2>
<p>A través del canal de YouTube Universo Curioso ES.</p>""")
