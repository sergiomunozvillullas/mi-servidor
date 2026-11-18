"""Terminal Linux en el navegador (/terminal), solo con contraseña."""
import fcntl
import json
import os
import pty
import select
import signal
import struct
import termios
import threading
import time

from flask import Blueprint
from flask_sock import Sock

import comun

bp = Blueprint("terminal", __name__)
sock = Sock()


def init_app(app):
    app.register_blueprint(bp)
    sock.init_app(app)


PAGINA_TERMINAL = """<!doctype html><html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Mi terminal</title>
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/@xterm/xterm@5.5.0/css/xterm.css">
<style>html,body{margin:0;height:100%;background:#000}
#barra{font:13px system-ui;color:#aaa;background:#111;padding:6px 12px;display:flex;gap:16px}
#barra a{color:#aaa}#estado{flex:1}#t{position:absolute;top:30px;left:0;right:0;bottom:0;padding:4px}</style></head><body>
<div id="barra"><span id="estado">Conectando…</span><a href="/claude-free" target="_blank">✳️ Claude gratis</a><a href="/panel">Panel</a><a href="/salir">Salir</a></div><div id="t"></div>
<script src="https://cdn.jsdelivr.net/npm/@xterm/xterm@5.5.0/lib/xterm.js"></script>
<script src="https://cdn.jsdelivr.net/npm/@xterm/addon-fit@0.10.0/lib/addon-fit.js"></script>
<script src="https://cdn.jsdelivr.net/npm/@xterm/addon-web-links@0.11.0/lib/addon-web-links.js"></script>
<script>
const term = new Terminal({cursorBlink:true, fontSize:14});
const fit = new FitAddon.FitAddon(); term.loadAddon(fit);
term.loadAddon(new WebLinksAddon.WebLinksAddon());  // los enlaces (p. ej. el de claude-free) se abren con un toque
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

PROMPT = r"\[\e[32m\]yo@mi-servidor\[\e[0m\]:\[\e[34m\]\w\[\e[0m\]$ "


@bp.route("/terminal")
@comun.requiere_login
def terminal():
    return PAGINA_TERMINAL


@sock.route("/terminal/ws", bp=bp)
def terminal_ws(ws):
    if not comun.conectado():
        ws.close()
        return

    os.makedirs(comun.ESPACIO, exist_ok=True)
    pid, fd = pty.fork()
    if pid == 0:  # proceso hijo: se convierte en bash
        os.chdir(comun.ESPACIO)
        os.execvpe("bash", ["bash", "--norc", "-i"],
                   comun.entorno_usuario(TERM="xterm-256color", PS1=PROMPT))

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
