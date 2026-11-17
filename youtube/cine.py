#!/usr/bin/env python3
"""Cine: app para ver los vídeos generados, ordenados por carpetas, ANTES de subir nada.

    python cine.py                    # lee youtube/output/ de este ordenador (puerto 8300)
    python cine.py --puerto 9000

En el servidor de Render (lo arranca cine_lanzador.py) lee los vídeos de la rama «videos»
del repositorio de GitHub, porque Render no guarda archivos grandes entre reinicios.
Variables: CINE_REPO (usuario/repo), CINE_TOKEN (token de GitHub), CINE_RAMA (por defecto «videos»).

Solo usa la biblioteca estándar de Python. No sube nada a YouTube.
"""

import argparse
import json
import mimetypes
import os
import re
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

AQUI = Path(__file__).resolve().parent
SALIDA = AQUI / "output"
PAGINA = AQUI / "cine.html"
FORMATOS = ("shorts", "largos")

CARPETAS = [
    {"id": "curiosidades", "nombre": "Curiosidades", "icono": "💡", "color": "#ff9f0a"},
    {"id": "ciencia", "nombre": "Ciencia", "icono": "🔬", "color": "#0a84ff"},
    {"id": "espacio", "nombre": "Espacio", "icono": "🪐", "color": "#5e5ce6"},
    {"id": "animales", "nombre": "Animales", "icono": "🐙", "color": "#30d158"},
    {"id": "misterio", "nombre": "Misterio", "icono": "🕵️", "color": "#8e8e93"},
    {"id": "terror", "nombre": "Terror", "icono": "👻", "color": "#ff375f"},
    {"id": "historia", "nombre": "Historia", "icono": "🏛️", "color": "#bf8a4c"},
    {"id": "aventura", "nombre": "Aventura", "icono": "🧭", "color": "#64d2ff"},
]

REPO = os.environ.get("CINE_REPO", "")
TOKEN = os.environ.get("CINE_TOKEN", "")
RAMA = os.environ.get("CINE_RAMA", "videos")
CACHE = Path(os.environ.get("CINE_CACHE", "/tmp/cine-cache"))
DESDE_GITHUB = bool(REPO)


# ------------------------------------------------------------------ origen: este ordenador

def _ficha_desde_txt(txt):
    m = re.search(r"TÍTULO:\n(.+)", txt)
    d = re.search(r"DESCRIPCIÓN:\n(.*?)\n\n", txt, re.S)
    return {"titulo": (m.group(1) if m else "").replace(" #Shorts", ""), "descripcion": d.group(1) if d else ""}


def _completar(meta, formato, nombre, fecha):
    meta.setdefault("titulo", nombre)
    meta.setdefault("carpeta", "curiosidades")
    meta["carpeta"] = str(meta["carpeta"]).lower()
    meta["formato"] = "short" if formato == "shorts" else "largo"
    meta["video"] = f"archivo/{formato}/{nombre}.mp4"
    meta.setdefault("creado", fecha)
    return meta


def videos_locales():
    lista = []
    for formato in FORMATOS:
        d = SALIDA / formato
        if not d.exists():
            continue
        for mp4 in d.glob("*.mp4"):
            js, txt, jpg = mp4.with_suffix(".json"), mp4.with_suffix(".txt"), mp4.with_suffix(".jpg")
            if js.exists():
                meta = json.loads(js.read_text(encoding="utf-8"))
            elif txt.exists():
                meta = _ficha_desde_txt(txt.read_text(encoding="utf-8"))
            else:
                meta = {}
            fecha = time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(mp4.stat().st_mtime))
            meta = _completar(meta, formato, mp4.stem, fecha)
            meta["miniatura"] = f"archivo/{formato}/{mp4.stem}.jpg" if jpg.exists() else ""
            meta["ficha"] = f"archivo/{formato}/{mp4.stem}.txt" if txt.exists() else ""
            meta["mb"] = round(mp4.stat().st_size / 1e6, 1)
            lista.append(meta)
    return lista


