"""Página «Promocionar canción» (/promocion): pegas un enlace (canción, EP o disco), se detecta y te da un plan de promoción gratis.

Detección con song.link/Odesli (gratis, sin llave): saca título, artista, portada y enlaces en todas las plataformas.
Texto de presentación con Gemini gratis (GOOGLE_AI_KEY) si existe; si no, plantilla.
Nada se paga. Los envíos a curadores piden cuenta propia del artista: la página da el enlace directo y el texto listo.
"""
import html
import os
from urllib.parse import quote

import requests
from flask import Blueprint, jsonify, request

import comun

bp = Blueprint("promocion", __name__)

PLATAFORMAS = {"spotify": "Spotify", "appleMusic": "Apple Music", "youtube": "YouTube", "youtubeMusic": "YouTube Music",
               "soundcloud": "SoundCloud", "deezer": "Deezer", "tidal": "Tidal", "amazonMusic": "Amazon Music",
               "bandcamp": "Bandcamp", "audiomack": "Audiomack", "pandora": "Pandora"}

# Sitios gratuitos (o con opción gratis) para que la gente lo escuche
SITIOS = [
    ("🎯", "Spotify for Artists · pitch editorial", "https://artists.spotify.com/", "Gratis. Solo canciones AÚN no publicadas (≥7 días antes). La vía más fuerte para listas oficiales."),
    ("🎧", "SubmitHub · créditos gratis", "https://www.submithub.com/", "Envía a blogs y playlists con créditos estándar gratis."),
    ("📋", "Daily Playlists", "https://www.dailyplaylists.com/", "Curadores de Spotify; envío gratis."),
    ("🎼", "IndieMono", "https://www.indiemono.com/", "Playlists indie; envío gratis."),
    ("🟢", "Soundplate", "https://soundplate.com/submit-music/", "Envío gratis a sus playlists."),
    ("🔥", "Hypeddit", "https://hypeddit.com/", "Plan gratis: smart links y campañas de fans."),
    ("👽", "Reddit r/ShareYourMusic", "https://www.reddit.com/r/ShareYourMusic/submit", "Publica el enlace; lee las normas del grupo."),
    ("👽", "Reddit r/IndieMusicFeedback", "https://www.reddit.com/r/IndieMusicFeedback/", "Pide opiniones; suelen pedir comentar a otros."),
    ("👽", "Reddit r/promoteyourmusic", "https://www.reddit.com/r/promoteyourmusic/submit", "Hecho para autopromoción."),
    ("🎵", "Last.fm", "https://www.last.fm/", "Crea perfil de artista: recomendaciones automáticas."),
    ("📝", "Genius", "https://genius.com/new", "Sube la letra: sale en Google y Spotify."),
    ("📱", "TikTok / Reels con tu videoclip", "/videoclip", "Crea el vídeo con letra en tu Editor TikTok."),
]


def _detectar(url):
    r = requests.get("https://api.song.link/v1-alpha.1/links", params={"url": url, "userCountry": "ES"}, timeout=20)
    if not r.ok:
        return None
    d = r.json()
    ent = d.get("entitiesByUniqueId", {}).get(d.get("entityUniqueId", ""), {})
    enlaces = {PLATAFORMAS.get(k, k): v["url"] for k, v in d.get("linksByPlatform", {}).items() if k in PLATAFORMAS}
    return {"titulo": ent.get("title", ""), "artista": ent.get("artistName", ""), "portada": ent.get("thumbnailUrl", ""),
            "tipo": "disco/EP" if ent.get("type") == "album" else "canción", "pagina": d.get("pageUrl", url), "enlaces": enlaces}


def _texto(info):
    base = (f"🎵 {info['artista']} – «{info['titulo']}». Nueva {info['tipo']}, escúchala aquí: {info['pagina']}")
    clave = os.environ.get("GOOGLE_AI_KEY", "")
    if not clave:
        return base
    try:
        import youtube_web
        prompt = (f"Escribe en español un mensaje corto (máx. 280 caracteres) y natural para promocionar la {info['tipo']} "
                  f"«{info['titulo']}» de {info['artista']}, sin inventar datos, con 2-3 hashtags y este enlace al final: {info['pagina']}")
        cuerpo = {"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"temperature": 0.7, "maxOutputTokens": 200}}
        for m in youtube_web._modelos_gemini(clave)[:3]:
            r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent", json=cuerpo,
                              headers={"x-goog-api-key": clave}, timeout=40)
            if r.ok:
                return r.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
    except Exception as e:
        print(f"[promocion] gemini {e}", flush=True)
    return base


