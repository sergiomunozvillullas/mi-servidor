"""Avisa a tu servidor de cómo va el vídeo (para la barra de carga de /videoclip).

Solo usa la librería estándar, así funciona incluso antes de instalar nada.
Uso desde la terminal:  python videoclip/progreso.py <carpeta> <porcentaje> "<texto>" [fin]
"""
import json
import os
import sys
import threading
import time
import urllib.request

_cfg = {"url": None, "clave": None}
_ultimo = {"t": 0.0, "pct": 0.0}


def configurar(carpeta):
    try:
        cfg = json.load(open(os.path.join(carpeta, "config.json"), encoding="utf-8"))
    except (OSError, ValueError):
        cfg = {}
    _cfg.update(url=cfg.get("url_progreso"), clave=cfg.get("clave_progreso"))


def _enviar(datos):
    try:
        req = urllib.request.Request(_cfg["url"], data=json.dumps(datos).encode(), method="POST",
                                     headers={"Content-Type": "application/json"})
        urllib.request.urlopen(req, timeout=10).read()
    except Exception as e:  # noqa: BLE001 - la barra es un extra: nunca debe parar el vídeo
        print(f"[progreso] no pude avisar al servidor: {e}", flush=True)


def informar(pct, texto, forzar=False, **extra):
    """pct de 0 a 100. Envía como mucho un aviso cada 3 s (salvo forzar=True, que además espera)."""
    pct = max(_ultimo["pct"], min(100.0, float(pct)))  # la barra nunca va hacia atrás
    _ultimo["pct"] = pct
    if not _cfg["url"]:
        return
    ahora = time.time()
    if not forzar and ahora - _ultimo["t"] < 3:
        return
    _ultimo["t"] = ahora
    datos = {"clave": _cfg["clave"], "pct": round(pct, 1), "texto": texto, **extra}
    if forzar:
        _enviar(datos)
    else:
        threading.Thread(target=_enviar, args=(datos,), daemon=True).start()


def actual():
    return _ultimo["pct"]


def tramo(desde, hasta, fraccion, texto):
    """Informa de un punto dentro de un tramo de la barra (p. ej. el render va de 55 % a 94 %)."""
    informar(desde + (hasta - desde) * max(0.0, min(1.0, fraccion)), texto)


if __name__ == "__main__":
    configurar(sys.argv[1])
    fin = len(sys.argv) > 4 and sys.argv[4] == "fin"
    informar(float(sys.argv[2]), sys.argv[3], forzar=True, **({"fin": True, "ok": False} if fin else {}))
