#!/usr/bin/env python3
"""Voces con emoción con Chatterbox (código abierto, licencia MIT, multilingüe; gratis y sin límite diario).

Cada personaje tiene una muestra de voz de referencia INVENTADA (sintética, hecha con edge-tts y su tono), así que no
se imita a ninguna persona real. La emoción se controla con «exageracion» (0,3 calmado · 0,5 normal · 0,8 intenso ·
1,2 gritos) y «cfg» (más bajo = más pausado y dramático).

    python youtube/voces_chatterbox.py --prueba salida.mp3     (prueba de 5 frases, en GitHub Actions)
"""
import argparse
import asyncio
import os
import subprocess
import sys
import time
from pathlib import Path

PERSONAJES = {  # nombre → (voz edge de referencia, tono, frase de referencia)
    "narrador": ("es-MX-JorgeNeural", "-12Hz", "Durante siglos, nadie se atrevió a cruzar aquella frontera. Hasta hoy."),
    "lucia": ("es-ES-XimenaNeural", "+0Hz", "No sé qué hay ahí fuera, pero voy a averiguarlo, cueste lo que cueste."),
    "padre": ("es-ES-AlvaroNeural", "-14Hz", "Escúchame bien, hija. Ahí arriba no queda nada que merezca la pena."),
    "consejera": ("es-ES-ElviraNeural", "-6Hz", "Las normas existen por una razón. Y quien las rompa, pagará por ello."),
    "extrano": ("es-AR-TomasNeural", "-22Hz", "Aquí arriba aprendes rápido, chaval. O te mueres. Así de sencillo."),
}


async def _edge(texto, voz, tono, mp3):
    import edge_tts
    await edge_tts.Communicate(texto, voz, rate="-6%", pitch=tono).save(str(mp3))


def referencia(nombre, carpeta):
    voz, tono, frase = PERSONAJES[nombre]
    wav = carpeta / f"ref_{nombre}.wav"
    if not wav.exists():
        mp3 = carpeta / f"ref_{nombre}.mp3"
        asyncio.run(_edge(frase, voz, tono, mp3))
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(mp3), "-ar", "24000", "-ac", "1", str(wav)], check=True)
    return wav


_modelo = None


def modelo():
    global _modelo
    if _modelo is None:
        from chatterbox.mtl_tts import ChatterboxMultilingualTTS
        _modelo = ChatterboxMultilingualTTS.from_pretrained(device="cpu")
    return _modelo


def decir(texto, personaje, destino_wav, exageracion=0.5, cfg=0.5, carpeta=Path("voces_ref")):
    import torchaudio
    carpeta.mkdir(exist_ok=True)
    m = modelo()
    wav = m.generate(texto, language_id="es", audio_prompt_path=str(referencia(personaje, carpeta)),
                     exaggeration=exageracion, cfg_weight=cfg)
    torchaudio.save(str(destino_wav), wav, m.sr)
    return destino_wav


def prueba(salida):
    frases = [("narrador", "Hace doscientos años, el mundo ardió. En una sola mañana.", 0.7, 0.3),
              ("lucia", "Papá... ¿qué hay ahí arriba?", 0.45, 0.4),
              ("padre", "¡Lucía, corre! ¡No mires atrás!", 1.2, 0.3),
              ("consejera", "Nadie abre la Compuerta. Nadie sube. Es la única ley de la Colmena.", 0.35, 0.5),
              ("extrano", "Hace mucho que nadie de abajo pregunta eso, niña.", 0.8, 0.35)]
    tmp = Path("prueba_voces")
    tmp.mkdir(exist_ok=True)
    lista = []
    for i, (p, t, e, c) in enumerate(frases):
        t0 = time.time()
        w = decir(t, p, tmp / f"{i}.wav", e, c)
        print(f"{p}: {time.time() - t0:.0f}s de cálculo", flush=True)
        lista += [f"file '{w.resolve()}'", f"file '{(tmp / 'silencio.wav').resolve()}'"]
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono", "-t", "0.8",
                    str(tmp / "silencio.wav")], check=True)
    (tmp / "lista.txt").write_text("\n".join(lista))
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(tmp / "lista.txt"),
                    "-ar", "44100", "-b:a", "192k", str(salida)], check=True)
    print("LISTO", salida)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--prueba", required=True)
    prueba(ap.parse_args().prueba)
