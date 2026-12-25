"""Página «YouTube automático» (/youtube): conectar el canal una vez, ver la cola y pausar las subidas.

- Conectar: pegas el Client ID y el Client secret de tu proyecto de Google Cloud, autorizas con tu cuenta de
  YouTube y el permiso (refresh token) se guarda cifrado en los secretos de GitHub, que es donde se sube.
  Nada de eso se queda en este servidor.
- La subida la hace GitHub Actions (.github/workflows/youtube.yml + youtube/subir.py) con los vídeos de la rama
  «videos» (cola.json). Aquí solo se ve el estado y se puede pausar.
"""
import base64
import html
import json
import os
import re
import secrets
import threading
import time
from datetime import datetime, timedelta
from urllib.parse import quote, urlencode
from zoneinfo import ZoneInfo

import requests
from flask import Blueprint, Response, jsonify, redirect, request, send_file

import comun
import videoclip_web as vc

bp = Blueprint("youtube_web", __name__)
RAMA = "videos"
# Los canales: cada uno con su rama de datos, su llave de YouTube (secreto de GitHub) y su flujo de GitHub Actions
CANALES = {
    "1": {"rama": "videos", "secreto": "YT_REFRESH_TOKEN", "nombre": "Universo Curioso ES", "flujo": "youtube.yml",
          "logo": "/youtube/logo?canal=1", "ritmo": "10 al día"},
    "2": {"rama": "noticias", "secreto": "YT2_REFRESH_TOKEN", "nombre": "El Mundo en 4 Horas", "flujo": "noticias.yml",
          "logo": "/youtube/logo?canal=2", "ritmo": "cada 4 horas"},
    "3": {"rama": "aviacion", "secreto": "YT3_REFRESH_TOKEN", "nombre": "Caja Negra", "flujo": "aviacion.yml",
          "logo": "/youtube/logo?canal=3", "ritmo": "8 al día"},
    "4": {"rama": "animacion", "secreto": "YT4_REFRESH_TOKEN", "nombre": "Trazo Vivo", "flujo": "animacion.yml",
          "logo": "/youtube/logo?canal=4", "ritmo": "1 al día"},
}


_host = os.environ.get("RENDER_EXTERNAL_URL", "https://mi-servidor-clba.onrender.com").rstrip("/")
_secretos = {}  # nombre -> (cuándo, existe)
_metas = {}  # (rama, ruta) -> (cuándo, ficha del vídeo)
_hilo = threading.local()  # canal y archivos ya traídos, para preparar los datos en segundo plano


def _cid():
    """Canal elegido en la web (?canal=2 → El Mundo en 4 Horas; si no, Universo Curioso ES)."""
    if getattr(_hilo, "cid", None):
        return _hilo.cid
    try:
        c = request.values.get("canal")
        return c if c in CANALES else "1"
    except RuntimeError:  # fuera de una petición
        return "1"


def _rama():
    return CANALES[_cid()]["rama"]
ALCANCE = ("https://www.googleapis.com/auth/youtube https://www.googleapis.com/auth/youtube.upload "
           "https://www.googleapis.com/auth/youtube.readonly https://www.googleapis.com/auth/yt-analytics.readonly "
           "https://www.googleapis.com/auth/youtube.force-ssl")  # force-ssl: responder comentarios
_pendientes = {}  # estado -> (client_id, client_secret, caduca): solo vive en memoria unos minutos
_lock = threading.Lock()
ARCHIVO_CANAL = f"{comun.CONFIG}/youtube_canal.json"
CACHE_VIDEOS = "/tmp/yt_cola_videos"  # MP4 de la cola (aún no subidos) para verlos aquí; se borran solos
# Mismas listas que crea youtube/subir.py en el canal
LISTAS_CARPETA = {"curiosidades": "Curiosidades 💡", "ciencia": "Ciencia 🔬", "espacio": "Espacio 🪐", "animales": "Animales 🐙",
                  "misterio": "Misterio 🕵️", "terror": "Terror 👻", "historia": "Historia 🏛️", "aventura": "Aventura 🧭", "videojuegos": "Videojuegos 🎮"}


def _redirect():
    global _host
    try:
        _host = request.host_url.replace("http://", "https://").rstrip("/")
    except RuntimeError:  # preparando datos por detrás: la última dirección vista
        pass
    return _host + "/youtube/callback"


def _leer_rama(nombre, rama=None):
    pre = getattr(_hilo, "pre", None)
    if pre is not None and (nombre, rama or _rama()) in pre:
        return pre[(nombre, rama or _rama())]
    # primero raw.githubusercontent (repo público): no gasta el cupo de 5000/h de la API
    try:
        r = requests.get(f"https://raw.githubusercontent.com/{vc.almacen.REPO}/{rama or _rama()}/{nombre}", timeout=20)
        if r.status_code == 200:
            return r.text
        if r.status_code == 404:
            return None
    except requests.RequestException:
        pass
    r = vc._gh("GET", f"/contents/{nombre}?ref={rama or _rama()}", timeout=20, headers={"Accept": "application/vnd.github.raw"})
    if r.status_code in (403, 429) and r.headers.get("x-ratelimit-remaining") == "0":
        raise RuntimeError("cupo de GitHub agotado")  # mejor seguir enseñando lo guardado que datos vacíos
    return r.text if r.status_code == 200 else None


