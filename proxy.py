"""Publica las apps que arranques dentro del servidor.

Render solo deja abrir UN puerto al exterior, así que este módulo hace de
"recepcionista": si tu app escucha en el puerto 8000 dentro del servidor,
la verás en https://<tu-web>/p/8000/

Además puedes elegir una "app principal" en el panel, que se verá
directamente en https://<tu-web>/
"""
import os

import requests
from flask import Response, request

import comun

SALTO = {"connection", "keep-alive", "proxy-authenticate", "proxy-authorization", "te",
         "trailers", "transfer-encoding", "upgrade", "content-encoding", "content-length", "host"}
ARCHIVO_PRINCIPAL = os.path.join(comun.CONFIG, "app_principal")
_http = requests.Session()


def puertos_abiertos():
    """Puertos en los que hay algo escuchando dentro del servidor."""
    puertos = set()
    for fichero in ("/proc/net/tcp", "/proc/net/tcp6"):
        try:
            with open(fichero) as f:
                next(f)
                for linea in f:
                    partes = linea.split()
                    if partes[3] == "0A":  # LISTEN
                        puertos.add(int(partes[1].rsplit(":", 1)[1], 16))
        except OSError:
            pass
    return sorted(p for p in puertos if p != comun.PUERTO_WEB and p >= 1024)


def puerto_principal():
    try:
        with open(ARCHIVO_PRINCIPAL) as f:
            return int(f.read().strip())
    except (OSError, ValueError):
        return None


def fijar_puerto_principal(puerto):
    os.makedirs(comun.CONFIG, exist_ok=True)
    if puerto:
        with open(ARCHIVO_PRINCIPAL, "w") as f:
            f.write(str(puerto))
    elif os.path.exists(ARCHIVO_PRINCIPAL):
        os.remove(ARCHIVO_PRINCIPAL)


ARCHIVO_PRIVADOS = os.path.join(comun.CONFIG, "privados")


def puertos_privados():
    """Puertos que solo se pueden abrir tras poner la contraseña."""
    try:
        with open(ARCHIVO_PRIVADOS) as f:
            return {int(x) for x in f.read().split() if x.isdigit()}
    except OSError:
        return set()


def fijar_privado(puerto, privado):
    actuales = puertos_privados()
    actuales = actuales | {puerto} if privado else actuales - {puerto}
    os.makedirs(comun.CONFIG, exist_ok=True)
    with open(ARCHIVO_PRIVADOS, "w") as f:
        f.write("\n".join(str(p) for p in sorted(actuales)) + "\n")


def puerto_valido(puerto):
    return 1024 <= puerto <= 65535 and puerto != comun.PUERTO_WEB


def reenviar(puerto, ruta, prefijo=""):
    if not puerto_valido(puerto):
        return Response("Puerto no permitido.", 400)
    url = f"http://127.0.0.1:{puerto}/{ruta}"
    if request.query_string:
        url += "?" + request.query_string.decode("latin-1")

    cabeceras = {k: v for k, v in request.headers if k.lower() not in SALTO}
    # Nuestra cookie de sesión no se le pasa a tus apps.
    galletas = [c for c in request.headers.get("Cookie", "").split(";")
                if c.strip() and not c.strip().startswith("mi_servidor_sesion=")]
    cabeceras.pop("Cookie", None)
    if galletas:
        cabeceras["Cookie"] = ";".join(galletas)
    cabeceras.update({"X-Forwarded-Host": request.host, "X-Forwarded-Proto": "https",
                      "X-Forwarded-For": comun.ip_cliente()})
    if prefijo:
        cabeceras["X-Forwarded-Prefix"] = prefijo

    try:
        r = _http.request(request.method, url, headers=cabeceras, data=request.get_data(),
                          stream=True, allow_redirects=False, timeout=(5, 300))
    except requests.ConnectionError:
        return Response(
            f"<!doctype html><meta charset=utf-8>{comun.ESTILO}<main><div class=card>"
            f"<h2>No hay nada funcionando en el puerto {puerto}</h2>"
            f"<p class=muted>Arranca tu app en la <a href=/terminal>terminal</a> escuchando en el "
            f"puerto {puerto}, por ejemplo:</p><code>python3 -m http.server {puerto}</code>"
            f"</div></main>", 502)

    respuesta = []
    for k, v in r.raw.headers.items():
        if k.lower() in SALTO:
            continue
        if k.lower() == "location" and prefijo:
            for base in (f"http://127.0.0.1:{puerto}", f"http://localhost:{puerto}"):
                if v.startswith(base):
                    v = v[len(base):] or "/"
            if v.startswith("/") and not v.startswith(prefijo + "/"):
                v = prefijo + v
        respuesta.append((k, v))
    return Response(r.iter_content(65536), status=r.status_code, headers=respuesta)
