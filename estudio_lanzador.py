"""Arranca el Estudio Ritmo (estudio/servidor.py) en su propio puerto y lo vigila.

Se ve en https://<tu-web>/p/8200/ (cambia el puerto con la variable ESTUDIO_PUERTO).
La primera vez se marca como privado (pide tu contraseña); puedes hacerlo público en el panel.
"""
import os
import socket
import subprocess
import sys
import threading
import time

import comun
import proxy

PUERTO = int(os.environ.get("ESTUDIO_PUERTO", "8200"))
SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "estudio", "servidor.py")
MARCA = os.path.join(comun.CONFIG, "estudio_configurado")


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
    entorno["TERMINAL_HOME"] = comun.ESPACIO
    with open(os.path.join(logs, "estudio.log"), "a") as salida:
        subprocess.Popen([sys.executable, SCRIPT, str(PUERTO)], stdout=salida, stderr=subprocess.STDOUT,
                         stdin=subprocess.DEVNULL, start_new_session=True, env=entorno,
                         cwd=os.path.dirname(SCRIPT))


def _vigilar():
    time.sleep(3)
    while True:
        try:
            if not _escucha():
                _lanzar()
        except Exception as e:  # nunca tumbar el servidor principal
            print(f"[estudio] no se pudo arrancar: {e}", flush=True)
        time.sleep(30)


def arrancar():
    try:
        if not os.path.exists(MARCA):
            proxy.fijar_privado(PUERTO, True)
            os.makedirs(comun.CONFIG, exist_ok=True)
            open(MARCA, "w").close()
    except OSError:
        pass
    threading.Thread(target=_vigilar, daemon=True, name="estudio").start()