def _canal():
    try:
        with open(ARCHIVO_CANAL, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _secreto_existe(nombre):
    pre = getattr(_hilo, "pre", None)
    if pre is not None and ("secreto", nombre) in pre:
        return pre[("secreto", nombre)]
    viejo = _secretos.get(nombre)
    if viejo and time.time() - viejo[0] < 3600:  # casi nunca cambia: 1 h
        return viejo[1]
    try:
        r = vc._gh("GET", f"/actions/secrets/{nombre}", timeout=20)
        if r.status_code in (403, 429) and r.headers.get("x-ratelimit-remaining") == "0":
            return viejo[1] if viejo else True  # sin cupo: no romper la carga de datos
        _secretos[nombre] = (time.time(), r.status_code == 200)
        return r.status_code == 200
    except requests.RequestException:
        return viejo[1] if viejo else None


def _pausa(activar):
    r = vc._gh("GET", f"/contents/pausa?ref={_rama()}", timeout=20)
    if activar and r.status_code == 404:
        r = vc._gh("PUT", "/contents/pausa", timeout=20, json={"message": "Pausar subidas a YouTube", "branch": _rama(),
                                                             "content": base64.b64encode(b"pausado desde la web\n").decode()})
        return r.status_code in (200, 201)
    if not activar and r.status_code == 200:
        r = vc._gh("DELETE", "/contents/pausa", timeout=20, json={"message": "Reanudar subidas a YouTube", "branch": _rama(),
                                                                "sha": r.json()["sha"]})
        return r.status_code == 200
    return True


def _fecha(iso):
    try:
        d = datetime.fromisoformat(iso)
        return d.strftime("%d/%m %H:%M")
    except (TypeError, ValueError):
        return iso or ""


@bp.route("/youtube", methods=["GET", "POST"])
@comun.requiere_login
def youtube():
    """Studio: la página es una app (paginas/youtube_studio.html) que pide los datos a /youtube/api/datos."""
    if request.method == "POST":
        accion, aviso = request.form.get("accion"), ""
        if accion == "conectar":
            cid, csec = request.form.get("client_id", "").strip(), request.form.get("client_secret", "").strip()
            if not cid.endswith(".apps.googleusercontent.com") or len(csec) < 10:
                return redirect("/youtube?aviso=" + quote("El ID de cliente debe terminar en .apps.googleusercontent.com"))
            estado = secrets.token_urlsafe(24)
            with _lock:
                for k in [k for k, v in _pendientes.items() if v[2] < time.time()]:
                    _pendientes.pop(k, None)
                _pendientes[estado] = (cid, csec, time.time() + 900, _cid())
            return redirect("https://accounts.google.com/o/oauth2/v2/auth?" + urlencode({
                "client_id": cid, "redirect_uri": _redirect(), "response_type": "code", "scope": ALCANCE,
                "access_type": "offline", "prompt": "consent", "include_granted_scopes": "true", "state": estado}))
        if accion in ("pausar", "reanudar"):
            ok = _pausa(accion == "pausar")
            aviso = ("Subidas en pausa" if accion == "pausar" else "Subidas reanudadas") if ok else "GitHub no dejó cambiar la pausa"
        elif accion == "ahora":
            r = vc._gh("POST", f"/actions/workflows/{CANALES[_cid()]['flujo']}/dispatches", timeout=20, json={"ref": "main"})
            aviso = "Programando… en 1-2 minutos estará al día" if r.status_code == 204 else \
                f"GitHub no dejó lanzarlo ({r.status_code}): la llave necesita permiso «Actions». Se hará solo en la próxima pasada"
        elif accion == "activar_ia":
            # Copia la clave gratuita de Gemini (variable GOOGLE_AI_KEY de Render) a los secretos de GitHub, para que el
            # canal de noticias la use. La clave no se enseña en ningún sitio.
            clave = os.environ.get("GOOGLE_AI_KEY", "")
            if not clave:
                aviso = "No hay GOOGLE_AI_KEY en Render"
            else:
                aviso = "IA gratis activada para las noticias ✅" if not vc._guardar_secreto("GOOGLE_AI_KEY", clave) else \
                    "GitHub no dejó guardar la clave (la llave GITHUB_TOKEN necesita permiso «Secrets»)"
        _cache.clear()
        return redirect(f"/youtube?canal={_cid()}&aviso=" + quote(aviso))
    with open(PLANTILLA, encoding="utf-8") as f:
        return f.read()


PLANTILLA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "paginas", "youtube_studio.html")
_cache = {}


