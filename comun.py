"""Cosas compartidas: carpeta de trabajo, contraseña y estilos."""
import functools
import glob
import hmac
import os
import threading
import time

from flask import redirect, request, session, url_for

# Tu carpeta de trabajo: aquí vive todo lo tuyo y es lo que se guarda en GitHub.
ESPACIO = os.environ.get("TERMINAL_HOME", os.path.expanduser("~/mi-espacio"))
CONFIG = os.path.join(ESPACIO, ".servidor")  # ajustes del panel (también se guardan)
CONTRASENA = os.environ.get("TERMINAL_PASSWORD", "")
PUERTO_WEB = int(os.environ.get("PORT", "10000"))

# Variables que tus programas NUNCA deben ver.
SECRETOS = ("TERMINAL_PASSWORD", "SECRET_KEY", "GITHUB_TOKEN")


def entorno_usuario(**extra):
    """Entorno para la terminal y tus programas, sin las claves del servidor."""
    entorno = {k: v for k, v in os.environ.items() if k not in SECRETOS and k != "VIRTUAL_ENV"}
    # Quitamos el Python interno de la app del PATH: lo que instales con pip va a TU carpeta
    # (~/.local, que se guarda) y no puede romper el servidor.
    venv_app = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".venv")
    rutas = [r for r in entorno.get("PATH", "/usr/bin:/bin").split(":") if r and not r.startswith(venv_app)]
    python_render = sorted(glob.glob("/opt/render/project/python/Python-*/bin"))
    local_bin = os.path.join(ESPACIO, ".local", "bin")
    entorno.update(HOME=ESPACIO, PATH=":".join([local_bin, *python_render[-1:], *rutas]),
                   PIP_USER="1", PIP_BREAK_SYSTEM_PACKAGES="1")
    entorno.update(extra)
    return entorno


# --- Inicio de sesión -------------------------------------------------------

_fallos: dict[str, list[float]] = {}
_fallos_lock = threading.Lock()
MAX_FALLOS, VENTANA_SEG = 5, 15 * 60


def ip_cliente():
    return (request.headers.get("X-Forwarded-For") or request.remote_addr or "?").split(",")[0].strip()


def bloqueado(ip):
    ahora = time.time()
    with _fallos_lock:
        _fallos[ip] = [t for t in _fallos.get(ip, []) if ahora - t < VENTANA_SEG]
        return len(_fallos[ip]) >= MAX_FALLOS


def apuntar_fallo(ip):
    with _fallos_lock:
        _fallos.setdefault(ip, []).append(time.time())


def contrasena_correcta(texto):
    return bool(CONTRASENA) and hmac.compare_digest(texto.encode(), CONTRASENA.encode())


def conectado():
    return bool(CONTRASENA) and session.get("terminal_ok") is True


def requiere_login(vista):
    @functools.wraps(vista)
    def envoltura(*a, **kw):
        if not conectado():
            return redirect(url_for("entrar", siguiente=request.path))
        return vista(*a, **kw)
    return envoltura


# --- Estilo común de las páginas ---------------------------------------------

ESTILO = """<style>
:root{--bg:#0f0f10;--card:#19191b;--fg:#ececec;--muted:#9a9a9a;--line:#2c2c2f;--acc:#22c55e;--err:#f87171}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:15px/1.5 system-ui,sans-serif;padding:24px 16px}
main{max-width:760px;margin:0 auto}h1{font-size:22px;margin:0 0 4px}h2{font-size:16px;margin:0 0 10px}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:18px;margin-top:16px}
.muted{color:var(--muted)}.err{color:var(--err)}.ok{color:var(--acc)}a{color:var(--acc)}
input,button{font:inherit;padding:9px 12px;border-radius:8px;border:1px solid var(--line);background:#000;color:var(--fg)}
button,.btn{background:var(--acc);color:#04130a;border:0;font-weight:600;cursor:pointer;text-decoration:none;display:inline-block;padding:9px 14px;border-radius:8px}
.btn.sec{background:transparent;color:var(--fg);border:1px solid var(--line)}
table{width:100%;border-collapse:collapse}td{padding:6px 4px;border-top:1px solid var(--line);vertical-align:top}
code{background:#000;padding:1px 6px;border-radius:5px;font-size:13px;word-break:break-all}
.fila{display:flex;gap:8px;flex-wrap:wrap;align-items:center}
</style>"""