@bp.route("/promocion/api/detectar", methods=["POST"])
@comun.requiere_login
def api_detectar():
    url = ((request.get_json(silent=True) or {}).get("url") or "").strip()
    if not url.startswith("http"):
        return jsonify({"error": "Pega un enlace que empiece por http"})
    try:
        info = _detectar(url)
    except Exception as e:
        info, _ = None, e
    if not info or not info["titulo"]:
        return jsonify({"error": "No se ha detectado. Prueba un enlace de Spotify, Apple Music, YouTube, SoundCloud o Deezer."})
    info["texto"] = _texto(info)
    t = quote(info["texto"])
    u = quote(info["pagina"])
    tit = quote(f"{info['artista']} - {info['titulo']}")
    info["compartir"] = {"X / Twitter": f"https://x.com/intent/post?text={t}", "WhatsApp": f"https://wa.me/?text={t}",
                         "Telegram": f"https://t.me/share/url?url={u}&text={tit}",
                         "Facebook": f"https://www.facebook.com/sharer/sharer.php?u={u}",
                         "Reddit": f"https://www.reddit.com/r/ShareYourMusic/submit?url={u}&title={tit}"}
    return jsonify(info)


@bp.route("/promocion")
@comun.requiere_login
def promocion():
    sitios = "".join(f"<li>{i} <a href='{u}' target=_blank><b>{html.escape(n)}</b></a> <span class=muted>· {html.escape(d)}</span></li>"
                     for i, n, u, d in SITIOS)
    return f"""<!doctype html><html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Promocionar canción</title>{comun.ESTILO}
<style>#res img{{width:120px;border-radius:10px;float:left;margin-right:14px}} .chips a{{display:inline-block;margin:4px 6px 0 0}}
li{{margin:8px 0}} textarea{{width:100%;min-height:90px}}</style></head><body><main>
<p><a href="/panel">← Panel</a></p><h1>📣 Promocionar canción</h1>
<div class=card><p class=muted>Pega el enlace de tu canción, EP o disco (Spotify, Apple Music, YouTube, SoundCloud, Deezer…).</p>
<div class=fila><input id=url placeholder="https://open.spotify.com/..." style="flex:1"><button class=btn id=ir>Detectar</button></div>
<p id=msg class=muted></p></div>
<div id=res class=card style="display:none"></div>
<div class=card><h2>Dónde promocionarla gratis</h2><ol>{sitios}</ol>
<p class=muted>Sin pagar nada. Los envíos a curadores piden tu cuenta de artista: aquí tienes enlace y texto listos.</p></div>
<script>
var e = function (s) {{ var d = document.createElement("div"); d.textContent = s; return d.innerHTML; }};
document.getElementById("ir").onclick = function () {{
  var m = document.getElementById("msg"), res = document.getElementById("res");
  m.textContent = "Detectando…"; res.style.display = "none";
  fetch("/promocion/api/detectar", {{method: "POST", credentials: "same-origin", headers: {{"Content-Type": "application/json"}},
    body: JSON.stringify({{url: document.getElementById("url").value}})}}).then(function (r) {{ return r.json(); }}).then(function (d) {{
    if (d.error) {{ m.textContent = "❌ " + d.error; return; }}
    m.textContent = "✅ Detectada correctamente";
    var enl = Object.keys(d.enlaces).map(function (k) {{ return "<a class='btn sec' target=_blank href='" + e(d.enlaces[k]) + "'>" + e(k) + "</a>"; }}).join("");
    var comp = Object.keys(d.compartir).map(function (k) {{ return "<a class=btn target=_blank href='" + e(d.compartir[k]) + "'>" + e(k) + "</a>"; }}).join("");
    res.innerHTML = (d.portada ? "<img src='" + e(d.portada) + "'>" : "") + "<h2>" + e(d.titulo) + "</h2><p>" + e(d.artista) +
      " · " + e(d.tipo) + "</p><p><a target=_blank href='" + e(d.pagina) + "'>Enlace único para todas las plataformas</a></p>" +
      "<div style='clear:both'></div><h3>Está en</h3><div class=chips>" + enl + "</div><h3>Texto listo</h3><textarea id=tx>" +
      e(d.texto) + "</textarea><button class='btn sec' onclick=\\"navigator.clipboard.writeText(document.getElementById('tx').value)\\">Copiar texto</button>" +
      "<h3>Compartir en un clic</h3><div class=chips>" + comp + "</div>";
    res.style.display = "block";
  }}).catch(function () {{ m.textContent = "❌ Error de conexión"; }});
}};
</script></main></body></html>"""
