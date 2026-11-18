"""Interfaz web de claude-free (/claude-free): Claude Code con IAs gratuitas, con pantalla tipo app.

- La página (paginas/claude_free.html) lista tus conversaciones y habla por WebSocket con /claude-free/ws.
- Cada mensaje lanza `claude -p … --resume <conversación>` (Claude Code sin pantalla) y va enviando
  a la página lo que hace: texto, herramientas que usa y sus resultados.
- Las conversaciones son las mismas que las de `claude-free` en la terminal (~/.servidor/claude-free,
  se guardan en GitHub con tu carpeta).
- FreeLLMAPI se enciende al escribir y se apaga solo tras 15 minutos sin usar la web
  (si no lo está usando también una terminal).
"""
import json
import os
import queue
import re
import subprocess
import threading
import time

from flask import Blueprint, jsonify, request, send_file

import almacen
import claude_free
import claude_nube
import comun
import terminal

bp = Blueprint("claude_free_web", __name__)

PAGINA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "paginas", "claude_free.html")
CONVERSACIONES = os.path.join(comun.CONFIG, "claude-free", "projects")
MARCA_WEB = os.path.join(comun.ESPACIO, ".cache", "claude-free", "usos", "web")
APAGAR_TRAS_MIN = 15
ID_VALIDO = re.compile(r"^[0-9a-fA-F-]{8,64}$")

_lock = threading.Lock()
_estado = {"ocupado": False, "ultimo_uso": 0.0, "vigilando": False}


# --- Conversaciones guardadas ------------------------------------------------------------

def _archivos():
    if not os.path.isdir(CONVERSACIONES):
        return []
    rutas = []
    for carpeta in os.listdir(CONVERSACIONES):
        ruta_carpeta = os.path.join(CONVERSACIONES, carpeta)
        if os.path.isdir(ruta_carpeta):
            rutas += [os.path.join(ruta_carpeta, f) for f in os.listdir(ruta_carpeta) if f.endswith(".jsonl")]
    return rutas


def _texto_usuario(contenido):
    """Texto que escribió el usuario (None si es un mensaje interno de Claude Code)."""
    if isinstance(contenido, list):
        partes = [c.get("text", "") for c in contenido if isinstance(c, dict) and c.get("type") == "text"]
        contenido = "\n".join(partes) if partes else None
    if not isinstance(contenido, str) or not contenido.strip():
        return None
    if contenido.lstrip().startswith(("<command", "<local-command", "<system-reminder", "Caveat:")):
        return None
    return contenido


def _leer_lineas(ruta, maximo=None):
    lineas = []
    try:
        with open(ruta, encoding="utf-8", errors="replace") as f:
            for i, linea in enumerate(f):
                if maximo and i >= maximo:
                    break
                try:
                    lineas.append(json.loads(linea))
                except ValueError:
                    pass
    except OSError:
        pass
    return lineas


def _resumen_herramienta(nombre, entrada):
    entrada = entrada if isinstance(entrada, dict) else {}
    for clave in ("command", "file_path", "path", "pattern", "url", "query", "description", "prompt"):
        if entrada.get(clave):
            return str(entrada[clave])[:300]
    return json.dumps(entrada, ensure_ascii=False)[:300] if entrada else ""


def _texto_resultado(contenido):
    if isinstance(contenido, list):
        contenido = "\n".join(c.get("text", "") for c in contenido if isinstance(c, dict))
    return str(contenido or "")[:4000]


def listar():
    sesiones = []
    for ruta in _archivos():
        titulo, cwd = None, None
        for d in _leer_lineas(ruta, maximo=400):
            cwd = cwd or d.get("cwd")
            if d.get("type") == "summary" and d.get("summary"):
                titulo = d["summary"]
            if not titulo and d.get("type") == "user" and not d.get("isMeta"):
                titulo = _texto_usuario((d.get("message") or {}).get("content"))
        if not titulo:
            continue
        sesiones.append({"id": os.path.basename(ruta)[:-6], "titulo": titulo.strip().splitlines()[0][:90],
                         "fecha": os.path.getmtime(ruta), "cwd": cwd,
                         "nube": bool(cwd and cwd.startswith(claude_nube.PROYECTOS))})
    sesiones.sort(key=lambda s: s["fecha"], reverse=True)
    return sesiones[:80]


