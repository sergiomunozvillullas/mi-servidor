"""Prueba de VoxCPM2 (el motor «studio 48 kHz, voice design» de VoiceStudio, github.com/debpalash/VoiceStudio;
modelo openbmb/VoxCPM2, Apache-2.0, uso comercial permitido). Voces DISEÑADAS con una descripción: no se clona a nadie.

Escena: el chico grita «¡Ayuda!» y la madre, preocupada, pregunta «¿Qué pasa, hijo?». 3 versiones (voces distintas).
Salen prueba_voxcpm_1.mp4, _2.mp4, _3.mp4 (y los WAV en pruebas_voz/).
"""
import subprocess
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import cine  # noqa: E402

HIJO = "¡Ayuda! ¡Mamá, ayuda!"
MADRE = "¿Qué pasa, hijo? ¿Dónde estás?"
CLIP_HIJO = "https://assets.mixkit.co/videos/44294/44294-1080.mp4"    # chico asustado en casa oscura
CLIP_MADRE = "https://assets.mixkit.co/videos/32773/32773-1080.mp4"   # mujer con linterna en piso oscuro
VERSIONES = {
    "1": ("A Spanish teenage boy, about 15, screaming desperately for help at the top of his lungs, terrified, voice cracking with panic",
          "A Spanish mother in her forties, warm low voice, very worried and frightened, speaking fast and anxious"),
    "2": ("A young Spanish boy, around 12, crying and shouting in panic from far away, breathless and scared",
          "A Spanish woman around 45, gentle maternal voice, trembling with fear, almost whispering, deeply concerned"),
    "3": ("Joven español de 16 años gritando con todas sus fuerzas, aterrorizado, pidiendo auxilio desesperado",
          "Madre española de unos 40 años, voz cálida, muy preocupada y alarmada, con miedo en la voz"),
}
OUT = Path("pruebas_voz")
OUT.mkdir(exist_ok=True)


def voces():
    from voxcpm import VoxCPM
    m = VoxCPM.from_pretrained("openbmb/VoxCPM2", load_denoiser=False, optimize=False)
    sr = getattr(getattr(m, "tts_model", None), "sample_rate", 48000)
    for v, (desc_hijo, desc_madre) in VERSIONES.items():
        for quien, desc, texto in (("hijo", desc_hijo, HIJO), ("madre", desc_madre, MADRE)):
            print(f"  versión {v}: {quien}…", flush=True)
            try:
                wav = m.generate(text=f"({desc}){texto}", cfg_value=2.0, inference_timesteps=10,
                                 max_len=min(4096, max(256, len(texto) * 6)), retry_badcase=False, retry_badcase_max_times=1)
                a = np.asarray(wav, dtype=np.float32).reshape(-1)
                sf.write(OUT / f"X{v}_{quien}.wav", a, sr)
                print(f"    {len(a) / sr:.1f} s", flush=True)
            except Exception as e:
                print(f"    falló: {e}", flush=True)


def dur(f):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(f)]))


def montar(v):
    hijo, madre = OUT / f"X{v}_hijo.wav", OUT / f"X{v}_madre.wav"
    if not (hijo.exists() and madre.exists()):
        return
    W, H = 1920, 1080
    d1 = max(4.0, dur(hijo) + 1.4)        # plano del chico (grita)
    d2 = max(10.0 - d1, dur(madre) + 1.6)  # plano de la madre (contesta)
    total = d1 + d2
    vf = f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps=25,{cine.color(1.1)}"
    filtro = (
        f"[0:v]setpts=1.6*(PTS-STARTPTS),trim=0:{d1},setpts=PTS-STARTPTS,{vf}[a];"
        f"[1:v]trim=1:{1 + d2},setpts=PTS-STARTPTS,{vf}[b];"
        f"[a][b]xfade=transition=fadeblack:duration=0.25:offset={d1 - 0.25},format=yuv420p,{cine.final(W, H, '', grano=8)},"
        f"fade=in:st=0:d=0.5,fade=out:st={total - 0.8}:d=0.8[v];"
        f"[2:a]aresample=48000,adelay=600:all=1,volume=1.1,aecho=0.8:0.6:70:0.25[h];"
        f"[3:a]aresample=48000,adelay={int((d1 + 0.5) * 1000)}:all=1,volume=1.0[m];"
        f"anoisesrc=color=brown:amplitude=0.35:d={total}:r=48000,lowpass=f=180,volume=0.5[viento];"
        f"sine=f=46:d={total}:r=48000,volume=0.18[zumbido];"
        f"sine=f=55:d=0.6:r=48000,afade=out:d=0.6,volume=0.9,adelay={int((d1 - 0.1) * 1000)}:all=1[golpe];"
        f"[h][m][viento][zumbido][golpe]amix=inputs=5:normalize=0,alimiter=limit=0.95,atrim=0:{total}[au]"
    )
    salida = Path(f"prueba_voxcpm_{v}.mp4")
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", CLIP_HIJO, "-i", CLIP_MADRE, "-i", str(hijo), "-i", str(madre),
                    "-filter_complex", filtro, "-map", "[v]", "-map", "[au]", "-t", f"{total:.2f}",
                    "-c:v", "libx264", "-preset", "medium", "-crf", "23", "-c:a", "aac", "-b:a", "192k", str(salida)], check=True)
    print(f"Vídeo {salida}: {total:.1f} s", flush=True)


if __name__ == "__main__":
    voces()
    for v in VERSIONES:
        try:
            montar(v)
        except Exception as e:
            print(f"Montaje {v} falló: {e}", flush=True)
