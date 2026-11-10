"""Guarda tu carpeta ~/mi-espacio en GitHub y la recupera al arrancar.

- Al arrancar: descarga lo guardado (rama "datos" del repositorio) y lo deja
  todo como estaba. Después ejecuta ~/mi-espacio/arranque.sh si existe.
- Cada GUARDADO_MINUTOS (5 por defecto) y al apagarse: sube los cambios.

La rama "datos" guarda solo la última versión (no acumula historial), así el
repositorio no crece sin parar. Archivos de más de 95 MB no se guardan
(GitHub no los admite).
"""
import atexit
import base64
import os
import subprocess
import threading
import time
from datetime import datetime, timezone

import comun

TOKEN = os.environ.get("GITHUB_TOKEN", "")
REPO = os.environ.get("DATOS_REPO") or os.environ.get("RENDER_GIT_REPO_SLUG", "")
RAMA = os.environ.get("DATOS_RAMA", "datos")
MINUTOS = int(os.environ.get("GUARDADO_MINUTOS", "5"))
LIMITE_MB = 95
GIT_DIR = os.path.join(os.path.dirname(comun.ESPACIO.rstrip("/")), ".mi-espacio-git")
URL = f"https://github.com/{REPO}.git"
IGNORAR = [".cache/", "__pycache__/", "*.pyc", ".servidor/logs/"]

estado = {"activo": False, "restaurado": False, "ultimo_guardado": None,
          "ultimo_error": None, "base": None, "mensaje": "Arrancando…"}
_lock = threading.Lock()


def _ahora():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _git(*args, auth=False, check=True, timeout=900):
    cmd = ["git", f"--git-dir={GIT_DIR}", f"--work-tree={comun.ESPACIO}",
           "-c", "user.name=mi-servidor", "-c", "user.email=mi-servidor@localhost",
           "-c", "core.quotepath=off"]
    if auth:
        b64 = base64.b64encode(f"x-access-token:{TOKEN}".encode()).decode()
        cmd += ["-c", f"http.extraHeader=Authorization: Basic {b64}"]
    r = subprocess.run(cmd + list(args), capture_output=True, text=True, timeout=timeout,
                       env={**os.environ, "GIT_TERMINAL_PROMPT": "0"})
    if check and r.returncode != 0:
        raise RuntimeError(f"git {args[0]}: {(r.stderr or r.stdout).strip()[:300]}")
    return r


def _sha_remoto():
    r = _git("ls-remote", URL, f"refs/heads/{RAMA}", auth=True)
    return r.stdout.split()[0] if r.stdout.strip() else None


def _escribir_exclusiones():
    grandes = []
    for raiz, dirs, archivos in os.walk(comun.ESPACIO):
        dirs[:] = [d for d in dirs if d not in (".cache", ".git")]
        for a in archivos:
            ruta = os.path.join(raiz, a)
            try:
                if os.path.getsize(ruta) > LIMITE_MB * 1024 * 1024:
                    grandes.append("/" + os.path.relpath(ruta, comun.ESPACIO))
            except OSError:
                pass
    os.makedirs(os.path.join(GIT_DIR, "info"), exist_ok=True)
    with open(os.path.join(GIT_DIR, "info", "exclude"), "w") as f:
        f.write("\n".join(IGNORAR + grandes) + "\n")
    return grandes


def restaurar():
    os.makedirs(comun.ESPACIO, exist_ok=True)
    if not TOKEN or not REPO:
        estado["mensaje"] = "Guardado desactivado: falta GITHUB_TOKEN en Render."
        return
    try:
        if not os.path.isdir(GIT_DIR):
            _git("init", "-q", "-b", RAMA)
        sha = _sha_remoto()
        if sha:
            _git("fetch", "-q", "--depth=1", URL, f"refs/heads/{RAMA}", auth=True)
            _git("reset", "-q", "--hard", "FETCH_HEAD")
            estado["base"] = sha
            estado["mensaje"] = "Carpeta recuperada de GitHub."
        else:
            estado["mensaje"] = "Primera vez: aún no había nada guardado."
        estado["restaurado"] = True
        estado["activo"] = True  # solo guardamos si la recuperación fue bien
    except Exception as e:
        # Si no pudimos leer lo guardado, NO guardamos: así nunca se pisa con una carpeta vacía.
        estado["ultimo_error"] = f"{_ahora()} al recuperar: {e}"
        estado["mensaje"] = "No se pudo recuperar la carpeta; el guardado queda en pausa."


