#!/usr/bin/env python3
"""Publicador automático: programa en YouTube los vídeos de la cola y limpia los ya publicados.

Lo ejecuta GitHub Actions cada día (.github/workflows/youtube.yml) sobre una copia de la rama «videos»:

    python youtube/subir.py --rama /ruta/a/la/rama/videos            # de verdad
    python youtube/subir.py --rama ... --simular                    # solo dice lo que haría

En la rama «videos»:
  cola.json        franjas (mañana, mediodía, noche) con su hora y la lista ordenada de vídeos a publicar
  publicados.json  lo ya subido: id de YouTube, cuándo se publica, cuándo se borró el MP4
  pausa            si existe este archivo, no se sube nada (se activa desde la web, página YouTube)

Cada vídeo se sube como privado con fecha de publicación (publishAt), así YouTube lo hace público solo a su
hora. Se marca como contenido sintético (IA) y no dirigido a niños. Tres días después de publicarse se borra el
MP4 de la rama (se quedan la ficha y la miniatura, con el enlace a YouTube) y se compacta la rama para liberar
espacio de verdad.

Secretos (variables de entorno): YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN.
"""

import argparse
import json
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import requests

DIAS_BORRAR = 3
MARGEN_MIN = 40          # no programar nada para dentro de menos de 40 minutos
MAX_SUBIDAS = 6          # por ejecución (cupo de YouTube: 100 subidas al día)
CATEGORIA = {"ciencia": "28", "espacio": "28", "animales": "28", "curiosidades": "27", "historia": "27",
             "misterio": "24", "terror": "24", "aventura": "24"}


# ------------------------------------------------------------------ YouTube

def token():
    r = requests.post("https://oauth2.googleapis.com/token", timeout=30, data={
        "client_id": os.environ["YT_CLIENT_ID"], "client_secret": os.environ["YT_CLIENT_SECRET"],
        "refresh_token": os.environ["YT_REFRESH_TOKEN"], "grant_type": "refresh_token"})
    if r.status_code != 200:
        sys.exit(f"ERROR: Google no renovó el permiso ({r.status_code}): {r.text[:300]}\n"
                 "Vuelve a conectar YouTube desde la web (página YouTube).")
    return r.json()["access_token"]


