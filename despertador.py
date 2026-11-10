"""Mantiene la app despierta en Render (plan gratuito).

Render apaga la app tras 15 minutos sin visitas. Este hilo visita la propia
web pública cada 10 minutos para que eso no pase.
"""
import os
import threading
import time
import urllib.request

URL = os.environ.get("RENDER_EXTERNAL_URL", "").rstrip("/")  # Render la pone sola
MINUTOS = int(os.environ.get("DESPERTADOR_MINUTOS", "10"))


def _bucle():
    while True:
        time.sleep(MINUTOS * 60)
        try:
            with urllib.request.urlopen(f"{URL}/estado", timeout=30) as r:
                print(f"[despertador] visita a {URL}/estado -> {r.status}", flush=True)
        except Exception as e:
            print(f"[despertador] fallo al visitar {URL}/estado: {e}", flush=True)


def arrancar():
    if URL:  # solo en Render, no en tu ordenador
        threading.Thread(target=_bucle, daemon=True, name="despertador").start()
