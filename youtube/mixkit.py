#!/usr/bin/env python3
"""Busca vídeos REALES gratis en Mixkit (licencia Mixkit: uso gratis en vídeos de YouTube, sin clave ni atribución).

    python youtube/mixkit.py "miami night" "police car" …   # lista: id · título · url, y una hoja de miniaturas

Para cada búsqueda imprime los clips (id, título, url del MP4 de 1080 o 720) y guarda output/revision/mixkit_<busqueda>.jpg
con un fotograma de cada clip numerado (para elegir con UNA imagen). En guion_real.json usa la url como un clip de vídeo:
  {"tipo": "video", "url": "https://assets.mixkit.co/videos/17376/17376-720.mp4", "desde": 1, "velocidad": 0.7}
Búsquedas en inglés (miami, neon city night, palm trees sunset, police car lights, highway night aerial, sports car…).
"""
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

AQUI = Path(__file__).resolve().parent
UA = {"User-Agent": "Mozilla/5.0"}


def get(url, metodo="GET"):
    """Usa curl (urllib recibe 429 de Mixkit)."""
    if metodo == "GET":
        r = subprocess.run(["curl", "-sSL", "-m", "25", "-A", "Mozilla/5.0", url], capture_output=True)
        return r.stdout.decode("utf-8", "ignore") if r.returncode == 0 else ""
    r = subprocess.run(["curl", "-sSI", "-m", "20", "-A", "Mozilla/5.0", "-o", "/dev/null", "-w", "%{http_code}", url], capture_output=True)
    try:
        return int(r.stdout.decode()[-3:])
    except ValueError:
        return 0


def buscar(q, maximo=12):
    slug = re.sub(r"[^a-z0-9]+", "-", q.lower()).strip("-")
    html = get(f"https://mixkit.co/free-stock-video/{slug}/") or get(f"https://mixkit.co/free-stock-video/search/?q={q.replace(' ', '+')}")
    vistos, clips = set(), []
    for pag, vid in re.findall(r'/free-stock-video/([a-z0-9-]+)-(\d+)/', html):
        if vid in vistos:
            continue
        vistos.add(vid)
        url = next((u for u in (f"https://assets.mixkit.co/videos/{vid}/{vid}-{c}.mp4" for c in (1080, 720))
                    if get(u, "HEAD") == 200), None)
        if url:
            clips.append((vid, pag.replace("-", " "), url))
        if len(clips) >= maximo:
            break
    return slug, clips


def hoja(slug, clips):
    """Una imagen con el fotograma 2 s de cada clip, numerado (el productor elige mirando solo esto)."""
    if not clips:
        return None
    destino = AQUI / "output" / "revision" / f"mixkit_{slug}.jpg"
    destino.parent.mkdir(parents=True, exist_ok=True)
    tmp = destino.parent / "_mk"
    tmp.mkdir(exist_ok=True)
    fotos = []
    for i, (vid, _, url) in enumerate(clips):
        f = tmp / f"{i:02d}.jpg"
        r = subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-ss", "2", "-i", url.replace("-1080.", "-360.").replace("-720.", "-360."),
                            "-frames:v", "1", "-vf", f"scale=320:180:force_original_aspect_ratio=increase,crop=320:180,"
                            f"drawtext=text='{i + 1}':x=8:y=6:fontsize=30:fontcolor=yellow:box=1:boxcolor=black@0.6", str(f)],
                           capture_output=True, env={**__import__("os").environ, "http_proxy": __import__("os").environ.get("HTTPS_PROXY", "")})
        if r.returncode == 0:
            fotos.append(f)
    if not fotos:
        return None
    cols = 4
    filas = (len(fotos) + cols - 1) // cols
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-pattern_type", "glob", "-i", str(tmp / "*.jpg"),
                    "-vf", f"tile={cols}x{filas}", "-frames:v", "1", str(destino)], capture_output=True)
    for f in tmp.glob("*.jpg"):
        f.unlink()
    return destino


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    for q in sys.argv[1:]:
        slug, clips = buscar(q)
        print(f"\n«{q}»: {len(clips)} clips")
        for i, (vid, titulo, url) in enumerate(clips, 1):
            print(f"  {i:>2}. {titulo[:60]:<60} {url}")
        h = hoja(slug, clips)
        if h:
            print(f"  ver: {h.relative_to(AQUI)}")
