"""Saca la letra de la canción con sus tiempos (palabra a palabra) para los subtítulos.

1. (Opcional) separa la voz de la música con Demucs: Whisper entiende mucho mejor la voz sola.
2. Whisper transcribe con el tiempo de cada palabra.
3. Si tú le pasas la letra escrita, se usa TU texto (sin faltas) y de Whisper solo se toman los tiempos.
"""
import difflib
import os
import re
import subprocess
import sys
import tempfile
import unicodedata

import progreso
from dataclasses import dataclass, field

MAX_CARACTERES_LINEA = 26


@dataclass
class Palabra:
    texto: str
    inicio: float
    fin: float


@dataclass
class Linea:
    palabras: list = field(default_factory=list)

    @property
    def inicio(self):
        return self.palabras[0].inicio

    @property
    def fin(self):
        return self.palabras[-1].fin

    @property
    def texto(self):
        return " ".join(p.texto for p in self.palabras)


MODELO_VOZ = "htdemucs"  # un solo modelo: ~4 veces más rápido que «htdemucs_ft» (que junta 4) y casi igual de bueno
MODELO_TURBO = "large-v3-turbo"  # Whisper turbo (en faster-whisper ≥1.1): ~5x más rápido que large-v3, casi igual de preciso
PISTA_ES = "Letra de una canción en español, con mayúsculas y comas."


def separar_voz_rapido(ruta_audio):
    """Demucs dentro de este mismo programa (sin arrancar otro ni necesitar ffmpeg del sistema).
    Devuelve la voz sola como audio de 16 kHz mono (lista para Whisper), o None si falla."""
    try:
        import librosa
        import numpy as np
        import torch
        from demucs.apply import apply_model
        from demucs.pretrained import get_model
        torch.set_num_threads(os.cpu_count() or 4)
        m = get_model(MODELO_VOZ)
        m.eval()
        wav, _ = librosa.load(ruta_audio, sr=m.samplerate, mono=False)
        if wav.ndim == 1:
            wav = np.stack([wav, wav])
        wav = wav[:2].astype(np.float32)
        ref = wav.mean(0)
        media, desv = float(ref.mean()), float(ref.std()) or 1.0
        with torch.no_grad():
            fuentes = apply_model(m, torch.from_numpy((wav - media) / desv)[None], device="cpu", shifts=0,
                                  split=True, overlap=0.25, progress=False)[0]
        voz = (fuentes[m.sources.index("vocals")] * desv + media).mean(0).numpy()
        return librosa.resample(voz, orig_sr=m.samplerate, target_sr=16000)
    except Exception as e:  # noqa: BLE001
        print(f"[letra] Demucs rápido no pudo ({e}); pruebo el normal.", flush=True)
        return None


def separar_voz(ruta_audio, carpeta):
    """Devuelve la ruta de la voz sola, o None si Demucs no está o falla."""
    for modelo in (MODELO_VOZ, "htdemucs_ft"):
        try:
            subprocess.run([sys.executable, "-m", "demucs", "--two-stems=vocals", "-n", modelo,
                            "-j", str(min(4, os.cpu_count() or 2)), "-o", carpeta, ruta_audio],
                           check=True, timeout=2400)
        except Exception as e:  # noqa: BLE001 - si falla probamos el otro modelo o seguimos sin separar
            print(f"[letra] No se pudo separar la voz con {modelo} ({e}).", flush=True)
            continue
        nombre = os.path.splitext(os.path.basename(ruta_audio))[0]
        voz = os.path.join(carpeta, modelo, nombre, "vocals.wav")
        if os.path.exists(voz):
            return voz
    print("[letra] Uso el audio completo.", flush=True)
    return None


def _pasada(m, audio, idioma, pista, con_vad, tramo):
    """Una transcripción completa con tiempos por palabra."""
    segmentos, _ = m.transcribe(
        audio, language=idioma or None, word_timestamps=True,
        beam_size=5, best_of=5, patience=1.2,
        temperature=(0.0, 0.2, 0.4, 0.6, 0.8),  # si duda, vuelve a intentarlo con más libertad
        vad_filter=con_vad,
        vad_parameters={"threshold": 0.3, "min_silence_duration_ms": 500, "speech_pad_ms": 300},
        initial_prompt=(pista[:800] if pista else (PISTA_ES if (idioma or "es") == "es" else None)),
        condition_on_previous_text=False, no_speech_threshold=0.5, compression_ratio_threshold=2.2)
    palabras, cortes = [], set()
    dur = max(1.0, len(audio) / 16000)
    for s in segmentos:
        progreso.tramo(tramo[0], tramo[1], s.end / dur, f"Escuchando la letra… «{s.text.strip()[:40]}»")
        for w in s.words or []:
            t = w.word.strip()
            if t:
                palabras.append(Palabra(t, float(w.start), float(w.end)))
        cortes.add(len(palabras))  # fin de frase de Whisper = buen sitio para cortar línea
    return palabras, cortes


