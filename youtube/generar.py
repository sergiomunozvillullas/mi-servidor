#!/usr/bin/env python3
"""Generador de vídeos SIN CARA para YouTube (muñecos de palitos Sticklore + voz edge-tts).

Uso:
    python generar.py --tema "Los pulpos tienen tres corazones" --formato short
    python generar.py --tema "Los pulpos tienen tres corazones" --formato largo
    python generar.py --tema "..." --formato ambos

El guion lo escribe Claude (skill sticklore:stick-animation) en palitos/<tema>/:
    storyboard_short.json   5 escenas  (formato Sticklore)
    storyboard_largo.json   ~10 escenas (formato Sticklore)
    info.json               gancho, título, descripción y fuentes comprobadas

Qué hace este script (todo gratis, sin claves ni APIs de pago):
  1. Comprueba el guion con el validador de Sticklore.
  2. Voz: edge-tts, es-ES-AlvaroNeural, +8 %, con tiempos por palabra (WordBoundary).
  3. SIN silencios: cada escena dura su frase + 0,12 s antes + 0,28 s después, y los
     tiempos de la animación se escalan en proporción.
  4. Graba la animación fotograma a fotograma (30 fps) con Playwright/Chromium y
     mezcla la voz con ffmpeg (loudnorm I=-14).
  5. short = 1080x1920 con gancho arriba y subtítulos de 3 palabras (la que suena en
     amarillo, ASS quemado con libass). largo = 1920x1080 con la frase debajo del dibujo.
Salida: output/shorts/<tema>.mp4 y output/largos/<tema>.mp4 (+ un .txt con título,
descripción y el recordatorio de marcar "contenido generado con IA").
"""

import argparse
import asyncio
import copy
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unicodedata
from pathlib import Path

import serie

AQUI = Path(__file__).resolve().parent
STICKLORE = AQUI / "sticklore"
PALITOS = AQUI / "palitos"
SALIDA = AQUI / "output"
PROGRESO = SALIDA / "progreso.json"

VOZ = "es-ES-AlvaroNeural"
VELOCIDAD = "+8%"
TONO = "+0Hz"     # tono de la voz (las series usan uno por personaje)
ANTES = 0.12      # segundos de aire antes de cada frase
DESPUES = 0.28    # segundos de aire después de cada frase
FPS = 30

FORMATOS = {
    "short": {"W": 1080, "H": 1920, "carpeta": "shorts", "escenas": "5-8", "dur": "20-50 s"},
    "largo": {"W": 1920, "H": 1080, "carpeta": "largos", "escenas": "~20-80", "dur": "2-12 min"},
    "serie": {"W": 1080, "H": 1920, "carpeta": "shorts", "escenas": "~8-10", "dur": "35-50 s"},
}


# ------------------------------------------------------------------ utilidades

def aviso(msg):
    print(msg, flush=True)


def slug(texto):
    t = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().lower()
    t = re.sub(r"[^a-z0-9]+", "-", t).strip("-")
    return t[:60] or "video"


def ffmpeg(*args, cwd=None):
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *map(str, args)]
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit(f"ERROR de ffmpeg:\n{r.stderr}")


def guardar_progreso(**datos):
    try:
        SALIDA.mkdir(parents=True, exist_ok=True)
        datos["actualizado"] = time.time()
        tmp = PROGRESO.with_suffix(".tmp")
        tmp.write_text(json.dumps(datos, ensure_ascii=False), encoding="utf-8")
        tmp.replace(PROGRESO)
    except OSError:
        pass


# ------------------------------------------------------------------ guion