def guardar(motivo="automático"):
    with _lock:
        if not estado["activo"]:
            return False
        try:
            _escribir_exclusiones()
            _git("add", "-A")
            hay_cambios = bool(_git("status", "--porcelain").stdout.strip())
            remoto = _sha_remoto()
            if remoto and remoto != estado["base"] and not hay_cambios:
                # Otra copia del servidor (la de antes de publicar) guardó algo después: lo adoptamos.
                _git("fetch", "-q", "--depth=1", URL, f"refs/heads/{RAMA}", auth=True)
                _git("reset", "-q", "--hard", "FETCH_HEAD")
                estado["base"] = remoto
                return True
            if not hay_cambios:
                return True
            tiene_head = _git("rev-parse", "--verify", "-q", "HEAD", check=False).returncode == 0
            mensaje = f"Guardado {motivo} {_ahora()}"
            if tiene_head:
                _git("commit", "-q", "--amend", "-m", mensaje)
            else:
                _git("commit", "-q", "-m", mensaje)
            _git("push", "-q", "--force", URL, f"HEAD:refs/heads/{RAMA}", auth=True)
            estado["base"] = _git("rev-parse", "HEAD").stdout.strip()
            estado["ultimo_guardado"] = _ahora()
            estado["ultimo_error"] = None
            print(f"[almacen] guardado ({motivo})", flush=True)
            return True
        except Exception as e:
            estado["ultimo_error"] = f"{_ahora()}: {e}"
            print(f"[almacen] error al guardar: {e}", flush=True)
            return False


def _arranque_usuario():
    """Ejecuta ~/mi-espacio/arranque.sh una vez por arranque del servidor."""
    script = os.path.join(comun.ESPACIO, "arranque.sh")
    marca = "/tmp/mi-servidor-arranque.hecho"
    if not os.path.exists(script):
        with open(script, "w") as f:
            f.write("#!/bin/bash\n"
                    "# Todo lo que pongas aquí se ejecuta solo cada vez que el servidor arranca.\n"
                    "# Ejemplo: arrancar tu web en el puerto 8000 y verla en /p/8000/\n"
                    "#   cd ~/mi-app && python3 -m http.server 8000 &\n")
        return
    if os.path.exists(marca):
        return
    open(marca, "w").close()
    logs = os.path.join(comun.CONFIG, "logs")
    os.makedirs(logs, exist_ok=True)
    salida = open(os.path.join(logs, "arranque.log"), "a")
    salida.write(f"\n=== Arranque {_ahora()} ===\n")
    salida.flush()
    subprocess.Popen(["bash", script], cwd=comun.ESPACIO, stdout=salida, stderr=subprocess.STDOUT,
                     stdin=subprocess.DEVNULL, start_new_session=True, env=comun.entorno_usuario())


def _bucle():
    restaurar()
    try:
        _arranque_usuario()
    except Exception as e:
        print(f"[almacen] error en arranque.sh: {e}", flush=True)
    time.sleep(60)
    while True:
        if not estado["activo"] and TOKEN and REPO:
            restaurar()  # reintenta si la recuperación falló (p. ej. un corte de red)
        guardar()
        time.sleep(MINUTOS * 60)


def arrancar():
    threading.Thread(target=_bucle, daemon=True, name="almacen").start()
    atexit.register(lambda: guardar("al apagar"))
