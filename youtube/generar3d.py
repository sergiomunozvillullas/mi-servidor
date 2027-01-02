#!/usr/bin/env python3
"""Generador de vídeos con el motor 3D (Three.js): estilos «ps2», «plano» (vector plano) y «explicativo».

    python generar3d.py --tema "Niebla capitulo 1"

Lee palitos/<tema>/guion3d.json (escenas con texto, objetos, cámara…) e info.json, y hace lo mismo que
generar.py: voz edge-tts sin silencios, grabación fotograma a fotograma a 30 fps, subtítulos y volumen -14 LUFS.
  - ps2:         vertical 1080x1920, cuadro de diálogo que se escribe con la voz (sin subtítulos aparte).
  - plano:       vertical 1080x1920, ficha DÍA/hora, tarjetas de serie y subtítulos Anton.
  - explicativo: horizontal 1920x1080, etiquetas, rótulos, secciones y subtítulos abajo (Inter).

En el guion, cualquier "t", "aparece", "desaparece", "hasta" o "etiquetaT" puede ser un número entre 0 y 1
(fracción de la escena) o "@palabra": el momento en que la voz dice esa palabra.
"""

import argparse
import json
import mimetypes
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import generar as G
import cine  # noqa: E402
import serie

MOTOR = G.AQUI / "motor3d"
FUENTES = G.AQUI / "fuentes"
CLAVES_TIEMPO = {"t", "aparece", "desaparece", "hasta", "etiquetaT", "etiquetaHasta"}


def resolver_tiempos(nodo, palabras_escena, inicio, dur):
    """Cambia "@palabra" por la fracción de la escena en que se dice (un pelín antes)."""
    if isinstance(nodo, dict):
        for k, v in list(nodo.items()):
            if k in CLAVES_TIEMPO and isinstance(v, str) and v.startswith("@"):
                t = serie.momento(v[1:], palabras_escena, None)
                if t is None:
                    G.aviso(f"  aviso: no encuentro la palabra «{v[1:]}» en la escena; la pongo a la mitad")
                    nodo[k] = 0.5
                else:
                    nodo[k] = round(max(0.0, min(1.0, (t - 0.06 - inicio) / dur)), 4)
            else:
                resolver_tiempos(v, palabras_escena, inicio, dur)
    elif isinstance(nodo, list):
        for v in nodo:
            resolver_tiempos(v, palabras_escena, inicio, dur)


def preparar(guion, cache, tmp):
    import numpy as np
    escenas, pistas, palabras_glob, t0 = guion["escenas"], [], [], 0.0
    previo = {}
    for sc in escenas:  # el día, la hora y el rótulo de capítulo siguen hasta que cambian
        for k in ("dia", "hora", "hud"):
            if sc.get(k):
                previo[k] = sc[k]
            elif previo.get(k):
                sc[k] = previo[k]
    for i, sc in enumerate(escenas):
        G.guardar_progreso(fase=f"voz {i + 1}/{len(escenas)}", **G._ctx)
        marcado = sc["texto"].strip()
        antes = (G.VOZ, G.VELOCIDAD, G.TONO)  # cada escena puede tener su personaje: voz, velocidad y tono propios
        G.VOZ, G.VELOCIDAD, G.TONO = sc.get("voz", G.VOZ), sc.get("velocidad_voz", G.VELOCIDAD), sc.get("tono", G.TONO)
        try:
            mp3 = None
            if sc.get("voz_ia"):  # voz con emoción (IA de Google); si no se puede, la normal
                import voces_ia
                import wave
                frase = serie.limpiar(marcado)
                wav = cache / f"{voces_ia.clave_cache(frase, sc['voz_ia'], sc.get('emocion', ''))}.wav"
                if wav.exists() or (voces_ia.disponible() and voces_ia.generar(frase, sc["voz_ia"], sc.get("emocion", ""), wav)):
                    with wave.open(str(wav)) as w:
                        durw = w.getnframes() / w.getframerate()
                    mp3, palabras = wav, voces_ia.palabras_aprox(frase, durw)
            if mp3 is None and sc.get("voz_studio"):  # voz de Voice Studio (Qwen3-TTS); si no se puede, la normal
                import voces_studio
                import wave
                frase = serie.limpiar(marcado)
                wav = cache / f"{voces_studio.clave_cache(frase, sc['voz_studio'], sc.get('matiz', ''))}.wav"
                if wav.exists() or voces_studio.generar(frase, sc["voz_studio"], sc.get("matiz", ""), wav):
                    with wave.open(str(wav)) as w:
                        durw = w.getnframes() / w.getframerate()
                    import voces_ia
                    mp3, palabras = wav, voces_ia.palabras_aprox(frase, durw)
            if mp3 is None:
                mp3, palabras = G.voz_escena(serie.limpiar(marcado), cache)
        finally:
            G.VOZ, G.VELOCIDAD, G.TONO = antes
        limpio, palabras = G.quitar_silencios(G.leer_audio(mp3), palabras)
        extra = float(sc.get("extra", 0))
        pista = np.concatenate([np.zeros(int(round(G.ANTES * G.SR)), np.float32), limpio,
                                np.zeros(int(round((G.DESPUES + extra) * G.SR)), np.float32)])
        dur = len(pista) / G.SR
        pistas.append(pista)
        pal = [{"texto": p["texto"], "ini": t0 + G.ANTES + p["ini"], "fin": t0 + G.ANTES + p["fin"], "escena": i} for p in palabras]
        palabras_glob += pal
        sc["inicio"], sc["duracion"] = round(t0, 4), round(dur, 4)
        sc["fichas"] = serie.alinear(serie.fichas(marcado), pal)
        resolver_tiempos(sc, pal, t0, dur)
        tj = sc.get("tarjeta")
        if tj:  # elementos de las tarjetas que aparecen cuando la voz los nombra (en segundos absolutos)
            items = tj.get("items", [])
            for k, it in enumerate(items):
                reparto = t0 + 0.25 + (dur - 0.8) * k / max(1, len(items))
                it["t"] = serie.momento(it["en"], pal, reparto) if it.get("en") else reparto
            if tj.get("tipo") == "dato":
                tj["t"] = serie.momento(tj["en"], pal, t0 + 0.4) if tj.get("en") else t0 + 0.4
        t0 += dur
    G.escribir_wav(tmp / "voz.wav", np.concatenate(pistas))
    return palabras_glob, tmp / "voz.wav", t0


