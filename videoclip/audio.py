"""Analiza el audio: ritmo (beats), golpes, energía y frecuencias, fotograma a fotograma."""
from dataclasses import dataclass

import librosa
import numpy as np

SR = 22050
BANDAS = 48  # barras del espectro


@dataclass
class Analisis:
    duracion: float
    fps: int
    energia: np.ndarray     # (frames,) 0..1, volumen general
    graves: np.ndarray      # (frames,) 0..1, bombo/bajo
    agudos: np.ndarray      # (frames,) 0..1, platos/voces
    espectro: np.ndarray    # (frames, BANDAS) 0..1
    golpe: np.ndarray       # (frames,) 0..1, pico en cada beat que decae
    beats: np.ndarray       # tiempos (s) de cada beat
    bpm: float

    @property
    def frames(self):
        return len(self.energia)


def _norm(x, pct=98):
    tope = np.percentile(x, pct) if x.size else 1
    return np.clip(x / (tope or 1), 0, 1)


def _suavizar(x, subida=0.6, bajada=0.15):
    """Sube rápido y baja despacio (como un vúmetro) para que no tiemble."""
    y = np.empty_like(x)
    v = 0.0
    for i, a in enumerate(x):
        k = subida if a > v else bajada
        v += (a - v) * k
        y[i] = v
    return y


def analizar(ruta, fps=30):
    y, sr = librosa.load(ruta, sr=SR, mono=True)
    duracion = len(y) / sr
    hop = 512

    mel = librosa.feature.melspectrogram(y=y, sr=sr, n_mels=BANDAS, hop_length=hop, fmax=11000)
    mel_db = librosa.power_to_db(mel, ref=np.max)
    mel_n = np.clip((mel_db + 70) / 70, 0, 1)  # (BANDAS, t)
    rms = librosa.feature.rms(y=y, hop_length=hop)[0]
    onset = librosa.onset.onset_strength(y=y, sr=sr, hop_length=hop)
    tempo, beat_frames = librosa.beat.beat_track(onset_envelope=onset, sr=sr, hop_length=hop)
    beats = librosa.frames_to_time(beat_frames, sr=sr, hop_length=hop)

    # Pasar de "frames de análisis" a fotogramas del vídeo
    n = int(np.ceil(duracion * fps))
    t_video = np.arange(n) / fps
    t_audio = librosa.frames_to_time(np.arange(mel_n.shape[1]), sr=sr, hop_length=hop)

    def a_video(serie):
        return np.interp(t_video, t_audio[: len(serie)], serie)

    espectro = np.stack([a_video(b) for b in mel_n], axis=1)
    espectro = np.stack([_suavizar(espectro[:, i], 0.7, 0.2) for i in range(BANDAS)], axis=1)
    energia = _suavizar(_norm(a_video(rms)))
    graves = _suavizar(_norm(espectro[:, :6].mean(axis=1)), 0.8, 0.18)
    agudos = _suavizar(_norm(espectro[:, BANDAS * 2 // 3:].mean(axis=1)))

    # Pulso que salta en cada beat y se apaga en ~0,25 s
    golpe = np.zeros(n)
    for b in beats:
        i = int(round(b * fps))
        if 0 <= i < n:
            fuerza = 0.6 + 0.4 * graves[i]
            k = np.arange(n - i)
            golpe[i:] = np.maximum(golpe[i:], fuerza * np.exp(-k / (0.25 * fps)))

    bpm = float(np.atleast_1d(tempo)[0]) if np.size(tempo) else 0.0
    return Analisis(duracion, fps, energia, graves, agudos, espectro, golpe, beats, bpm)
