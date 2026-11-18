"""Traer tus sesiones de la nube de Claude (claude.ai/code) a claude-free, sin gastar tu plan.

1. Conectas tu cuenta de Claude una vez (enlace + código que pegas tú). El inicio de sesión se
   guarda SOLO en ~/.cache/claude-cuenta: no se sube a GitHub y se borra con cada reinicio de Render.
2. Se pide la lista de tus sesiones a la API de sesiones de Anthropic (la misma que usa `claude --teleport`).
3. Al traer una, `claude --teleport <id> -p …` descarga la conversación, pero con la IA apuntando a
   /claude-free/sin-ia (aquí mismo), que responde "no" al instante: así se guarda la conversación en el
   servidor sin enviar nada a Anthropic ni gastar plan.
4. La conversación se copia a las de claude-free (~/.servidor/claude-free) y se sigue con IAs gratis.
"""
import glob
import json
import os
import pty
import re
import select
import shutil
import subprocess
import threading
import time
import urllib.request

import claude_free
import comun

CUENTA = os.path.join(comun.ESPACIO, ".cache", "claude-cuenta")
PROYECTOS = os.path.join(comun.ESPACIO, ".cache", "proyectos")
CLAUDE = os.path.join(comun.ESPACIO, ".cache", "claude-free", "npm", "bin", "claude")
CONVERSACIONES = os.path.join(comun.CONFIG, "claude-free", "projects")
CODIGO_APP = os.path.dirname(os.path.abspath(__file__))  # este repositorio (mi-servidor), ya en el servidor
REPO_APP = os.environ.get("RENDER_GIT_REPO_SLUG") or "sergiomunozvillullas/mi-servidor"
API = "https://api.anthropic.com/v1/sessions"
ID_NUBE = re.compile(r"^[A-Za-z0-9_-]{6,80}$")
ANSI = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]|\x1b\][^\x07]*\x07|\x1b[()][0-9A-Za-z]|\r")

_lock = threading.Lock()
_login = {"proceso": None, "fd": None}
_trabajo = {"estado": "libre", "mensaje": "", "sesion": None, "titulo": None}


def _entorno(**extra):
    entorno = comun.entorno_usuario(CLAUDE_CONFIG_DIR=CUENTA, DISABLE_AUTOUPDATER="1", **extra)
    for nombre in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_BASE_URL", "ANTHROPIC_MODEL"):
        entorno.pop(nombre, None)
    return entorno


