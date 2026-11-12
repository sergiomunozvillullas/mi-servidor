"""Publica las apps que arranques dentro del servidor.

Render solo deja abrir UN puerto al exterior, así que este módulo hace de
"recepcionista": si tu app escucha en el puerto 8000 dentro del servidor,
la verás en https://<tu-web>/p/8000/

Además puedes elegir una "app principal" en el panel, que se verá
directamente en https://<tu-web>/
"""
import os
import shutil
import signal
import time

import requests
from flask import Response, request

import comun

SALTO = {"connection", "keep-alive", "proxy-authenticate", "proxy-authorization", "te",
         "trailers", "transfer-encoding", "upgrade", "content-encoding", "content-length", "host"}
ARCHIVO_PRINCIPAL = os.path.join(comun.CONFIG, "app_principal")
_http = requests.Session()


def _escuchando():
    """{inodo del socket: puerto} de todo lo que escucha dentro del servidor."""
    inodos = {}
    for fichero in ("/proc/net/tcp", "/proc/net/tcp6"):
        try:
            with open(fichero) as f:
                next(f)
                for linea in f:
                    partes = linea.split()
                    if partes[3] == "0A":  # LISTEN
                        inodos[partes[9]] = int(partes[1].rsplit(":", 1)[1], 16)
        except (OSError, IndexError, StopIteration):
            pass
    return inodos


def _leer(ruta, binario=False):
    try:
        with open(ruta, "rb") as f:
            datos = f.read()
        return datos if binario else datos.decode(errors="replace")
    except OSError:
        return b"" if binario else ""


def _es_tuyo(pid):
    """Tus programas (los de la terminal y arranque.sh) tienen tu carpeta como HOME; los de Render, no."""
    return f"HOME={comun.ESPACIO}".encode() in _leer(f"/proc/{pid}/environ", True).split(b"\0")


def _cwd(pid):
    try:
        return os.readlink(f"/proc/{pid}/cwd")
    except OSError:
        return ""


def _padre(pid):
    try:
        return int(_leer(f"/proc/{pid}/stat").rsplit(")", 1)[1].split()[1])
    except (IndexError, ValueError):
        return 0


def apps():
    """Solo TUS apps: [{puerto, pid, carpeta, nombre}] (se ocultan los procesos internos de Render)."""
    inodos = _escuchando()
    duenos = {}
    for pid in filter(str.isdigit, os.listdir("/proc")):
        try:
            fds = os.listdir(f"/proc/{pid}/fd")
        except OSError:
            continue
        for fd in fds:
            try:
                destino = os.readlink(f"/proc/{pid}/fd/{fd}")
            except OSError:
                continue
            if destino.startswith("socket:["):
                inodo = destino[8:-1]
                if inodo in inodos:
                    duenos.setdefault(inodos[inodo], int(pid))
    lista = []
    for puerto, pid in sorted(duenos.items()):
        if puerto == comun.PUERTO_WEB or puerto < 1024 or not _es_tuyo(pid):
            continue
        carpeta = _cwd(pid)
        if carpeta.startswith(comun.ESPACIO + "/"):
            nombre = os.path.relpath(carpeta, comun.ESPACIO).split("/")[0]
        else:
            nombre = os.path.basename(_leer(f"/proc/{pid}/cmdline").split("\0")[0]) or f"app {puerto}"
        lista.append({"puerto": puerto, "pid": pid, "carpeta": carpeta, "nombre": nombre})
    return lista


def puertos_abiertos():
    """Puertos de tus apps (sin los internos de Render)."""
    return [a["puerto"] for a in apps()]


def borrar_app(puerto):
    """Para la app del puerto, la quita de ~/arranque.sh y borra su carpeta. Devuelve un texto para el panel."""
    app = next((a for a in apps() if a["puerto"] == puerto), None)
    if not app:
        return f"No hay ninguna app tuya en el puerto {puerto}."
    # parar el proceso y los que lo vuelven a lanzar (p. ej. un iniciar.sh con un bucle), si son de la misma carpeta
    victimas, pid = [app["pid"]], _padre(app["pid"])
    for _ in range(4):
        if pid <= 1 or not _es_tuyo(pid) or _cwd(pid) != app["carpeta"] or app["carpeta"] == comun.ESPACIO:
            break
        victimas.append(pid)
        pid = _padre(pid)
    for sen in (signal.SIGTERM, signal.SIGKILL):
        for v in reversed(victimas):  # primero el que lo relanza
            try:
                os.kill(v, sen)
            except OSError:
                pass
        time.sleep(1)
    texto = f"Parada la app «{app['nombre']}» del puerto {puerto}"
    # quitarla del arranque y borrar su carpeta (solo si es una carpeta propia dentro de la tuya)
    if app["carpeta"].startswith(comun.ESPACIO + "/"):
        raiz = os.path.join(comun.ESPACIO, app["nombre"])
        arranque = os.path.join(comun.ESPACIO, "arranque.sh")
        if os.path.exists(arranque):
            lineas = open(arranque).read().splitlines(keepends=True)
            quedan = [l for l in lineas if f"~/{app['nombre']}" not in l and raiz not in l]
            if len(quedan) != len(lineas):
                with open(arranque, "w") as f:
                    f.writelines(quedan)
                texto += ", quitada del arranque"
        shutil.rmtree(raiz, ignore_errors=True)
        texto += f" y borrada su carpeta {app['nombre']}"
    fijar_privado(puerto, False)
    if puerto_principal() == puerto:
        fijar_puerto_principal(None)
    return texto + "."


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