def transcribir(ruta_audio, idioma="es", modelo="large-v3", pista=None, usar_demucs=True):
    from faster_whisper import WhisperModel
    import librosa

    import threading
    if modelo in ("large-v3", "large"):  # lo de antes: ahora se usa la versión turbo
        modelo = MODELO_TURBO
    cargado = {}

    def cargar():  # Whisper se carga a la vez que Demucs separa la voz (así no se espera dos veces)
        try:
            cargado["m"] = WhisperModel(modelo, device="cpu", compute_type="int8", cpu_threads=os.cpu_count() or 4)
        except Exception as e:  # noqa: BLE001
            cargado["error"] = e

    hilo = threading.Thread(target=cargar, daemon=True)
    hilo.start()
    with tempfile.TemporaryDirectory() as tmp:
        audio = None
        voz_sola = None
        if usar_demucs:
            progreso.informar(18, "Separando tu voz de la música…", forzar=True)
            audio = separar_voz_rapido(ruta_audio)
            if audio is None:
                voz_sola = separar_voz(ruta_audio, tmp)
        progreso.informar(34, "Preparando el oído (cargando Whisper)…", forzar=True)
        print(f"[letra] Transcribiendo con Whisper ({modelo})…", flush=True)
        hilo.join()
        if "error" in cargado:
            raise cargado["error"]
        m = cargado["m"]
        # El audio se pasa ya decodificado (16 kHz mono): así no dependemos del lector de audio de
        # faster-whisper (PyAV), que cambia entre versiones.
        separada = audio is not None or voz_sola is not None
        if audio is None:
            audio = librosa.load(voz_sola or ruta_audio, sr=16000, mono=True)[0]
        voz_sola = voz_sola or (ruta_audio if separada else None)
        palabras, cortes = _pasada(m, audio, idioma, pista, True, (38, 50 if voz_sola else 54))
        dur = len(audio) / 16000
        if voz_sola and len(palabras) < dur * 0.6:
            # Muy pocas palabras para una canción: segunda oportunidad con la canción completa y sin filtro
            print(f"[letra] Solo {len(palabras)} palabras; pruebo con la canción completa.", flush=True)
            completa = librosa.load(ruta_audio, sr=16000, mono=True)[0]
            otra, otros_cortes = _pasada(m, completa, idioma, pista, False, (50, 54))
            if len(otra) > len(palabras):
                palabras, cortes = otra, otros_cortes
    print(f"[letra] {len(palabras)} palabras: {' '.join(p.texto for p in palabras)[:300]}", flush=True)
    return palabras, cortes


def _normal(t):
    t = unicodedata.normalize("NFD", t.lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9ñ]", "", t)


def alinear_con_letra(texto_letra, palabras_whisper, duracion):
    """Pone los tiempos de Whisper a tu letra escrita. Devuelve líneas respetando tus saltos de línea."""
    lineas_usuario = [l.split() for l in texto_letra.splitlines() if l.strip()]
    mias = [(w, i) for i, l in enumerate(lineas_usuario) for w in l]
    if not mias:
        return []
    tiempos = [None] * len(mias)
    a = [_normal(w) for w, _ in mias]
    b = [_normal(p.texto) for p in palabras_whisper]
    for bloque in difflib.SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks():
        for k in range(bloque.size):
            p = palabras_whisper[bloque.b + k]
            tiempos[bloque.a + k] = (p.inicio, p.fin)

    # Palabras que Whisper no pilló: repartir el hueco entre las vecinas conocidas
    conocidos = [i for i, t in enumerate(tiempos) if t]
    if not conocidos:
        paso = duracion / len(mias)
        tiempos = [(i * paso, (i + 1) * paso) for i in range(len(mias))]
    else:
        i = 0
        while i < len(tiempos):
            if tiempos[i]:
                i += 1
                continue
            j = i
            while j < len(tiempos) and not tiempos[j]:
                j += 1
            ini = tiempos[i - 1][1] if i > 0 else max(0.0, tiempos[j][0] - 0.4 * (j - i))
            fin = tiempos[j][0] if j < len(tiempos) else min(duracion, ini + 0.4 * (j - i))
            paso = max(fin - ini, 0.05 * (j - i)) / (j - i)
            for k in range(i, j):
                tiempos[k] = (ini + (k - i) * paso, ini + (k - i + 1) * paso)
            i = j

    lineas, actual, idx = [], Linea(), 0
    for (w, n_linea), (ini, fin) in zip(mias, tiempos):
        if actual.palabras and (n_linea != idx or len(actual.texto) + len(w) + 1 > MAX_CARACTERES_LINEA + 8):
            lineas.append(actual)
            actual = Linea()
        idx = n_linea
        actual.palabras.append(Palabra(w, ini, fin))
    if actual.palabras:
        lineas.append(actual)
    return lineas


