"""Prueba de 10 s con el motor Qwen3-TTS de Voice Studio (github.com/msrbuilds/voice-studio, MIT; modelo Apache-2.0).

Madre: «Hijo… ¿eres tú?»  ·  Hijo (gritando): «¡Ayuda, mamá!»
Voces sintéticas (sin clonar a nadie). Dos versiones:
  A) CustomVoice (lo que usa Voice Studio): voz incluida + instrucción de estilo.
  B) VoiceDesign: la voz se describe con palabras (madre de 40 años, chico de 16).
Imagen: planos reales de Mixkit con el acabado «cine». Salen prueba_voz_A.mp4 y prueba_voz_B.mp4.
"""
import gc
import subprocess
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
import torch

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import cine  # noqa: E402

MADRE = "Hijo... ¿eres tú?"
HIJO = "¡Ayuda, mamá! ¡Ayuda!"
CLIP_MADRE = "https://assets.mixkit.co/videos/32773/32773-1080.mp4"   # mujer con linterna en piso oscuro
CLIP_HIJO = "https://assets.mixkit.co/videos/44294/44294-1080.mp4"    # chico asustado en casa oscura
OUT = Path("pruebas_voz")
OUT.mkdir(exist_ok=True)

torch.set_num_threads(max(1, torch.get_num_threads()))


def guardar(wavs, sr, nombre):
    a = wavs[0] if isinstance(wavs, (list, tuple)) else wavs
    a = a.detach().float().cpu().numpy() if hasattr(a, "detach") else np.asarray(a, dtype=np.float32)
    sf.write(OUT / nombre, a.reshape(-1), sr)
    print(f"  {nombre}: {len(a.reshape(-1)) / sr:.1f} s", flush=True)


def version_a():
    from qwen_tts import Qwen3TTSModel
    print("A) CustomVoice…", flush=True)
    m = Qwen3TTSModel.from_pretrained("Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice", device_map="cpu",
                                      dtype=torch.bfloat16, attn_implementation="sdpa")
    torch.manual_seed(7)
    guardar(*m.generate_custom_voice(text=MADRE, language="spanish", speaker="serena",
            instruct="Madre asustada en una casa a oscuras. Voz temblorosa, casi un susurro, con esperanza y miedo, pausa larga tras «Hijo»."),
            "A_madre.wav")
    torch.manual_seed(7)
    guardar(*m.generate_custom_voice(text=HIJO, language="spanish", speaker="aiden",
            instruct="Gritando con todas sus fuerzas, aterrorizado y desesperado, la voz se rompe de pánico."),
            "A_hijo.wav")
    del m
    gc.collect()


def version_b():
    from qwen_tts import Qwen3TTSModel
    print("B) VoiceDesign…", flush=True)
    m = Qwen3TTSModel.from_pretrained("Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign", device_map="cpu",
                                      dtype=torch.bfloat16, attn_implementation="sdpa")
    torch.manual_seed(7)
    guardar(*m.generate_voice_design(text=MADRE, language="spanish",
            instruct="Mujer española de unos 40 años, madre, voz cálida y grave. Habla bajito, temblando de miedo y esperanza, "
                     "con una pausa larga después de «Hijo», como si no se atreviera a creerlo."),
            "B_madre.wav")
    torch.manual_seed(7)
    guardar(*m.generate_voice_design(text=HIJO, language="spanish",
            instruct="Chico español de 16 años gritando desesperado y aterrorizado desde lejos, pidiendo auxilio a su madre, "
                     "voz aguda que se quiebra por el pánico."),
            "B_hijo.wav")
    del m
    gc.collect()


def dur(f):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(f)]))


def montar(v):
    madre, hijo = OUT / f"{v}_madre.wav", OUT / f"{v}_hijo.wav"
    if not (madre.exists() and hijo.exists()):
        return
    W, H = 1920, 1080
    d1 = max(4.5, dur(madre) + 1.6)       # plano de la madre (silencio, frase, silencio)
    d2 = max(10.5 - d1, dur(hijo) + 1.2)  # plano del chico
    total = d1 + d2
    vf = f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps=25,{cine.color(1.1)}"
    ini = 0.9
    # ambiente: zumbido grave + viento (ruido marrón filtrado) y un golpe sordo al cortar al chico
    filtro = (
        f"[0:v]trim=1:{1 + d1},setpts=PTS-STARTPTS,{vf}[a];"
        f"[1:v]setpts=1.6*(PTS-STARTPTS),trim=0:{d2},setpts=PTS-STARTPTS,{vf},zoompan=z='min(1+0.0009*on,1.12)':d=1:s={W}x{H}:fps=25[b];"
        f"[a][b]xfade=transition=fadeblack:duration=0.25:offset={d1 - 0.25},format=yuv420p,{cine.final(W, H, 'S U P E R F I C I E', grano=8)},"
        f"fade=in:st=0:d=0.6,fade=out:st={total - 0.8}:d=0.8[v];"
        f"[2:a]adelay={int(ini * 1000)}:all=1,volume=1.0[m];"
        f"[3:a]adelay={int((d1 + 0.35) * 1000)}:all=1,volume=1.15,aecho=0.8:0.6:60:0.25[h];"
        f"anoisesrc=color=brown:amplitude=0.35:d={total},lowpass=f=180,volume=0.5[viento];"
        f"sine=f=46:d={total},volume=0.18[zumbido];"
        f"sine=f=55:d=0.6,afade=out:d=0.6,volume=0.9,adelay={int((d1 - 0.1) * 1000)}:all=1[golpe];"
        f"[m][h][viento][zumbido][golpe]amix=inputs=5:normalize=0,alimiter=limit=0.95,atrim=0:{total}[au]"
    )
    salida = Path(f"prueba_voz_{v}.mp4")
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", CLIP_MADRE, "-i", CLIP_HIJO, "-i", str(madre), "-i", str(hijo),
                    "-filter_complex", filtro, "-map", "[v]", "-map", "[au]", "-t", f"{total:.2f}",
                    "-c:v", "libx264", "-preset", "medium", "-crf", "21", "-c:a", "aac", "-b:a", "192k", str(salida)], check=True)
    print(f"Vídeo {salida}: {total:.1f} s", flush=True)


if __name__ == "__main__":
    for nombre, f in (("A", version_a), ("B", version_b)):
        try:
            f()
        except Exception as e:  # una versión puede fallar sin tumbar la otra
            print(f"Versión {nombre} falló: {e}", flush=True)
        try:
            montar(nombre)
        except Exception as e:
            print(f"Montaje {nombre} falló: {e}", flush=True)
