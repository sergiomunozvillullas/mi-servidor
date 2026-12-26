"""Muestras de narrador diseñado con VoxCPM2 (VoiceStudio): «hombre joven intrigante». Sin clonar a nadie.
Salen prueba_narrador_1.mp3 … _3.mp3 con la misma frase, para que el dueño elija."""
import subprocess
from pathlib import Path

import numpy as np
import soundfile as sf

TEXTO = ("¿Sabías que hay un lugar en el océano donde ningún barco quiere pasar? "
         "Lo llaman el Punto Nemo. Y lo que hay allí abajo… te va a sorprender.")
VOCES = {
    "1": "A young Spanish man in his twenties, intriguing storyteller voice, slightly low and husky, calm but suspenseful, "
         "dramatic pauses, like a mystery TikTok narrator",
    "2": "A young Spanish man around 25, clear and engaging narrator, energetic and curious, building suspense, "
         "fast pace with emphasis on key words, viral short video style",
    "3": "Hombre joven español de unos 25 años, voz grave e intrigante, narrador de misterios, cercano, susurra un poco en "
         "los momentos de tensión",
}


def main():
    from voxcpm import VoxCPM
    m = VoxCPM.from_pretrained("openbmb/VoxCPM2", load_denoiser=False, optimize=False)
    sr = getattr(getattr(m, "tts_model", None), "sample_rate", 48000)
    for v, desc in VOCES.items():
        try:
            wav = m.generate(text=f"({desc}){TEXTO}", cfg_value=2.0, inference_timesteps=10,
                             max_len=min(4096, max(256, len(TEXTO) * 6)), retry_badcase=False, retry_badcase_max_times=1)
            a = np.asarray(wav, dtype=np.float32).reshape(-1)
            sf.write(f"narrador_{v}.wav", a, sr)
            subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", f"narrador_{v}.wav", "-af", "loudnorm=I=-14",
                            "-b:a", "192k", f"prueba_narrador_{v}.mp3"], check=True)
            print(f"voz {v}: {len(a) / sr:.1f} s", flush=True)
        except Exception as e:
            print(f"voz {v} falló: {e}", flush=True)


if __name__ == "__main__":
    main()
