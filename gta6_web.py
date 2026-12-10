"""Mapa público de GTA 6 (/gta6): secretos y easter eggs + comentarios sin registro.

Comentarios en ~/mi-espacio/gta6/comentarios.json (almacen.py lo guarda en GitHub).
"""
import json
import os
import threading
import time
import uuid

from flask import Blueprint, Response, jsonify, request, send_file

import comun

bp = Blueprint("gta6_web", __name__)
BASE = os.path.dirname(os.path.abspath(__file__))
PAGINA = os.path.join(BASE, "paginas", "gta6_mapa.html")
CARPETA = os.path.join(comun.ESPACIO, "gta6")
ARCHIVO = os.path.join(CARPETA, "comentarios.json")
URL = os.environ.get("GTA6_URL", "https://mi-servidor-clba.onrender.com/gta6")
_cerrojo = threading.Lock()
_ultimos = {}  # ip -> hora del último comentario
MAX_TOTAL = 5000
PROHIBIDO = ("http://", "https://", "www.", "<script")


def _leer():
    try:
        with open(ARCHIVO, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return []


def _guardar(datos):
    os.makedirs(CARPETA, exist_ok=True)
    tmp = ARCHIVO + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(datos, f, ensure_ascii=False)
    os.replace(tmp, ARCHIVO)


@bp.route("/gta6")
@bp.route("/gta6/")
def pagina():
    r = send_file(PAGINA, mimetype="text/html", max_age=300)
    return r


@bp.route("/gta6/api/comentarios")
def comentarios():
    lugar = request.args.get("lugar", "")
    datos = _leer()
    if lugar:
        datos = [c for c in datos if c.get("lugar") == lugar]
    return jsonify(datos[-300:])


@bp.route("/gta6/api/comentarios", methods=["POST"])
def comentar():
    d = request.get_json(silent=True) or {}
    if d.get("web"):  # campo trampa para robots
        return jsonify(ok=True)
    nombre = str(d.get("nombre", "")).strip()[:30] or "Anónimo"
    texto = str(d.get("texto", "")).strip()[:600]
    lugar = str(d.get("lugar", "general"))[:40]
    if len(texto) < 2:
        return jsonify(error="Escribe algo."), 400
    if any(p in texto.lower() for p in PROHIBIDO):
        return jsonify(error="No se permiten enlaces."), 400
    ip = (request.headers.get("X-Forwarded-For", request.remote_addr or "").split(",")[0]).strip()
    ahora = time.time()
    if ahora - _ultimos.get(ip, 0) < 20:
        return jsonify(error="Espera unos segundos."), 429
    _ultimos[ip] = ahora
    nuevo = {"id": uuid.uuid4().hex[:10], "nombre": nombre, "texto": texto, "lugar": lugar,
             "fecha": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    with _cerrojo:
        datos = _leer()
        datos.append(nuevo)
        _guardar(datos[-MAX_TOTAL:])
    return jsonify(nuevo)


@bp.route("/robots.txt")
def robots():
    return Response(f"User-agent: *\nAllow: /gta6\nDisallow: /panel\nDisallow: /p/\n"
                    f"Sitemap: {URL.rsplit('/gta6', 1)[0]}/sitemap.xml\n", mimetype="text/plain")


@bp.route("/sitemap.xml")
def sitemap():
    return Response('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
                    f"<url><loc>{URL}</loc><changefreq>daily</changefreq><priority>1.0</priority></url></urlset>",
                    mimetype="application/xml")


@bp.route("/ads.txt")
def ads_txt():
    # Poner ADSENSE_PUB=pub-XXXXXXXX en Render cuando AdSense lo dé.
    pub = os.environ.get("ADSENSE_PUB", "")
    return Response(f"google.com, {pub}, DIRECT, f08c47fec0942fa0\n" if pub else "", mimetype="text/plain")