CONECTORES = {"y", "que", "si", "pero", "porque", "cuando", "como", "me", "te", "en", "de", "a", "con", "sin",
              "no", "ni", "o", "para", "por", "mi", "tu", "la", "el", "lo", "los", "las", "yo", "tú", "se", "ya",
              "and", "but", "i", "you"}
MAX_LINEA = 34


def _largo(ps):
    return sum(len(p.texto) for p in ps) + max(0, len(ps) - 1)


def _partir_frase(ps):
    """Parte una frase larga por el sitio más natural (comas, mayúsculas, conectores, silencios) y equilibrado."""
    if _largo(ps) <= MAX_LINEA or len(ps) < 2:
        return [ps]
    mejor = None
    for k in range(1, len(ps)):
        a, b = ps[:k], ps[k:]
        nota = abs(_largo(a) - _largo(b))
        if ps[k - 1].texto[-1:] in ",.;:?!":
            nota -= 14
        if ps[k].texto[:1].isupper():
            nota -= 10
        if ps[k].texto.lower().strip(",.¿?¡!") in CONECTORES:
            nota -= 5
        if len(a) == 1 or len(b) == 1:
            nota += 15  # nada de palabras sueltas
        nota -= 25 * max(0.0, ps[k].inicio - ps[k - 1].fin)
        if mejor is None or nota < mejor[0]:
            mejor = (nota, k)
    k = mejor[1]
    return _partir_frase(ps[:k]) + _partir_frase(ps[k:])


def agrupar_en_lineas(palabras, cortes=()):
    """Junta las palabras en líneas cortas y legibles para el móvil, sin dejar palabras sueltas."""
    frases, actual = [], []
    for i, p in enumerate(palabras):
        if actual:
            hueco = p.inicio - actual[-1].fin
            fin_frase = actual[-1].texto[-1:] in ".?!"
            # Whisper pone mayúscula al empezar frase (pero no a los nombres propios: «Sakura»)
            empieza = (p.texto[:1].isupper() and p.texto not in ("I", "I'm") and len(actual) >= 2
                       and (p.texto.lower().strip(",.¿?¡!") in CONECTORES or hueco > 0.25))
            if hueco > 0.6 or fin_frase or empieza or (i in cortes and _largo(actual) > 12):
                frases.append(actual)
                actual = []
        actual.append(p)
    if actual:
        frases.append(actual)
    trozos = [t for f in frases for t in _partir_frase(f)]
    # juntar líneas de 1-2 palabras cortitas con la vecina más cercana
    cambiado = True
    while cambiado:
        cambiado = False
        for n, t in enumerate(trozos):
            if len(t) > 2 or _largo(t) >= 12 or len(trozos) == 1:
                continue
            ant = trozos[n - 1] if n > 0 else None
            sig = trozos[n + 1] if n + 1 < len(trozos) else None
            h_ant = t[0].inicio - ant[-1].fin if ant else 99
            h_sig = sig[0].inicio - t[-1].fin if sig else 99
            inicio_frase = t[0].texto[:1].isupper()  # «En», «La»… empiezan la frase siguiente
            if inicio_frase and sig and h_sig < 4.0 and _largo(sig) + _largo(t) <= MAX_LINEA + 8:
                trozos[n + 1] = t + sig
            elif ant and h_ant <= h_sig and h_ant < 1.2 and _largo(ant) + _largo(t) <= MAX_LINEA + 8:
                trozos[n - 1] = ant + t
            elif sig and h_sig < 1.2 and _largo(sig) + _largo(t) <= MAX_LINEA + 8:
                trozos[n + 1] = t + sig
            else:
                continue
            del trozos[n]
            cambiado = True
            break
    return [Linea(list(t)) for t in trozos]


def obtener_lineas(ruta_audio, duracion, letra=None, idioma="es", modelo="large-v3", usar_demucs=True):
    palabras, cortes = transcribir(ruta_audio, idioma, modelo, pista=letra, usar_demucs=usar_demucs)
    if letra and letra.strip():
        return alinear_con_letra(letra, palabras, duracion)
    return agrupar_en_lineas(palabras, cortes)


def a_srt(lineas):
    def ts(s):
        ms = int(round(s * 1000))
        return f"{ms // 3600000:02}:{ms // 60000 % 60:02}:{ms // 1000 % 60:02},{ms % 1000:03}"
    return "\n".join(f"{i}\n{ts(l.inicio)} --> {ts(l.fin)}\n{l.texto}\n" for i, l in enumerate(lineas, 1))


def a_json(lineas):
    return [[{"texto": p.texto, "inicio": round(p.inicio, 3), "fin": round(p.fin, 3)} for p in l.palabras]
            for l in lineas]


def desde_json(datos):
    return [Linea([Palabra(p["texto"], p["inicio"], p["fin"]) for p in l]) for l in datos]
