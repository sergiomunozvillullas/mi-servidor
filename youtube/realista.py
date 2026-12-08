#!/usr/bin/env python3
"""Vídeos REALISTAS: planos reales libres de derechos (NASA = dominio público, etc.) + voz, subtítulos, música y efectos.

    python realista.py --tema "Los astronautas ven 16 amaneceres al dia"

Guion en palitos/<slug>/guion_real.json:
{
 "formato": "vertical" | "horizontal",
 "creditos": "Imágenes: NASA (dominio público)",
 "cine": true,                      (por defecto: bandas negras, color de película, grano; false = colores vivos)
 "tono": "neon",                   (opcional: noche de neón oscura magenta/azul, estilo cinemática de GTA; por defecto "pelicula")
 "titulo": "La Tierra",             (opcional: título pequeño con letras separadas al empezar, como en los de cine)
 "escenas": [
   {"texto": "Si vivieras aquí, verías salir el sol *16 veces al día*.",
    "clip": {"tipo": "foto", "url": "https://…jpg", "foco": [0.5, 0.4], "zoom": "in"}},
   {"texto": "…", "clip": {"tipo": "video", "url": "https://…mp4", "desde": 630, "velocidad": 2}}
 ]
}
- foto: zoom lento tipo documental (in / out), centrado en «foco» (x, y de 0 a 1).
- video: se corta desde «desde» (segundos) el trozo que dure la frase (× velocidad: 2 = rápido, 0.6 = cámara lenta).
- «fundido»: true en un plano = entra desde negro (en 2-4 momentos clave, no en todos).
- «destello»: true = entra con un flash blanco (1-2 por vídeo: el giro o la revelación).
Los archivos se descargan una vez a palitos/<slug>/clips/. Solo material con licencia libre (y créditos en la descripción).
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import generar as G  # noqa: E402
import generar3d as G3  # noqa: E402
import serie  # noqa: E402
import cine  # noqa: E402

FPS = 30


def bajar(url, carpeta):
    """Descarga una foto (entera). Los vídeos no se descargan enteros: se cortan al vuelo con ffmpeg."""
    carpeta.mkdir(parents=True, exist_ok=True)
    destino = carpeta / (hashlib.sha1(url.encode()).hexdigest()[:12] + Path(url.split("?")[0]).suffix.lower())
    if not destino.exists():
        subprocess.run(["curl", "-sSLf", "-o", str(destino), url], check=True)
    return destino


def ffmpeg(*args):
    env = dict(os.environ)
    if env.get("HTTPS_PROXY") and not env.get("http_proxy"):
        env["http_proxy"] = env["HTTPS_PROXY"]  # ffmpeg solo usa http_proxy para leer https://
    r = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *map(str, args)], env=env, capture_output=True, text=True)
    if r.returncode:
        sys.exit("ERROR de ffmpeg: " + r.stderr[-800:])


ACABADO_VIVO = "eq=contrast=1.06:saturation=1.12,vignette=PI/5"  # el de antes: más color (con "cine": false)
ACABADO = cine.color()  # por defecto, color de película como los vídeos de referencia (lo cambia generar())


def fundido(clip):
    """«fundido»: true → el plano entra desde negro (como en los vídeos de cine); úsalo en 2-4 cambios clave."""
    if clip.get("destello"):  # flash blanco en el giro o la revelación (como los Shorts que enganchan)
        return ",fade=in:st=0:d=0.18:color=white"
    return ",fade=in:st=0:d=0.4" if clip.get("fundido") else ""


def rotulo(clip, W, H):
    """Rótulo opcional arriba a la izquierda (p. ej. «#3 · RAPE ABISAL · 900 m»)."""
    t = clip.get("rotulo")
    if not t:
        return ""
    t = t.replace("\\", "").replace(":", "\\:").replace("'", "’")
    fuente = (G.AQUI / "fuentes" / "Anton-Regular.ttf").as_posix()
    tam = 58 if W > H else 64
    return (f",drawtext=fontfile='{fuente}':text='{t}':x={int(W * 0.04)}:y={cine.bandas(W, H) + int(H * 0.035)}:fontsize={tam}:fontcolor=white:"
            f"box=1:boxcolor={clip.get('rotulo_color', '0x0b1030')}@0.82:boxborderw=22:shadowcolor=black@0.4:shadowy=3")


def tramo_foto(clip, dur, W, H, carpeta, salida):
    foto = bajar(clip["url"], carpeta / "clips")
    fx, fy = clip.get("foco", [0.5, 0.5])
    n = max(1, int(round(dur * FPS)))
    z0, z1 = (1.0, 1.18) if clip.get("zoom", "in") == "in" else (1.18, 1.0)
    from PIL import Image
    iw, ih = Image.open(foto).size
    if clip.get("encuadre") == "completo" or (clip.get("encuadre") != "recorte" and (iw / ih) / (W / H) > 2.2):
        # foto muy panorámica en un vídeo vertical: entera en el centro (con zoom) y detrás ella misma, grande y desenfocada
        fh = int(round(W * ih / iw / 2)) * 2
        zoom = f"zoompan=z='{z0}+({z1}-{z0})*on/{n}':x='iw*{fx}-(iw/zoom/2)':y='ih*{fy}-(ih/zoom/2)':d={n}:s={W}x{fh}:fps={FPS}"
        filtro = (f"[0]split[a][b];[a]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},boxblur=30:3,eq=brightness=-0.12[fondo];"
                  f"[b]scale={W * 3}:-2,{zoom}[delante];[fondo][delante]overlay=0:(H-h)/2,{ACABADO}{fundido(clip)},format=yuv420p")
        ffmpeg("-loop", "1", "-i", foto, "-filter_complex", filtro, "-frames:v", n, "-r", FPS, "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", salida)
        return
    # 1) recorte con la proporción de salida alrededor del foco  2) zoom lento suave (sin temblor: se escala grande antes)
    recorte = (f"crop='min(iw,ih*{W}/{H})':'min(ih,iw*{H}/{W})':"
               f"'max(0,min(iw-ow,iw*{fx}-ow/2))':'max(0,min(ih-oh,ih*{fy}-oh/2))'")
    zoom = (f"zoompan=z='{z0}+({z1}-{z0})*on/{n}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={n}:s={W}x{H}:fps={FPS}")
    ffmpeg("-loop", "1", "-i", foto, "-vf", f"{recorte},scale={W * 3}:{H * 3},{zoom},{ACABADO}{fundido(clip)},format=yuv420p",
           "-frames:v", n, "-r", FPS, "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", salida)


def tramo_video(clip, dur, W, H, salida):
    """Un mini vídeo real: el trozo que dura la frase (acelerado si «velocidad» > 1, al revés si «reves»), con un
    zoom muy lento para que respire. «encuadre: completo» = el plano entero en el centro con fondo desenfocado
    (para vídeos de poca resolución o muy panorámicos en un Short)."""
    vel = float(clip.get("velocidad", 1))
    n = max(1, int(round(dur * FPS)))
    vuelta = ",reverse" if clip.get("reves") else ""
    if clip.get("encuadre") == "completo":
        filtro = (f"[0]setpts=PTS/{vel}{vuelta},fps={FPS},split[a][b];"
                  f"[a]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},boxblur=40:4,eq=brightness=-0.32:saturation=0.8[fondo];"
                  f"[b]scale={W}:-2:flags=lanczos[delante];[fondo][delante]overlay=0:(H-h)/2,{ACABADO}{fundido(clip)}{rotulo(clip, W, H)},format=yuv420p")
        ffmpeg("-ss", clip.get("desde", 0), "-t", f"{dur * vel + 0.3:.2f}", "-i", clip["url"], "-an", "-filter_complex", filtro,
               "-frames:v", n, "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", salida)
        return
    recorte = f"crop='min(iw,ih*{W}/{H})':'min(ih,iw*{H}/{W})',scale={W}:{H}:flags=lanczos"
    ffmpeg("-ss", clip.get("desde", 0), "-t", f"{dur * vel + 0.3:.2f}", "-i", clip["url"], "-an",
           "-vf", f"setpts=PTS/{vel}{vuelta},fps={FPS},{recorte},{ACABADO}{fundido(clip)}{rotulo(clip, W, H)},format=yuv420p", "-frames:v", n,
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", salida)


def generar(tema):
    G._ctx.clear()
    G._ctx.update(tema=tema, formato="real")
    carpeta = G.PALITOS / G.slug(tema)
    guion = json.loads((carpeta / "guion_real.json").read_text(encoding="utf-8"))
    info = json.loads((carpeta / "info.json").read_text(encoding="utf-8")) if (carpeta / "info.json").exists() else {}
    vertical = guion.get("formato", "vertical") == "vertical"
    global ACABADO
    de_cine = guion.get("cine", True)
    ACABADO = cine.color(tono=guion.get("tono", "pelicula")) if de_cine else ACABADO_VIVO
    W, H = (1080, 1920) if vertical else (1920, 1080)
    formato = "short" if vertical else "largo"
    final = G.SALIDA / G.FORMATOS[formato]["carpeta"] / f"{G.slug(tema)}.mp4"
    final.parent.mkdir(parents=True, exist_ok=True)
    cache = carpeta / "voz"
    cache.mkdir(parents=True, exist_ok=True)
    G.aviso(f"\n=== {tema} · realista · {W}x{H} ===")
    with tempfile.TemporaryDirectory(prefix="real_") as t:
        tmp = Path(t)
        G.aviso("1/3 Voz…")
        if vertical and not guion.get("narrador_fijo"):  # cada Short con un narrador distinto, rotando (el dueño, 08/12)
            import voces_studio
            vs, matiz, edge = voces_studio.narrador(G.slug(tema))
            for sc in guion["escenas"]:
                if not any(k in sc for k in ("voz", "voz_ia", "voz_studio")):
                    sc.update({"voz_studio": vs, "matiz": matiz, "voz": edge})
            G.aviso(f"    narrador: {vs} (respaldo {edge})")
        palabras, voz, total = G3.preparar(guion, cache, tmp)
        voz = G.normalizar(voz, tmp)
        G.aviso(f"    {total:.1f} s, {len(guion['escenas'])} escenas")
        G.aviso("2/3 Planos reales…")
        lista = []
        for i, sc in enumerate(guion["escenas"]):
            tramo = tmp / f"t{i:02d}.mp4"
            clip = sc["clip"]
            (tramo_foto(clip, sc["duracion"], W, H, carpeta, tramo) if clip["tipo"] == "foto" else tramo_video(clip, sc["duracion"], W, H, tramo))
            lista.append(f"file '{tramo}'")
            G.aviso(f"    plano {i + 1}/{len(guion['escenas'])} ({clip['tipo']})")
        (tmp / "lista.txt").write_text("\n".join(lista), encoding="utf-8")
        ffmpeg("-f", "concat", "-safe", "0", "-i", tmp / "lista.txt", "-c", "copy", tmp / "planos.mp4")
        # subtítulos grandes estilo Shorts (palabra a palabra)
        ass = tmp / "subs.ass"
        subs = [{"inicio": sc["inicio"], "fin": sc["inicio"] + sc["duracion"], "fichas": sc["fichas"]} for sc in guion["escenas"]]
        serie.crear_ass(subs, W, H, 1250 if vertical else H - 120, ass, estilo="serie")
        shutil.copytree(G.AQUI / "fuentes", tmp / "fuentes", dirs_exist_ok=True)
        G.aviso("3/3 Montando…")
        # GitHub no acepta archivos de más de 100 MB: el vídeo entero ≤ ~85 MB (largos de 5 min a ~2,1 Mbit/s)
        tasa = max(1500, min(6000, int(85 * 8 * 1000 / max(total, 1)) - 200))
        parcial = tmp / "final.mp4"
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", "planos.mp4", "-i", str(voz),
                        "-vf", (cine.final(W, H, guion.get("titulo", "")) + "," if de_cine else "") + "ass=subs.ass:fontsdir=fuentes", "-map", "0:v", "-map", "1:a", "-t", f"{total:.3f}",
                        "-c:v", "libx264", "-preset", "medium", "-crf", "21", "-maxrate", f"{tasa}k", "-bufsize", f"{2 * tasa}k", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
                        "-movflags", "+faststart", "parcial.mp4"], cwd=tmp, check=True)
        shutil.move(str(tmp / "parcial.mp4"), final)
        # para la música y los efectos (cortes y palabras clave) y para la web
        cfg = {"W": W, "H": H, "estilo": "realista", "escenas": [{k: v for k, v in sc.items() if k != "clip"} for sc in guion["escenas"]]}
        (carpeta / "guion3d_cronometrado.json").write_text(json.dumps(cfg, ensure_ascii=False, indent=1), encoding="utf-8")
    info.setdefault("estilo", "realista")
    G.escribir_ficha(final.with_suffix(".txt"), tema, formato, info, total)
    G.escribir_meta(final, tema, formato, info, total)
    G.aviso(f"LISTO: {final}  ({total:.1f} s)")
    return final


def main():
    ap = argparse.ArgumentParser(description="Vídeo realista con planos reales libres de derechos.")
    ap.add_argument("--tema", required=True)
    generar(ap.parse_args().tema)


if __name__ == "__main__":
    main()
