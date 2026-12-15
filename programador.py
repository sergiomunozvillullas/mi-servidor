"""Reloj propio de las tareas de YouTube (las lanza este servidor, no el reloj de GitHub).

El reloj gratuito de GitHub («schedule») se retrasa horas o se salta ejecuciones cuando va saturado: en noviembre de
2026 las subidas «cada hora» salían 1-2 veces al día. Este hilo mira la hora (UTC) cada 30 s y, al llegar cada cita,
lanza el flujo con la API de GitHub (workflow_dispatch). Los flujos ya no tienen «schedule» para no ir dobles.
"""
import threading
import time
from datetime import datetime, timezone

# (minuto, horas UTC o None = todas, días de la semana o None = todos, flujo, entradas)
CITAS = [
    (23, None, None, "youtube.yml", {}),                                        # subidas y estadísticas del canal 1
    (7, (0, 4, 8, 12, 16, 20), None, "noticias.yml", {}),                      # El Mundo en 4 Horas
    (37, (16,), (6,), "noticias.yml", {"semanal": "true"}),                    # domingo 17:37 Madrid: resumen semanal
    (17, (7, 14), None, "aviacion.yml", {}),                                   # Caja Negra: 08:17 y 15:17 Madrid
    (23, None, None, "animacion.yml", {}),                                      # subidas y estadísticas de Trazo Vivo
]
ultimo = {}      # (flujo, entradas) -> "AAAA-MM-DD HH:MM" de la última vez que se lanzó (para no repetir)
historial = []   # últimas ejecuciones, para verlas en /estado


def _ya_lanzado(vc, flujo):
    """¿Ya hay una ejecución de ese flujo de hace menos de 5 min? (al reiniciar el servidor, el viejo y el nuevo
    coinciden unos segundos y se lanzaba dos veces la misma tanda)."""
    try:
        runs = vc._gh("GET", f"/actions/workflows/{flujo}/runs?per_page=3&event=workflow_dispatch", timeout=20).json().get("workflow_runs", [])
        ahora = datetime.now(timezone.utc)
        return any((ahora - datetime.fromisoformat(r["created_at"].replace("Z", "+00:00"))).total_seconds() < 300 for r in runs)
    except Exception:
        return False


def _lanzar(flujo, entradas):
    import videoclip_web as vc
    if not entradas and _ya_lanzado(vc, flujo):
        print(f"[programador] {flujo}: ya lanzado hace un momento, no lo repito", flush=True)
        return True
    try:
        r = vc._gh("POST", f"/actions/workflows/{flujo}/dispatches", timeout=30,
                   json={"ref": "main", **({"inputs": entradas} if entradas else {})})
        ok = r.status_code == 204
        texto = "ok" if ok else f"{r.status_code} {' '.join(r.text.split())[:200]}"
    except Exception as e:  # sin red un momento: se apunta y se sigue
        ok, texto = False, str(e)[:150]
    historial.append({"t": datetime.now(timezone.utc).isoformat(timespec="seconds"), "flujo": flujo, "resultado": texto})
    del historial[:-30]
    print(f"[programador] {flujo} {entradas or ''} -> {texto}", flush=True)
    return ok


def _lanzar_con_reintentos(flujo, entradas):
    """Si GitHub falla un momento (p. ej. 403 por límite de peticiones), lo intenta otra vez: el 09/12 se perdió una subida."""
    for espera in (0, 60, 180, 600):
        time.sleep(espera)
        if _lanzar(flujo, entradas):
            return


def _bucle():
    while True:
        ahora = datetime.now(timezone.utc)
        marca = ahora.strftime("%Y-%m-%d %H:%M")
        for minuto, horas, dias, flujo, entradas in CITAS:
            if ahora.minute != minuto or (horas and ahora.hour not in horas) or (dias and ahora.weekday() not in dias):
                continue
            clave = (flujo, tuple(sorted(entradas.items())))
            if ultimo.get(clave) == marca:
                continue
            # el resumen del domingo sustituye a la tanda normal de esa misma hora (no hay a las 16:37, así que no chocan)
            ultimo[clave] = marca
            threading.Thread(target=_lanzar_con_reintentos, args=(flujo, entradas), daemon=True).start()
        time.sleep(30)


def arrancar():
    import os
    if os.environ.get("RENDER_EXTERNAL_URL"):  # solo en Render
        threading.Thread(target=_bucle, daemon=True, name="programador").start()
