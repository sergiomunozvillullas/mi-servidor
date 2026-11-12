"""Mi servidor: terminal Linux, carpeta que se guarda sola y apps publicadas por puerto."""
import html
import os
import secrets
from datetime import datetime, timezone

from flask import Flask, jsonify, redirect, request, session, url_for

import almacen
import comun
import despertador
import proxy
import terminal
import videoclip_web

app = Flask(__name__, static_folder=None)
app.secret_key = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
app.config.update(SESSION_COOKIE_NAME="mi_servidor_sesion", SESSION_COOKIE_HTTPONLY=True,
                  SESSION_COOKIE_SAMESITE="Lax", SESSION_COOKIE_SECURE=bool(os.environ.get("RENDER")),
                  MAX_CONTENT_LENGTH=200 * 1024 * 1024)
terminal.init_app(app)
app.register_blueprint(videoclip_web.bp)
almacen.arrancar()
despertador.arrancar()
ARRANQUE = datetime.now(timezone.utc)
TODOS = ["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "HEAD"]


# --- Salud (la usan Render y el despertador; no la quites) ----------------------

@app.route("/estado")
def estado():
    ahora = datetime.now(timezone.utc)
    return jsonify(ok=True, hora_servidor=ahora.isoformat(), encendida_desde=ARRANQUE.isoformat(),
                   segundos_encendida=int((ahora - ARRANQUE).total_seconds()))


# --- Página de la canción "me blokea y me desblokea" (pública) ------------------

@app.route("/fuchi")
def fuchi():
    from flask import send_file
    return send_file(os.path.join(os.path.dirname(os.path.abspath(__file__)), "paginas", "fuchi.html"))


# --- Entrar / salir ----------------------------------------------------------

@app.route("/entrar", methods=["GET", "POST"])
def entrar():
    if not comun.CONTRASENA:
        return "Falta la variable TERMINAL_PASSWORD en Render (Environment).", 503
    siguiente = request.args.get("siguiente", "/panel")
    if not siguiente.startswith("/") or siguiente.startswith("//"):
        siguiente = "/panel"
    error = ""
    if request.method == "POST":
        ip = comun.ip_cliente()
        if comun.bloqueado(ip):
            error = "Demasiados intentos. Espera 15 minutos."
        elif comun.contrasena_correcta(request.form.get("password", "")):
            session.clear()
            session["terminal_ok"] = True
            session.permanent = True
            return redirect(siguiente)
        else:
            comun.apuntar_fallo(ip)
            error = "Contraseña incorrecta."
    return f"""<!doctype html><html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Mi servidor</title>{comun.ESTILO}</head>
<body><main style="max-width:340px;margin-top:12vh"><form method="post" class="card">
<h1>🖥️ Mi servidor</h1><p class="muted">Escribe tu contraseña.</p>
<input type="password" name="password" autofocus required style="width:100%">
<button style="width:100%;margin-top:10px">Entrar</button>
<p class="err">{error}</p></form></main></body></html>"""


@app.route("/salir")
def salir():
    session.clear()
    return redirect(url_for("entrar"))


# --- Panel -------------------------------------------------------------------

@app.route("/panel", methods=["GET", "POST"])
@comun.requiere_login
def panel():
    aviso = ""
    if request.method == "POST":
        accion = request.form.get("accion")
        if accion == "guardar":
            aviso = ("✅ Guardando en GitHub… recarga en unos segundos para ver la hora." if almacen.pedir_guardado()
                     else "❌ El proceso de guardado no está funcionando.")
        elif accion == "principal":
            valor = request.form.get("puerto", "").strip()
            if valor.isdigit() and proxy.puerto_valido(int(valor)):
                proxy.fijar_puerto_principal(int(valor))
                aviso = f"✅ Tu web principal ahora es la app del puerto {valor}."
            elif not valor:
                proxy.fijar_puerto_principal(None)
                aviso = "✅ Quitada la app principal."
            else:
                aviso = "❌ Puerto no válido (usa 1024–65535)."
        elif accion == "privado":
            valor = request.form.get("puerto", "")
            if valor.isdigit():
                privado = request.form.get("privado") == "1"
                proxy.fijar_privado(int(valor), privado)
                aviso = f"✅ Puerto {valor}: ahora es {'privado (con contraseña)' if privado else 'público'}."

    base = request.host_url.rstrip("/")
    privados = proxy.puertos_privados()

    def fila(p):
        es_privado = p in privados
        boton = (f"<form method=post style='margin:0'><input type=hidden name=accion value=privado>"
                 f"<input type=hidden name=puerto value={p}><input type=hidden name=privado value={'0' if es_privado else '1'}>"
                 f"<button class='btn sec' style='padding:4px 10px'>{'Hacer público' if es_privado else 'Hacer privado'}</button></form>")
        return (f"<tr><td><b>{p}</b></td><td><a href='/p/{p}/' target=_blank>{base}/p/{p}/</a><br>"
                f"<span class=muted>{'🔒 Privado: solo tú, con contraseña' if es_privado else '🌐 Público'}</span></td>"
                f"<td>{boton}</td></tr>")

    videoclips = (f"<tr><td><b>🎬</b></td><td><a href='/videoclip'>{base}/videoclip</a><br>"
                  "<span class=muted>🔒 Videoclips para TikTok: subes un audio y te hace el vídeo con la letra</span></td>"
                  "<td><a class='btn' style='padding:4px 10px' href='/videoclip'>Abrir</a></td></tr>")
    filas = videoclips + "".join(fila(p) for p in proxy.puertos_abiertos())
    principal = proxy.puerto_principal()
    e = almacen.leer_estado()
    estado_guardado = (f"<span class=ok>Activo</span> · cada {almacen.MINUTOS} min y al apagarse"
                       if e["activo"] else "<span class=err>En pausa</span>")
    return f"""<!doctype html><html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Mi servidor</title>{comun.ESTILO}</head>
<body><main>
<div class="fila" style="justify-content:space-between"><h1>🖥️ Mi servidor</h1><a href="/salir" class="muted">Salir</a></div>
<p class="ok">{html.escape(aviso)}</p>

<div class="card"><h2>Terminal</h2>
<p class="muted">Tu carpeta es <code>~</code> ({html.escape(comun.ESPACIO)}). Todo lo que pongas ahí se guarda.</p>
<a class="btn" href="/terminal">Abrir terminal</a></div>

<div class="card"><h2>Tus apps</h2>
<p class="muted">Arranca una app en la terminal en cualquier puerto (p. ej. 8000) y aparecerá aquí con su enlace.
Las apps <b>públicas</b> las ve cualquiera con la URL; las <b>privadas</b> piden tu contraseña.</p>
<table>{filas}</table>
<form method="post" class="fila" style="margin-top:14px">
<input type="hidden" name="accion" value="principal">
<span>App en la portada (<code>{html.escape(base)}/</code>): puerto</span>
<input name="puerto" value="{principal or ''}" placeholder="ninguna" style="width:110px" inputmode="numeric">
<button>Guardar</button></form></div>

<div class="card"><h2>Guardado en GitHub</h2>
<table>
<tr><td>Estado</td><td>{estado_guardado}</td></tr>
<tr><td>Último guardado</td><td>{html.escape(e['ultimo_guardado'] or '—')} (UTC)</td></tr>
<tr><td>Info</td><td>{html.escape(e['mensaje'])}</td></tr>
{f"<tr><td>Error</td><td class=err>{html.escape(e['ultimo_error'])}</td></tr>" if e['ultimo_error'] else ''}
</table>
<form method="post" style="margin-top:12px"><input type="hidden" name="accion" value="guardar">
<button class="btn sec">Guardar ahora</button></form></div>

<div class="card"><h2>Arrancar cosas solas</h2>
<p class="muted">Lo que escribas en <code>~/arranque.sh</code> se ejecuta cada vez que el servidor arranca
(su salida queda en <code>~/.servidor/logs/arranque.log</code>). Para que algo siga funcionando al cerrar la
terminal, arráncalo con <code>nohup comando &amp;</code>.</p></div>
</main></body></html>"""


# --- Apps publicadas ---------------------------------------------------------

@app.route("/p/<int:puerto>", methods=TODOS)
def app_puerto_sin_barra(puerto):
    return redirect(f"/p/{puerto}/" + (f"?{request.query_string.decode()}" if request.query_string else ""))


@app.route("/p/<int:puerto>/", defaults={"ruta": ""}, methods=TODOS)
@app.route("/p/<int:puerto>/<path:ruta>", methods=TODOS)
def app_puerto(puerto, ruta):
    if puerto in proxy.puertos_privados() and not comun.conectado():
        return redirect(url_for("entrar", siguiente=f"/p/{puerto}/"))
    return proxy.reenviar(puerto, ruta, prefijo=f"/p/{puerto}")


@app.route("/", defaults={"ruta": ""}, methods=TODOS)
@app.route("/<path:ruta>", methods=TODOS)
def portada(ruta):
    principal = proxy.puerto_principal()
    if principal:
        if principal in proxy.puertos_privados() and not comun.conectado():
            return redirect(url_for("entrar", siguiente="/"))
        return proxy.reenviar(principal, ruta)
    if ruta == "":
        return redirect(url_for("panel"))
    return "No encontrado", 404