def _cacheado(clave, segundos, funcion):
    ahora = time.time()
    if clave in _cache and ahora - _cache[clave][0] < segundos:
        return _cache[clave][1]
    valor = funcion()
    _cache[clave] = (ahora, valor)
    # limpieza: antes las miniaturas se quedaban en memoria para siempre y Render se reiniciaba por falta de RAM
    minis = [k for k in _cache if k.startswith("mini:")]
    for k in [k for k in minis if ahora - _cache[k][0] > 6 * 3600]:
        _cache.pop(k, None)
    minis = sorted((k for k in _cache if k.startswith("mini:")), key=lambda k: _cache[k][0])
    for k in minis[:-40]:  # como mucho 40 miniaturas en memoria
        _cache.pop(k, None)
    return valor


def _json_rama(nombre, defecto, rama=None):
    try:
        t = _leer_rama(nombre, rama)
        return json.loads(t) if t else defecto
    except ValueError:
        return defecto


def _equipo():
    try:
        return (json.loads(_leer_rama("equipo.json", "videos") or "[]") or [])[-12:]
    except ValueError:
        return []


def _datos():
    cola = _json_rama("cola.json", None) or {"zona": "Europe/Madrid", "franjas": []}
    pub = _json_rama("publicados.json", [])
    est = _json_rama("estadisticas.json", {"canal": {}, "videos": {}, "historial_canal": []})
    pausado = _leer_rama("pausa") is not None
    zona = ZoneInfo(cola.get("zona", "Europe/Madrid"))
    ahora = datetime.now(zona)
    publicados = {p["ruta"]: p for p in pub}
    rutas = list(publicados)
    franja_de = {}
    estimado = {}
    for fr in cola.get("franjas", []):
        h, m = map(int, fr["hora"].split(":"))
        ocupados = {p["publicar_local"][:10] for p in pub if p["franja"] == fr["id"]}
        dia = ahora.date()
        pendientes = [v for v in fr["videos"] if v not in publicados]
        for ruta in pendientes:  # fecha estimada: siguiente día libre de esa franja
            for _ in range(400):
                cuando = datetime(dia.year, dia.month, dia.day, h, m, tzinfo=zona)
                if (cuando > ahora + timedelta(minutes=40) and dia.isoformat() not in ocupados
                        and fr.get("desde", "0000") <= dia.isoformat() <= fr.get("hasta", "9999")):
                    break
                dia += timedelta(days=1)
            estimado[ruta] = cuando.isoformat()
            ocupados.add(dia.isoformat())
        for v in fr["videos"]:
            franja_de[v] = fr
        rutas += [v for v in pendientes if v not in rutas]
    for f in cola.get("fijos", []):  # vídeos con día y hora fijos
        if f["ruta"] not in publicados:
            estimado[f["ruta"]] = f'{f["fecha"]}T{f["hora"]}:00+01:00'
            franja_de[f["ruta"]] = {"nombre": "📌 " + f.get("nombre", "Especial")}
            if f["ruta"] not in rutas:
                rutas.append(f["ruta"])
    from concurrent.futures import ThreadPoolExecutor
    rama_canal = _rama()  # los hilos de abajo no saben el canal: se les pasa la rama
    # la ficha de cada vídeo casi nunca cambia: se guarda 12 h (antes se pedían cientos a GitHub en cada carga)
    faltan = [r for r in rutas if (rama_canal, r) not in _metas or time.time() - _metas[(rama_canal, r)][0] > 43200]
    with ThreadPoolExecutor(8) as ex:
        for r, m in zip(faltan, ex.map(lambda r: _json_rama(f"{r}.json", {}, rama_canal), faltan)):
            _metas[(rama_canal, r)] = (time.time(), m)
    metas = {r: _metas[(rama_canal, r)][1] for r in rutas}
    for k in [k for k in _metas if k[0] == rama_canal and k[1] not in rutas]:  # vídeos que ya no salen
        _metas.pop(k, None)
    videos = []
    for ruta in rutas:
        meta = metas[ruta]
        p = publicados.get(ruta)
        fr = franja_de.get(ruta, {})
        v = {"ruta": ruta, "titulo": meta.get("titulo") or ruta.split("/")[-1].replace("-", " "), "descripcion": meta.get("descripcion", ""),
             "fuentes": meta.get("fuentes", []), "carpeta": meta.get("carpeta", ""), "duracion": meta.get("duracion"),
             "formato": "short" if ruta.startswith("shorts/") else "largo", "serie": meta.get("serie", ""),
             "franja": fr.get("nombre", ""), "miniatura": "/youtube/miniatura?canal=" + _cid() + "&ruta=" + quote(ruta),
             "listas": ([LISTAS_CARPETA[meta["carpeta"]]] if meta.get("carpeta") in LISTAS_CARPETA else [])
                       + ([f"{meta['serie']} · Serie completa"] if meta.get("serie") else [])
                       + (["Shorts ⚡"] if ruta.startswith("shorts/") else []),
             "episodio": meta.get("episodio")}
        if p and p.get("youtube"):  # ya está en YouTube: la miniatura la sirve YouTube (no ocupa el servidor)
            v["miniatura"] = f"https://i.ytimg.com/vi/{p['youtube']}/mqdefault.jpg"
        if p:
            s = est.get("videos", {}).get(p["youtube"], {})
            cuando_pub = datetime.fromisoformat(p["publicar_local"])
            publicado = cuando_pub <= ahora
            if s.get("eliminado"):
                estado = "eliminado"
            elif not publicado:
                estado = "programado"
            elif s.get("privacidad") == "unlisted" or (s.get("privacidad") == "private" and ahora - cuando_pub > timedelta(hours=6)):
                estado = "oculto"   # ya debería verse, pero en YouTube está oculto o privado
            else:
                estado = "publicado"
            v.update(estado=estado, cuando=p["publicar_local"], youtube=p["youtube"], url=p["url"],
                     vistas=s.get("vistas"), megusta=s.get("megusta"), comentarios=s.get("comentarios"),
                     privacidad=s.get("privacidad"), historial=s.get("historial", []), en_github=not p.get("borrado"))
        else:
            v.update(estado="cola", cuando=estimado.get(ruta), en_github=True)
        videos.append(v)
    # actividad: lo que apuntan subir.py y publicar.py + cuándo se ha hecho público cada vídeo
    titulos = {r: (metas[r].get("titulo") or r.split("/")[-1]) for r in rutas}
    actividad = [dict(a) for a in _json_rama("registro.json", [])]
    ya_pub = {a.get("ruta") for a in actividad if a.get("tipo") == "publicado"}
    for p in pub:
        c = datetime.fromisoformat(p["publicar_local"])
        if c <= ahora and p["ruta"] not in ya_pub:
            actividad.append({"t": c.isoformat(), "tipo": "publicado", "ruta": p["ruta"], "texto": f"Publicado en YouTube · {CANALES[_cid()]['nombre']}", "url": p.get("url")})
    for a in actividad:
        a["titulo"] = titulos.get(a.get("ruta"), (a.get("ruta") or "").split("/")[-1].replace("-", " "))
    actividad.sort(key=lambda a: a["t"], reverse=True)
    # top de vídeos que mejor funcionan: vistas por hora desde que se publicaron
    top = []
    for v in videos:
        if v.get("estado") == "publicado" and v.get("vistas") and v.get("cuando"):
            horas = max(1.0, (ahora - datetime.fromisoformat(v["cuando"])).total_seconds() / 3600)
            top.append({"ruta": v["ruta"], "titulo": v["titulo"], "vistas": v["vistas"], "vph": round(v["vistas"] / horas, 1),
                        "miniatura": v["miniatura"], "formato": v["formato"], "megusta": v.get("megusta")})
    seg = _json_rama("seguimiento.json", {}) or {}
    for t in top:
        sv = seg.get("videos", {}).get(t["ruta"], {})
        t.update(ultima_hora=sv.get("ultima_hora"), tendencia=sv.get("tendencia"), retencion=sv.get("retencion_pct"))
    top.sort(key=lambda x: -x["vph"])
    return {"canal": est.get("canal", {}), "actividad": actividad[:150], "top": top[:5],
            "informes": list(reversed(_json_rama("informes.json", [])))[:30],
            "alertas": list(reversed(seg.get("alertas", [])))[:10], "seguimiento_fecha": seg.get("actualizado"),
            "con_retencion": seg.get("con_retencion", False),
            "estado": _json_rama("estado.json", {}) or {},
            "equipo": _equipo(),  # el equipo es común a los dos canales: su conversación vive en la rama «videos»
            "tendencias_fecha": (_json_rama("tendencias.json", {}) or {}).get("fecha"), "historial_canal": est.get("historial_canal", []), "actualizado": est.get("actualizado"),
            "playlists": _json_rama("playlists.json", {}), "carpetas": list(LISTAS_CARPETA.values()),
            "pausado": pausado, "conectado": _secreto_existe(CANALES[_cid()]["secreto"]), "canal_id": _cid(),
            "canales": [{"id": k, "nombre": v["nombre"], "logo": v["logo"], "ritmo": v["ritmo"]} for k, v in CANALES.items()],
            "ia_noticias": _secreto_existe("GOOGLE_AI_KEY") if _cid() in ("2", "3") else None, "videos": videos,
            "franjas": [{"id": f["id"], "nombre": f.get("nombre", f["id"]), "hora": f["hora"], "tema": f.get("tema", ""),
                         "activa": f.get("desde", "0000") <= ahora.date().isoformat() <= f.get("hasta", "9999"),
                         "desde": f.get("desde"), "hasta": f.get("hasta"),
                         "en_cola": len([v for v in f["videos"] if v not in publicados])} for f in cola.get("franjas", [])],
            "redirect": _redirect(), "ahora": ahora.isoformat()}


