#!/usr/bin/env python3
"""Publicador automático: programa en YouTube los vídeos de la cola y limpia los ya publicados.

Lo ejecuta GitHub Actions cada día (.github/workflows/youtube.yml) sobre una copia de la rama «videos»:

    python youtube/subir.py --rama /ruta/a/la/rama/videos            # de verdad
    python youtube/subir.py --rama ... --simular                    # solo dice lo que haría

En la rama «videos»:
  cola.json        franjas (10 al día: 6 Shorts y 4 largos) con su hora y la lista ordenada de vídeos a publicar
  publicados.json  lo ya subido: id de YouTube, cuándo se publica, cuándo se borró el MP4
  pausa            si existe este archivo, no se sube nada (se activa desde la web, página YouTube)

Cada vídeo se sube como privado con fecha de publicación (publishAt), así YouTube lo hace público solo a su
hora. Se marca como contenido sintético (IA) y no dirigido a niños. En cuanto YouTube confirma que lo ha procesado
(o, como muy tarde, un día después de subirlo) se borra el MP4 de la rama: se quedan la ficha y la miniatura con
el enlace a YouTube, y la web lo reproduce desde YouTube. La rama se compacta para liberar espacio de verdad.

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

HORAS_BORRAR = 24       # como muy tarde, aunque YouTube no haya confirmado el procesado
MARGEN_MIN = 40          # no programar nada para dentro de menos de 40 minutos
MAX_SUBIDAS = 20         # por ejecución (cupo de YouTube: 100 subidas al día)
LISTAS_CARPETA = {"curiosidades": "Curiosidades 💡", "ciencia": "Ciencia 🔬", "espacio": "Espacio 🪐", "animales": "Animales 🐙",
                  "misterio": "Misterio 🕵️", "terror": "Terror 👻", "historia": "Historia 🏛️", "aventura": "Aventura 🧭", "videojuegos": "Videojuegos 🎮",
                  "noticias": "Noticias 🌍"}
API = "https://www.googleapis.com/youtube/v3"
NOMBRE = os.environ.get("CANAL_NOMBRE", "Universo Curioso ES")
CATEGORIA = {"noticias": "25", "ciencia": "28", "espacio": "28", "animales": "28", "curiosidades": "27", "historia": "27",
             "misterio": "24", "terror": "24", "aventura": "24", "videojuegos": "20"}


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


def registrar(rama, tipo, texto, ruta=None, **extra):
    """Apunta un suceso en registro.json (lo muestra la web, en «Actividad»). tipo: programado, publicado, cola,
    borrado, eliminado, oculto, miniatura, lista, aviso."""
    reg = leer(rama, "registro.json", [])
    reg.append({"t": datetime.now(ZoneInfo("UTC")).isoformat(timespec="seconds"), "tipo": tipo, "texto": texto, "ruta": ruta, **extra})
    guardar(rama, "registro.json", reg[-600:])


def cuerpo_youtube(meta, ruta, cuando_utc):
    corto = ruta.startswith("shorts/")
    titulo = (meta.get("titulo") or meta.get("tema") or ruta.split("/")[-1]).strip()
    if corto and "#shorts" not in titulo.lower():
        titulo = f"{titulo} #Shorts"
    titulo = titulo[:100]
    fuentes = "\n".join(f"• {f}" for f in meta.get("fuentes", []))
    tags = meta.get("hashtags") or []
    if not tags:
        tags = {"ciencia": ["ciencia", "curiosidades", "datoscuriosos"], "espacio": ["espacio", "universo", "ciencia"],
                "animales": ["animales", "naturaleza", "curiosidades"], "misterio": ["misterio", "historia", "serie"],
                "terror": ["terror", "historiasdeterror", "serie"], "historia": ["historia", "curiosidades"],
                "aventura": ["supervivencia", "aventura", "serie"]}.get(meta.get("carpeta", ""), ["curiosidades", "sabiasque"])
    tags = [t.lstrip("#").replace(" ", "") for t in tags][:5]
    hashtags = " ".join("#" + t for t in (tags + (["shorts"] if corto else []))[:6])
    serie = f"\n\n▶ Serie «{meta['serie']}» completa en la lista del canal." if meta.get("serie") else ""
    descripcion = (meta.get("descripcion", "").strip() + serie + ("\n\nFuentes:\n" + fuentes if fuentes else "") +
                   "\n\n" + os.environ.get("CANAL_PIE", "🔔 Suscríbete a Universo Curioso ES 🔭: curiosidades y ciencia todos los días.") +
                   "\nVoz y animación generadas con IA (contenido sintético).\n\n" + hashtags)[:4900]
    etiquetas = list(dict.fromkeys(tags + [t for t in [meta.get("carpeta", ""), meta.get("serie", ""), *os.environ.get("CANAL_ETIQUETAS", "curiosidades,universo curioso").split(",")] if t]))
    return {
        "snippet": {"title": titulo, "description": descripcion, "tags": etiquetas[:15],
                    "categoryId": CATEGORIA.get(meta.get("carpeta", ""), "27"), "defaultLanguage": "es", "defaultAudioLanguage": "es"},
        "status": {"privacyStatus": "private", "publishAt": cuando_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
                   "selfDeclaredMadeForKids": False, "containsSyntheticMedia": True, "embeddable": True},
    }


# ------------------------------------------------------------------ principal

def reconciliar(rama, acceso, pub, cola, zona):
    """Apunta los vídeos de la cola que ya están en el canal pero no en publicados.json (p. ej. si una pasada se cortó
    a medias). Así nunca se sube dos veces el mismo vídeo."""
    cab = {"Authorization": f"Bearer {acceso}"}
    r = requests.get(f"{API}/channels?part=contentDetails&mine=true", headers=cab, timeout=30)
    if r.status_code != 200 or not r.json().get("items"):
        raise RuntimeError(f"no pude leer el canal ({r.status_code})")
    subidas = r.json()["items"][0]["contentDetails"]["relatedPlaylists"]["uploads"]
    r = requests.get(f"{API}/playlistItems?part=contentDetails&maxResults=50&playlistId={subidas}", headers=cab, timeout=30)
    ids = [i["contentDetails"]["videoId"] for i in r.json().get("items", [])] if r.status_code == 200 else []
    conocidos = {p.get("youtube") for p in pub}
    ids = [i for i in ids if i not in conocidos]
    if not ids:
        return 0
    r = requests.get(f"{API}/videos?part=snippet,status&id=" + ",".join(ids), headers=cab, timeout=30)
    en_canal = {it["snippet"]["title"]: it for it in (r.json().get("items", []) if r.status_code == 200 else [])}
    ya = {p["ruta"] for p in pub}
    nuevos = 0
    for franja in cola["franjas"]:
        for ruta in franja["videos"]:
            if ruta in ya:
                continue
            titulo = cuerpo_youtube(leer(rama, f"{ruta}.json", {}), ruta, datetime.now(ZoneInfo("UTC")))["snippet"]["title"]
            it = en_canal.pop(titulo, None)
            if not it:
                continue
            st = it["status"]
            cuando = datetime.fromisoformat((st.get("publishAt") or it["snippet"]["publishedAt"]).replace("Z", "+00:00")).astimezone(zona)
            reg = {"ruta": ruta, "franja": franja["id"], "youtube": it["id"], "url": f"https://youtu.be/{it['id']}",
                   "publicar_local": cuando.isoformat(), "subido": it["snippet"]["publishedAt"], "estado": st.get("privacyStatus"),
                   "recuperado": True}
            pub.append(reg)
            ya.add(ruta)
            meta = leer(rama, f"{ruta}.json", {})
            meta.update(youtube=it["id"], youtube_url=reg["url"], publicar=cuando.isoformat())
            guardar(rama, f"{ruta}.json", meta)
            print(f"↺ Ya estaba en el canal (lo apunto): {ruta} → {reg['url']} · {cuando:%d/%m %H:%M}")
            registrar(rama, "programado", f"«{it['snippet']['title']}» programado para el {cuando:%d/%m/%Y a las %H:%M}", ruta, cuando=cuando.isoformat())
            nuevos += 1
    return nuevos


def reprogramar(rama, acceso, pub, ahora_utc):
    """Cambia la fecha de publicación de vídeos ya programados (siguen privados hasta su nueva hora).
    En publicados.json: "reprogramar": "AAAA-MM-DDTHH:MM:SS+01:00" y, si cambia de franja, "reprogramar_franja"."""
    cambios = 0
    for p in pub:
        nuevo = p.get("reprogramar")
        if not nuevo or not p.get("youtube"):
            continue
        cuando = datetime.fromisoformat(nuevo)
        actual = datetime.fromisoformat(p["publicar_local"])
        if actual <= ahora_utc or cuando <= ahora_utc + timedelta(minutes=MARGEN_MIN):
            print(f"⚠ No reprogramo {p['ruta']}: ya se publicó o la nueva hora está demasiado cerca.")
            p.pop("reprogramar", None), p.pop("reprogramar_franja", None)
            cambios += 1
            continue
        cuerpo = {"id": p["youtube"], "status": {"privacyStatus": "private",
                  "publishAt": cuando.astimezone(ZoneInfo("UTC")).strftime("%Y-%m-%dT%H:%M:%SZ"),
                  "selfDeclaredMadeForKids": False, "containsSyntheticMedia": True, "embeddable": True}}
        r = requests.put(f"{API}/videos?part=status", headers={"Authorization": f"Bearer {acceso}", "Content-Type": "application/json"},
                         data=json.dumps(cuerpo), timeout=30)
        if r.status_code != 200:
            print(f"⚠ YouTube no dejó reprogramar {p['ruta']} ({r.status_code}): {r.text[:200]}")
            continue
        p["publicar_local"] = cuando.isoformat()
        if p.get("reprogramar_franja"):
            p["franja"] = p["reprogramar_franja"]
        p.pop("reprogramar", None), p.pop("reprogramar_franja", None)
        meta = leer(rama, f"{p['ruta']}.json", {})
        if meta:
            meta["publicar"] = cuando.isoformat()
            guardar(rama, f"{p['ruta']}.json", meta)
        print(f"⇢ Reprogramado: {p['ruta']} → {cuando:%d/%m %H:%M}")
        registrar(rama, "programado", f"Reprogramado para el {cuando:%d/%m/%Y a las %H:%M}", p["ruta"], cuando=cuando.isoformat())
        cambios += 1
    return cambios


def prestado(cola, franja, ya, rama):
    """Vídeo pendiente de otra franja del mismo tipo (Short/largo, GTA/normal) que tenga al menos 2 en cola.
    Se coge el ÚLTIMO de esa franja, para no quitarle el que le toca a ella."""
    tipo = "shorts/" if "short" in (franja.get("tipo", "") + franja["id"]).lower() and "largo" not in franja["id"] else None
    gta = franja["id"].startswith("gta")
    if gta:
        tipo = None  # las franjas de GTA admiten Short o largo
    mejor = None
    for f in cola["franjas"]:
        if f is franja or f["id"].startswith("gta") != gta:
            continue
        pend = [r for r in f["videos"] if r not in ya and (rama / f"{r}.mp4").exists()]
        if tipo:
            pend = [r for r in pend if r.startswith(tipo)]
        elif not gta:
            pend = [r for r in pend if r.startswith("largos/")]
        if len(pend) >= 2 and (not mejor or len(pend) > len(mejor)):
            mejor = pend
    return mejor[-1] if mejor else None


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
    if not simular:
        try:
            if reconciliar(rama, acceso, pub, cola, zona):
                guardar(rama, "publicados.json", pub)
                ya = {p["ruta"] for p in pub}
            if reprogramar(rama, acceso, pub, ahora_utc):
                guardar(rama, "publicados.json", pub)
        except Exception as e:  # sin esto no se arriesga a duplicar: no se sube nada
            print("No pude comprobar los vídeos que ya hay en el canal; no subo nada en esta pasada:", e)
            return []
        ocupadas = {(p["franja"], p["publicar_local"][:10]) for p in pub}
    hechas = []
    sin_miniaturas = False
    parar = False
    # YouTube deja subir unos 10 vídeos cada 24 h en este canal: contamos los de las últimas 24 h para no pasarnos.
    limite = cola.get("limite_diario", 10)
    recientes = sum(1 for p in pub if p.get("subido")
                    and ahora_utc - datetime.fromisoformat(p["subido"].replace("Z", "+00:00")) < timedelta(hours=24))
    libres = max(0, limite - recientes)
    if not libres:
        print(f"Ya se han subido {recientes} vídeos en las últimas 24 h (límite {limite}): espero a la siguiente pasada.")
    # «fijos»: vídeos concretos a un día y hora concretos (pedidos a mano); van antes que todo
    for f in cola.get("fijos", []):
        if len(hechas) >= min(MAX_SUBIDAS, libres) or parar:
            break
        ruta = f["ruta"]
        h, m = map(int, f["hora"].split(":"))
        y, mo, d = map(int, f["fecha"].split("-"))
        cuando = datetime(y, mo, d, h, m, tzinfo=zona)
        if f.get("ahora"):  # noticias: salen enseguida (YouTube pide la hora de publicación unos minutos en el futuro)
            cuando = max(cuando, ahora + timedelta(minutes=12))
        if ruta in ya or (cuando < ahora + timedelta(minutes=MARGEN_MIN) and not f.get("ahora")) or cuando.date() > ahora.date() + timedelta(days=1) \
                or not (rama / f"{ruta}.mp4").exists():
            continue
        meta = leer(rama, f"{ruta}.json", {})
        cuerpo = cuerpo_youtube(meta, ruta, cuando.astimezone(ZoneInfo("UTC")))
        print(f"→ fijo {cuando:%d/%m %H:%M}: {ruta} · «{cuerpo['snippet']['title']}»")
        if simular:
            vid, estado = "SIMULADO", "private"
        else:
            try:
                res = subir_video(acceso, rama / f"{ruta}.mp4", cuerpo)
            except Exception as e:
                print(f"⛔ Paro las subidas de esta pasada: {e}")
                parar = True
                break
            vid, estado = res["id"], res.get("status", {}).get("privacyStatus")
            mini = rama / f"{ruta}.mini.jpg"
            if mini.exists():
                ok, info = subir_miniatura(acceso, vid, mini)
                print("   miniatura:", "ok" if ok else "no se pudo")
        reg = {"ruta": ruta, "franja": f.get("franja", "fijo"), "youtube": vid, "url": f"https://youtu.be/{vid}",
               "publicar_local": cuando.isoformat(), "subido": ahora_utc.isoformat(timespec="seconds"), "estado": estado}
        pub.append(reg)
        ya.add(ruta)
        meta.update(youtube=vid, youtube_url=reg["url"], publicar=cuando.isoformat())
        if not simular:
            guardar(rama, f"{ruta}.json", meta)
            guardar(rama, "publicados.json", pub)
            registrar(rama, "programado", f"«{cuerpo['snippet']['title']}» subido y programado para el {cuando:%d/%m/%Y a las %H:%M}", ruta,
                      cuando=cuando.isoformat(), url=reg["url"])
        hechas.append(reg)
    # Las franjas con menor «prioridad» se suben primero (YouTube limita las subidas diarias del canal);
    # «desde» / «hasta» (AAAA-MM-DD) limitan las fechas de una franja especial (p. ej. GTA 6).
    # Las prioritarias (GTA 6, prioridad 1) van ANTES que todo, también las de mañana: así el cupo diario nunca
    # se gasta en vídeos normales dejando un día sin GTA. Después, las normales de hoy y de mañana.
    orden = sorted(cola["franjas"], key=lambda f: (f.get("prioridad", 5), f["hora"]))
    dias = (ahora.date(), ahora.date() + timedelta(days=1))
    plan = [(d, f) for f in orden if f.get("prioridad", 5) <= 1 for d in dias]
    plan += [(d, f) for d in dias for f in orden if f.get("prioridad", 5) > 1]
    solo_gta = set(cola.get("dias_solo_prioritarias", []))  # días en que solo entran vídeos nuevos de franjas prioritarias
    for dia, franja in plan:
        if not (franja.get("desde", "0000") <= dia.isoformat() <= franja.get("hasta", "9999")):
            continue
        if dia.isoformat() in solo_gta and franja.get("prioridad", 5) > 1:
            continue
        if len(hechas) >= min(MAX_SUBIDAS, libres) or parar:
            break
        h, m = map(int, franja["hora"].split(":"))
        cuando = datetime(dia.year, dia.month, dia.day, h, m, tzinfo=zona)
        if cuando < ahora + timedelta(minutes=MARGEN_MIN) or (franja["id"], dia.isoformat()) in ocupadas:
            continue
        ruta = next((r for r in franja["videos"] if r not in ya and (rama / f"{r}.mp4").exists()), None)
        if not ruta:  # que ninguna franja se quede sin vídeo: se lo presta la franja con más del mismo tipo
            ruta = prestado(cola, franja, ya, rama)
            if ruta:
                print(f"↪ «{franja['id']}» estaba vacía: le presto {ruta}")
        if not ruta:
            print(f"⚠ La franja «{franja['id']}» no tiene vídeos listos para el {dia}.")
            continue
        meta = leer(rama, f"{ruta}.json", {})
        cuerpo = cuerpo_youtube(meta, ruta, cuando.astimezone(ZoneInfo("UTC")))
        print(f"→ {franja['id']} {cuando:%d/%m %H:%M}: {ruta} · «{cuerpo['snippet']['title']}»")
        mini_hecha = False
        if simular:
            vid, estado = "SIMULADO", "private"
        else:
            try:
                res = subir_video(acceso, rama / f"{ruta}.mp4", cuerpo)
            except Exception as e:
                print(f"⛔ Paro las subidas de esta pasada: {e}")
                registrar(rama, "aviso", "YouTube ha puesto tope a las subidas de hoy; lo que falta se sube en la siguiente pasada"
                          if "uploadLimitExceeded" in str(e) else f"No se pudo subir «{cuerpo['snippet']['title']}»", ruta)
                if "uploadLimitExceeded" in str(e):
                    print("   YouTube limita cuántos vídeos sube este canal al día; lo que falte se sube en la siguiente pasada.")
                parar = True
                break
            vid, estado = res["id"], res.get("status", {}).get("privacyStatus")
            mini = rama / f"{ruta}.mini.jpg" if (rama / f"{ruta}.mini.jpg").exists() else rama / f"{ruta}.jpg"
            if not sin_miniaturas and mini.exists() and (ruta.startswith("largos/") or mini.name.endswith(".mini.jpg")):
                ok, info = subir_miniatura(acceso, vid, mini)
                print("   miniatura:", "ok" if ok else "no se pudo")
                mini_hecha = ok
                if not ok and "permissions" in info:
                    sin_miniaturas = True
                    print("   ⚠ YouTube no deja poner miniaturas: hay que verificar el canal con el teléfono en youtube.com/verify")
        reg = {"ruta": ruta, "franja": franja["id"], "youtube": vid, "url": f"https://youtu.be/{vid}",
               "publicar_local": cuando.isoformat(), "subido": ahora_utc.isoformat(timespec="seconds"), "estado": estado}
        if mini_hecha:
            reg["mini_ok"] = True
        pub.append(reg)
        ya.add(ruta)
        ocupadas.add((franja["id"], dia.isoformat()))
        meta.update(youtube=vid, youtube_url=reg["url"], publicar=cuando.isoformat())
        if not simular:
            guardar(rama, f"{ruta}.json", meta)
            guardar(rama, "publicados.json", pub)  # apuntado al momento: si algo falla después, no se duplica
            registrar(rama, "programado", f"«{cuerpo['snippet']['title']}» subido y programado para el {cuando:%d/%m/%Y a las %H:%M}", ruta,
                      cuando=cuando.isoformat(), url=reg["url"])
        hechas.append(reg)
    if not simular:
        guardar(rama, "publicados.json", pub)
    return hechas


def limpiar(rama, simular, ahora_utc):
    """Borra el MP4 de lo ya subido a YouTube (se queda la ficha con el enlace; la web lo ve desde YouTube)."""
    pub = leer(rama, "publicados.json", [])
    est = leer(rama, "estadisticas.json", {}).get("videos", {})
    borrados = []
    for p in pub:
        if p.get("borrado") or p.get("youtube") in (None, "SIMULADO"):
            continue
        procesado = est.get(p["youtube"], {}).get("estado_subida") == "processed"
        subido = datetime.fromisoformat(p.get("subido") or p["publicar_local"])
        if procesado or ahora_utc >= subido + timedelta(hours=HORAS_BORRAR):
            mp4 = rama / f"{p['ruta']}.mp4"
            if mp4.exists():
                print(f"🗑 {p['ruta']}.mp4 (ya está en YouTube: {p.get('url')})")
                if not simular:
                    mp4.unlink()
                    registrar(rama, "borrado", f"MP4 de «{p['ruta'].split('/')[-1]}» borrado de GitHub (ya está en YouTube)", p["ruta"])
                borrados.append(p["ruta"])
            p["borrado"] = ahora_utc.isoformat(timespec="seconds")
    if not simular:
        guardar(rama, "publicados.json", pub)
    return borrados


def listas(rama, acceso):
    """Mete cada vídeo subido en la lista de su carpeta y, si es de una serie, en la lista de la serie (las crea si hace falta)."""
    pub = leer(rama, "publicados.json", [])
    ids = leer(rama, "playlists.json", {})
    cab = {"Authorization": f"Bearer {acceso}", "Content-Type": "application/json"}

    def lista(nombre, descripcion):
        if nombre in ids:
            return ids[nombre]
        r = requests.post(f"{API}/playlists?part=snippet,status", headers=cab, timeout=30, json={
            "snippet": {"title": nombre[:150], "description": descripcion[:4900], "defaultLanguage": "es"}, "status": {"privacyStatus": "public"}})
        if r.status_code != 200:
            raise PermissionError(f"{r.status_code} {r.text[:200]}")
        ids[nombre] = r.json()["id"]
        print(f"📁 Lista creada: {nombre}")
        return ids[nombre]

    hechos = 0
    try:
        for p in pub:
            if p.get("listas_ok") or p.get("youtube") in (None, "SIMULADO"):
                continue
            meta = leer(rama, f"{p['ruta']}.json", {})
            destino = []
            if meta.get("carpeta") in LISTAS_CARPETA:
                destino.append(lista(LISTAS_CARPETA[meta["carpeta"]], f"Vídeos de {meta['carpeta']} de {NOMBRE}."))
            if meta.get("serie"):
                destino.append(lista(f"{meta['serie']} · Serie completa", f"Todos los episodios de «{meta['serie']}», en orden. {NOMBRE}."))
            if p["ruta"].startswith("shorts/"):
                destino.append(lista("Shorts ⚡", f"Todos los Shorts de {NOMBRE}."))
            for pl in destino:
                r = requests.post(f"{API}/playlistItems?part=snippet", headers=cab, timeout=30, json={
                    "snippet": {"playlistId": pl, "resourceId": {"kind": "youtube#video", "videoId": p["youtube"]}}})
                if r.status_code not in (200, 409):
                    raise PermissionError(f"{r.status_code} {r.text[:200]}")
            p["listas_ok"] = True
            hechos += 1
            if destino:
                nombres = [n for n, i in ids.items() if i in destino]
                registrar(rama, "lista", f"Añadido a {', '.join(nombres)}", p["ruta"])
    except PermissionError as e:
        print("Listas pendientes (¿falta reconectar YouTube con permiso para gestionar el canal?):", e)
    guardar(rama, "playlists.json", ids)
    guardar(rama, "publicados.json", pub)
    print(f"Listas: {hechos} vídeos colocados")


def miniaturas_pendientes(rama, acceso):
    """Pone la miniatura de diseño a los vídeos que se subieron sin ella (p. ej. antes de verificar el canal)."""
    pub = leer(rama, "publicados.json", [])
    hechas = 0
    for p in pub:
        if p.get("mini_ok") or p.get("youtube") in (None, "SIMULADO") or p.get("mini_intentos", 0) >= 3:
            continue
        mini = rama / f"{p['ruta']}.mini.jpg"
        if not mini.exists():
            p["mini_ok"] = True
            continue
        ok, info = subir_miniatura(acceso, p["youtube"], mini)
        if ok:
            p["mini_ok"] = True
            hechas += 1
            registrar(rama, "miniatura", "Miniatura de diseño puesta en YouTube", p["ruta"])
        elif "permissions" in info:
            print("Miniaturas: el canal aún no tiene permiso (verificación por teléfono).")
            break
        else:
            p["mini_intentos"] = p.get("mini_intentos", 0) + 1
    guardar(rama, "publicados.json", pub)
    print(f"Miniaturas puestas ahora: {hechas}")


BUSQUEDAS = ["curiosidades", "datos curiosos", "misterio sin resolver", "historia de terror", "ciencia explicada",
             "sabías que", "espacio universo", "supervivencia",
             "cuerpo humano por qué", "animales increíbles", "qué pasaría si", "por qué", "naturaleza rara", "navidad curiosidades"]


def tendencias(rama, acceso, ahora_utc):
    """Una vez al día: lo más visto en España y los Shorts en español que más funcionan esta semana (para el productor)."""
    t = leer(rama, "tendencias.json", {})
    if t.get("fecha") == ahora_utc.date().isoformat():
        return
    cab = {"Authorization": f"Bearer {acceso}"}

    def detalles(ids):
        if not ids:
            return []
        r = requests.get(f"{API}/videos?part=snippet,statistics,contentDetails&id=" + ",".join(ids[:50]), headers=cab, timeout=30)
        out = []
        for it in (r.json().get("items", []) if r.status_code == 200 else []):
            st, sn = it.get("statistics", {}), it["snippet"]
            out.append({"id": it["id"], "titulo": sn.get("title"), "canal": sn.get("channelTitle"), "publicado": sn.get("publishedAt"),
                        "vistas": int(st.get("viewCount", 0)), "megusta": int(st.get("likeCount", 0) or 0),
                        "comentarios": int(st.get("commentCount", 0) or 0), "duracion": it.get("contentDetails", {}).get("duration"),
                        "etiquetas": (sn.get("tags") or [])[:12], "descripcion": (sn.get("description") or "")[:400]})
        return sorted(out, key=lambda x: -x["vistas"])

    populares = {}
    for cat in ("", "28", "27", "24"):
        r = requests.get(f"{API}/videos?part=id&chart=mostPopular&regionCode=ES&maxResults=25" + (f"&videoCategoryId={cat}" if cat else ""),
                         headers=cab, timeout=30)
        if r.status_code == 200:
            populares[cat or "todo"] = detalles([i["id"] for i in r.json().get("items", [])])
    semana = (ahora_utc - timedelta(days=7)).strftime("%Y-%m-%dT%H:%M:%SZ")
    shorts = {}
    for q in BUSQUEDAS:
        r = requests.get(f"{API}/search", headers=cab, timeout=30, params={
            "part": "id", "q": q + " #shorts", "type": "video", "videoDuration": "short", "order": "viewCount",
            "publishedAfter": semana, "regionCode": "ES", "relevanceLanguage": "es", "maxResults": 12})
        if r.status_code == 200:
            shorts[q] = detalles([i["id"]["videoId"] for i in r.json().get("items", [])])
    refs = leer(rama, "referencias.json", [])
    t = {"fecha": ahora_utc.date().isoformat(), "populares_es": populares, "shorts_semana": shorts,
         "referencias": detalles([x["id"] if isinstance(x, dict) else x for x in refs])}
    guardar(rama, "tendencias.json", t)
    print(f"Tendencias: {sum(len(v) for v in populares.values())} populares, {sum(len(v) for v in shorts.values())} shorts de la semana")


def retencion(acceso, ids, ahora_utc):
    """Retención media de cada vídeo (YouTube Analytics). Necesita el permiso yt-analytics.readonly y la «YouTube
    Analytics API» activada en Google Cloud; si no, devuelve {} sin romper nada. Los datos llegan con 1-2 días de retraso."""
    if not ids:
        return {}
    r = requests.get("https://youtubeanalytics.googleapis.com/v2/reports", headers={"Authorization": f"Bearer {acceso}"}, timeout=30, params={
        "ids": "channel==MINE", "startDate": "2026-01-01", "endDate": ahora_utc.date().isoformat(),
        "metrics": "views,averageViewDuration,averageViewPercentage,likes,subscribersGained", "dimensions": "video",
        "filters": "video==" + ",".join(ids[:200]), "maxResults": 200, "sort": "-views"})
    if r.status_code != 200:
        print("Retención no disponible:", r.status_code, r.text[:160])
        return {}
    cols = [c["name"] for c in r.json().get("columnHeaders", [])]
    return {fila[0]: dict(zip(cols[1:], fila[1:])) for fila in r.json().get("rows", [])}


def seguimiento(rama, acceso, ahora_utc):
    """Cada hora: cómo evoluciona cada vídeo (vistas en la última hora, media, tendencia, retención) y alertas si uno
    despega. Lo escribe en seguimiento.json para la web, el analista y el productor."""
    pub = leer(rama, "publicados.json", [])
    est = leer(rama, "estadisticas.json", {}).get("videos", {})
    seg = leer(rama, "seguimiento.json", {"videos": {}, "alertas": []})
    ids = [p["youtube"] for p in pub if p.get("youtube") not in (None, "SIMULADO")]
    ret = retencion(acceso, ids, ahora_utc)
    for p in pub:
        vid = p.get("youtube")
        s = est.get(vid)
        if not s or datetime.fromisoformat(p["publicar_local"]) > ahora_utc:
            continue
        h = s.get("historial", [])
        horas = max(1.0, (ahora_utc - datetime.fromisoformat(p["publicar_local"])).total_seconds() / 3600)
        ultima = (h[-1]["vistas"] - h[-2]["vistas"]) if len(h) >= 2 else s.get("vistas", 0)
        anterior = (h[-2]["vistas"] - h[-3]["vistas"]) if len(h) >= 3 else None
        media = s.get("vistas", 0) / horas
        meta = leer(rama, f"{p['ruta']}.json", {})
        r = ret.get(vid, {})
        v = {"titulo": meta.get("titulo", p["ruta"]), "youtube": vid, "horas": round(horas, 1), "vistas": s.get("vistas", 0),
             "ultima_hora": ultima, "media_h": round(media, 1),
             "tendencia": "↑" if anterior is not None and ultima > anterior else ("↓" if anterior is not None and ultima < anterior else "="),
             "megusta": s.get("megusta", 0), "comentarios": s.get("comentarios", 0)}
        if r:
            v.update(retencion_pct=round(float(r.get("averageViewPercentage", 0)), 1), duracion_media_s=int(r.get("averageViewDuration", 0)),
                     subs_ganados=int(r.get("subscribersGained", 0)))
        seg["videos"][p["ruta"]] = v
        # alerta: un vídeo que despega (la última hora vale 3 veces su media y al menos 20 vistas)
        ya = [a for a in seg["alertas"] if a["ruta"] == p["ruta"]]
        if ultima >= max(20, 3 * media) and (not ya or ahora_utc - datetime.fromisoformat(ya[-1]["t"]) > timedelta(hours=6)):
            texto = f"«{v['titulo']}» está despegando: +{ultima} vistas en la última hora (×{ultima / max(media, 0.1):.0f} su media)"
            seg["alertas"].append({"t": ahora_utc.isoformat(timespec="seconds"), "ruta": p["ruta"], "texto": texto})
            registrar(rama, "alerta", texto, p["ruta"], url=p.get("url"))
            print("🔥", texto)
    seg["alertas"] = seg["alertas"][-100:]
    seg["actualizado"] = ahora_utc.isoformat(timespec="seconds")
    seg["con_retencion"] = bool(ret)
    guardar(rama, "seguimiento.json", seg)


def suma_vistas_canal(cab, subidas):
    """Suma las visitas de todos los vídeos del canal (lista de subidas), que YouTube actualiza mucho antes que el total."""
    if not subidas:
        return 0
    ids, token_pag = [], None
    for _ in range(20):  # hasta 1.000 vídeos
        params = {"part": "contentDetails", "playlistId": subidas, "maxResults": 50}
        if token_pag:
            params["pageToken"] = token_pag
        r = requests.get(f"{API}/playlistItems", headers=cab, params=params, timeout=30)
        if r.status_code != 200:
            return 0
        ids += [i["contentDetails"]["videoId"] for i in r.json().get("items", [])]
        token_pag = r.json().get("nextPageToken")
        if not token_pag:
            break
    total = 0
    for i in range(0, len(ids), 50):
        r = requests.get(f"{API}/videos?part=statistics&id=" + ",".join(ids[i:i + 50]), headers=cab, timeout=30)
        if r.status_code == 200:
            total += sum(int(it.get("statistics", {}).get("viewCount", 0)) for it in r.json().get("items", []))
    return total


def informe_auto(rama, ahora_utc):
    """Informe diario automático y gratis (sin Claude): números del seguimiento y de las tendencias. Lo escribe a partir
    de la 01:00 (Madrid) si aún no hay informe de hoy; Claude (analista, 02:58) lo sustituye por el suyo."""
    madrid = ahora_utc.astimezone(ZoneInfo("Europe/Madrid"))
    hoy = madrid.date().isoformat()
    inf = leer(rama, "informes.json", [])
    if any(r.get("fecha") == hoy for r in inf) or madrid.hour < 1:
        return
    seg = leer(rama, "seguimiento.json", {}).get("videos", {})
    ten = leer(rama, "tendencias.json", {})
    vids = [v for v in seg.values() if v.get("horas", 0) >= 3]
    vids.sort(key=lambda v: -v.get("media_h", 0))
    metas = {}
    for ruta, v in seg.items():
        m = leer(rama, f"{ruta}.json", {})
        metas[v.get("titulo")] = (m.get("carpeta", "?"), m.get("estilo", "?"))
    corto = lambda t: (t or "")[:48]
    funciona = [f"«{corto(v['titulo'])}»: {v['media_h']:.0f} vistas/h" + (f", {v['retencion_pct']} % retención" if v.get("retencion_pct") else "")
                for v in vids[:2]]
    mejorar = [f"«{corto(v['titulo'])}» va flojo ({v['media_h']:.1f} vistas/h): gancho más directo" for v in vids[-1:] if len(vids) > 3]
    baja = [v for v in vids if v.get("retencion_pct") and v["retencion_pct"] < 40]
    if baja:
        mejorar.append(f"Retención baja en «{corto(baja[0]['titulo'])}» ({baja[0]['retencion_pct']} %): acortar el inicio")
    shorts = [x for lista in ten.get("shorts_semana", {}).values() for x in lista]
    shorts.sort(key=lambda x: -x.get("vistas", 0))
    vistos, ganchos = set(), []
    for x in shorts:
        t = (x.get("titulo") or "").split("#")[0].strip()
        if t and t not in vistos and "¿" in t:
            ganchos.append(f"«{t[:60]}» ({x['vistas'] / 1e6:.1f} M)" if x["vistas"] >= 1e6 else f"«{t[:60]}» ({x['vistas'] // 1000} mil)")
            vistos.add(t)
        if len(ganchos) == 2:
            break
    populares = [x.get("titulo", "") for x in ten.get("populares_es", {}).get("todo", [])[:12]]
    gta = sum("GTA" in t.upper() for t in populares)
    temas = sorted(((q, sum(x.get("vistas", 0) for x in l[:5])) for q, l in ten.get("shorts_semana", {}).items()), key=lambda z: -z[1])
    otros = ([f"GTA 6: {gta} de los 12 vídeos más vistos hoy en España"] if gta else []) + \
            [f"Shorts que más suben esta semana: {', '.join(q for q, _ in temas[:2])}"] if temas else []
    probar = ["NUEVO: 1 vídeo en un estilo que el canal nunca ha probado"]  # reparto pedido por el dueño
    if vids:
        carpeta, estilo = metas.get(vids[0]["titulo"], ("?", "?"))
        probar.append(f"MÍO: {carpeta} en estilo {estilo} (lo que mejor va)")
    else:
        probar.append("MÍO: repetir el estilo propio con más vistas por hora")
    probar.append(f"OTROS: Short de {temas[0][0]}, lo que más sube esta semana" if temas
                  else "OTROS: títulos en pregunta, como los Shorts que más funcionan")
    total_24 = sum(v.get("ultima_hora", 0) for v in seg.values())
    resumen = (f"Lo que mejor va: «{corto(vids[0]['titulo'])}» ({vids[0]['media_h']:.0f} vistas/h)." if vids
               else "Aún no hay vídeos con datos suficientes.")
    inf.append({"fecha": hoy, "hora": madrid.strftime("%H:%M"), "auto": True, "resumen": resumen,
                "funciona": funciona, "ganchos": ganchos, "mejorar": mejorar[:2], "otros_canales": otros[:2], "probar": probar[:3]})
    guardar(rama, "informes.json", inf[-60:])
    registrar(rama, "lista", "Informe diario automático escrito (gratis, sin Claude)")
    print("Informe automático escrito:", resumen, total_24)


def estadisticas(rama, ahora_utc):
    """Lee de YouTube las cifras del canal y de cada vídeo subido y las guarda (con historial) en estadisticas.json."""
    pub = leer(rama, "publicados.json", [])
    ids = [p["youtube"] for p in pub if p.get("youtube") not in (None, "SIMULADO")]
    est = leer(rama, "estadisticas.json", {"canal": {}, "videos": {}, "historial_canal": []})
    acceso = token()
    cab = {"Authorization": f"Bearer {acceso}"}
    r = requests.get("https://www.googleapis.com/youtube/v3/channels?part=snippet,statistics,contentDetails&mine=true", headers=cab, timeout=30)
    if r.status_code == 200 and r.json().get("items"):
        c = r.json()["items"][0]
        st = c.get("statistics", {})
        # El total del canal (viewCount) YouTube lo recalcula con mucho retraso (a veces 1 vez al día). Las visitas de
        # cada vídeo se actualizan casi al momento, así que sumamos las de TODOS los vídeos del canal y nos quedamos
        # con la cifra más alta de las dos.
        suma = suma_vistas_canal(cab, c.get("contentDetails", {}).get("relatedPlaylists", {}).get("uploads"))
        est["canal"] = {"titulo": c["snippet"].get("title", ""), "foto": c["snippet"].get("thumbnails", {}).get("default", {}).get("url", ""),
                        "suscriptores": int(st.get("subscriberCount", 0)), "vistas": max(int(st.get("viewCount", 0)), suma),
                        "vistas_youtube": int(st.get("viewCount", 0)), "vistas_suma_videos": suma,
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
        vistos = {it["id"] for it in r.json().get("items", [])}
        for vid in ids[i:i + 50]:
            v = est["videos"].setdefault(vid, {"historial": []})
            if vid not in vistos and not v.get("eliminado"):
                v["eliminado"] = True
                ruta = next((p["ruta"] for p in pub if p.get("youtube") == vid), None)
                registrar(rama, "eliminado", f"El vídeo {vid} ya no está en YouTube (eliminado)", ruta)
        for it in r.json().get("items", []):
            st, stt = it.get("statistics", {}), it.get("status", {})
            v = est["videos"].setdefault(it["id"], {"historial": []})
            antes = v.get("privacidad")
            ruta = next((p["ruta"] for p in pub if p.get("youtube") == it["id"]), None)
            if antes == "public" and stt.get("privacyStatus") in ("private", "unlisted"):
                registrar(rama, "oculto", f"El vídeo {it['id']} ha pasado a {'privado' if stt.get('privacyStatus') == 'private' else 'oculto'}", ruta)
            if antes and antes != "public" and stt.get("privacyStatus") == "public":
                registrar(rama, "publicado", "Ya es público en YouTube", ruta, url=f"https://youtu.be/{it['id']}")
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
    try:
        listas(rama, acceso)
    except Exception as e:
        print("Listas no disponibles:", e)
    try:
        miniaturas_pendientes(rama, acceso)
    except Exception as e:
        print("Miniaturas pendientes no disponibles:", e)
    try:
        tendencias(rama, acceso, ahora_utc)
    except Exception as e:
        print("Tendencias no disponibles:", e)
    try:
        seguimiento(rama, acceso, ahora_utc)
    except Exception as e:
        print("Seguimiento no disponible:", e)
    try:
        informe_auto(rama, ahora_utc)
    except Exception as e:
        print("Informe automático no disponible:", e)
    print(f"Estadísticas: canal {est['canal'].get('vistas', '?')} vistas · {len(ids)} vídeos")


def main():
    ap = argparse.ArgumentParser(description="Programa los vídeos de la cola en YouTube y limpia los publicados.")
    ap.add_argument("--rama", required=True, help="carpeta con la rama «videos»")
    ap.add_argument("--simular", action="store_true")
    ap.add_argument("--ahora", help="fecha y hora UTC para pruebas, p. ej. 2026-11-20T10:00:00+00:00")
    args = ap.parse_args()
    rama = Path(args.rama)
    ahora = datetime.fromisoformat(args.ahora) if args.ahora else datetime.now(ZoneInfo("UTC"))
    if not args.simular and os.environ.get("YT_REFRESH_TOKEN"):
        # SEGURO: la llave tiene que ser de ESTE canal (si se reconectó en el hueco equivocado, no se sube nada)
        try:
            cab = {"Authorization": f"Bearer {token()}"}
            titulo = requests.get(f"{API}/channels?part=snippet&mine=true", headers=cab, timeout=30).json()["items"][0]["snippet"]["title"]
        except Exception as e:
            titulo = None
            print("No pude comprobar de qué canal es la llave:", e)
        esperado = NOMBRE.lower().split()[0:2]
        if titulo and [w for w in titulo.lower().split()[0:2]] != esperado:
            print(f"⛔ La llave es del canal «{titulo}», pero esta tarea es de «{NOMBRE}». No subo nada.")
            registrar(rama, "alerta", f"Llave equivocada: es de «{titulo}» y debería ser de «{NOMBRE}». "
                      "Reconecta este canal en la web (Studio → elige el canal → Ajustes → Reconectar).")
            return
        print(f"✓ Llave del canal correcto: «{titulo}»")
    if (rama / "pausa").exists():
        print("⏸ Publicación en pausa (existe el archivo «pausa» en la rama videos). No se sube nada.")
    else:
        hechas = programar(rama, args.simular, ahora)
        print(f"Programados: {len(hechas)}")
    if not args.simular and os.environ.get("YT_REFRESH_TOKEN"):
        try:
            estadisticas(rama, ahora)
        except Exception as e:  # las cifras nunca deben romper la publicación
            print("Estadísticas no disponibles:", e)
        try:  # responder comentarios nuevos (desde el 04/12/2026) con la IA gratis
            import comentarios
            cab = {"Authorization": f"Bearer {token()}"}
            canal_id = requests.get(f"{API}/channels?part=id&mine=true", headers=cab, timeout=30).json()["items"][0]["id"]
            n = comentarios.responder(rama, cab, canal_id, lambda tipo, texto: registrar(rama, tipo, texto))
            print(f"Comentarios respondidos: {n}")
        except Exception as e:  # nunca rompe la publicación
            print("Comentarios no disponibles:", e)
    borrados = limpiar(rama, args.simular, ahora)
    print(f"MP4 borrados: {len(borrados)}")
    out = os.environ.get("GITHUB_OUTPUT")
    if out:
        with open(out, "a") as f:
            f.write(f"borrados={len(borrados)}\n")


if __name__ == "__main__":
    main()
