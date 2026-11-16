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

import almacen
import comun
import proxy

PUERTO = int(os.environ.get("ESTUDIO_PUERTO", "8200"))
SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "estudio", "servidor.py")
MARCA = os.path.join(comun.CONFIG, "estudio_privado_v2")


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


def _configurar_privado():
    """La primera vez deja el estudio privado. Se hace DESPUÉS de recuperar la carpeta de GitHub,
    porque la recuperación sobrescribe los ajustes del panel."""
    if os.path.exists(MARCA):
        return
    proxy.fijar_privado(PUERTO, True)
    open(MARCA, "w").close()


def _vigilar():
    inicio = time.time()
    configurado = False
    while True:
        if not configurado:
            e = almacen.leer_estado()
            # esperar a que termine la recuperación (o a que se sepa que no la habrá)
            if e.get("restaurado") or e.get("ultimo_error") or "desactivado" in e.get("mensaje", "") \
                    or time.time() - inicio > 300:
                try:
                    _configurar_privado()
                    configurado = True
                except OSError as ex:
                    print(f"[estudio] no se pudo marcar como privado: {ex}", flush=True)
        try:
            if not _escucha():
                _lanzar()
        except Exception as e:  # nunca tumbar el servidor principal
            print(f"[estudio] no se pudo arrancar: {e}", flush=True)
        time.sleep(30 if configurado else 3)


def arrancar():
    threading.Thread(target=_vigilar, daemon=True, name="estudio").start()