ARCHIVOS_DATOS = ("cola.json", "publicados.json", "estadisticas.json", "pausa", "registro.json", "seguimiento.json",
                  "informes.json", "estado.json", "tendencias.json", "playlists.json")


def _datos_canal(cid):
    """Datos de un canal sin petición web: trae todos los archivos de GitHub A LA VEZ (antes, uno detrás de otro: ~10 s)."""
    from concurrent.futures import ThreadPoolExecutor
    rama = CANALES[cid]["rama"]
    tareas = [(n, rama) for n in ARCHIVOS_DATOS] + [("equipo.json", "videos")]
    secretos = [CANALES[cid]["secreto"], "GOOGLE_AI_KEY"]
    _hilo.cid = cid
    try:
        with ThreadPoolExecutor(12) as ex:
            leidos = list(ex.map(lambda t: _leer_rama(*t), tareas))
            sec = list(ex.map(_secreto_existe, secretos))
        _hilo.pre = dict(zip(tareas, leidos))
        _hilo.pre.update({("secreto", n): v for n, v in zip(secretos, sec)})
        return _datos()
    finally:
        _hilo.cid = None
        _hilo.pre = None


_refrescando = set()


def _refrescar(cid):
    if cid in _refrescando:
        return
    _refrescando.add(cid)
    def tarea():
        try:
            _cache["datos" + cid] = (time.time(), _datos_canal(cid))
        except Exception as e:  # noqa: BLE001
            print(f"[studio] no pude refrescar el canal {cid}: {e}", flush=True)
        finally:
            _refrescando.discard(cid)
    threading.Thread(target=tarea, daemon=True).start()


