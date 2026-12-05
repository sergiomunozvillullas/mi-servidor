"""Voces con emoción para las series (IA de voz de Google/Gemini, capa gratuita con GOOGLE_AI_KEY).

Cada escena puede llevar  "voz_ia": "Leda", "emocion": "con miedo, susurrando".  Si no hay clave, se acabó la cuota
gratuita o falla, se usa la voz normal (edge-tts) de esa escena: el vídeo nunca se queda sin voz.

Voces útiles (Gemini): graves → Charon, Algenib (rasgada), Orus (firme), Iapetus, Alnilam, Rasalgethi;
femeninas → Leda (joven), Kore (firme), Gacrux (madura), Sulafat (cálida), Achernar (suave), Aoede; enérgica → Fenrir.
"""
import base64
import hashlib
import json
import os
import time
import urllib.request
import wave
from pathlib import Path

# OJO: instrucción corta («Dilo …: texto»). Con instrucciones largas la IA las leía en voz alta.
_modelo = None
_agotado = False


def _modelos(clave):
    r = urllib.request.Request("https://generativelanguage.googleapis.com/v1beta/models?pageSize=200",
                               headers={"x-goog-api-key": clave})
    ms = json.load(urllib.request.urlopen(r, timeout=30)).get("models", [])
    tts = [m["name"].split("/")[-1] for m in ms if "tts" in m["name"] and "generateContent" in m.get("supportedGenerationMethods", [])]
    tts.sort(key=lambda n: ("pro" in n, "preview" in n, n), reverse=False)
    return tts


def disponible():
    return bool(os.environ.get("GOOGLE_AI_KEY")) and not _agotado


def generar(texto, voz, emocion, destino_wav):
    """Escribe un WAV (24 kHz, mono) con la frase dicha con esa emoción. Devuelve True si lo consiguió."""
    global _modelo, _agotado
    clave = os.environ.get("GOOGLE_AI_KEY")
    if not clave or _agotado:
        return False
    try:
        if _modelo is None:
            opciones = _modelos(clave)
            if not opciones:
                _agotado = True
                return False
            _modelo = opciones[0]
            print(f"  (voces con emoción: {_modelo})", flush=True)
        pedido = f"Dilo {emocion}: {texto}" if emocion else texto
        cuerpo = json.dumps({"contents": [{"parts": [{"text": pedido}]}],
                             "generationConfig": {"responseModalities": ["AUDIO"],
                                                  "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voz}}}}}).encode()
        for intento in range(4):
            try:
                r = urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{_modelo}:generateContent",
                                           data=cuerpo, headers={"Content-Type": "application/json", "x-goog-api-key": clave})
                datos = json.load(urllib.request.urlopen(r, timeout=120))
                parte = datos["candidates"][0]["content"]["parts"][0]["inlineData"]
                pcm = base64.b64decode(parte["data"])
                dur = len(pcm) / 2 / 24000
                tope = 2.5 + 0.75 * len(texto.split())  # ~0,75 s por palabra como mucho (lento y dramático)
                if dur > tope:  # ha leído también la instrucción o se ha enrollado: mejor la voz normal
                    print(f"  (voz IA descartada: {dur:.1f}s para {len(texto.split())} palabras)", flush=True)
                    return False
                with wave.open(str(destino_wav), "wb") as w:
                    w.setnchannels(1)
                    w.setsampwidth(2)
                    w.setframerate(24000)
                    w.writeframes(pcm)
                time.sleep(21)  # la capa gratuita deja ~3 frases por minuto: así no choca con el límite
                return True
            except urllib.error.HTTPError as e:
                cuerpo_err = e.read().decode("utf-8", "ignore")[:200]
                if e.code == 429 and ("per day" in cuerpo_err.lower() or "PerDay" in cuerpo_err):
                    print("  (cuota diaria de voces con emoción agotada: sigo con la voz normal)", flush=True)
                    _agotado = True
                    return False
                espera = 25 if e.code == 429 else 5
                print(f"  (voz IA {e.code}, reintento en {espera}s: {cuerpo_err[:100]})", flush=True)
                time.sleep(espera)
        return False
    except Exception as e:
        print(f"  (voz IA no disponible: {e})", flush=True)
        return False


def clave_cache(texto, voz, emocion):
    return hashlib.sha1(f"ia|{voz}|{emocion}|{texto}".encode()).hexdigest()[:16]


def palabras_aprox(texto, duracion):
    """La IA no da tiempos por palabra: se reparten según la longitud de cada palabra (para los subtítulos)."""
    ws = texto.split()
    total = sum(len(w) + 1 for w in ws) or 1
    t, out = 0.0, []
    for w in ws:
        d = duracion * (len(w) + 1) / total
        out.append({"texto": w, "ini": round(t, 3), "fin": round(t + d * 0.92, 3)})
        t += d
    return out
