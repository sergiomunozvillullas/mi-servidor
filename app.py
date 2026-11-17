"""Mi servidor: terminal Linux, carpeta que se guarda sola y apps publicadas por puerto."""
import html
import os
import secrets
from datetime import datetime, timezone

from flask import Flask, jsonify, redirect, request, session, url_for

import almacen
import cine_lanzador
import comun
import despertador
import estudio_lanzador
import proxy
import terminal
import videoclip_web
import youtube_web

app = Flask(__name__, static_folder=None)
app.secret_key = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
app.config.update(SESSION_COOKIE_NAME="mi_servidor_sesion", SESSION_COOKIE_HTTPONLY=True,
                  SESSION_COOKIE_SAMESITE="Lax", SESSION_COOKIE_SECURE=bool(os.environ.get("RENDER")),
                  MAX_CONTENT_LENGTH=200 * 1024 * 1024)
terminal.init_app(app)
app.register_blueprint(videoclip_web.bp)
app.register_blueprint(youtube_web.bp)
almacen.arrancar()
despertador.arrancar()
estudio_lanzador.arrancar()
cine_lanzador.arrancar()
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
        elif accion == "estudio_privado":
            publico = request.form.get("publico") == "1"
            estudio_lanzador.fijar_publico(publico)
            aviso = f"✅ Estudio Ritmo: ahora es {'público' if publico else 'privado (con contraseña)'}."
        elif accion == "cine_privado":
            publico = request.form.get("publico") == "1"
            cine_lanzador.fijar_publico(publico)
            aviso = f"✅ Cine: ahora es {'público' if publico else 'privado (con contraseña)'}."
        elif accion == "borrar_app":
            valor = request.form.get("puerto", "")
            if valor.isdigit():
                aviso = "✅ " + proxy.borrar_app(int(valor))

    base = request.host_url.rstrip("/")
    privados = proxy.puertos_privados()

    def copiar(url):
        return (f"<button type=button class='btn sec copiar' data-url='{html.escape(url, quote=True)}' "
                f"title='Copiar el enlace' aria-label='Copiar el enlace'>📋</button>")

    def fila(a):
        p = a["puerto"]
        es_privado = p in privados
        url = f"{base}/p/{p}/"
        cambiar = (f"<form method=post><input type=hidden name=accion value=privado>"
                   f"<input type=hidden name=puerto value={p}><input type=hidden name=privado value={'0' if es_privado else '1'}>"
                   f"<button class='btn sec' title='{'Hacer pública' if es_privado else 'Hacer privada'}'>"
                   f"{'🔓' if es_privado else '🔒'}</button></form>")
        borrar = (f"<form method=post onsubmit=\"return confirm('¿Borrar la app «{html.escape(a['nombre'])}»? "
                  f"Se parará, no volverá a arrancar sola y se borrará su carpeta.')\">"
                  f"<input type=hidden name=accion value=borrar_app><input type=hidden name=puerto value={p}>"
                  f"<button class='btn sec borrar' title='Borrar la app'>🗑</button></form>")
        return (f"<tr><td class=ico>🧩</td><td><b>{html.escape(a['nombre'])}</b><br>"
                f"<span class=muted>{'🔒 Privada' if es_privado else '🌐 Pública'} · puerto {p}</span></td>"
                f"<td><div class=acciones-app><a class=btn href='/p/{p}/' target=_blank>Abrir</a>{copiar(url)}"
                f"{cambiar}{borrar}</div></td></tr>")

    videoclips = ("<tr><td class=ico>🎬</td><td><b>Editor TikTok de subtítulos</b><br>"
                  "<span class=muted>🔒 Sube un audio y te crea el videoclip con la letra</span></td>"
                  f"<td><div class=acciones-app><a class=btn href='/videoclip'>Abrir</a>{copiar(base + '/videoclip')}"
                  "</div></td></tr>")
    ep = estudio_lanzador.PUERTO
    est_priv = estudio_lanzador.es_privado()
    estudio = ("<tr><td class=ico>🎹</td><td><b>Estudio Ritmo</b><br>"
               f"<span class=muted>{'🔒 Privada' if est_priv else '🌐 Pública'} · puerto {ep} · "
               "beats, melodías, acordes y sintetizadores</span></td>"
               f"<td><div class=acciones-app><a class=btn href='/p/{ep}/' target=_blank>Abrir</a>"
               f"{copiar(f'{base}/p/{ep}/')}"
               f"<form method=post><input type=hidden name=accion value=estudio_privado>"
               f"<input type=hidden name=publico value={'1' if est_priv else '0'}>"
               f"<button class='btn sec' title='{'Hacer pública' if est_priv else 'Hacer privada'}'>"
               f"{'🔒' if est_priv else '🔓'}</button></form></div></td></tr>")
    cp = cine_lanzador.PUERTO
    cine_priv = cine_lanzador.es_privado()
    cine = ("<tr><td class=ico>🍿</td><td><b>Cine</b><br>"
            f"<span class=muted>{'🔒 Privada' if cine_priv else '🌐 Pública'} · puerto {cp} · "
            "tus vídeos de YouTube por carpetas, antes de subirlos</span></td>"
            f"<td><div class=acciones-app><a class=btn href='/p/{cp}/' target=_blank>Abrir</a>"
            f"{copiar(f'{base}/p/{cp}/')}"
            f"<form method=post><input type=hidden name=accion value=cine_privado>"
            f"<input type=hidden name=publico value={'1' if cine_priv else '0'}>"
            f"<button class='btn sec' title='{'Hacer pública' if cine_priv else 'Hacer privada'}'>"
            f"{'🔒' if cine_priv else '🔓'}</button></form></div></td></tr>")
    yt = ("<tr><td class=ico>📺</td><td><b>YouTube automático</b><br>"
          "<span class=muted>🔒 3 vídeos al día programados solos (mañana, mediodía y noche)</span></td>"
          f"<td><div class=acciones-app><a class=btn href='/youtube'>Abrir</a>{copiar(base + '/youtube')}</div></td></tr>")
    filas = videoclips + yt + estudio + cine + "".join(fila(a) for a in proxy.apps())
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