def _precarga():
    """Mantiene los 4 canales siempre preparados: la web abre al instante con los datos de hace como mucho 10 min."""
    time.sleep(20)
    while True:
        for cid in CANALES:
            _refrescar(cid)
            time.sleep(5)
        time.sleep(600)


threading.Thread(target=_precarga, daemon=True).start()


@bp.route("/youtube/api/datos")
@comun.requiere_login
def api_datos():
    cid = _cid()
    guardado = _cache.get("datos" + cid)
    if guardado:  # se responde ya con lo guardado y, si tiene más de 1 min, se actualiza por detrás
        if time.time() - guardado[0] > 60:
            _refrescar(cid)
        valor = guardado[1]
    else:
        valor = _datos_canal(cid)
        _cache["datos" + cid] = (time.time(), valor)
    cuerpo = json.dumps(valor, ensure_ascii=False).encode()
    if "gzip" in request.headers.get("Accept-Encoding", ""):  # comprimido: 3 MB → ~300 KB
        import gzip
        return Response(gzip.compress(cuerpo, 5), mimetype="application/json", headers={"Content-Encoding": "gzip", "Vary": "Accept-Encoding"})
    return Response(cuerpo, mimetype="application/json")


@bp.route("/youtube/logo")
@comun.requiere_login
def logo():
    """Logo de cada canal (el diseño de youtube/canal*/logo.png)."""
    carpeta = {"2": "canal2", "3": "canal3", "4": "canal4"}.get(_cid(), "canal")
    return send_file(os.path.join(os.path.dirname(os.path.abspath(__file__)), "youtube", carpeta, "logo.png"), mimetype="image/png", max_age=3600)


@bp.route("/youtube/miniatura")
@comun.requiere_login
def miniatura():
    ruta = request.args.get("ruta", "")
    if not re.fullmatch(r"(shorts|largos)/[\w.-]+", ruta):
        return "", 404
    def traer():  # la miniatura de diseño (la misma que en YouTube) y, si no hay, el fotograma
        for ext in (".mini.jpg", ".jpg"):
            try:  # raw: rápido y sin cupo
                r = requests.get(f"https://raw.githubusercontent.com/{vc.almacen.REPO}/{_rama()}/{ruta}{ext}", timeout=10)
            except requests.RequestException:
                continue
            if r.status_code == 200:
                return r.content
        return b""
    datos = _cacheado("mini:" + _cid() + ruta, 6 * 3600, traer)
    if not datos:
        return "", 404
    return Response(datos, mimetype="image/jpeg", headers={"Cache-Control": "private, max-age=86400"})


@bp.route("/youtube/video")
@comun.requiere_login
def video_cola():
    """MP4 de un vídeo que aún está en la cola (los subidos se ven desde YouTube y ya no están en GitHub)."""
    ruta = request.args.get("ruta", "")
    if not re.fullmatch(r"(shorts|largos)/[\w.-]+", ruta):
        return "", 404
    os.makedirs(CACHE_VIDEOS, exist_ok=True)
    for f in os.listdir(CACHE_VIDEOS):  # limpieza: nada de más de 6 horas
        fp = os.path.join(CACHE_VIDEOS, f)
        if time.time() - os.path.getmtime(fp) > 6 * 3600:
            os.remove(fp)
    destino = os.path.join(CACHE_VIDEOS, ruta.replace("/", "__") + ".mp4")
    if not os.path.exists(destino):
        r = vc._gh("GET", f"/contents/{ruta}.mp4?ref={_rama()}", timeout=180, stream=True,
                   headers={"Accept": "application/vnd.github.raw"})
        if r.status_code != 200:
            return "Este vídeo ya no está en GitHub (ya se subió a YouTube).", 404
        tmp = destino + ".parcial"
        with open(tmp, "wb") as fh:
            for trozo in r.iter_content(1 << 20):
                fh.write(trozo)
        os.replace(tmp, destino)
    return send_file(destino, mimetype="video/mp4", conditional=True, max_age=3600)