def servir(tmp):
    """Archivos que pide la página: primero los de la carpeta temporal, luego motor3d/, vendor/ y fuentes/."""
    carpetas = [tmp, MOTOR, MOTOR / "vendor", FUENTES]

    def manejar(route):
        nombre = route.request.url.split("http://motor.local/", 1)[-1].split("?")[0]
        for c in carpetas:
            f = c / nombre
            if f.is_file():
                tipo = mimetypes.guess_type(f.name)[0] or "application/octet-stream"
                if f.suffix == ".js":
                    tipo = "text/javascript"
                return route.fulfill(path=str(f), headers={"Content-Type": tipo, "Access-Control-Allow-Origin": "*"})
        return route.fulfill(status=404, body="no")
    return manejar


def grabar(html, W, H, total, voz, ass, destino, tmp, extra_vf=""):
    from playwright.sync_api import sync_playwright
    n = int(round(total * G.FPS))
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "image2pipe", "-c:v", "mjpeg",
           "-framerate", str(G.FPS), "-i", "-", "-i", str(voz)]
    vf = [extra_vf] if extra_vf else []
    if ass:
        shutil.copytree(FUENTES, tmp / "fuentes", dirs_exist_ok=True)
        vf.append("ass=subs.ass:fontsdir=fuentes")
    if vf:
        cmd += ["-vf", ",".join(vf)]
    cmd += ["-af", "apad", "-ar", "48000", "-t", f"{n / G.FPS:.3f}", "-c:v", "libx264", "-preset", "medium", "-crf", "18",
            "-pix_fmt", "yuv420p", "-r", str(G.FPS), "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(destino)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, cwd=tmp)
    inicio = time.time()
    args = ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"] if sys.platform.startswith("linux") else []
    with sync_playwright() as p:
        try:
            nav = p.chromium.launch(args=args)
        except Exception:
            nav = p.chromium.launch(executable_path="/opt/pw-browsers/chromium", args=args)
        pag = nav.new_page(viewport={"width": W, "height": H}, device_scale_factor=1)
        errores = []
        pag.on("pageerror", lambda e: errores.append(str(e)))
        pag.route("http://motor.local/**", servir(tmp))
        pag.goto(f"http://motor.local/{html.name}")
        try:
            pag.wait_for_function("window.listo === true && typeof window.capas === 'function'", timeout=60000)
        except Exception:
            sys.exit("ERROR: la página 3D no arrancó:\n" + "\n".join(errores))
        pag.evaluate("document.fonts.ready.then(() => true)")
        for i in range(n):
            pag.evaluate("t => window.pintar(t)", i / G.FPS)
            proc.stdin.write(pag.screenshot(type="jpeg", quality=93))
            if errores:
                sys.exit("ERROR en la escena 3D: " + errores[0])
            if i % 30 == 0 or i == n - 1:
                trans = time.time() - inicio
                resto = trans / (i + 1) * (n - i - 1)
                G.guardar_progreso(fase="grabando", fotograma=i + 1, fotogramas=n, quedan_s=round(resto), **G._ctx)
                print(f"\r  grabando {i + 1}/{n} fotogramas · quedan ~{resto:.0f} s   ", end="", flush=True)
        nav.close()
    print()
    proc.stdin.close()
    if proc.wait() != 0:
        sys.exit("ERROR: ffmpeg no pudo montar el vídeo.")


def generar(tema, solo=None):
    G._ctx.clear()
    G._ctx.update(tema=tema, formato="3d")
    carpeta = G.PALITOS / G.slug(tema)
    ruta = carpeta / "guion3d.json"
    if not ruta.exists():
        sys.exit(f"No hay guion 3D: {ruta}\nPídele a Claude que lo escriba.")
    guion = json.loads(ruta.read_text(encoding="utf-8"))
    info = json.loads((carpeta / "info.json").read_text(encoding="utf-8")) if (carpeta / "info.json").exists() else {}
    estilo = guion.get("estilo", "explicativo")
    vertical = guion.get("formato", "horizontal" if estilo == "explicativo" else "vertical") == "vertical"
    W, H = (1080, 1920) if vertical else (1920, 1080)
    if solo:  # para probar: solo unas escenas
        guion["escenas"] = [guion["escenas"][int(k)] for k in solo.split(",")]
    G.aviso(f"\n=== {tema} · {estilo} · {W}x{H} ===")
    cache = carpeta / "voz"
    cache.mkdir(parents=True, exist_ok=True)
    formato = "short" if vertical else "largo"
    final = G.SALIDA / G.FORMATOS[formato]["carpeta"] / f"{G.slug(tema)}.mp4"
    final.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="yt3d_") as t:
        tmp = Path(t)
        G.aviso("1/3 Voz (edge-tts, Álvaro +8 %)…")
        palabras, voz, total = preparar(guion, cache, tmp)
        G.aviso(f"    duración total: {total:.1f} s, {len(guion['escenas'])} escenas, {len(palabras)} palabras")
        voz = G.normalizar(voz, tmp)
        ass = None
        if estilo in ("plano", "explicativo", "juguete"):
            ass = tmp / "subs.ass"
            subs = [{"inicio": sc["inicio"], "fin": sc["inicio"] + sc["duracion"], "fichas": sc["fichas"]} for sc in guion["escenas"]
                    if not (sc.get("tarjeta", {}).get("tipo") == "portada" and estilo == "explicativo" and sc.get("sinSubtitulos"))]
            centro = (1215 if estilo == "juguete" else 1370) if vertical else H - 92
            serie.crear_ass(subs, W, H, centro, ass, estilo=estilo if estilo in ("explicativo", "juguete") else "serie")
        cfg = {"W": W, "H": H, "estilo": estilo, "insignia": guion.get("insignia", ""), "hud": guion.get("hud", ""),
               "marca": guion.get("marca", ""), "parte": guion.get("parte", ""), "escenas": guion["escenas"]}
        plantilla = (MOTOR / "motor.html").read_text(encoding="utf-8")
        html = tmp / "pagina.html"
        html.write_text(plantilla.replace("__W__", str(W)).replace("__H__", str(H)).replace("__ESTILO__", estilo)
                        .replace("__CONFIG__", json.dumps(cfg, ensure_ascii=False).replace("<", "\\u003c")), encoding="utf-8")
        (carpeta / "guion3d_cronometrado.json").write_text(json.dumps(cfg, ensure_ascii=False, indent=1), encoding="utf-8")
        G.aviso(f"2/3 Grabando 3D {W}x{H} a {G.FPS} fps…")
        parcial = tmp / "video.mp4"
        # «cine»: true → acabado de película (bandas, color, grano, desenfoque de movimiento, título) como las cinemáticas de referencia
        extra = (cine.color() + "," + cine.final(W, H, guion.get("titulo", ""), movimiento=True)) if guion.get("cine") else ""
        grabar(html, W, H, total, voz, ass, parcial, tmp, extra)
        G.aviso("3/3 Guardando…")
        shutil.move(str(parcial), final)
    G.escribir_ficha(final.with_suffix(".txt"), tema, formato, info, total)
    G.escribir_meta(final, tema, formato, info, total)
    G.guardar_progreso(fase="terminado", archivo=str(final.relative_to(G.AQUI)), **G._ctx)
    G.aviso(f"LISTO: {final}  ({total:.1f} s)")
    return final


def main():
    ap = argparse.ArgumentParser(description="Vídeos con el motor 3D (ps2, vector plano o explicativo).")
    ap.add_argument("--tema", required=True, action="append", help="se puede repetir para hacer varios seguidos")
    ap.add_argument("--solo", help="probar solo estas escenas, p. ej. 0,3")
    args = ap.parse_args()
    for t in args.tema:
        generar(t, args.solo)


if __name__ == "__main__":
    main()
