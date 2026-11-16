"""Estudio Ritmo: estudio de música en el navegador (servidor propio en otro puerto).

Sirve la web del estudio y guarda proyectos y muestras de audio en
~/mi-espacio/estudio (esa carpeta se copia sola a GitHub).

    python3 estudio/servidor.py 8200   ->   https://<tu-web>/p/8200/
"""
import json
import os
import re
import secrets
import sys
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote, urlparse

AQUI = os.path.dirname(os.path.abspath(__file__))
ESTATICO = os.path.join(AQUI, "static")
DATOS = os.environ.get("ESTUDIO_DATOS") or os.path.join(
    os.environ.get("TERMINAL_HOME", os.path.expanduser("~/mi-espacio")), "estudio")
PROYECTOS = os.path.join(DATOS, "proyectos")
MUESTRAS = os.path.join(DATOS, "muestras")
MAX_PROYECTO = 5 * 1024 * 1024
MAX_MUESTRA = 15 * 1024 * 1024
TIPOS_AUDIO = {".wav": "audio/wav", ".mp3": "audio/mpeg", ".ogg": "audio/ogg", ".flac": "audio/flac",
               ".m4a": "audio/mp4", ".webm": "audio/webm"}


def _nombre_valido(nombre):
    nombre = nombre.strip()
    if not nombre or len(nombre) > 80 or not re.fullmatch(r"[\w .\-()áéíóúñüÁÉÍÓÚÑÜ]+", nombre) or nombre.startswith("."):
        return None
    return nombre


class Manejador(SimpleHTTPRequestHandler):
    server_version = "EstudioRitmo/1.0"

    def __init__(self, *a, **kw):
        super().__init__(*a, directory=ESTATICO, **kw)

    def log_message(self, formato, *args):
        sys.stderr.write("[estudio] " + (formato % args) + "\n")

    def end_headers(self):
        self.send_header("X-Content-Type-Options", "nosniff")
        if self.path.split("?")[0].endswith((".html", ".js", ".css", "/")):
            self.send_header("Cache-Control", "no-cache")
        super().end_headers()

    # --- utilidades ---
    def _json(self, datos, codigo=200):
        cuerpo = json.dumps(datos, ensure_ascii=False).encode()
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(cuerpo)))
        self.end_headers()
        self.wfile.write(cuerpo)

    def _cuerpo(self, limite):
        largo = int(self.headers.get("Content-Length") or 0)
        if largo <= 0 or largo > limite:
            return None
        return self.rfile.read(largo)

    def _ruta(self):
        return unquote(urlparse(self.path).path)

    # --- GET ---
    def do_GET(self):
        ruta = self._ruta()
        if ruta == "/api/proyectos":
            os.makedirs(PROYECTOS, exist_ok=True)
            lista = []
            for f in os.listdir(PROYECTOS):
                if f.endswith(".json"):
                    p = os.path.join(PROYECTOS, f)
                    lista.append({"nombre": f[:-5], "modificado": int(os.path.getmtime(p))})
            lista.sort(key=lambda x: -x["modificado"])
            return self._json(lista)
        if ruta.startswith("/api/proyectos/"):
            nombre = _nombre_valido(ruta[len("/api/proyectos/"):])
            p = nombre and os.path.join(PROYECTOS, nombre + ".json")
            if not p or not os.path.isfile(p):
                return self._json({"error": "No existe ese proyecto"}, 404)
            with open(p, "rb") as f:
                datos = f.read()
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(datos)))
            self.end_headers()
            return self.wfile.write(datos)
        if ruta.startswith("/muestras/"):
            ident = ruta[len("/muestras/"):]
            ext = os.path.splitext(ident)[1].lower()
            if not re.fullmatch(r"[a-f0-9]{16}\.[a-z0-9]{2,5}", ident) or ext not in TIPOS_AUDIO:
                return self._json({"error": "Muestra no válida"}, 404)
            p = os.path.join(MUESTRAS, ident)
            if not os.path.isfile(p):
                return self._json({"error": "No existe esa muestra"}, 404)
            with open(p, "rb") as f:
                datos = f.read()
            self.send_response(200)
            self.send_header("Content-Type", TIPOS_AUDIO[ext])
            self.send_header("Content-Length", str(len(datos)))
            self.send_header("Cache-Control", "max-age=31536000, immutable")
            self.end_headers()
            return self.wfile.write(datos)
        if ruta.startswith("/api/"):
            return self._json({"error": "No encontrado"}, 404)
        return super().do_GET()

    # --- PUT / POST / DELETE ---
    def do_PUT(self):
        ruta = self._ruta()
        if not ruta.startswith("/api/proyectos/"):
            return self._json({"error": "No encontrado"}, 404)
        nombre = _nombre_valido(ruta[len("/api/proyectos/"):])
        if not nombre:
            return self._json({"error": "Nombre no válido (letras, números, espacios, - _ . ( ))"}, 400)
        cuerpo = self._cuerpo(MAX_PROYECTO)
        if cuerpo is None:
            return self._json({"error": "Proyecto vacío o demasiado grande (máx. 5 MB)"}, 413)
        try:
            datos = json.loads(cuerpo)
            if not isinstance(datos, dict):
                raise ValueError
        except ValueError:
            return self._json({"error": "El proyecto no es JSON válido"}, 400)
        os.makedirs(PROYECTOS, exist_ok=True)
        destino = os.path.join(PROYECTOS, nombre + ".json")
        tmp = destino + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(datos, f, ensure_ascii=False, separators=(",", ":"))
        os.replace(tmp, destino)
        return self._json({"ok": True, "nombre": nombre})

    def do_POST(self):
        if self._ruta() != "/api/muestras":
            return self._json({"error": "No encontrado"}, 404)
        original = unquote(self.headers.get("X-Nombre", "muestra.wav"))
        ext = os.path.splitext(original)[1].lower()
        if ext not in TIPOS_AUDIO:
            return self._json({"error": "Formato no admitido (wav, mp3, ogg, flac, m4a, webm)"}, 400)
        cuerpo = self._cuerpo(MAX_MUESTRA)
        if cuerpo is None:
            return self._json({"error": "Archivo vacío o demasiado grande (máx. 15 MB)"}, 413)
        os.makedirs(MUESTRAS, exist_ok=True)
        ident = secrets.token_hex(8) + ext
        with open(os.path.join(MUESTRAS, ident), "wb") as f:
            f.write(cuerpo)
        return self._json({"ok": True, "id": ident, "url": "muestras/" + ident})

    def do_DELETE(self):
        ruta = self._ruta()
        if not ruta.startswith("/api/proyectos/"):
            return self._json({"error": "No encontrado"}, 404)
        nombre = _nombre_valido(ruta[len("/api/proyectos/"):])
        p = nombre and os.path.join(PROYECTOS, nombre + ".json")
        if not p or not os.path.isfile(p):
            return self._json({"error": "No existe ese proyecto"}, 404)
        os.remove(p)
        return self._json({"ok": True})


def main():
    puerto = int(sys.argv[1]) if len(sys.argv) > 1 else int(os.environ.get("ESTUDIO_PUERTO", "8200"))
    os.makedirs(PROYECTOS, exist_ok=True)
    os.makedirs(MUESTRAS, exist_ok=True)
    servidor = ThreadingHTTPServer(("127.0.0.1" if os.environ.get("RENDER") else "0.0.0.0", puerto), Manejador)
    print(f"[estudio] Estudio Ritmo escuchando en el puerto {puerto} (datos en {DATOS})", flush=True)
    servidor.serve_forever()


if __name__ == "__main__":
    main()