@bp.route("/youtube/callback")
@comun.requiere_login
def callback():
    if request.args.get("error"):
        return vc._pagina(f"<p class=err>Google dijo: {html.escape(request.args.get('error', ''))}</p><a href='/youtube'>Volver</a>", "YouTube")
    with _lock:
        datos = _pendientes.pop(request.args.get("state", ""), None)
    if not datos or datos[2] < time.time():
        return vc._pagina("<p class=err>El enlace ha caducado. Vuelve a <a href='/youtube'>conectar</a>.</p>", "YouTube")
    cid, csec, _, canal = datos
    r = requests.post("https://oauth2.googleapis.com/token", timeout=30, data={
        "code": request.args.get("code", ""), "client_id": cid, "client_secret": csec,
        "redirect_uri": _redirect(), "grant_type": "authorization_code"})
    tok = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
    if "refresh_token" not in tok:
        return vc._pagina(f"<p class=err>No funcionó ({r.status_code}): {html.escape(str(tok)[:300])}</p><a href='/youtube'>Volver</a>", "YouTube")
    titulo = ""
    try:
        c = requests.get("https://www.googleapis.com/youtube/v3/channels?part=snippet&mine=true", timeout=20,
                         headers={"Authorization": f"Bearer {tok['access_token']}"}).json()
        titulo = c.get("items", [{}])[0].get("snippet", {}).get("title", "")
    except (requests.RequestException, ValueError, IndexError):
        pass
    valores = (("YT_CLIENT_ID", cid), ("YT_CLIENT_SECRET", csec), (CANALES[canal]["secreto"], tok["refresh_token"]))
    fallos = [n for n, v in valores if vc._guardar_secreto(n, v)]
    if fallos:
        # GitHub no dejó guardarlos solo: se enseñan para pegarlos a mano (solo los ve el dueño, con su contraseña)
        cajas = "".join(f"<label><b>{n}</b><textarea rows=2 readonly onclick='this.select()'>{html.escape(v)}</textarea></label>"
                        for n, v in valores)
        url = f"https://github.com/{html.escape(vc.almacen.REPO)}/settings/secrets/actions/new"
        return vc._pagina(f"""<div class=card><h2>✅ Google ha dado permiso{f" · Canal: {html.escape(titulo)}" if titulo else ""}</h2>
<p class=err>Pero GitHub no dejó guardar las claves automáticamente (la llave GITHUB_TOKEN de Render no tiene permiso
para «Secrets»).</p>
<p>Guárdalas tú en un minuto: abre <a href="{url}" target=_blank>GitHub → Settings → Secrets → New repository secret</a>
y crea estos tres secretos, uno a uno (nombre exacto y valor). No se los enseñes a nadie.</p>{cajas}
<p class=muted>Cuando estén los tres, vuelve a <a href="/youtube">YouTube automático</a> y pulsa «Programar ahora».</p></div>""",
                          "YouTube: guardar claves")
    try:
        import os
        os.makedirs(comun.CONFIG, exist_ok=True)
        with open(ARCHIVO_CANAL, "w", encoding="utf-8") as f:
            json.dump({"titulo": titulo, "conectado": datetime.now().isoformat(timespec="seconds")}, f, ensure_ascii=False)
    except OSError:
        pass
    if "force-ssl" not in tok.get("scope", ""):
        return vc._pagina(f"""<div class=card><h2>⚠️ Conectado, pero falta un permiso</h2>
<p>Canal: <b>{html.escape(titulo or "(sin nombre)")}</b> · las subidas funcionan.</p>
<p class=err>No se marcó el permiso de <b>comentarios</b>, así que no podrá responderlos.</p>
<p>Vuelve a <a href="/youtube?canal={canal}">Studio</a> → Ajustes → <b>Reconectar</b> y, en la pantalla de Google,
<b>marca todas las casillas</b> (también «Ver, editar y eliminar… comentarios») antes de pulsar Continuar.</p></div>""",
                          "YouTube: falta un permiso")
    return vc._pagina(f"""<div class=card><h2>✅ YouTube conectado</h2>
<p>Canal: <b>{html.escape(titulo or "(sin nombre)")}</b></p>
<p>Canal de la web: <b>{html.escape(CANALES[canal]["nombre"])}</b> ({CANALES[canal]["ritmo"]}). Puedes verlo y pausarlo en <a href="/youtube?canal={canal}">Studio</a>.</p></div>""",
                      "YouTube conectado")


# --- Páginas públicas que Google pide para publicar la app (sin contraseña) -----------------------------

def _publica(titulo, cuerpo):
    return f"""<!doctype html><html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>{titulo}</title>{comun.ESTILO}</head>
<body><main><div class=card>{cuerpo}</div></main></body></html>"""