def _ruta_sesion(sesion_id):
    if not ID_VALIDO.match(sesion_id or ""):
        return None
    for ruta in _archivos():
        if os.path.basename(ruta) == f"{sesion_id}.jsonl":
            return ruta
    return None


def mensajes(sesion_id):
    ruta = _ruta_sesion(sesion_id)
    if not ruta:
        return None
    salida = []
    for d in _leer_lineas(ruta):
        tipo, contenido = d.get("type"), (d.get("message") or {}).get("content")
        if tipo == "user" and not d.get("isMeta"):
            if isinstance(contenido, list) and any(isinstance(c, dict) and c.get("type") == "tool_result" for c in contenido):
                for c in contenido:
                    if isinstance(c, dict) and c.get("type") == "tool_result":
                        salida.append({"tipo": "resultado", "texto": _texto_resultado(c.get("content")),
                                       "error": bool(c.get("is_error"))})
            else:
                texto = _texto_usuario(contenido)
                if texto:
                    salida.append({"tipo": "usuario", "texto": texto})
        elif tipo == "assistant" and isinstance(contenido, list):
            for c in contenido:
                if not isinstance(c, dict):
                    continue
                if c.get("type") == "text" and c.get("text", "").strip():
                    salida.append({"tipo": "texto", "texto": c["text"]})
                elif c.get("type") == "tool_use":
                    salida.append({"tipo": "herramienta", "nombre": c.get("name", ""),
                                   "detalle": _resumen_herramienta(c.get("name"), c.get("input"))})
    return salida[-400:]


# --- Encender / apagar FreeLLMAPI ----------------------------------------------------------

def _comando():
    return claude_free.COMANDO


