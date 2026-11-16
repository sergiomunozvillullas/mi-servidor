"""Arranca «Cine» (youtube/cine.py) en su propio puerto y lo vigila.

Se ve en https://<tu-web>/p/8300/ (cambia el puerto con la variable CINE_PUERTO).
Muestra los vídeos de YouTube guardados en la rama «videos» del repositorio, por carpetas.
Es privado (pide tu contraseña) salvo que lo hagas público con el candado del panel.
"""
import os
import socket
import subprocess
import sys
import threading
import time

import almacen
import comun

PUERTO = int(os.environ.get("CINE_PUERTO", "8300"))
SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "youtube", "cine.py")
ARCHIVO_PUBLICO = os.path.join(comun.CONFIG, "cine_publico")


def _escucha():
    try:
        with socket.create_connection(("127.0.0.1", PUERTO), timeout=1):
            return True
    except OSError:
        return False


def _lanzar():
    logs = os.path.join(comun.CONFIG, "logs")
    os.makedirs(logs, exist_ok=True)
    entorno = {k: v for k, v in os.environ.items() if k not in comun.SECRETOS}
    # Solo para leer la rama «videos» del repositorio (es código del servidor, no un programa tuyo).
    entorno.update(CINE_REPO=almacen.REPO, CINE_TOKEN=almacen.TOKEN, TERMINAL_HOME=comun.ESPACIO)
    with open(os.path.join(logs, "cine.log"), "a") as salida:
        subprocess.Popen([sys.executable, SCRIPT, str(PUERTO)], stdout=salida, stderr=subprocess.STDOUT,
                         stdin=subprocess.DEVNULL, start_new_session=True, env=entorno,
                         cwd=os.path.dirname(SCRIPT))


def es_privado():
    """Privado salvo que lo hagas público desde el panel (crea el archivo ~/.servidor/cine_publico)."""
    return not os.path.exists(ARCHIVO_PUBLICO)


def fijar_publico(publico):
    os.makedirs(comun.CONFIG, exist_ok=True)
    if publico:
        open(ARCHIVO_PUBLICO, "w").close()
    elif os.path.exists(ARCHIVO_PUBLICO):
        os.remove(ARCHIVO_PUBLICO)


def _vigilar():
    time.sleep(4)
    while True:
        try:
            if almacen.REPO and not _escucha():
                _lanzar()
        except Exception as e:  # nunca tumbar el servidor principal
            print(f"[cine] no se pudo arrancar: {e}", flush=True)
        time.sleep(30)


def arrancar():
    threading.Thread(target=_vigilar, daemon=True, name="cine").start()