def cargar_guion(carpeta, formato):
    sb_path = carpeta / f"storyboard_{formato}.json"
    if not sb_path.exists():
        sys.exit(
            f"\nNo hay guion para este tema en formato {formato}:\n  {sb_path}\n\n"
            "El guion lo escribe Claude. Pídele, por ejemplo:\n"
            f'  «Escribe el guion {formato} de "{carpeta.name}" con Sticklore '
            f'({FORMATOS[formato]["escenas"]} escenas, {FORMATOS[formato]["dur"]}, datos comprobados)»\n'
            "y luego vuelve a ejecutar este comando.\n"
        )
    # Validador oficial de Sticklore: errores = parar; avisos = solo informar.
    r = subprocess.run([sys.executable, str(STICKLORE / "scripts" / "render.py"), "check", str(sb_path)],
                       capture_output=True, text=True)
    salida = (r.stdout + r.stderr).strip()
    if r.returncode != 0:
        sys.exit(f"El guion tiene errores (Sticklore):\n{salida}")
    avisos = [l for l in salida.splitlines() if l.lower().startswith("warn") and "caption takes" not in l and "nothing on screen" not in l and "is a lot" not in l]
    for l in avisos:
        aviso("  aviso Sticklore: " + l)
    sb = json.loads(sb_path.read_text(encoding="utf-8"))
    info_path = carpeta / "info.json"
    info = json.loads(info_path.read_text(encoding="utf-8")) if info_path.exists() else {}
    for i, sc in enumerate(sb["scenes"], 1):
        if not str(sc.get("caption", "")).strip():
            sys.exit(f"La escena {i} no tiene 'caption' (narración). Sin frase no hay voz y quedaría un silencio.")
    return sb, info


# ------------------------------------------------------------------ voz

async def _tts(texto, mp3_path):
    import edge_tts
    proxy = os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy") or None
    com = edge_tts.Communicate(texto, VOZ, rate=VELOCIDAD, pitch=TONO, boundary="WordBoundary", proxy=proxy)
    palabras, audio = [], bytearray()
    async for trozo in com.stream():
        if trozo["type"] == "audio":
            audio.extend(trozo["data"])
        elif trozo["type"] == "WordBoundary":
            palabras.append({"texto": trozo["text"],
                             "ini": trozo["offset"] / 1e7,
                             "fin": (trozo["offset"] + trozo["duration"]) / 1e7})
    if not audio or not palabras:
        raise RuntimeError("edge-tts no devolvió audio")
    mp3_path.write_bytes(bytes(audio))
    return palabras


def voz_escena(texto, cache):
    """Genera (o reutiliza) la voz de una frase. Devuelve (mp3, palabras)."""
    clave = hashlib.sha1(f"{VOZ}|{VELOCIDAD}|{TONO}|{texto}".encode()).hexdigest()[:16]
    mp3, js = cache / f"{clave}.mp3", cache / f"{clave}.json"
    if mp3.exists() and js.exists():
        return mp3, json.loads(js.read_text(encoding="utf-8"))
    for intento in range(4):
        try:
            palabras = asyncio.run(_tts(texto, mp3))
            js.write_text(json.dumps(palabras, ensure_ascii=False), encoding="utf-8")
            return mp3, palabras
        except Exception as exc:  # red caída, etc.
            aviso(f"  la voz falló ({exc}); reintento {intento + 1}/3…")
            time.sleep(2 + intento * 3)
    sys.exit("No se pudo generar la voz con edge-tts (¿hay internet?).")


# ------------------------------------------------------------------ tiempos

def escalar_escena(sc, nueva, lib):
    """Estira o encoge todos los tiempos de la escena para que dure 'nueva' segundos."""
    f = nueva / float(sc["duration"])
    sc["duration"] = round(nueva, 3)
    walk = lib["dims"]["walkSpeed"]
    for a in sc.get("actors", []):
        x_prev, esc = a.get("x"), a.get("scale", 1)
        for k in a.get("keys", []):
            k["at"] = round(k["at"] * f, 3)
            if k.get("x") is not None and x_prev is not None and k["x"] != x_prev:
                normal = max(0.3, abs(k["x"] - x_prev) / (walk * esc))
                k["dur"] = round(k.get("dur", normal) * f, 3)
            if k.get("x") is not None:
                x_prev = k["x"]
    for p in sc.get("props", []):
        for campo in ("appear", "disappear", "start", "dur"):
            if campo in p:
                p[campo] = round(p[campo] * f, 3)
        for k in p.get("keys", []):
            k["at"] = round(k["at"] * f, 3)
            k["dur"] = round(k.get("dur", 0.6) * f, 3)
    return sc


SR = 48000          # muestras por segundo del audio de trabajo
PAUSA_MAX = 0.22   # ninguna pausa dentro de una frase dura más que esto


def leer_audio(mp3):
    import numpy as np
    r = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-i", str(mp3),
                        "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"], capture_output=True)
    if r.returncode != 0:
        sys.exit(f"ERROR leyendo la voz: {r.stderr.decode(errors='ignore')}")
    return np.frombuffer(r.stdout, dtype=np.float32)