def _liberar():
    try:
        subprocess.run(["bash", _comando(), "--liberar"], env=comun.entorno_usuario(), timeout=30,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception as e:
        print(f"[claude-free web] no se pudo liberar: {e}", flush=True)


def _vigilar():
    """Apaga FreeLLMAPI cuando la web lleva un rato sin usarse (si ninguna terminal lo usa)."""
    while True:
        time.sleep(60)
        with _lock:
            inactivo = (not _estado["ocupado"] and _estado["ultimo_uso"]
                        and time.time() - _estado["ultimo_uso"] > APAGAR_TRAS_MIN * 60)
            if inactivo:
                _estado["ultimo_uso"] = 0.0
        if inactivo and os.path.exists(MARCA_WEB):
            _liberar()


def _empezar_a_vigilar():
    with _lock:
        if _estado["vigilando"]:
            return
        _estado["vigilando"] = True
    threading.Thread(target=_vigilar, daemon=True, name="claude-free-web").start()


def _preparar(enviar):
    """Ejecuta `claude-free --entorno`: descarga/instala si hace falta, enciende FreeLLMAPI y
    devuelve cómo lanzar Claude Code. Los avisos del comando se van enseñando en la página."""
    proceso = subprocess.Popen(["bash", _comando(), "--entorno"], env=comun.entorno_usuario(), cwd=comun.ESPACIO,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

    def avisos():
        for linea in proceso.stderr:
            linea = re.sub(r"\x1b\[[0-9;]*m", "", linea).replace("[claude-free]", "").strip()
            if linea:
                enviar({"tipo": "estado", "texto": linea})

    hilo = threading.Thread(target=avisos, daemon=True)
    hilo.start()
    salida = proceso.stdout.read()  # los avisos (stderr) los lee solo el hilo de arriba
    proceso.wait(timeout=600)
    hilo.join(timeout=5)
    if proceso.returncode != 0:
        raise RuntimeError("No se pudo preparar claude-free (mira los avisos de arriba).")
    return json.loads(salida.strip().splitlines()[-1])


# --- Conversación en vivo ------------------------------------------------------------------

def _traducir(evento):
    """Convierte un evento de `claude --output-format stream-json` en algo sencillo para la página."""
    tipo = evento.get("type")
    if tipo == "system" and evento.get("subtype") == "init":
        return [{"tipo": "inicio", "sesion": evento.get("session_id")}]
    contenido = (evento.get("message") or {}).get("content")
    if tipo == "assistant" and isinstance(contenido, list):
        salida = []
        for c in contenido:
            if c.get("type") == "text" and c.get("text", "").strip():
                salida.append({"tipo": "texto", "texto": c["text"]})
            elif c.get("type") == "tool_use":
                salida.append({"tipo": "herramienta", "nombre": c.get("name", ""),
                               "detalle": _resumen_herramienta(c.get("name"), c.get("input"))})
        return salida
    if tipo == "user" and isinstance(contenido, list):
        return [{"tipo": "resultado", "texto": _texto_resultado(c.get("content")), "error": bool(c.get("is_error"))}
                for c in contenido if isinstance(c, dict) and c.get("type") == "tool_result"]
    if tipo == "result":
        error = evento.get("subtype") != "success" or evento.get("is_error")
        return [{"tipo": "fin", "sesion": evento.get("session_id"), "error": bool(error),
                 "texto": (evento.get("result") or "") if error else ""}]
    return []


def _conversar(ws, peticion):
    enviar = lambda datos: ws.send(json.dumps(datos, ensure_ascii=False))
    texto = (peticion.get("texto") or "").strip()
    sesion = peticion.get("sesion") or None
    if not texto:
        return
    if sesion and not ID_VALIDO.match(sesion):
        enviar({"tipo": "error", "texto": "Conversación no válida."})
        return

    enviar({"tipo": "estado", "texto": "Preparando las IAs gratuitas…"})
    entorno_claude = _preparar(enviar)
    entorno = comun.entorno_usuario(**entorno_claude["env"])
    entorno.pop("ANTHROPIC_API_KEY", None)
    permisos = (["--dangerously-skip-permissions"] if peticion.get("modo") == "total"
                else ["--permission-mode", "acceptEdits"])
    orden = [entorno_claude["claude"], "-p", texto, "--output-format", "stream-json", "--verbose", *permisos]
    carpeta = comun.ESPACIO
    ruta = _ruta_sesion(sesion) if sesion else None
    if ruta:
        orden += ["--resume", sesion]
        # Claude Code busca la conversación según la carpeta: las traídas de la nube viven en la de su proyecto.
        cwd = next((d.get("cwd") for d in _leer_lineas(ruta, maximo=50) if d.get("cwd")), None)
        claude_nube.asegurar_carpeta(cwd)
        if cwd and os.path.isdir(cwd):
            carpeta = cwd

    enviar({"tipo": "estado", "texto": "Pensando…"})
    proceso = subprocess.Popen(orden, env=entorno, cwd=carpeta, stdin=subprocess.DEVNULL,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True)
    cola = queue.Queue()

    def leer():
        for linea in proceso.stdout:
            cola.put(linea)
        cola.put(None)

    threading.Thread(target=leer, daemon=True).start()
    terminado, parado, fin_enviado = False, False, False
    while not terminado:
        try:
            linea = cola.get(timeout=0.3)
        except queue.Empty:
            linea = ""
        if linea is None:
            terminado = True
        elif linea:
            try:
                for datos in _traducir(json.loads(linea)):
                    fin_enviado = fin_enviado or datos["tipo"] == "fin"
                    enviar(datos)
            except ValueError:
                pass
        try:
            mensaje = ws.receive(timeout=0)
        except Exception:
            mensaje = None
        if mensaje and json.loads(mensaje).get("parar") and proceso.poll() is None:
            proceso.terminate()
            parado = True
    proceso.wait(timeout=30)
    if parado:
        enviar({"tipo": "fin", "parado": True})
    elif not fin_enviado:
        error = (proceso.stderr.read() or "").strip().splitlines()
        error = [e for e in error if "recognize the model" not in e and "unrecognized_model" not in e]
        enviar({"tipo": "fin", "error": proceso.returncode != 0,
                "texto": "\n".join(error[-6:]) or "Claude Code se cerró con un error." if proceso.returncode else ""})


@terminal.sock.route("/claude-free/ws", bp=bp)
def conversacion_ws(ws):
    if not comun.conectado():
        ws.close()
        return
    _empezar_a_vigilar()
    while True:
        mensaje = ws.receive()
        if mensaje is None:
            break
        peticion = json.loads(mensaje)
        if peticion.get("parar"):
            continue
        with _lock:
            if _estado["ocupado"]:
                ws.send(json.dumps({"tipo": "error", "texto": "Ya hay una respuesta en marcha. Espera a que termine."}))
                continue
            _estado["ocupado"] = True
        try:
            _conversar(ws, peticion)
        except Exception as e:
            try:
                ws.send(json.dumps({"tipo": "fin", "error": True, "texto": str(e)}, ensure_ascii=False))
            except Exception:
                break
        finally:
            with _lock:
                _estado["ocupado"] = False
                _estado["ultimo_uso"] = time.time()
            try:  # guardar ya la conversación en GitHub (si no, espera al guardado de cada 5 min)
                almacen.pedir_guardado()
            except Exception:
                pass


# --- Página y API --------------------------------------------------------------------------

@bp.route("/claude-free")
@comun.requiere_login
def pagina():
    return send_file(PAGINA, mimetype="text/html", max_age=0)


@bp.route("/claude-free/api/sesiones")
@comun.requiere_login
def api_sesiones():
    return jsonify(listar())


@bp.route("/claude-free/api/sesion/<sesion_id>")
@comun.requiere_login
def api_sesion(sesion_id):
    datos = mensajes(sesion_id)
    return (jsonify(datos), 200) if datos is not None else (jsonify({"error": "No existe"}), 404)


@bp.route("/claude-free/api/sesion/<sesion_id>", methods=["DELETE"])
@comun.requiere_login
def api_borrar(sesion_id):
    ruta = _ruta_sesion(sesion_id)
    if not ruta:
        return jsonify({"error": "No existe"}), 404
    os.remove(ruta)
    return jsonify({"ok": True})


@bp.route("/claude-free/api/estado")
@comun.requiere_login
def api_estado():
    encendido = False
    try:
        import urllib.request
        with urllib.request.urlopen(f"http://127.0.0.1:{claude_free.PUERTO}/api/ping", timeout=2) as r:
            encendido = r.status == 200
    except Exception:
        pass
    return jsonify({"claves": bool(os.environ.get("GOOGLE_AI_KEY") or os.environ.get("OPENROUTER_API_KEY")),
                    "encendido": encendido, "ocupado": _estado["ocupado"]})


@bp.route("/claude-free/api/apagar", methods=["POST"])
@comun.requiere_login
def api_apagar():
    with _lock:
        _estado["ultimo_uso"] = 0.0
    _liberar()
    return jsonify({"ok": True})


# --- Traer sesiones de la nube (claude_nube.py) ----------------------------------------------

def _respuesta(funcion, *args):
    try:
        return jsonify(funcion(*args))
    except Exception as e:
        return jsonify({"error": str(e) or "Algo falló."}), 400


@bp.route("/claude-free/api/nube/estado")
@comun.requiere_login
def api_nube_estado():
    return _respuesta(claude_nube.estado)


@bp.route("/claude-free/api/nube/conectar", methods=["POST"])
@comun.requiere_login
def api_nube_conectar():
    return _respuesta(lambda: {"enlace": claude_nube.empezar_login()})


@bp.route("/claude-free/api/nube/codigo", methods=["POST"])
@comun.requiere_login
def api_nube_codigo():
    return _respuesta(claude_nube.enviar_codigo, (request.get_json(silent=True) or {}).get("codigo"))


@bp.route("/claude-free/api/nube/desconectar", methods=["POST"])
@comun.requiere_login
def api_nube_desconectar():
    return _respuesta(claude_nube.desconectar)


@bp.route("/claude-free/api/nube/sesiones")
@comun.requiere_login
def api_nube_sesiones():
    return _respuesta(claude_nube.listar_nube)


@bp.route("/claude-free/api/nube/traer", methods=["GET", "POST"])
@comun.requiere_login
def api_nube_traer():
    if request.method == "GET":
        return jsonify(claude_nube.estado_traer())
    datos = request.get_json(silent=True) or {}
    return _respuesta(lambda: claude_nube.empezar_traer(datos.get("id"), datos.get("repo"), datos.get("titulo"))
                      or {"ok": True})


@bp.route("/claude-free/sin-ia", defaults={"ruta": ""}, methods=["GET", "POST"])
@bp.route("/claude-free/sin-ia/<path:ruta>", methods=["GET", "POST"])
def sin_ia(ruta):
    """IA falsa para traer sesiones: responde "no" al instante, así Claude Code guarda la conversación
    sin enviar nada a Anthropic (no gasta plan). Solo para el propio servidor."""
    if request.remote_addr not in ("127.0.0.1", "::1"):
        return jsonify({"error": "No encontrado"}), 404
    return jsonify({"type": "error", "error": {"type": "invalid_request_error",
                                               "message": "claude-free: solo se está trayendo la conversación"}}), 400