def archivo_local(formato, nombre):
    f = (SALIDA / formato / nombre).resolve()
    return f if SALIDA.resolve() in f.parents and f.is_file() else None


# ------------------------------------------------------------------ origen: GitHub (Render)

_arbol = {"t": 0, "datos": None, "error": ""}
_arbol_lock = threading.Lock()
_descargas = {}
_descargas_lock = threading.Lock()


def _gh(ruta, crudo=False, timeout=60):
    cab = {"Accept": "application/vnd.github.raw" if crudo else "application/vnd.github+json",
           "User-Agent": "cine-mi-servidor"}
    if TOKEN:
        cab["Authorization"] = f"Bearer {TOKEN}"
    req = urllib.request.Request(f"https://api.github.com/repos/{REPO}{ruta}", headers=cab)
    return urllib.request.urlopen(req, timeout=timeout)


def arbol():
    """{ruta: {sha, size}} de la rama de vídeos (se refresca cada 60 s)."""
    with _arbol_lock:
        if _arbol["datos"] is not None and time.time() - _arbol["t"] < 60:
            return _arbol["datos"]
        try:
            with _gh(f"/git/trees/{RAMA}?recursive=1") as r:
                datos = {e["path"]: {"sha": e["sha"], "size": e.get("size", 0)}
                         for e in json.load(r).get("tree", []) if e.get("type") == "blob"}
            _arbol.update(t=time.time(), datos=datos, error="")
        except urllib.error.HTTPError as e:
            _arbol.update(t=time.time(), datos=_arbol["datos"] or {},
                          error="Todavía no hay vídeos publicados." if e.code == 404 else f"GitHub respondió {e.code}.")
        except Exception as e:  # sin red, etc.: seguimos con lo último que supimos
            _arbol.update(t=time.time(), datos=_arbol["datos"] or {}, error=f"No pude leer GitHub: {e}")
        return _arbol["datos"]


def descargar(ruta):
    """Copia local (en caché por su sha) de un archivo de la rama de vídeos."""
    info = arbol().get(ruta)
    if not info:
        return None
    destino = CACHE / f"{info['sha']}{Path(ruta).suffix}"
    if destino.exists():
        return destino
    with _descargas_lock:
        cerrojo = _descargas.setdefault(ruta, threading.Lock())
    with cerrojo:
        if destino.exists():
            return destino
        CACHE.mkdir(parents=True, exist_ok=True)
        parcial = destino.with_suffix(destino.suffix + ".part")
        with _gh(f"/contents/{ruta}?ref={RAMA}", crudo=True, timeout=300) as r, open(parcial, "wb") as f:
            while True:
                trozo = r.read(1 << 16)
                if not trozo:
                    break
                f.write(trozo)
        parcial.replace(destino)
    return destino


def videos_github():
    t = arbol()
    lista = []
    for ruta, info in t.items():
        partes = ruta.split("/")
        if len(partes) != 2 or partes[0] not in FORMATOS or not ruta.endswith(".json"):
            continue
        formato, nombre = partes[0], partes[1][:-5]
        base = f"{formato}/{nombre}"
        try:
            meta = json.loads(descargar(f"{base}.json").read_text(encoding="utf-8"))
        except Exception:
            meta = {}
        hay_mp4 = f"{base}.mp4" in t
        if not hay_mp4 and not meta.get("youtube_url"):
            continue  # ficha suelta sin vídeo ni enlace
        meta = _completar(meta, formato, nombre, "")
        if not hay_mp4:
            meta["video"] = ""  # ya borrado del almacenamiento: se ve en YouTube
        meta["miniatura"] = f"archivo/{base}.jpg" if f"{base}.jpg" in t else ""
        meta["ficha"] = f"archivo/{base}.txt" if f"{base}.txt" in t else ""
        meta["mb"] = round(t[f"{base}.mp4"]["size"] / 1e6, 1) if hay_mp4 else 0
        lista.append(meta)
    return lista