def _instalar_claude():
    if not os.path.exists(CLAUDE):
        subprocess.run(["bash", claude_free.COMANDO, "--instalar"], env=comun.entorno_usuario(),
                       timeout=600, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if not os.path.exists(CLAUDE):
        raise RuntimeError("No se pudo instalar Claude Code en el servidor.")


# --- Cuenta ---------------------------------------------------------------------------------

def estado():
    if not os.path.exists(CLAUDE) or not os.path.isdir(CUENTA):
        return {"conectada": False}
    try:
        salida = subprocess.run([CLAUDE, "auth", "status", "--json"], env=_entorno(), capture_output=True,
                                text=True, timeout=30).stdout
        datos = json.loads(salida[salida.index("{"):])
        return {"conectada": bool(datos.get("loggedIn")), "correo": datos.get("email")}
    except Exception:
        return {"conectada": False}


def _leer_pty(fd, hasta, segundos):
    """Lee la pantalla del proceso hasta encontrar `hasta` (regex) o agotar el tiempo."""
    texto, fin = "", time.time() + segundos
    while time.time() < fin:
        listo, _, _ = select.select([fd], [], [], 0.5)
        if listo:
            try:
                trozo = os.read(fd, 65536).decode(errors="replace")
            except OSError:
                break
            if not trozo:
                break
            texto += ANSI.sub("", trozo)
            if re.search(hasta, texto.replace("\n", "")):
                break
    return texto


def empezar_login():
    """Lanza `claude auth login` y devuelve el enlace de autorización."""
    if not os.path.exists(CLAUDE):
        # Instalarlo tarda ~1 minuto: más que lo que aguanta una petición web. Se hace aparte.
        threading.Thread(target=_instalar_claude, daemon=True).start()
        raise RuntimeError("Estoy instalando Claude Code en el servidor (1-2 minutos). "
                           "Vuelve a pulsar «Conectar mi cuenta de Claude» dentro de un momento.")
    os.makedirs(CUENTA, exist_ok=True)
    os.chmod(CUENTA, 0o700)
    with _lock:
        if _login["proceso"] and _login["proceso"].poll() is None:
            _login["proceso"].kill()
        maestro, esclavo = pty.openpty()
        proceso = subprocess.Popen([CLAUDE, "auth", "login"], env=_entorno(TERM="dumb", COLUMNS="2000"),
                                   stdin=esclavo, stdout=esclavo, stderr=esclavo, start_new_session=True)
        os.close(esclavo)
        _login.update(proceso=proceso, fd=maestro)
    texto = _leer_pty(maestro, r"Paste code here", 30).replace("\n", "")
    enlace = re.search(r"https://claude\.(?:com|ai)/\S*?oauth/authorize\?\S+?(?=Paste code|$)", texto)
    if not enlace:
        raise RuntimeError("No salió el enlace para conectar tu cuenta. Inténtalo otra vez.")
    return enlace.group(0)


def enviar_codigo(codigo):
    codigo = (codigo or "").strip()
    with _lock:
        proceso, fd = _login["proceso"], _login["fd"]
    if not proceso or proceso.poll() is not None:
        raise RuntimeError("El inicio de sesión caducó. Pulsa «Conectar» otra vez.")
    if not re.fullmatch(r"[A-Za-z0-9_\-#]{10,400}", codigo):
        raise RuntimeError("Ese código no parece completo. Cópialo entero (lleva un # en medio).")
    os.write(fd, (codigo + "\r").encode())
    texto = _leer_pty(fd, r"Login successful|Couldn't log in|error", 45)
    try:
        proceso.wait(timeout=10)
    except subprocess.TimeoutExpired:
        proceso.kill()
    os.close(fd)
    with _lock:
        _login.update(proceso=None, fd=None)
    if "Login successful" not in texto:
        raise RuntimeError("Claude no aceptó el código. Pulsa «Conectar» para sacar uno nuevo "
                           "(cada intento necesita su propio código).")
    return estado()


def desconectar():
    if os.path.exists(CLAUDE) and os.path.isdir(CUENTA):
        subprocess.run([CLAUDE, "auth", "logout"], env=_entorno(), timeout=30, capture_output=True)
    shutil.rmtree(CUENTA, ignore_errors=True)
    return {"conectada": False}


# --- Lista de sesiones de la nube -----------------------------------------------------------

def _credenciales():
    with open(os.path.join(CUENTA, ".credentials.json"), encoding="utf-8") as f:
        token = json.load(f)["claudeAiOauth"]["accessToken"]
    organizacion = None
    try:
        with open(os.path.join(CUENTA, ".claude.json"), encoding="utf-8") as f:
            organizacion = (json.load(f).get("oauthAccount") or {}).get("organizationUuid")
    except (OSError, ValueError):
        pass
    return token, organizacion


def _repositorio(sesion):
    """owner/repo de una sesión, si la API lo da."""
    texto = json.dumps(sesion.get("session_context") or sesion.get("sources") or sesion)
    encontrado = re.search(r"github\.com[/:]([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+?)(?:\.git)?[\"/]", texto)
    return encontrado.group(1) if encontrado else None


def listar_nube():
    token, organizacion = _credenciales()
    cabeceras = {"Authorization": f"Bearer {token}", "anthropic-version": "2023-06-01",
                 "anthropic-beta": "ccr-byoc-2025-07-29", "content-type": "application/json"}
    if organizacion:
        cabeceras["x-organization-uuid"] = organizacion
    peticion = urllib.request.Request(API, headers=cabeceras)
    with urllib.request.urlopen(peticion, timeout=20) as r:
        datos = json.load(r)
    lista = datos.get("data") if isinstance(datos, dict) else datos
    sesiones = []
    for s in lista or []:
        if not isinstance(s, dict) or not s.get("id"):
            continue
        sesiones.append({"id": s["id"], "titulo": s.get("title") or s.get("name") or "(sin título)",
                         "fecha": s.get("updated_at") or s.get("created_at"), "repo": _repositorio(s),
                         "estado": s.get("session_status") or s.get("status")})
    sesiones.sort(key=lambda s: s["fecha"] or "", reverse=True)
    return sesiones


# --- Traer una sesión -------------------------------------------------------------------------

def _carpeta_conversaciones(cwd):
    return re.sub(r"[^A-Za-z0-9]", "-", cwd)


def preparar_proyecto(repo):
    """Carpeta con una copia del repositorio de la sesión (teleport lo exige). Devuelve su ruta."""
    os.makedirs(PROYECTOS, exist_ok=True)
    if not repo:
        carpeta = os.path.join(PROYECTOS, "sin-repositorio")
        os.makedirs(carpeta, exist_ok=True)
        return carpeta
    nombre = repo.split("/")[-1]
    carpeta = os.path.join(PROYECTOS, nombre)
    if os.path.isdir(os.path.join(carpeta, ".git")):
        return carpeta
    url = f"https://github.com/{repo}.git"
    if repo.lower() == REPO_APP.lower() and os.path.isdir(os.path.join(CODIGO_APP, ".git")):
        # Es este mismo servidor (repositorio privado): copiamos el código que Render ya descargó.
        shutil.copytree(CODIGO_APP, carpeta, ignore=shutil.ignore_patterns(".venv", "__pycache__"), dirs_exist_ok=True)
        subprocess.run(["git", "-C", carpeta, "remote", "remove", "origin"], capture_output=True)
        subprocess.run(["git", "-C", carpeta, "remote", "add", "origin", url], capture_output=True)
        return carpeta
    clon = subprocess.run(["git", "clone", "--depth", "50", url, carpeta], env=comun.entorno_usuario(GIT_TERMINAL_PROMPT="0"),
                          capture_output=True, text=True, timeout=300)
    if clon.returncode != 0:
        shutil.rmtree(carpeta, ignore_errors=True)
        raise RuntimeError(f"No pude descargar {repo}: si es privado, este servidor no tiene acceso. "
                           "Ahora mismo solo se pueden traer sesiones de mi-servidor o de repositorios públicos.")
    return carpeta


def _traer(id_nube, repo, titulo):
    carpeta = preparar_proyecto(repo)
    _trabajo["mensaje"] = "Descargando la conversación de la nube…"
    origen = os.path.join(CUENTA, "projects", _carpeta_conversaciones(carpeta))
    antes = set(glob.glob(os.path.join(origen, "*.jsonl")))
    inicio = time.time()
    falsa_ia = f"http://127.0.0.1:{comun.PUERTO_WEB}/claude-free/sin-ia"
    resultado = subprocess.run(
        [CLAUDE, "--teleport", id_nube, "-p", "Sigo esta conversación desde mi servidor con claude-free."],
        env=_entorno(ANTHROPIC_BASE_URL=falsa_ia), cwd=carpeta, capture_output=True, text=True, timeout=240)
    nuevos = [r for r in glob.glob(os.path.join(origen, "*.jsonl"))
              if r not in antes or os.path.getmtime(r) >= inicio - 1]
    if not nuevos:
        pista = re.search(r"from a checkout of (\S+?)\.?\s*$", resultado.stdout + resultado.stderr, re.M)
        if pista and pista.group(1) != repo:
            return _traer(id_nube, pista.group(1), titulo)  # la API no dio el repositorio: reintentar con el bueno
        detalle = ANSI.sub("", (resultado.stderr or resultado.stdout or "").strip())[-400:]
        raise RuntimeError("No se pudo traer la conversación." + (f"\n{detalle}" if detalle else ""))
    archivo = max(nuevos, key=os.path.getmtime)
    destino = os.path.join(CONVERSACIONES, _carpeta_conversaciones(carpeta))
    os.makedirs(destino, exist_ok=True)
    shutil.copy2(archivo, destino)
    return os.path.basename(archivo)[:-6]


def empezar_traer(id_nube, repo=None, titulo=None):
    if not ID_NUBE.match(id_nube or ""):
        raise RuntimeError("Sesión no válida.")
    if repo and not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo):
        repo = None
    with _lock:
        if _trabajo["estado"] == "trayendo":
            raise RuntimeError("Ya estoy trayendo otra sesión. Espera a que termine.")
        _trabajo.update(estado="trayendo", mensaje="Preparando…", sesion=None, titulo=titulo)

    def tarea():
        try:
            _instalar_claude()
            sesion = _traer(id_nube, repo, titulo)
            _trabajo.update(estado="hecho", mensaje="¡Lista! Ya puedes seguirla con IAs gratis.", sesion=sesion)
        except Exception as e:
            _trabajo.update(estado="error", mensaje=str(e))

    threading.Thread(target=tarea, daemon=True, name="claude-nube").start()


def estado_traer():
    return dict(_trabajo)


def asegurar_carpeta(cwd):
    """Antes de seguir una conversación traída: si su copia del proyecto se borró (reinicio), rehacerla."""
    if not cwd or os.path.isdir(cwd) or not cwd.startswith(PROYECTOS + os.sep):
        return
    nombre = os.path.basename(cwd)
    try:
        if nombre == REPO_APP.split("/")[-1]:
            preparar_proyecto(REPO_APP)
    except Exception as e:
        print(f"[claude-nube] no se pudo rehacer {cwd}: {e}", flush=True)
    os.makedirs(cwd, exist_ok=True)