@bp.route("/youtube/app")
def pagina_app():
    return _publica("Universo Curioso ES automático", """<h1>Universo Curioso ES automático</h1>
<p>Herramienta privada del canal de YouTube <b>Universo Curioso ES</b>. La usa únicamente el propietario del canal
para programar en su propio canal los vídeos de divulgación que prepara (voz y animación generadas con IA, marcadas
siempre como contenido generado con IA).</p>
<p>No es un servicio abierto al público: nadie más puede iniciar sesión ni usarla.</p>
<p><a href="/youtube/privacidad">Política de privacidad</a></p>""")


@bp.route("/youtube/privacidad")
def privacidad():
    return _publica("Política de privacidad", """<h1>Política de privacidad</h1>
<p><b>Universo Curioso ES automático</b> es una herramienta privada que usa solo el propietario del canal de YouTube
Universo Curioso ES.</p>
<h2>Qué datos usa</h2>
<ul><li>Un permiso de acceso de Google (token OAuth) con los ámbitos <code>youtube</code>, <code>youtube.upload</code> y
<code>youtube.readonly</code> y <code>yt-analytics.readonly</code>, para subir y programar vídeos en el canal del propietario,
organizarlos en listas de reproducción, mantener la descripción y el banner del canal, leer las estadísticas del canal y de
sus vídeos y la retención media de cada vídeo (YouTube Analytics), solo para mejorar los vídeos del propio canal.</li></ul>
<h2>Cómo se guardan</h2>
<p>El permiso se guarda cifrado en los secretos privados del repositorio de GitHub del propietario. No se guarda en
ningún otro sitio, no se vende ni se comparte con terceros y no se usa para publicidad.</p>
<h2>Uso de los datos de Google</h2>
<p>El uso de la información recibida de las API de Google cumple la
<a href="https://developers.google.com/terms/api-services-user-data-policy" target=_blank>Política de datos de usuario de los servicios de API de Google</a>,
incluidos los requisitos de uso limitado. La herramienta usa también los
<a href="https://www.youtube.com/t/terms" target=_blank>Términos del servicio de YouTube</a>.</p>
<h2>Cómo revocar el acceso</h2>
<p>En cualquier momento desde <a href="https://myaccount.google.com/permissions" target=_blank>myaccount.google.com/permissions</a>.</p>
<h2>Contacto</h2>
<p>A través del canal de YouTube Universo Curioso ES.</p>""")


# ------------------------------------------------------------------ mini chat de la oficina (IA gratis de Google)
_modelos_ia = {"t": 0, "lista": []}
FLUJOS = {"youtube.yml": "Subidas (canal 1)", "noticias.yml": "Noticias (canal 2)", "aviacion.yml": "Caja Negra (canal 3)",
          "animacion.yml": "Trazo Vivo (canal 4)"}


def _modelos_gemini(clave):
    if time.time() - _modelos_ia["t"] < 6 * 3600 and _modelos_ia["lista"]:
        return _modelos_ia["lista"]
    try:
        ms = requests.get("https://generativelanguage.googleapis.com/v1beta/models?pageSize=200", timeout=20,
                          headers={"x-goog-api-key": clave}).json().get("models", [])
        malos = ("image", "tts", "audio", "live", "embedding", "vision", "exp", "preview", "thinking", "robotics", "learnlm", "gemma")
        nombres = [m["name"].split("/")[-1] for m in ms if "generateContent" in m.get("supportedGenerationMethods", [])]
        buenos = [n for n in nombres if n.startswith("gemini") and not any(x in n for x in malos)]

        def nota(n):
            v = re.search(r"gemini-(\d+(?:\.\d+)?)", n)
            # el chat usa primero los «lite»: más cuota gratis y más rápidos (los «flash» los gastan noticias y comentarios)
            return (0 if "lite" in n else 1 if "flash" in n else 2, -(float(v.group(1)) if v else 0))
        _modelos_ia.update(t=time.time(), lista=sorted(buenos, key=nota)[:6])
    except Exception:
        pass
    return _modelos_ia["lista"] or ["gemini-2.5-flash"]


def _contexto_chat():
    """Lo que la IA necesita saber para contestar: conversación del equipo y últimas ejecuciones de GitHub."""
    partes = ["CONVERSACIÓN DEL EQUIPO (más reciente al final):"]
    for m in _cacheado("equipo_chat", 120, _equipo):
        partes.append(f"- {m.get('t', '')[:16]} {m.get('de')}→{m.get('para')}{' [IMPORTANTE]' if m.get('importante') else ''}: {m.get('texto', '')[:300]}")
    partes.append("\nÚLTIMAS EJECUCIONES EN GITHUB (hora UTC):")

    def ejecuciones(flujo, nombre):  # las 3 consultas a GitHub van a la vez (antes, una detrás de otra)
        try:
            runs = vc._gh("GET", f"/actions/workflows/{flujo}/runs?per_page=4", timeout=15).json().get("workflow_runs", [])
        except Exception:
            return [f"- {nombre}: no pude leerlo ahora"]
        lineas = []
        for r in runs:
            linea = f"- {nombre}: {r.get('created_at', '')[:16]} {r.get('status')} {r.get('conclusion') or ''}"
            if r.get("conclusion") == "failure" and r is runs[0]:  # el detalle solo del último fallo (es lo que importa)
                try:
                    jobs = vc._gh("GET", f"/actions/runs/{r['id']}/jobs", timeout=15).json().get("jobs", [])
                    malos = [x["name"] for j in jobs for x in j.get("steps", []) if x.get("conclusion") == "failure"]
                    linea += f" (falló el paso: {', '.join(malos)[:150]})"
                except Exception:
                    pass
            lineas.append(linea)
        return lineas
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(4) as ex:
        for lineas in ex.map(lambda fn: ejecuciones(*fn), FLUJOS.items()):
            partes += lineas
    return "\n".join(partes)