# ------------------------------------------------------------------ servidor web

class Manejador(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        ruta = unquote(urlparse(self.path).path)
        if ruta in ("/", "/index.html"):
            return self.enviar(200, "text/html; charset=utf-8", PAGINA.read_bytes())
        if ruta == "/api/videos":
            lista = videos_github() if DESDE_GITHUB else videos_locales()
            lista.sort(key=lambda v: v.get("creado", ""), reverse=True)
            ids = {c["id"] for c in CARPETAS}
            extra = [{"id": c, "nombre": c.capitalize(), "icono": "📁", "color": "#8e8e93"}
                     for c in sorted({v["carpeta"] for v in lista} - ids)]
            cuerpo = {"carpetas": CARPETAS + extra, "videos": lista,
                      "origen": "github" if DESDE_GITHUB else "local",
                      "aviso": _arbol["error"] if DESDE_GITHUB else ""}
            return self.enviar(200, "application/json; charset=utf-8",
                               json.dumps(cuerpo, ensure_ascii=False).encode("utf-8"))
        m = re.fullmatch(r"/archivo/(shorts|largos)/([\w.-]+\.(mp4|jpg|txt|json))", ruta)
        if m:
            formato, nombre = m.group(1), m.group(2)
            try:
                f = descargar(f"{formato}/{nombre}") if DESDE_GITHUB else archivo_local(formato, nombre)
            except Exception as e:
                return self.enviar(502, "text/plain; charset=utf-8", f"No pude traer el archivo: {e}".encode())
            if f:
                return self.archivo(f, nombre)
        self.enviar(404, "text/plain; charset=utf-8", "No encontrado".encode())

    def enviar(self, codigo, tipo, cuerpo):
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(cuerpo)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(cuerpo)

    def archivo(self, f, nombre):
        """Sirve el archivo admitiendo «Range» (para adelantar y retroceder en el vídeo)."""
        tam = f.stat().st_size
        tipo = mimetypes.guess_type(nombre)[0] or "application/octet-stream"
        if tipo.startswith("text/"):
            tipo += "; charset=utf-8"
        ini, fin, codigo = 0, tam - 1, 200
        m = re.match(r"bytes=(\d*)-(\d*)", self.headers.get("Range", ""))
        if m and tam:
            if m.group(1):
                ini = int(m.group(1))
                fin = int(m.group(2)) if m.group(2) else tam - 1
            else:
                ini = max(0, tam - int(m.group(2) or 0))
            fin = min(fin, tam - 1)
            codigo = 206
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(fin - ini + 1))
        self.send_header("Cache-Control", "private, max-age=3600")
        if codigo == 206:
            self.send_header("Content-Range", f"bytes {ini}-{fin}/{tam}")
        self.end_headers()
        if self.command == "HEAD":
            return
        try:
            with open(f, "rb") as fh:
                fh.seek(ini)
                resto = fin - ini + 1
                while resto > 0:
                    trozo = fh.read(min(1 << 16, resto))
                    if not trozo:
                        break
                    self.wfile.write(trozo)
                    resto -= len(trozo)
        except (BrokenPipeError, ConnectionResetError):
            pass


def main():
    ap = argparse.ArgumentParser(description="Cine: ver los vídeos generados por carpetas.")
    ap.add_argument("puerto_pos", nargs="?", type=int, help=argparse.SUPPRESS)
    ap.add_argument("--puerto", type=int, default=8300)
    args = ap.parse_args()
    puerto = args.puerto_pos or args.puerto
    srv = ThreadingHTTPServer(("0.0.0.0", puerto), Manejador)
    origen = f"GitHub {REPO} (rama {RAMA})" if DESDE_GITHUB else str(SALIDA)
    print(f"Cine en http://localhost:{puerto}  ·  vídeos de: {origen}", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