def quitar_silencios(audio, palabras):
    """Corta el silencio del principio y del final y acorta las pausas internas.
    Devuelve el audio limpio y las palabras con sus tiempos recolocados."""
    import numpy as np
    win = SR // 100  # ventanas de 10 ms
    n = len(audio) // win
    if n == 0:
        return audio, palabras
    pico = np.abs(audio[: n * win]).reshape(n, win).max(axis=1)
    voz = pico > 0.012  # ~ -38 dBFS
    if not voz.any():
        return audio, palabras
    idx = np.flatnonzero(voz)
    a, b = max(0, idx[0] - 2), min(n, idx[-1] + 5)   # 20 ms antes, 50 ms después
    tramos, ini = [], a
    j = a
    margen = int(PAUSA_MAX * 100 / 2)
    while j < b:
        if not voz[j]:
            k = j
            while k < b and not voz[k]:
                k += 1
            if (k - j) / 100 > PAUSA_MAX:  # pausa larga: dejar solo PAUSA_MAX
                tramos.append((ini, j + margen))
                ini = k - margen
            j = k
        else:
            j += 1
    tramos.append((ini, b))
    trozos, mapa, acc = [], [], 0
    for s, e in tramos:
        trozos.append(audio[s * win: e * win])
        mapa.append((s / 100, e / 100, acc / SR))
        acc += (e - s) * win

    def nuevo_t(t):
        for s, e, base in mapa:
            if t < s:
                return base
            if t <= e:
                return base + (t - s)
        s, e, base = mapa[-1]
        return base + (e - s)

    nuevas = [{"texto": p["texto"], "ini": nuevo_t(p["ini"]), "fin": nuevo_t(p["fin"])} for p in palabras]
    return np.concatenate(trozos), nuevas


def escribir_wav(ruta, audio):
    import wave
    import numpy as np
    pcm = (np.clip(audio, -1, 1) * 32767).astype("<i2").tobytes()
    with wave.open(str(ruta), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm)


def preparar_audio_y_tiempos(sb, lib, cache, tmp):
    """Voz por escena sin silencios; escena = frase + 0,12 s + 0,28 s."""
    import numpy as np
    sb = copy.deepcopy(sb)
    palabras_globales, pistas, t0 = [], [], 0.0
    n = len(sb["scenes"])
    for i, sc in enumerate(sb["scenes"]):
        guardar_progreso(fase=f"voz {i + 1}/{n}", **_ctx)
        sc["caption_marcado"] = sc["caption"].strip()
        sc["caption"] = serie.limpiar(sc["caption_marcado"])
        mp3, palabras = voz_escena(sc["caption"], cache)
        limpio, palabras = quitar_silencios(leer_audio(mp3), palabras)
        pista = np.concatenate([np.zeros(int(round(ANTES * SR)), np.float32), limpio,
                                np.zeros(int(round(DESPUES * SR)), np.float32)])
        dur = len(pista) / SR
        pistas.append(pista)
        for p in palabras:
            palabras_globales.append({"texto": p["texto"], "ini": t0 + ANTES + p["ini"],
                                      "fin": t0 + ANTES + p["fin"], "escena": i})
        escalar_escena(sc, dur, lib)
        t0 += dur
    escribir_wav(tmp / "voz.wav", np.concatenate(pistas))
    return sb, palabras_globales, tmp / "voz.wav", t0


def normalizar(wav, tmp):
    """loudnorm I=-14 en dos pasadas (mide y luego corrige) para clavar el volumen."""
    filtro = "loudnorm=I=-14:TP=-1.5:LRA=11"
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(wav), "-af", filtro + ":print_format=json",
                        "-f", "null", "-"], capture_output=True, text=True)
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", r.stderr)
    if not m:
        sys.exit("ERROR midiendo el volumen con loudnorm")
    d = json.loads(m.group(0))
    filtro += (f":measured_I={d['input_i']}:measured_TP={d['input_tp']}:measured_LRA={d['input_lra']}"
               f":measured_thresh={d['input_thresh']}:offset={d['target_offset']}:linear=true")
    salida = tmp / "voz_norm.wav"
    ffmpeg("-i", wav, "-af", filtro, "-ar", str(SR), "-c:a", "pcm_s16le", salida)
    return salida


# ------------------------------------------------------------------ subtítulos (short)

