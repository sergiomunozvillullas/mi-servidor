"""Sube un vídeo a TikTok con la API oficial (Content Posting API).

Necesita estas variables (en GitHub: Settings > Secrets and variables > Actions):
  TIKTOK_CLIENT_KEY, TIKTOK_CLIENT_SECRET  -> de tu app en developers.tiktok.com
  TIKTOK_REFRESH_TOKEN                     -> lo consigues una vez en /videoclip/tiktok de tu servidor

Modos:
  "directo"  -> publica el vídeo con su texto y hashtags (permiso video.publish).
               Mientras TikTok no apruebe tu app, solo deja publicar en PRIVADO (SELF_ONLY).
  "borrador" -> lo manda a tu bandeja de TikTok y tú le das a publicar desde el móvil (permiso video.upload).
               En este modo TikTok no deja poner el texto: pégalo tú (se guarda en descripcion.txt).
"""
import math
import os
import time

import requests

API = "https://open.tiktokapis.com/v2"
MB = 1024 * 1024


class ErrorTikTok(RuntimeError):
    pass


def _comprobar(r):
    try:
        datos = r.json()
    except ValueError:
        raise ErrorTikTok(f"HTTP {r.status_code}: {r.text[:300]}")
    err = datos.get("error") or {}
    if r.status_code >= 400 or (err.get("code") not in (None, "ok")):
        raise ErrorTikTok(f"{err.get('code')}: {err.get('message')} (HTTP {r.status_code}, log_id={err.get('log_id')})")
    return datos.get("data", datos)


def renovar_token(client_key, client_secret, refresh_token):
    r = requests.post(f"{API}/oauth/token/", timeout=30, data={
        "client_key": client_key, "client_secret": client_secret,
        "grant_type": "refresh_token", "refresh_token": refresh_token})
    datos = r.json()
    if "access_token" not in datos:
        raise ErrorTikTok(f"No se pudo renovar el token: {datos}")
    if datos.get("refresh_token") and datos["refresh_token"] != refresh_token:
        print("[tiktok] ⚠️ TikTok ha dado un refresh_token NUEVO. Vuelve a conectar TikTok en /videoclip/tiktok "
              "y actualiza el secreto TIKTOK_REFRESH_TOKEN si deja de funcionar.", flush=True)
    return datos["access_token"]


def _cabeceras(token):
    return {"Authorization": f"Bearer {token}", "Content-Type": "application/json; charset=UTF-8"}


def _trozos(tamano):
    """TikTok pide trozos de 5-64 MB (el último puede ser mayor); si el vídeo es < 64 MB va de una vez."""
    if tamano <= 64 * MB:
        return tamano, 1
    trozo = 10 * MB
    return trozo, tamano // trozo


def _subir_archivo(url, ruta, trozo, n):
    tamano = os.path.getsize(ruta)
    with open(ruta, "rb") as f:
        for k in range(n):
            ini = k * trozo
            fin = tamano - 1 if k == n - 1 else ini + trozo - 1
            f.seek(ini)
            cuerpo = f.read(fin - ini + 1)
            r = requests.put(url, data=cuerpo, timeout=300, headers={
                "Content-Type": "video/mp4", "Content-Length": str(len(cuerpo)),
                "Content-Range": f"bytes {ini}-{fin}/{tamano}"})
            if r.status_code not in (200, 201, 206):
                raise ErrorTikTok(f"Fallo subiendo el trozo {k + 1}/{n}: HTTP {r.status_code} {r.text[:200]}")


def _esperar(token, publish_id, minutos=10):
    estado = {}
    for _ in range(minutos * 6):
        r = requests.post(f"{API}/post/publish/status/fetch/", headers=_cabeceras(token),
                          json={"publish_id": publish_id}, timeout=30)
        estado = _comprobar(r)
        s = estado.get("status")
        print(f"[tiktok] Estado: {s}", flush=True)
        if s in ("PUBLISH_COMPLETE", "SEND_TO_USER_INBOX"):
            return estado
        if s == "FAILED":
            raise ErrorTikTok(f"TikTok rechazó el vídeo: {estado.get('fail_reason')}")
        time.sleep(10)
    return estado


def subir(ruta_video, texto, modo="directo", privacidad="PUBLIC_TO_EVERYONE"):
    token = renovar_token(os.environ["TIKTOK_CLIENT_KEY"], os.environ["TIKTOK_CLIENT_SECRET"],
                          os.environ["TIKTOK_REFRESH_TOKEN"])
    tamano = os.path.getsize(ruta_video)
    trozo, n = _trozos(tamano)
    fuente = {"source": "FILE_UPLOAD", "video_size": tamano, "chunk_size": trozo, "total_chunk_count": n}

    if modo == "borrador":
        r = requests.post(f"{API}/post/publish/inbox/video/init/", headers=_cabeceras(token),
                          json={"source_info": fuente}, timeout=30)
        privacidad_usada = None
    else:
        info = _comprobar(requests.post(f"{API}/post/publish/creator_info/query/",
                                        headers=_cabeceras(token), json={}, timeout=30))
        opciones = info.get("privacy_level_options") or ["SELF_ONLY"]
        privacidad_usada = privacidad if privacidad in opciones else (
            "SELF_ONLY" if "SELF_ONLY" in opciones else opciones[0])
        if privacidad_usada != privacidad:
            print(f"[tiktok] ⚠️ Tu cuenta/app no permite '{privacidad}' (permite {opciones}); "
                  f"publico como '{privacidad_usada}'. Hasta que TikTok apruebe tu app, solo deja privado.",
                  flush=True)
        r = requests.post(f"{API}/post/publish/video/init/", headers=_cabeceras(token), timeout=30, json={
            "post_info": {"title": texto[:2200], "privacy_level": privacidad_usada,
                          "disable_comment": False, "disable_duet": False, "disable_stitch": False,
                          "video_cover_timestamp_ms": 1500},
            "source_info": fuente})
    datos = _comprobar(r)
    print(f"[tiktok] Subiendo {tamano / MB:.1f} MB…", flush=True)
    _subir_archivo(datos["upload_url"], ruta_video, trozo, n)
    estado = _esperar(token, datos["publish_id"])
    return {"publish_id": datos["publish_id"], "modo": modo, "privacidad": privacidad_usada,
            "estado": estado.get("status"), "post_ids": estado.get("publicaly_available_post_id")}
