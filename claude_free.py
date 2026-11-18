"""claude-free: Claude Code con IAs gratuitas (FreeLLMAPI) cuando se acaba el plan de Claude.

El comando `claude-free` se usa directamente desde el código (carpeta `claude_free/`, que
comun.entorno_usuario pone la primera del PATH de la terminal), así siempre es la versión actual.
FreeLLMAPI solo se enciende mientras usas claude-free y se apaga al salir.

Su puerto (3001) es SIEMPRE privado: nunca se publica en /p/3001/ ni sale en el panel.
"""
import os
import threading
import time

import comun

PUERTO = int(os.environ.get("FREELLMAPI_PUERTO", "3001"))
CARPETA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "claude_free")
COMANDO = os.path.join(CARPETA, "claude-free")
# Copia antigua que instalaban versiones anteriores en tu carpeta (se guardaba en GitHub y tapaba la nueva).
COPIA_ANTIGUA = os.path.join(comun.ESPACIO, ".local", "bin", "claude-free")


def _limpiar():
    time.sleep(120)  # después de que almacen.py recupere tu carpeta desde GitHub
    try:
        if os.path.exists(COPIA_ANTIGUA):
            os.remove(COPIA_ANTIGUA)
            print("[claude-free] quitada la copia antigua de ~/.local/bin/claude-free", flush=True)
    except OSError as e:
        print(f"[claude-free] no se pudo quitar la copia antigua: {e}", flush=True)


def arrancar():
    threading.Thread(target=_limpiar, daemon=True, name="claude-free").start()
