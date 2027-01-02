"""Voces de «Voice Studio» (github.com/msrbuilds/voice-studio, MIT): su motor Qwen3-TTS CustomVoice (Apache-2.0),
voces sintéticas incluidas en el modelo (no se clona a nadie). Gratis, en CPU (GitHub Actions).

Cada Short lleva un narrador distinto, rotando (lo pidió el dueño el 08/12): `narrador(slug)` lo elige del reparto
según el vídeo. Si el motor no está instalado (VOZ_STUDIO≠1), falla o se pasa del tiempo, se usa la voz edge-tts del
mismo narrador: el vídeo nunca se queda sin voz. Desde el 11/12 el narrador es fijo (VoxCPM2, `NARRADOR`);
la rotación Qwen sigue disponible con VOZ_MOTOR=qwen.
"""
import hashlib
import os
import time
import zlib

MODELO = os.environ.get("VOZ_STUDIO_MODELO", "Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice")
ESTILO = "Habla en español de España, con naturalidad, como un narrador de curiosidades que cuenta una historia: "
# (voz de Voice Studio, matiz, voz edge-tts de respaldo con el mismo género)
REPARTO = [
    ("serena", "voz cálida y cercana, con intriga", "es-ES-ElviraNeural"),
    ("ryan", "voz enérgica y segura, con ritmo", "es-ES-AlvaroNeural"),
    ("vivian", "voz joven y expresiva, con chispa", "es-ES-XimenaNeural"),
    ("aiden", "voz joven y animada, sorprendida", "es-MX-JorgeNeural"),
    ("eric", "voz grave de documental, pero con ritmo ágil", "es-ES-AlvaroNeural"),
    ("dylan", "voz desenfadada y divertida", "es-MX-JorgeNeural"),
]
_modelo = None
_apagado = False
_gastado = 0.0
TOPE = float(os.environ.get("VOZ_STUDIO_MAX_MIN", "45")) * 60  # tiempo máximo de voces por ejecución


# Narrador elegido por el dueño el 11/12: «hombre joven intrigante» (voz diseñada con VoxCPM2, Apache-2.0; no es de nadie).
# Se clona NUESTRA propia muestra sintética (voces/narrador.wav) para que el timbre sea siempre el mismo.
NARRADOR = ("narrador1", "", "es-ES-AlvaroNeural")
REF_WAV = os.path.join(os.path.dirname(os.path.abspath(__file__)), "voces", "narrador.wav")
REF_TXT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "voces", "narrador.txt")
_voxcpm = None


def narrador(slug):
    """Narrador del vídeo: el elegido (VoxCPM2) si el motor está; si no, rota el reparto Qwen."""
    if os.environ.get("VOZ_MOTOR", "voxcpm") == "voxcpm":
        return NARRADOR
    return REPARTO[zlib.crc32(slug.encode()) % len(REPARTO)]


def _voz_voxcpm(texto):
    global _voxcpm
    if _voxcpm is None:
        from voxcpm import VoxCPM
        print("  (voz del narrador: VoxCPM2)", flush=True)
        _voxcpm = VoxCPM.from_pretrained("openbmb/VoxCPM2", load_denoiser=False, optimize=False)
    ref = open(REF_TXT, encoding="utf-8").read().strip()
    a = _voxcpm.generate(text=texto, prompt_wav_path=REF_WAV, prompt_text=ref, reference_wav_path=REF_WAV,
                         cfg_value=2.0, inference_timesteps=10, max_len=min(4096, max(256, len(texto) * 6)),
                         retry_badcase=False, retry_badcase_max_times=1)
    return a, getattr(getattr(_voxcpm, "tts_model", None), "sample_rate", 48000)


def disponible():
    return os.environ.get("VOZ_STUDIO") == "1" and not _apagado and _gastado < TOPE


def clave_cache(texto, voz, matiz):
    motor = "voxcpm2" if voz == NARRADOR[0] else MODELO
    return hashlib.sha1(f"studio2|{motor}|{voz}|{matiz}|{texto}".encode()).hexdigest()[:16]


def generar(texto, voz, matiz, destino_wav):
    """Escribe un WAV con la frase. Devuelve True si lo consiguió."""
    global _modelo, _apagado, _gastado
    if not disponible():
        return False
    t = time.time()
    try:
        import numpy as np
        import soundfile as sf
        import torch
        if voz == NARRADOR[0]:
            a, sr = _voz_voxcpm(texto)
        elif _modelo is None:
            from qwen_tts import Qwen3TTSModel
            print(f"  (voces de Voice Studio: {MODELO})", flush=True)
            _modelo = Qwen3TTSModel.from_pretrained(MODELO, device_map="cpu", dtype=torch.bfloat16, attn_implementation="sdpa")
        if voz != NARRADOR[0]:
            torch.manual_seed(zlib.crc32(voz.encode()))
            wavs, sr = _modelo.generate_custom_voice(text=texto, language="spanish", speaker=voz, instruct=ESTILO + matiz)
            a = wavs[0] if isinstance(wavs, (list, tuple)) else wavs
        a = (a.detach().float().cpu().numpy() if hasattr(a, "detach") else np.asarray(a, dtype=np.float32)).reshape(-1)
        dur = len(a) / sr
        if dur < 0.3 or dur > 2.5 + 0.8 * len(texto.split()):  # vacío o se ha enrollado: mejor la voz normal
            print(f"  (voz Studio descartada: {dur:.1f}s para {len(texto.split())} palabras)", flush=True)
            return False
        # ritmo de Short: ~3 palabras por segundo (estas voces hablan pausado); atempo no cambia el tono
        ritmo = min(1.45, max(1.0, 3.0 / (len(texto.split()) / max(dur, 0.1))))
        if ritmo > 1.02:
            import subprocess
            crudo = str(destino_wav) + ".crudo.wav"
            sf.write(crudo, a, sr, subtype="PCM_16")
            subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", crudo, "-af", f"atempo={ritmo:.3f}", str(destino_wav)], check=True)
            os.remove(crudo)
        else:
            sf.write(str(destino_wav), a, sr, subtype="PCM_16")
        return True
    except Exception as e:
        print(f"  (voz Studio no disponible: {str(e)[:150]})", flush=True)
        _apagado = True
        return False
    finally:
        _gastado += time.time() - t
        if _gastado >= TOPE:
            print("  (tiempo de voces Studio agotado: sigo con la voz normal)", flush=True)
