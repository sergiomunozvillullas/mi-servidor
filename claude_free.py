"""claude-free: Claude Code con IAs gratuitas (FreeLLMAPI) cuando se acaba el plan de Claude.

Al arrancar el servidor copia el comando `claude_free/claude-free` a ~/.local/bin para que
puedas escribir `claude-free` en la terminal. No arranca nada más: FreeLLMAPI solo se enciende
mientras usas claude-free y se apaga al salir (así no gasta memoria el resto del tiempo).

Su puerto (3001) es SIEMPRE privado: nunca se publica en /p/3001/ ni sale en el panel.
"""
import os
import shutil

import comun

PUERTO = int(os.environ.get("FREELLMAPI_PUERTO", "3001"))
ORIGEN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "claude_free", "claude-free")
DESTINO = os.path.join(comun.ESPACIO, ".local", "bin", "claude-free")


def arrancar():
    try:
        os.makedirs(os.path.dirname(DESTINO), exist_ok=True)
        shutil.copyfile(ORIGEN, DESTINO)
        os.chmod(DESTINO, 0o755)
    except Exception as e:  # nunca tumbar el servidor principal
        print(f"[claude-free] no se pudo instalar el comando: {e}", flush=True)
