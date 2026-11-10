"""Terminal Linux en el navegador, protegida con contraseña.

Abre /terminal, escribe la contraseña (variable de entorno TERMINAL_PASSWORD
en Render) y tendrás una consola bash dentro del servidor.
"""
import fcntl
import hmac
import json
import os
import pty
import secrets
import select
import signal
import struct
import termios
import threading
import time

from flask import Blueprint, redirect, request, session, url_for
from flask_sock import Sock

bp = Blueprint("terminal", __name__)
sock = Sock()

CONTRASENA = os.environ.get("TERMINAL_PASSWORD", "")
CARPETA_INICIO = os.environ.get("TERMINAL_HOME", os.path.expanduser("~/mi-espacio"))

# Freno contra quien intente adivinar la contraseña: intentos fallidos por IP.
_fallos: dict[str, list[float]] = {}
_fallos_lock = threading.Lock()
MAX_FALLOS = 5
VENTANA_SEG = 15 * 60


def init_app(app):
    app.secret_key = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
    app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Strict",
                      SESSION_COOKIE_SECURE=bool(os.environ.get("RENDER")))
    app.register_blueprint(bp)
    sock.init_app(app)


def _ip():
    return (request.headers.get("X-Forwarded-For") or request.remote_addr or "?").split(",")[0].strip()


def _bloqueado(ip):
    ahora = time.time()
    with _fallos_lock:
        recientes = [t for t in _fallos.get(ip, []) if ahora - t < VENTANA_SEG]
        _fallos[ip] = recientes
        return len(recientes) >= MAX_FALLOS


def _apuntar_fallo(ip):
    with _fallos_lock:
        _fallos.setdefault(ip, []).append(time.time())


PAGINA_LOGIN = """<!doctype html><html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Mi terminal</title>
<style>body{{font-family:system-ui;background:#111;color:#eee;display:grid;place-items:center;min-height:100vh;margin:0;padding:16px;box-sizing:border-box}}
form{{background:#1c1c1c;padding:28px;border-radius:12px;width:100%;max-width:320px}}
input,button{{width:100%;box-sizing:border-box;padding:10px;margin-top:10px;border-radius:8px;border:1px solid #444;font-size:16px}}
input{{background:#000;color:#eee}}button{{background:#22c55e;border:0;font-weight:600;cursor:pointer}}
.err{{color:#f87171;margin-top:10px}}</style></head><body>
<form method="post"><h2 style="margin:0">🖥️ Mi terminal</h2>
<input type="password" name="password" placeholder="Contraseña" autofocus required>
<button>Entrar</button>{error}</form></body></html>"""

PAGINA_TERMINAL = """<!doctype html><html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Mi terminal</title>
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/@xterm/xterm@5.5.0/css/xterm.css">
<style>html,body{margin:0;height:100%;background:#000}
#barra{font:13px system-ui;color:#aaa;background:#111;padding:6px 12px;display:flex;justify-content:space-between}
#barra a{color:#aaa}#t{position:absolute;top:30px;left:0;right:0;bottom:0;padding:4px}</style></head><body>
<div id="barra"><span id="estado">Conectando…</span><a href="/terminal/salir">Salir</a></div><div id="t"></div>
<script src="https://cdn.jsdelivr.net/npm/@xterm/xterm@5.5.0/lib/xterm.js"></script>
<script src="https://cdn.jsdelivr.net/npm/@xterm/addon-fit@0.10.0/lib/addon-fit.js"></script>
<script>
const term = new Terminal({cursorBlink:true, fontSize:14});
const fit = new FitAddon.FitAddon(); term.loadAddon(fit);
term.open(document.getElementById('t')); fit.fit();
const estado = document.getElementById('estado');
const ws = new WebSocket((location.protocol==='https:'?'wss://':'ws://')+location.host+'/terminal/ws');
const tam = () => ws.readyState===1 && ws.send(JSON.stringify({resize:[term.cols, term.rows]}));
ws.onopen = () => { estado.textContent = '🟢 Conectado'; tam(); term.focus(); };
ws.onmessage = e => term.write(e.data);
ws.onclose = () => { estado.textContent = '🔴 Desconectado — recarga la página'; };
term.onData(d => ws.readyState===1 && ws.send(JSON.stringify({input:d})));
window.addEventListener('resize', () => { fit.fit(); tam(); });
setInterval(() => ws.readyState===1 && ws.send(JSON.stringify({ping:1})), 25000);
</script></body></html>"""


@bp.route("/terminal", methods=["GET", "POST"])
def terminal():
    if not CONTRASENA:
        return ("La terminal está desactivada: falta la variable TERMINAL_PASSWORD "
                "en Render (Environment).", 503)
    if session.get("terminal_ok"):
        return PAGINA_TERMINAL
    error = ""
    if request.method == "POST":
        ip = _ip()
        if _bloqueado(ip):
            error = '<p class="err">Demasiados intentos. Espera 15 minutos.</p>'
        elif hmac.compare_digest(request.form.get("password", "").encode(), CONTRASENA.encode()):
            session.clear()
            session["terminal_ok"] = True
            return redirect(url_for("terminal.terminal"))
        else:
            _apuntar_fallo(ip)
            time.sleep(1)
            error = '<p class="err">Contraseña incorrecta.</p>'
    return PAGINA_LOGIN.format(error=error)


@bp.route("/terminal/salir")
def salir():
    session.clear()
    return redirect(url_for("terminal.terminal"))


@sock.route("/terminal/ws", bp=bp)
def terminal_ws(ws):
    if not CONTRASENA or not session.get("terminal_ok"):
        ws.close()
        return

    os.makedirs(CARPETA_INICIO, exist_ok=True)
    pid, fd = pty.fork()
    if pid == 0:  # proceso hijo: se convierte en bash
        os.chdir(CARPETA_INICIO)
        entorno = {k: v for k, v in os.environ.items()
                   if k not in ("TERMINAL_PASSWORD", "SECRET_KEY")}
        entorno.update(TERM="xterm-256color", HOME=CARPETA_INICIO, PS1=r"\[\e[32m\]yo@mi-servidor\[\e[0m\]:\[\e[34m\]\w\[\e[0m\]$ ")
        os.execvpe("bash", ["bash", "--norc", "-i"], entorno)

    vivo = threading.Event()
    vivo.set()

    def leer_bash():
        try:
            while vivo.is_set():
                listo, _, _ = select.select([fd], [], [], 1)
                if listo:
                    datos = os.read(fd, 65536)
                    if not datos:
                        break
                    ws.send(datos.decode(errors="replace"))
        except Exception:
            pass
        finally:
            vivo.clear()
            try:
                ws.close()
            except Exception:
                pass

    threading.Thread(target=leer_bash, daemon=True).start()
    try:
        while vivo.is_set():
            msg = ws.receive(timeout=5)
            if msg is None:
                continue
            datos = json.loads(msg)
            if "input" in datos:
                os.write(fd, datos["input"].encode())
            elif "resize" in datos:
                cols, filas = (int(x) for x in datos["resize"])
                fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", filas, cols, 0, 0))
    except Exception:
        pass
    finally:
        vivo.clear()
        try:
            os.kill(pid, signal.SIGHUP)
            time.sleep(0.2)
            if os.waitpid(pid, os.WNOHANG) == (0, 0):
                os.kill(pid, signal.SIGKILL)
                os.waitpid(pid, 0)
        except (OSError, ChildProcessError):
            pass
        os.close(fd)
