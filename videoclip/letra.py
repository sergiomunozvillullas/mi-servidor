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


def separar_voz(ruta_audio, carpeta):
    """Devuelve la ruta de la voz sola, o None si Demucs no está o falla."""
    try:
        subprocess.run([sys.executable, "-m", "demucs", "--two-stems=vocals", "-n", "htdemucs",
                        "-o", carpeta, ruta_audio], check=True, timeout=1800)
    except Exception as e:  # noqa: BLE001 - si falla seguimos con el audio original
        print(f"[letra] No se pudo separar la voz ({e}); uso el audio completo.", flush=True)
        return None
    nombre = os.path.splitext(os.path.basename(ruta_audio))[0]
    voz = os.path.join(carpeta, "htdemucs", nombre, "vocals.wav")
    return voz if os.path.exists(voz) else None


def transcribir(ruta_audio, idioma="es", modelo="large-v3", pista=None, usar_demucs=True):
    from faster_whisper import WhisperModel

    with tempfile.TemporaryDirectory() as tmp:
        if usar_demucs:
            progreso.informar(18, "Separando tu voz de la música…", forzar=True)
        fuente = (separar_voz(ruta_audio, tmp) if usar_demucs else None) or ruta_audio
        progreso.informar(34, "Preparando el oído (cargando Whisper)…", forzar=True)
        print(f"[letra] Transcribiendo con Whisper ({modelo})…", flush=True)
        m = WhisperModel(modelo, device="cpu", compute_type="int8")
        # El audio se carga aquí (16 kHz mono) y se le pasa ya decodificado: así no dependemos del
        # lector de audio de faster-whisper (PyAV), que cambia entre versiones.
        import librosa
        voz, _ = librosa.load(fuente, sr=16000, mono=True)
        segmentos, _ = m.transcribe(
            voz, language=idioma or None, word_timestamps=True, vad_filter=True,
            vad_parameters={"min_silence_duration_ms": 400}, beam_size=5,
            initial_prompt=(pista[:800] if pista else None), condition_on_previous_text=False)
        palabras = []
        cortes = set()
        dur = max(1.0, len(voz) / 16000)
        for s in segmentos:
            progreso.tramo(38, 54, s.end / dur, f"Escuchando la letra… «{s.text.strip()[:40]}»")
            for w in s.words or []:
                t = w.word.strip()
                if t:
                    palabras.append(Palabra(t, float(w.start), float(w.end)))
            cortes.add(len(palabras))  # fin de frase de Whisper = buen sitio para cortar línea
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


def agrupar_en_lineas(palabras, cortes=()):
    """Junta las palabras en líneas cortas y legibles para el móvil."""
    lineas, actual = [], Linea()
    for i, p in enumerate(palabras):
        if actual.palabras:
            hueco = p.inicio - actual.fin
            larga = len(actual.texto) + len(p.texto) + 1 > MAX_CARACTERES_LINEA
            if hueco > 0.7 or larga or (i in cortes and len(actual.texto) > 10):
                lineas.append(actual)
                actual = Linea()
        actual.palabras.append(p)
    if actual.palabras:
        lineas.append(actual)
    return lineas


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