@bp.route("/youtube/api/preguntar", methods=["POST"])
@comun.requiere_login
def api_preguntar():
    datos = request.get_json(silent=True) or {}
    pregunta = (datos.get("pregunta") or "").strip()[:500]
    if not pregunta:
        return jsonify({"respuesta": "Escribe una pregunta."})
    clave = os.environ.get("GOOGLE_AI_KEY", "")
    if not clave:
        return jsonify({"respuesta": "Falta la IA gratis (GOOGLE_AI_KEY en Render)."})
    hist = [h for h in (datos.get("historial") or [])[-6:] if isinstance(h, dict)]
    ahora = datetime.now(ZoneInfo("Europe/Madrid")).strftime("%d/%m/%Y %H:%M")
    prompt = (f"Eres el asistente de la oficina de 4 canales de YouTube automáticos del dueño (no es programador). "
              f"Canales: 1 «Universo Curioso ES», 2 «El Mundo en 4 Horas» (noticias cada 4 h), 3 «Caja Negra» (aviación, "
              f"tandas 08:17 y 15:17 hora de Madrid), 4 «Trazo Vivo» (dilemas en animación 3D). Ahora en Madrid: {ahora} (GitHub da horas UTC: Madrid = UTC+1 en invierno, UTC+2 en verano).\n\n"
              f"{_cache_contexto()}\n\nResponde en español, muy corto (2-4 frases simples, sin tecnicismos), SOLO con lo que dicen "
              f"estos datos; si no se puede saber, dilo y sugiere preguntárselo a Claude. Si un aviso ya se ha resuelto "
              f"(una ejecución posterior salió bien), dilo claramente.\n\n"
              + "".join(f"{'Dueño' if h.get('de') == 'yo' else 'Asistente'}: {str(h.get('texto', ''))[:400]}\n" for h in hist)
              + f"Dueño: {pregunta}\nAsistente:")
    # sin «pensar» y respuesta corta: contesta en 1-3 s en vez de 10-20
    cuerpo = {"contents": [{"parts": [{"text": prompt}]}],
              "generationConfig": {"temperature": 0.3, "maxOutputTokens": 350, "thinkingConfig": {"thinkingBudget": 0}}}
    fallos = []
    for m in _modelos_gemini(clave):
        try:
            r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent", json=cuerpo,
                              headers={"x-goog-api-key": clave}, timeout=60)
            if not r.ok:
                fallos.append(f"{m}: {r.status_code}")
                print(f"[chat] {m} {r.status_code} {r.text[:300]}", flush=True)
            if r.ok:
                return jsonify({"respuesta": r.json()["candidates"][0]["content"]["parts"][0]["text"].strip()})
            if r.status_code == 400 and "thinking" in r.text.lower():  # modelo que no admite apagar el «pensar»
                cuerpo["generationConfig"].pop("thinkingConfig", None)
                r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent", json=cuerpo,
                                  headers={"x-goog-api-key": clave}, timeout=60)
                if r.ok:
                    return jsonify({"respuesta": r.json()["candidates"][0]["content"]["parts"][0]["text"].strip()})
        except Exception as e:
            fallos.append(f"{m}: {type(e).__name__}")
            print(f"[chat] {m} error {e}", flush=True)
            continue
    cuota = any(":" in f and f.endswith("429") for f in fallos)
    return jsonify({"respuesta": ("Se ha gastado la cuota gratis de la IA por hoy (la usan también las noticias y los comentarios). "
                                  "Vuelve a estar mañana." if cuota else "La IA gratis no responde ahora mismo. Prueba en un rato.")
                    + f" ({', '.join(fallos)[:120]})"})


def _cache_contexto():
    return _cacheado("contexto_chat", 180, _contexto_chat)


@bp.route("/youtube/api/preparar_chat")
@comun.requiere_login
def api_preparar_chat():
    """La web lo llama al escribir en la caja: los datos ya están listos cuando le das a «Preguntar»."""
    threading.Thread(target=lambda: (_cache_contexto(), _modelos_gemini(os.environ.get("GOOGLE_AI_KEY", ""))), daemon=True).start()
    return jsonify({"ok": True})