<style>
.ico{{font-size:22px;width:40px}}td{{vertical-align:middle}}
@media(max-width:620px){{table.apps tr{{display:grid;grid-template-columns:40px minmax(0,1fr);padding:6px 0}}
table.apps td{{border:0}}table.apps tr+tr{{border-top:1px solid var(--line)}}
table.apps td:last-child{{grid-column:1/-1}}.acciones-app{{justify-content:flex-start}}}}
.acciones-app{{display:flex;gap:6px;justify-content:flex-end;flex-wrap:wrap}}.acciones-app form{{margin:0}}
.acciones-app .btn{{padding:7px 12px}}.borrar:hover{{border-color:var(--err)!important}}
#copiado{{position:fixed;left:50%;bottom:24px;transform:translateX(-50%);background:#22c55e;color:#04130a;font-weight:600;
padding:9px 16px;border-radius:99px;opacity:0;transition:opacity .2s;pointer-events:none}}#copiado.si{{opacity:1}}
</style>
<div id=copiado>✓ Enlace copiado</div>
<script>
document.addEventListener("click", async (e) => {{
  const b = e.target.closest(".copiar"); if (!b) return;
  try {{ await navigator.clipboard.writeText(b.dataset.url); }}
  catch (_) {{ const t = document.createElement("textarea"); t.value = b.dataset.url; document.body.appendChild(t);
    t.select(); document.execCommand("copy"); t.remove(); }}
  const c = document.getElementById("copiado"); c.classList.add("si"); setTimeout(() => c.classList.remove("si"), 1600);
}});
</script>
<div class="card"><h2>Tus apps</h2>
<p class="muted">Arranca una app en la terminal en cualquier puerto (p. ej. 8000) y aparecerá aquí con su enlace.
Las apps <b>públicas</b> las ve cualquiera con la URL; las <b>privadas</b> piden tu contraseña.</p>
<table class=apps>{filas}</table>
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

def _es_privado(puerto):
    return (puerto in proxy.puertos_privados()
            or (puerto == estudio_lanzador.PUERTO and estudio_lanzador.es_privado())
            or (puerto == cine_lanzador.PUERTO and cine_lanzador.es_privado()))


@app.route("/p/<int:puerto>", methods=TODOS)
def app_puerto_sin_barra(puerto):
    return redirect(f"/p/{puerto}/" + (f"?{request.query_string.decode()}" if request.query_string else ""))


@app.route("/p/<int:puerto>/", defaults={"ruta": ""}, methods=TODOS)
@app.route("/p/<int:puerto>/<path:ruta>", methods=TODOS)
def app_puerto(puerto, ruta):
    privado = _es_privado(puerto)
    if privado and not comun.conectado():
        return redirect(url_for("entrar", siguiente=f"/p/{puerto}/"))
    return proxy.reenviar(puerto, ruta, prefijo=f"/p/{puerto}")


@app.route("/", defaults={"ruta": ""}, methods=TODOS)
@app.route("/<path:ruta>", methods=TODOS)
def portada(ruta):
    principal = proxy.puerto_principal()
    if principal:
        if _es_privado(principal) and not comun.conectado():
            return redirect(url_for("entrar", siguiente="/"))
        return proxy.reenviar(principal, ruta)
    if ruta == "":
        return redirect(url_for("panel"))
    return "No encontrado", 404
