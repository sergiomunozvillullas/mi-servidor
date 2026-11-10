"""Tarea automática de ejemplo.

GitHub Actions la ejecuta sola según el horario de
.github/workflows/tarea-automatica.yml. Cambia este archivo
para que haga lo que tú quieras.
"""
import os
from datetime import datetime, timezone

import requests

URL_APP = os.environ.get("URL_APP", "").rstrip("/")


def main():
    print("Tarea ejecutada a las", datetime.now(timezone.utc).isoformat(), "(UTC)")

    if not URL_APP:
        print("Aún no hay URL_APP configurada: me salto la comprobación de la app.")
        return

    r = requests.get(f"{URL_APP}/estado", timeout=90)
    print("Estado de la app:", r.status_code, r.json())
    r.raise_for_status()


if __name__ == "__main__":
    main()