def fuente_subtitulos():
    preferidas = ["Arial Black", "Inter Black", "Montserrat Black", "DejaVu Sans"]
    if shutil.which("fc-list"):
        r = subprocess.run(["fc-list", ":", "family"], capture_output=True, text=True)
        hay = r.stdout
        for nombre in preferidas:
            if nombre in hay:
                return nombre
    return preferidas[0]


def _ass_tiempo(s):
    s = max(0.0, s)
    h, s = divmod(s, 3600)
    m, s = divmod(s, 60)
    return f"{int(h)}:{int(m):02d}:{s:05.2f}"


def crear_ass(palabras, W, H, centro_y, ruta):
    fuente = fuente_subtitulos()
    lineas = [
        "[Script Info]", "ScriptType: v4.00+", f"PlayResX: {W}", f"PlayResY: {H}",
        "WrapStyle: 0", "ScaledBorderAndShadow: yes", "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
        "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, "
        "Alignment, MarginL, MarginR, MarginV, Encoding",
        f"Style: Sub,{fuente},100,&H00FFFFFF,&H00FFFFFF,&H00000000,&H96000000,-1,0,0,0,100,100,0,0,1,8,4,5,40,40,0,1",
        "", "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]
    # Grupos de 3 palabras sin cruzar de una escena a otra.
    grupos, actual = [], []
    for p in palabras:
        if actual and (len(actual) == 3 or actual[-1]["escena"] != p["escena"]):
            grupos.append(actual)
            actual = []
        actual.append(p)
    if actual:
        grupos.append(actual)
    for gi, g in enumerate(grupos):
        textos = [re.sub(r"[{}\\]", "", w["texto"]).upper() for w in g]
        largo = sum(len(t) for t in textos) + len(textos) - 1
        size = min(100, int(W * 0.9 / max(1, largo) / 0.62))
        sig = grupos[gi + 1][0]["ini"] if gi + 1 < len(grupos) else g[-1]["fin"] + 0.4
        for wi, w in enumerate(g):
            ini = w["ini"]
            fin = g[wi + 1]["ini"] if wi + 1 < len(g) else min(sig, w["fin"] + 0.5)
            partes = []
            for k, t in enumerate(textos):
                if k == wi:
                    partes.append(r"{\c&H00E6FF&\fscx108\fscy108}" + t + r"{\c&HFFFFFF&\fscx100\fscy100}")
                else:
                    partes.append(t)
            texto = r"{\an5\pos(%d,%d)\fs%d}" % (W // 2, centro_y, size) + " ".join(partes)
            lineas.append(f"Dialogue: 0,{_ass_tiempo(ini)},{_ass_tiempo(fin)},Sub,,0,0,0,,{texto}")
    ruta.write_text("\n".join(lineas) + "\n", encoding="utf-8")


# ------------------------------------------------------------------ maquetación

def zona_util(sb):
    """Recorte del escenario 1280x720 a la parte donde realmente hay dibujo."""
    xs = []
    for sc in sb["scenes"]:
        for a in sc.get("actors", []):
            m = 120 * a.get("scale", 1)
            for x in [a["x"]] + [k["x"] for k in a.get("keys", []) if k.get("x") is not None]:
                xs += [x - m, x + m]
        for p in sc.get("props", []):
            if "x" not in p:
                continue
            m = max(p.get("w", 0), p.get("r", 0) * 2, p.get("size", 90) if p["type"] in ("icon", "path") else 0, 60) / 2
            m *= p.get("scale", 1)
            if p["type"] == "text":
                lineas = str(p["text"]).split("\n")
                tam = {"s": 28, "m": 40, "l": 56, "xl": 80}.get(p.get("size", "m"), p.get("size", 40))
                m = max(len(l) for l in lineas) * float(tam) * 0.3
            xs += [p["x"] - m, p["x"] + m]
            if "x2" in p:
                xs += [p["x2"] - 30, p["x2"] + 30]
            for k in p.get("keys", []):
                if "x" in k:
                    xs += [k["x"] - m, k["x"] + m]
    x0 = max(0, min(xs) - 30) if xs else 60
    x1 = min(1280, max(xs) + 30) if xs else 1220
    if x1 - x0 < 760:  # que no quede demasiado estrecho
        c = (x0 + x1) / 2
        x0, x1 = max(0, c - 380), min(1280, c + 380)
    hay_titulo = any(sc.get("title") for sc in sb["scenes"])
    y0, y1 = (10 if hay_titulo else 150), 660
    return {"x": round(x0), "y": y0, "w": round(x1 - x0), "h": y1 - y0}


def configuracion(formato, sb, info):
    W, H = FORMATOS[formato]["W"], FORMATOS[formato]["H"]
    if formato == "short":
        rec = zona_util(sb)
        ancho = W
        alto = round(ancho * rec["h"] / rec["w"])
        if alto > 820:  # que no invada la zona de subtítulos
            alto = 820
            ancho = round(alto * rec["w"] / rec["h"])
        top = 560
        gancho = info.get("gancho") or sb.get("title", "")
        largo = len(gancho.replace("*", ""))
        size = 104 if largo <= 28 else 90 if largo <= 42 else 76
        cfg = {"recorte": rec, "escenario": {"x": (W - ancho) // 2, "y": top, "w": ancho, "h": alto},
               "gancho": gancho, "gancho_caja": {"y": 150, "h": 380, "size": size}}
        centro_subs = min(top + alto + 140, 1480)
        return W, H, cfg, centro_subs
    if formato == "serie":
        rec = zona_util(sb)
        ancho = W
        alto = round(ancho * rec["h"] / rec["w"])
        if alto > 960:
            alto = 960
            ancho = round(alto * rec["w"] / rec["h"])
        subs = 1370
        top = max(300, subs - 110 - alto)  # el dibujo, justo encima de los subtítulos
        cfg = {"recorte": rec, "escenario": {"x": (W - ancho) // 2, "y": top, "w": ancho, "h": alto}, "gancho": ""}
        return W, H, cfg, subs
    rec = {"x": 0, "y": 0, "w": 1280, "h": 720}
    ancho, alto = 1536, 864
    cfg = {"recorte": rec, "escenario": {"x": (W - ancho) // 2, "y": 12, "w": ancho, "h": alto},
           "gancho": "", "frase_caja": {"y": 12 + alto + 6, "h": H - (12 + alto + 6) - 8, "size": 44}}
    return W, H, cfg, None


def pagina(sb, cfg, W, H):
    lib = json.loads((STICKLORE / "assets" / "library.json").read_text(encoding="utf-8"))
    if sb.get("style_overrides"):
        lib["styles"][sb["style"]].update(sb["style_overrides"])

    def emb(d):
        return json.dumps(d, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")

    plantilla = (AQUI / "plantilla_grabacion.html").read_text(encoding="utf-8")
    partes = {"__ANTON__": (AQUI / "fuentes" / "Anton-Regular.ttf").as_uri(), "__W__": str(W), "__H__": str(H), "__STORYBOARD__": emb(sb), "__LIBRARY__": emb(lib),
              "__CONFIG__": emb(cfg), "__RUNTIME__": (STICKLORE / "assets" / "runtime.js").read_text(encoding="utf-8")}
    patron = re.compile("|".join(re.escape(k) for k in partes))
    return patron.sub(lambda m: partes[m.group(0)], plantilla)


# ------------------------------------------------------------------ grabación

def abrir_chromium(p):
    try:
        return p.chromium.launch()
    except Exception:
        for ruta in ("/opt/pw-browsers/chromium",):
            if Path(ruta).exists():
                return p.chromium.launch(executable_path=ruta)
        raise


def grabar(html_path, W, H, total, voz_wav, ass, destino, tmp):
    from playwright.sync_api import sync_playwright
    n = int(round(total * FPS))
    filtros_v = ["ass=subs.ass:fontsdir=fuentes"] if ass else []
    if ass:
        shutil.copytree(AQUI / "fuentes", Path(tmp) / "fuentes", dirs_exist_ok=True)
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
           "-f", "image2pipe", "-c:v", "mjpeg", "-framerate", str(FPS), "-i", "-",
           "-i", str(voz_wav)]
    if filtros_v:
        cmd += ["-vf", ",".join(filtros_v)]
    cmd += ["-af", "apad", "-ar", "48000", "-t", f"{n / FPS:.3f}",
            "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", "-r", str(FPS),
            "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(destino)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, cwd=tmp)
    inicio = time.time()
    with sync_playwright() as p:
        nav = abrir_chromium(p)
        pag = nav.new_page(viewport={"width": W, "height": H}, device_scale_factor=1)
        pag.goto(html_path.as_uri())
        pag.wait_for_function("typeof window.pintar === 'function'")
        for i in range(n):
            pag.evaluate("t => window.pintar(t)", i / FPS)
            proc.stdin.write(pag.screenshot(type="jpeg", quality=94))
            if i % 30 == 0 or i == n - 1:
                trans = time.time() - inicio
                resto = trans / (i + 1) * (n - i - 1)
                guardar_progreso(fase="grabando", fotograma=i + 1, fotogramas=n, quedan_s=round(resto), **_ctx)
                print(f"\r  grabando {i + 1}/{n} fotogramas · quedan ~{resto:.0f} s   ", end="", flush=True)
        nav.close()
    print()
    proc.stdin.close()
    if proc.wait() != 0:
        sys.exit("ERROR: ffmpeg no pudo montar el vídeo.")


# ------------------------------------------------------------------ principal

_ctx = {}


def generar(tema, formato):
    _ctx.clear()
    _ctx.update(tema=tema, formato=formato)
    carpeta = PALITOS / slug(tema)
    aviso(f"\n=== {tema} · {formato} ===")
    sb, info = cargar_guion(carpeta, formato)
    lib = json.loads((STICKLORE / "assets" / "library.json").read_text(encoding="utf-8"))
    cache = carpeta / "voz"
    cache.mkdir(parents=True, exist_ok=True)
    dest_dir = SALIDA / FORMATOS[formato]["carpeta"]
    dest_dir.mkdir(parents=True, exist_ok=True)
    final = dest_dir / f"{slug(tema)}.mp4"

    with tempfile.TemporaryDirectory(prefix="ytgen_") as t:
        tmp = Path(t)
        aviso("1/3 Voz (edge-tts, Álvaro +8 %)…")
        sb2, palabras, voz, total = preparar_audio_y_tiempos(sb, lib, cache, tmp)
        aviso(f"    duración total: {total:.1f} s, {len(sb2['scenes'])} escenas, {len(palabras)} palabras")
        (carpeta / f"storyboard_{formato}_cronometrado.json").write_text(
            json.dumps(sb2, ensure_ascii=False, indent=1), encoding="utf-8")

        if formato in ("short", "serie"):  # el gancho / la ficha hacen de título: fuera los títulos pequeños
            for sc in sb2["scenes"]:
                sc.pop("title", None)
        aviso("    normalizando volumen a -14 LUFS (2 pasadas)…")
        voz = normalizar(voz, tmp)
        W, H, cfg, centro_subs = configuracion(formato, sb2, info)
        ass = None
        if formato == "serie":
            extras_path = carpeta / "extras_serie.json"
            extras = json.loads(extras_path.read_text(encoding="utf-8")) if extras_path.exists() else {}
            inicios, acc = [], 0.0
            for sc in sb2["scenes"]:
                inicios.append(acc)
                acc += sc["duration"]
            linea = serie.linea_tiempo(sb2, extras, palabras, inicios)
            cfg["serie"] = {"insignia": extras.get("insignia", info.get("serie", "")), "linea": linea}
            escenas_subs = []
            for i, sc in enumerate(sb2["scenes"]):
                fs = serie.alinear(serie.fichas(sc["caption_marcado"]), [p for p in palabras if p["escena"] == i])
                escenas_subs.append({"inicio": linea[i]["inicio"], "fin": linea[i]["fin"], "fichas": fs})
            ass = tmp / "subs.ass"
            serie.crear_ass(escenas_subs, W, H, centro_subs, ass)
        elif formato == "short":
            ass = tmp / "subs.ass"
            crear_ass(palabras, W, H, centro_subs, ass)
        html_path = tmp / "grabacion.html"
        html_path.write_text(pagina(sb2, cfg, W, H), encoding="utf-8")

        aviso(f"2/3 Grabando animación {W}x{H} a {FPS} fps (Playwright)…")
        parcial = tmp / "video.mp4"
        grabar(html_path, W, H, total, voz, ass, parcial, tmp)
        aviso("3/3 Guardando…")
        shutil.move(str(parcial), final)

    escribir_ficha(final.with_suffix(".txt"), tema, formato, info, total)
    escribir_meta(final, tema, formato, info, total)
    guardar_progreso(fase="terminado", archivo=str(final.relative_to(AQUI)), **_ctx)
    aviso(f"LISTO: {final}  ({total:.1f} s)")
    return final


def escribir_ficha(ruta, tema, formato, info, total):
    titulo = info.get("titulo") or tema
    if formato in ("short", "serie") and "#shorts" not in titulo.lower():
        titulo += " #Shorts"
    fuentes = "\n".join(f"- {f}" for f in info.get("fuentes", []))
    texto = (
        f"TÍTULO:\n{titulo}\n\nDESCRIPCIÓN:\n{info.get('descripcion', '')}\n\n"
        f"Fuentes:\n{fuentes}\n\n"
        "Voz y animación generadas con IA.\n\n"
        f"---\nDuración: {total:.1f} s · formato {formato}\n"
        "RECORDATORIO al subir a YouTube: marcar «Contenido alterado o sintético» "
        "(contenido generado con IA) = Sí.\n"
    )
    ruta.write_text(texto, encoding="utf-8")


CARPETAS = ["curiosidades", "ciencia", "espacio", "animales", "misterio", "terror", "historia", "aventura", "videojuegos"]


def estilo_de(video, formato):
    cfg = PALITOS / video.stem / "guion3d_cronometrado.json"
    if cfg.exists():
        return json.loads(cfg.read_text(encoding="utf-8")).get("estilo", "3d")
    return {"serie": "serie-palitos", "largo": "palitos-largo"}.get(formato, "palitos")


def escribir_meta(video, tema, formato, info, total):
    """Ficha para la web (Studio) (<video>.json) y miniatura (<video>.jpg)."""
    titulo = info.get("titulo") or tema
    meta = {
        "titulo": titulo, "tema": tema, "slug": video.stem, "formato": "short" if formato == "serie" else formato,
        "serie": info.get("serie", ""), "episodio": info.get("episodio"),
        "estilo": info.get("estilo") or estilo_de(video, formato), "hashtags": info.get("hashtags", []),
        "miniatura": info.get("miniatura", ""), "prueba": info.get("prueba", ""),
        "carpeta": (info.get("carpeta") or "curiosidades").lower(),
        "duracion": round(total, 1), "gancho": info.get("gancho", "").replace("*", ""),
        "descripcion": info.get("descripcion", ""), "fuentes": info.get("fuentes", []),
        "creado": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(video.stat().st_mtime)),
    }
    video.with_suffix(".json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    ancho = 960 if formato == "largo" else 540
    ffmpeg("-ss", "2.0", "-i", video, "-frames:v", "1", "-vf", f"scale={ancho}:-2", "-q:v", "4",
           video.with_suffix(".jpg"))
    try:  # miniatura de diseño para YouTube (<vídeo>.mini.jpg)
        import miniatura
        miniatura.crear(video, miniatura.texto_por_defecto(info, titulo))
    except Exception as e:
        aviso(f"  (sin miniatura de diseño: {e})")
    try:  # música de fondo y efectos propios (sin copyright); no se repite si el MP4 ya los tiene
        import ambiente
        ambiente.ambientar(video)
    except Exception as e:
        aviso(f"  (sin música ni efectos: {e})")


def solo_ficha(tema, formato):
    """Rehace la ficha y la miniatura de un vídeo ya generado (sin volver a grabarlo)."""
    video = SALIDA / FORMATOS[formato]["carpeta"] / f"{slug(tema)}.mp4"
    if not video.exists():
        aviso(f"(no existe {video.name} en {formato}; me lo salto)")
        return
    info_path = PALITOS / slug(tema) / "info.json"
    info = json.loads(info_path.read_text(encoding="utf-8")) if info_path.exists() else {}
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(video)],
                       capture_output=True, text=True)
    total = float(r.stdout.strip() or 0)
    escribir_ficha(video.with_suffix(".txt"), tema, formato, info, total)
    escribir_meta(video, tema, formato, info, total)
    aviso(f"ficha y miniatura listas: {video.stem} ({formato})")


def main():
    ap = argparse.ArgumentParser(description="Generador de vídeos sin cara (palitos + voz) para YouTube.")
    ap.add_argument("--tema", required=True, help='tema del vídeo, p. ej. "Los pulpos tienen tres corazones"')
    ap.add_argument("--formato", choices=["short", "largo", "ambos", "serie"], default="short")
    ap.add_argument("--solo-ficha", action="store_true",
                    help="no grabar: solo rehacer la ficha (.json/.txt) y la miniatura de un vídeo ya hecho")
    args = ap.parse_args()
    formatos = ["short", "largo"] if args.formato == "ambos" else [args.formato]
    for f in formatos:
        if args.solo_ficha:
            solo_ficha(args.tema, f)
        else:
            generar(args.tema, f)


if __name__ == "__main__":
    main()
