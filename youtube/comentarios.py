"""Responde a los comentarios nuevos de los vídeos del canal, desde la misma cuenta, con algo relacionado con el
vídeo y con lo que ha dicho la persona. Lo llama subir.py en cada pasada (gratis: la respuesta la escribe Gemini).

- Solo comentarios publicados desde el 04/12/2026 (lo pidió el dueño) y que aún no tengan respuesta del canal.
- Nada de responder a spam, insultos, enlaces o comentarios sin sentido: la IA contesta «SALTAR» y se deja estar.
- Como mucho MAX_POR_PASADA respuestas por pasada (cada respuesta gasta 50 unidades de la cuota diaria de YouTube).
- Guarda en la rama del canal `comentarios.json` (respondidos y saltados) y un aviso en registro si falta permiso.
"""
import json
import os
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import requests

API = "https://www.googleapis.com/youtube/v3"
DESDE = "2026-12-04T00:00:00Z"
MAX_POR_PASADA = 15
NOMBRE = os.environ.get("CANAL_NOMBRE", "Universo Curioso ES")

PROMPT = """Eres quien lleva el canal de YouTube «{canal}» (en español). Alguien ha comentado en tu vídeo:

Vídeo: «{titulo}»
De qué trata: {descripcion}

Comentario de {autor}: «{comentario}»

Escribe UNA respuesta corta (1-2 frases, máximo 220 caracteres), cercana y natural, en el idioma del comentario,
relacionada con el vídeo y con lo que dice la persona: agradece, responde su duda con datos del vídeo (nada inventado:
si no lo sabes, dilo con naturalidad) o invítale a opinar. Sin enlaces, sin pedir suscripciones en cada respuesta,
como mucho 1 emoji. Si el comentario es spam, publicidad, un enlace, un insulto, odio, contenido sexual o no tiene
sentido, responde exactamente SALTAR.
Responde SOLO con el texto de la respuesta (o SALTAR)."""


def _gemini(prompt):
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import noticias  # reutiliza la elección automática de modelo gratis
    clave = os.environ.get("GOOGLE_AI_KEY")
    if not clave:
        return None
    cuerpo = json.dumps({"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"temperature": 0.7}}).encode()
    for m in noticias.modelos(clave)[:3]:
        try:
            r = urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent",
                                       data=cuerpo, headers={"Content-Type": "application/json", "x-goog-api-key": clave})
            return json.load(urllib.request.urlopen(r, timeout=60))["candidates"][0]["content"]["parts"][0]["text"].strip()
        except Exception:
            continue
    return None


def responder(rama, cab, canal_id, registrar=None):
    est_f = Path(rama) / "comentarios.json"
    est = json.loads(est_f.read_text(encoding="utf-8")) if est_f.exists() else {"respondidos": [], "saltados": []}
    hechos = set(est["respondidos"]) | set(est["saltados"])
    r = requests.get(f"{API}/commentThreads", headers=cab, timeout=30, params={
        "part": "snippet", "allThreadsRelatedToChannelId": canal_id, "maxResults": 50, "order": "time", "textFormat": "plainText"})
    if r.status_code != 200:
        print(f"Comentarios: no pude leerlos ({r.status_code}) {r.text[:300]}")
        try:  # qué permisos tiene de verdad la llave guardada (para saber si hay que reconectar)
            tok = cab.get("Authorization", "").split()[-1]
            info = requests.get("https://oauth2.googleapis.com/tokeninfo", params={"access_token": tok}, timeout=20).json()
            print("Comentarios: permisos de la llave →", info.get("scope", info))
        except Exception:
            pass
        if r.status_code == 403 and registrar and not est.get("avisado_permiso"):
            registrar("aviso", "Para responder comentarios hay que reconectar el canal: web → Studio → Ajustes → Reconectar")
            est["avisado_permiso"] = True
            est_f.write_text(json.dumps(est, ensure_ascii=False, indent=1), encoding="utf-8")
        return 0
    est.pop("avisado_permiso", None)
    titulos = {}
    nuevos = 0
    for th in r.json().get("items", []):
        top = th["snippet"]["topLevelComment"]
        s = top["snippet"]
        if top["id"] in hechos or s.get("publishedAt", "") < DESDE or s.get("authorChannelId", {}).get("value") == canal_id:
            continue
        if th["snippet"].get("totalReplyCount", 0) and _ya_respondido(cab, top["id"], canal_id):
            est["respondidos"].append(top["id"])
            continue
        if nuevos >= MAX_POR_PASADA:
            break
        vid = s.get("videoId") or th["snippet"].get("videoId")
        if vid not in titulos:
            v = requests.get(f"{API}/videos", headers=cab, timeout=30, params={"part": "snippet", "id": vid}).json().get("items", [{}])
            sn = (v[0] if v else {}).get("snippet", {})
            titulos[vid] = (sn.get("title", ""), sn.get("description", "")[:600])
        titulo, desc = titulos[vid]
        texto = _gemini(PROMPT.format(canal=NOMBRE, titulo=titulo, descripcion=desc, autor=s.get("authorDisplayName", ""),
                                      comentario=s.get("textDisplay", "")[:800]))
        if not texto:
            print("Comentarios: sin IA ahora mismo, sigo en la próxima pasada")
            break
        if texto.strip().upper().startswith("SALTAR"):
            est["saltados"].append(top["id"])
            continue
        resp = requests.post(f"{API}/comments?part=snippet", headers={**cab, "Content-Type": "application/json"}, timeout=30,
                             json={"snippet": {"parentId": top["id"], "textOriginal": texto[:480]}})
        if resp.status_code == 403 and "insufficient" in resp.text.lower():
            print("Comentarios: falta el permiso para responder. Hay que reconectar el canal en la web (Ajustes → Reconectar).")
            if registrar:
                registrar("aviso", "Para responder comentarios hay que reconectar el canal: web → Studio → Ajustes → Reconectar")
            break
        if resp.status_code != 200:
            print(f"Comentarios: YouTube no aceptó la respuesta ({resp.status_code}) {resp.text[:150]}")
            break
        est["respondidos"].append(top["id"])
        nuevos += 1
        print(f"💬 Respondido a {s.get('authorDisplayName', '')}: «{texto[:80]}»")
    est["respondidos"], est["saltados"] = est["respondidos"][-2000:], est["saltados"][-2000:]
    est["t"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    est_f.write_text(json.dumps(est, ensure_ascii=False, indent=1), encoding="utf-8")
    return nuevos


def _ya_respondido(cab, padre, canal_id):
    r = requests.get(f"{API}/comments", headers=cab, timeout=30, params={"part": "snippet", "parentId": padre, "maxResults": 50})
    return any(c["snippet"].get("authorChannelId", {}).get("value") == canal_id for c in r.json().get("items", [])) if r.ok else False