def subir_video(acceso, mp4, cuerpo):
    tam = mp4.stat().st_size
    r = requests.post("https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
                      headers={"Authorization": f"Bearer {acceso}", "Content-Type": "application/json; charset=UTF-8",
                               "X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(tam)},
                      data=json.dumps(cuerpo).encode("utf-8"), timeout=60)
    if r.status_code != 200 or "Location" not in r.headers:
        raise RuntimeError(f"YouTube no aceptó la subida ({r.status_code}): {r.text[:400]}")
    with open(mp4, "rb") as f:
        r2 = requests.put(r.headers["Location"], data=f, timeout=1800,
                          headers={"Authorization": f"Bearer {acceso}", "Content-Type": "video/mp4", "Content-Length": str(tam)})
    if r2.status_code not in (200, 201):
        raise RuntimeError(f"Fallo al enviar el vídeo ({r2.status_code}): {r2.text[:400]}")
    return r2.json()


def subir_miniatura(acceso, vid, jpg):
    try:
        r = requests.post(f"https://www.googleapis.com/upload/youtube/v3/thumbnails/set?videoId={vid}&uploadType=media",
                          headers={"Authorization": f"Bearer {acceso}", "Content-Type": "image/jpeg"}, data=jpg.read_bytes(), timeout=60)
        return r.status_code == 200, r.text[:200]
    except requests.RequestException as e:
        return False, str(e)


# ------------------------------------------------------------------ fichas

def leer(rama, nombre, defecto):
    f = rama / nombre
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else defecto


def guardar(rama, nombre, datos):
    (rama / nombre).write_text(json.dumps(datos, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def cuerpo_youtube(meta, ruta, cuando_utc):
    corto = ruta.startswith("shorts/")
    titulo = (meta.get("titulo") or meta.get("tema") or ruta.split("/")[-1]).strip()
    if corto and "#shorts" not in titulo.lower():
        titulo = f"{titulo} #Shorts"
    titulo = titulo[:100]
    fuentes = "\n".join(f"• {f}" for f in meta.get("fuentes", []))
    descripcion = (meta.get("descripcion", "").strip() + ("\n\nFuentes:\n" + fuentes if fuentes else "") +
                   "\n\nVoz y animación generadas con IA (contenido sintético).\n#ciencia #curiosidades")[:4900]
    etiquetas = [t for t in ["curiosidades", "ciencia", meta.get("carpeta", ""), meta.get("serie", ""), "explicación"] if t]
    return {
        "snippet": {"title": titulo, "description": descripcion, "tags": etiquetas[:15],
                    "categoryId": CATEGORIA.get(meta.get("carpeta", ""), "27"), "defaultLanguage": "es", "defaultAudioLanguage": "es"},
        "status": {"privacyStatus": "private", "publishAt": cuando_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
                   "selfDeclaredMadeForKids": False, "containsSyntheticMedia": True, "embeddable": True},
    }


# ------------------------------------------------------------------ principal

def programar(rama, simular, ahora_utc):
    cola = leer(rama, "cola.json", None)
    if not cola:
        print("No hay cola.json en la rama: nada que programar.")
        return []
    pub = leer(rama, "publicados.json", [])
    zona = ZoneInfo(cola.get("zona", "Europe/Madrid"))
    ahora = ahora_utc.astimezone(zona)
    ya = {p["ruta"] for p in pub}
    ocupadas = {(p["franja"], p["publicar_local"][:10]) for p in pub}
    acceso = None if simular else token()
    hechas = []
    for dia in (ahora.date(), ahora.date() + timedelta(days=1)):
        for franja in cola["franjas"]:
            if len(hechas) >= MAX_SUBIDAS:
                break
            h, m = map(int, franja["hora"].split(":"))
            cuando = datetime(dia.year, dia.month, dia.day, h, m, tzinfo=zona)
            if cuando < ahora + timedelta(minutes=MARGEN_MIN) or (franja["id"], dia.isoformat()) in ocupadas:
                continue
            ruta = next((r for r in franja["videos"] if r not in ya and (rama / f"{r}.mp4").exists()), None)
            if not ruta:
                print(f"⚠ La franja «{franja['id']}» no tiene vídeos listos para el {dia}.")
                continue
            meta = leer(rama, f"{ruta}.json", {})
            cuerpo = cuerpo_youtube(meta, ruta, cuando.astimezone(ZoneInfo("UTC")))
            print(f"→ {franja['id']} {cuando:%d/%m %H:%M}: {ruta} · «{cuerpo['snippet']['title']}»")
            if simular:
                vid, estado = "SIMULADO", "private"
            else:
                res = subir_video(acceso, rama / f"{ruta}.mp4", cuerpo)
                vid, estado = res["id"], res.get("status", {}).get("privacyStatus")
                if ruta.startswith("largos/") and (rama / f"{ruta}.jpg").exists():
                    ok, info = subir_miniatura(acceso, vid, rama / f"{ruta}.jpg")
                    print("   miniatura:", "ok" if ok else f"no se pudo ({info})")
            reg = {"ruta": ruta, "franja": franja["id"], "youtube": vid, "url": f"https://youtu.be/{vid}",
                   "publicar_local": cuando.isoformat(), "subido": ahora_utc.isoformat(timespec="seconds"), "estado": estado}
            pub.append(reg)
            ya.add(ruta)
            ocupadas.add((franja["id"], dia.isoformat()))
            meta.update(youtube=vid, youtube_url=reg["url"], publicar=cuando.isoformat())
            if not simular:
                guardar(rama, f"{ruta}.json", meta)
            hechas.append(reg)
    if not simular:
        guardar(rama, "publicados.json", pub)
    return hechas


def limpiar(rama, simular, ahora_utc):
    """Borra el MP4 de lo publicado hace más de 3 días (se queda la ficha con el enlace a YouTube)."""
    pub = leer(rama, "publicados.json", [])
    borrados = []
    for p in pub:
        if p.get("borrado") or p.get("youtube") in (None, "SIMULADO"):
            continue
        cuando = datetime.fromisoformat(p["publicar_local"])
        if ahora_utc >= cuando + timedelta(days=DIAS_BORRAR):
            mp4 = rama / f"{p['ruta']}.mp4"
            if mp4.exists():
                print(f"🗑 {p['ruta']}.mp4 (publicado el {cuando:%d/%m})")
                if not simular:
                    mp4.unlink()
                borrados.append(p["ruta"])
            p["borrado"] = ahora_utc.isoformat(timespec="seconds")
    if not simular:
        guardar(rama, "publicados.json", pub)
    return borrados


def estadisticas(rama, ahora_utc):
    """Lee de YouTube las cifras del canal y de cada vídeo subido y las guarda (con historial) en estadisticas.json."""
    pub = leer(rama, "publicados.json", [])
    ids = [p["youtube"] for p in pub if p.get("youtube") not in (None, "SIMULADO")]
    est = leer(rama, "estadisticas.json", {"canal": {}, "videos": {}, "historial_canal": []})
    acceso = token()
    cab = {"Authorization": f"Bearer {acceso}"}
    r = requests.get("https://www.googleapis.com/youtube/v3/channels?part=snippet,statistics&mine=true", headers=cab, timeout=30)
    if r.status_code == 200 and r.json().get("items"):
        c = r.json()["items"][0]
        st = c.get("statistics", {})
        est["canal"] = {"titulo": c["snippet"].get("title", ""), "foto": c["snippet"].get("thumbnails", {}).get("default", {}).get("url", ""),
                        "suscriptores": int(st.get("subscriberCount", 0)), "vistas": int(st.get("viewCount", 0)),
                        "videos": int(st.get("videoCount", 0)), "ocultos": st.get("hiddenSubscriberCount", False)}
        hc = est.setdefault("historial_canal", [])
        punto = {"t": ahora_utc.isoformat(timespec="minutes"), "vistas": est["canal"]["vistas"], "suscriptores": est["canal"]["suscriptores"]}
        if not hc or hc[-1]["t"][:13] != punto["t"][:13]:
            hc.append(punto)
        est["historial_canal"] = hc[-500:]
    for i in range(0, len(ids), 50):
        r = requests.get("https://www.googleapis.com/youtube/v3/videos?part=statistics,status,contentDetails&id=" + ",".join(ids[i:i + 50]),
                         headers=cab, timeout=30)
        if r.status_code != 200:
            print("No pude leer estadísticas:", r.status_code, r.text[:200])
            continue
        for it in r.json().get("items", []):
            st, stt = it.get("statistics", {}), it.get("status", {})
            v = est["videos"].setdefault(it["id"], {"historial": []})
            v.update(vistas=int(st.get("viewCount", 0)), megusta=int(st.get("likeCount", 0)), comentarios=int(st.get("commentCount", 0)),
                     privacidad=stt.get("privacyStatus"), publicar=stt.get("publishAt"), estado_subida=stt.get("uploadStatus"),
                     duracion=it.get("contentDetails", {}).get("duration"))
            h = v["historial"]
            punto = {"t": ahora_utc.isoformat(timespec="minutes"), "vistas": v["vistas"], "megusta": v["megusta"]}
            if not h or h[-1]["t"][:13] != punto["t"][:13]:
                h.append(punto)
            v["historial"] = h[-240:]
    est["actualizado"] = ahora_utc.isoformat(timespec="seconds")
    guardar(rama, "estadisticas.json", est)
    print(f"Estadísticas: canal {est['canal'].get('vistas', '?')} vistas · {len(ids)} vídeos")


def main():
    ap = argparse.ArgumentParser(description="Programa los vídeos de la cola en YouTube y limpia los publicados.")
    ap.add_argument("--rama", required=True, help="carpeta con la rama «videos»")
    ap.add_argument("--simular", action="store_true")
    ap.add_argument("--ahora", help="fecha y hora UTC para pruebas, p. ej. 2026-11-20T10:00:00+00:00")
    args = ap.parse_args()
    rama = Path(args.rama)
    ahora = datetime.fromisoformat(args.ahora) if args.ahora else datetime.now(ZoneInfo("UTC"))
    if (rama / "pausa").exists():
        print("⏸ Publicación en pausa (existe el archivo «pausa» en la rama videos). No se sube nada.")
    else:
        hechas = programar(rama, args.simular, ahora)
        print(f"Programados: {len(hechas)}")
    borrados = limpiar(rama, args.simular, ahora)
    if not args.simular and os.environ.get("YT_REFRESH_TOKEN"):
        try:
            estadisticas(rama, ahora)
        except Exception as e:  # las cifras nunca deben romper la publicación
            print("Estadísticas no disponibles:", e)
    print(f"MP4 borrados: {len(borrados)}")
    out = os.environ.get("GITHUB_OUTPUT")
    if out:
        with open(out, "a") as f:
            f.write(f"borrados={len(borrados)}\n")


if __name__ == "__main__":
    main()
