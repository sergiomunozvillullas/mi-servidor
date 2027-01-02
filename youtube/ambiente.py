#!/usr/bin/env python3
"""Música de fondo y efectos de sonido PROPIOS (sintetizados aquí, sin copyright) para los vídeos.

    python ambiente.py output/shorts/x.mp4            # le pone música y efectos (según su carpeta/estilo)
    python ambiente.py output/shorts/x.mp4 --ambiente terror
    python ambiente.py --todos                        # a todos los de output/ que aún no lo tengan

Cada vídeo recibe una pista distinta (tonalidad, tempo y acordes salen de su nombre), así no suenan todos igual:
  lofi       curiosidades, ciencia, animales, historia: piano eléctrico, bajo suave, batería lo-fi y vinilo
  espacio    pads lentos y destellos
  misterio   arpegio menor, pad grave y tic-tac
  terror     dron grave, latidos, viento, cuerdas disonantes, golpes («stingers») y algún grito lejano
  aventura   marimba alegre, bajo y percusión
  synthwave  videojuegos (GTA…): bombo a negras, caja con eco, bajo en octavas, arpegio y pad ochentero
  comedia    pizzicato saltarín
Además, un kit de efectos sincronizado con el guion (como los reels): whoosh en los cambios de escena, riser + sub en
la portada, pop + ding al salir un dato, click en cada punto de una lista, impacto al final, y sonidos que dispara la
narración (alarma → sirena, «vibra» → móvil vibrando, grito, explosión, latidos, golpes en la puerta, récords → brillo). La música baja sola cuando habla la voz (ducking) y
todo se normaliza a -14 LUFS. El MP4 queda marcado (comentario «ambiente=…») para no ponerla dos veces.
"""
import argparse
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent
SR = 48000
A4 = 440.0
POR_CARPETA = {"terror": "terror", "misterio": "misterio", "aventura": "aventura", "videojuegos": "synthwave",
               "espacio": "espacio", "comedia": "comedia"}


# ------------------------------------------------------------------ utilidades
def hz(m):
    return A4 * 2 ** ((m - 69) / 12)


def env(n, a=0.01, r=0.2, sostener=None):
    """Envolvente ataque/caída exponencial de n muestras."""
    t = np.arange(n) / SR
    e = np.minimum(1, t / max(a, 1e-4))
    if sostener is None:
        e *= np.exp(-t / max(r, 1e-3))
    else:
        rel = np.clip((t - sostener) / max(r, 1e-3), 0, 1)
        e *= 1 - rel
    return e


def filtro(x, lo=None, hi=None):
    """Filtro paso banda en frecuencia (FFT), con bordes suaves."""
    n = len(x)
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(n, 1 / SR)
    g = np.ones_like(f)
    if lo:
        g *= 1 / (1 + (lo / np.maximum(f, 1)) ** 4)
    if hi:
        g *= 1 / (1 + (f / hi) ** 4)
    return np.fft.irfft(X * g, n)


def reverb(x, segundos=1.8, mezcla=0.25, rng=None):
    rng = rng or np.random.default_rng(1)
    n = int(SR * segundos)
    ir = rng.standard_normal(n) * np.exp(-np.arange(n) / SR / (segundos / 5))
    ir = filtro(ir, hi=5000)
    ir /= np.sqrt(np.sum(ir ** 2)) + 1e-9
    m = 1 << int(np.ceil(np.log2(len(x) + n)))
    y = np.fft.irfft(np.fft.rfft(x, m) * np.fft.rfft(ir, m), m)[:len(x)]
    return x * (1 - mezcla) + y * mezcla


def poner(buf, sonido, t, vol=1.0):
    i = int(t * SR)
    if i >= len(buf) or i + len(sonido) <= 0:
        return
    s = sonido[max(0, -i):]
    i = max(0, i)
    fin = min(len(buf), i + len(s))
    buf[i:fin] += s[:fin - i] * vol


def rms_a(x, db):
    r = np.sqrt(np.mean(x ** 2)) + 1e-9
    return x * (10 ** (db / 20) / r)


# ------------------------------------------------------------------ instrumentos
def epiano(f, dur, vel=1.0):
    n = int(dur * SR)
    t = np.arange(n) / SR
    s = sum(a * np.sin(2 * np.pi * f * k * t) * np.exp(-t * (1.2 + k * 1.5)) for k, a in ((1, 1), (2, .45), (3, .18), (4, .08)))
    s *= 1 + 0.08 * np.sin(2 * np.pi * 4.5 * t)
    return s * env(n, 0.005, dur, sostener=dur * 0.8) * vel


def sierra(f, n, armonicos=10, detune=(0, 7, -7)):
    t = np.arange(n) / SR
    out = np.zeros(n)
    for d in detune:
        ff = f * 2 ** (d / 1200)
        for k in range(1, armonicos + 1):
            if ff * k > 9000:
                break
            out += np.sin(2 * np.pi * ff * k * t + k) / k
    return out / len(detune)


def pad(fs, dur, a=1.0, armonicos=8):
    n = int(dur * SR)
    s = sum(sierra(f, n, armonicos) for f in fs) / max(1, len(fs))
    return s * env(n, a, min(1.2, dur * 0.3), sostener=dur - min(1.2, dur * 0.3))


def pulsado(f, dur, brillo=3):
    n = int(dur * SR)
    t = np.arange(n) / SR
    return (np.sin(2 * np.pi * f * t) + 0.5 * np.sin(2 * np.pi * 2 * f * t) * np.exp(-t * brillo * 3)) * np.exp(-t * brillo)


def marimba(f, dur=0.6):
    n = int(dur * SR)
    t = np.arange(n) / SR
    return (np.sin(2 * np.pi * f * t) + 0.25 * np.sin(2 * np.pi * 4 * f * t) * np.exp(-t * 30)) * np.exp(-t * 7)


def bajo(f, dur):
    n = int(dur * SR)
    t = np.arange(n) / SR
    return (np.sin(2 * np.pi * f * t) + 0.3 * np.sin(2 * np.pi * 2 * f * t)) * env(n, 0.01, 0.08, sostener=dur * 0.85)


def bombo(fuerza=1.0, dur=0.4):
    n = int(dur * SR)
    t = np.arange(n) / SR
    fase = 2 * np.pi * np.cumsum(45 + 90 * np.exp(-t * 30)) / SR
    return np.sin(fase) * np.exp(-t * 9) * fuerza


def caja(rng, dur=0.25, tono=180):
    n = int(dur * SR)
    t = np.arange(n) / SR
    ruido = filtro(rng.standard_normal(n), lo=1200, hi=8000)
    return (0.6 * ruido + 0.5 * np.sin(2 * np.pi * tono * t)) * np.exp(-t * 18)


def charles(rng, dur=0.06):
    n = int(dur * SR)
    return filtro(rng.standard_normal(n), lo=7000) * np.exp(-np.arange(n) / SR * 70)


def whoosh(rng, dur=0.55):
    n = int(dur * SR)
    t = np.arange(n) / SR
    ruido = rng.standard_normal(n)
    grave, agudo = filtro(ruido, lo=200, hi=1500), filtro(ruido, lo=1500, hi=9000)
    u = t / dur
    forma = np.sin(np.pi * u) ** 2
    return (grave * (1 - u) + agudo * u) * forma


def golpe(rng, dur=1.6):
    n = int(dur * SR)
    t = np.arange(n) / SR
    boom = np.sin(2 * np.pi * np.cumsum(38 + 60 * np.exp(-t * 6)) / SR) * np.exp(-t * 2.2)
    return boom + 0.3 * filtro(rng.standard_normal(n), hi=900) * np.exp(-t * 4)


def stinger(rng, dur=2.2):
    """Golpe metálico disonante (FM inarmónica) + boom: el típico «susto» de las películas de terror."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    s = np.zeros(n)
    for f in (233, 247, 330, 466):
        s += np.sin(2 * np.pi * f * t + 3 * np.exp(-t * 2) * np.sin(2 * np.pi * f * 1.41 * t))
    return reverb(0.5 * s * np.exp(-t * 1.6) + golpe(rng, dur), 2.5, 0.45, rng)


def grito(rng, dur=1.6):
    """Grito lejano: glissando con vibrato filtrado por formantes de «a», mucho eco y a poco volumen."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    f0 = 620 + 520 * np.sin(np.pi * np.clip(t / dur * 1.3, 0, 1)) + 25 * np.sin(2 * np.pi * 6.5 * t)
    fase = 2 * np.pi * np.cumsum(f0) / SR
    voz = sum(np.sin(k * fase) / k for k in range(1, 14)) + 0.4 * rng.standard_normal(n)
    form = sum(filtro(voz, lo=c * 0.8, hi=c * 1.25) * g for c, g in ((850, 1), (1250, .7), (2600, .35)))
    return reverb(form * env(n, 0.08, 0.3, sostener=dur - 0.4), 3.0, 0.7, rng)


def latido(fuerza=1.0):
    return np.concatenate([bombo(fuerza, 0.18) * 0.9, np.zeros(int(0.12 * SR)), bombo(fuerza * 0.7, 0.3)])


def vinilo(rng, n):
    base = filtro(rng.standard_normal(n), lo=600, hi=4000) * 0.03
    clics = np.zeros(n)
    idx = rng.integers(0, n, n // SR * 6)
    clics[idx] = rng.uniform(-1, 1, len(idx))
    return base + filtro(clics, lo=1500) * 0.6


# ------------------------------------------------------------------ armonía
ESCALA_MAYOR = [0, 2, 4, 5, 7, 9, 11]
ESCALA_MENOR = [0, 2, 3, 5, 7, 8, 10]


def acorde(raiz, grado, escala, notas=4):
    return [raiz + escala[(grado + 2 * k) % 7] + 12 * ((grado + 2 * k) // 7) for k in range(notas)]


# ------------------------------------------------------------------ estilos
def componer(estilo, dur, rng):
    n = int((dur + 2) * SR)
    L, R = np.zeros(n), np.zeros(n)

    def ambos(s, t, vol=1.0, pan=0.0):
        poner(L, s, t, vol * (1 - max(0, pan)))
        poner(R, s, t, vol * (1 + min(0, pan)))

    if estilo in ("lofi", "comedia", "aventura", "synthwave"):
        bpm = {"lofi": rng.uniform(72, 84), "comedia": rng.uniform(112, 122), "aventura": rng.uniform(104, 116),
               "synthwave": rng.uniform(96, 104)}[estilo]
        negra = 60 / bpm
        compas = 4 * negra
        menor = estilo == "synthwave" or (estilo == "lofi" and rng.random() < 0.4)
        escala = ESCALA_MENOR if menor else ESCALA_MAYOR
        raiz = 48 + int(rng.integers(0, 12))
        prog = [[0, 5, 1, 4], [0, 3, 4, 3], [5, 3, 0, 4], [0, 5, 3, 4], [1, 4, 0, 5]][int(rng.integers(0, 5))]
        if estilo == "synthwave":
            prog = [[0, 5, 2, 6], [0, 5, 3, 4], [5, 3, 0, 6]][int(rng.integers(0, 3))]
        swing = 0.12 if estilo == "lofi" else 0.0
        b = 0
        t = 0.6
        while t < dur:
            g = prog[b % len(prog)]
            ch = acorde(raiz, g, escala, 4)
            fin_intro = b >= 1
            if estilo == "lofi":
                for k, m in enumerate(ch):
                    ambos(epiano(hz(m + 12), compas * 0.98, 0.5), t + k * 0.012, 0.18, pan=(k - 1.5) * 0.15)
                ambos(bajo(hz(ch[0] - 12), negra * 1.6), t, 0.35)
                ambos(bajo(hz(ch[0] - 12), negra * 1.4), t + 2 * negra, 0.3)
                if fin_intro:
                    for pos in (0, 1.5 if rng.random() < 0.5 else 2.5):
                        ambos(bombo(0.8), t + pos * negra, 0.5)
                    for pos in (1, 3):
                        ambos(caja(rng, tono=200), t + pos * negra, 0.16)
                    for k in range(8):
                        ambos(charles(rng), t + k * negra / 2 + (swing * negra if k % 2 else 0), 0.08 if k % 2 else 0.12, pan=0.3)
            elif estilo == "synthwave":
                ambos(pad([hz(m + 12) for m in ch], compas, 0.3, 6), t, 0.12)
                for k in range(8):
                    ambos(bajo(hz(ch[0] - 12 + (12 if k % 2 else 0)), negra / 2 * 0.9), t + k * negra / 2, 0.3)
                if fin_intro:
                    for k in range(4):
                        ambos(bombo(1.0), t + k * negra, 0.55)
                    for pos in (1, 3):
                        ambos(reverb(caja(rng, 0.4, 190), 1.4, 0.4, rng), t + pos * negra, 0.22)
                    for k in range(8):
                        ambos(charles(rng), t + k * negra / 2 + negra / 4, 0.07, pan=-0.3)
                    if b % 4 >= 2:
                        for k in range(16):
                            ambos(pulsado(hz(ch[k % 3] + 24), negra / 4, 6), t + k * negra / 4, 0.07, pan=0.4 if k % 2 else -0.4)
            elif estilo == "aventura":
                penta = [0, 2, 4, 7, 9]
                ambos(bajo(hz(ch[0] - 12), negra * 1.8), t, 0.3)
                ambos(bajo(hz(ch[0] - 12 + 7), negra * 1.8), t + 2 * negra, 0.25)
                for k in range(8):
                    if rng.random() < 0.7:
                        nota = raiz + 24 + penta[int(rng.integers(0, 5))] + (escala[g] if rng.random() < 0.4 else 0)
                        ambos(marimba(hz(nota)), t + k * negra / 2, 0.22, pan=rng.uniform(-0.4, 0.4))
                if fin_intro:
                    for pos in (0, 2):
                        ambos(bombo(0.8), t + pos * negra, 0.45)
                    for pos in (1, 3):
                        ambos(caja(rng, 0.15, 400), t + pos * negra, 0.14)
                    for k in range(16):
                        ambos(charles(rng, 0.04), t + k * negra / 4, 0.05 if k % 2 else 0.08, pan=0.35)
            else:  # comedia
                for k in range(8):
                    m = ch[k % 4] + (12 if k % 2 else 0)
                    ambos(pulsado(hz(m + 12), negra / 2, 9), t + k * negra / 2, 0.2, pan=(k % 2 - 0.5) * 0.6)
                for k in range(4):
                    ambos(bajo(hz(ch[0] - 12 + (7 if k % 2 else 0)), negra * 0.4), t + k * negra, 0.3)
            t += compas
            b += 1
        mezcla = np.stack([L, R])
        if estilo == "lofi":
            mezcla = np.stack([filtro(c, hi=4200) for c in mezcla]) + vinilo(rng, n)
        mezcla = np.stack([reverb(c, 1.6, 0.2, rng) for c in mezcla])
    else:  # ambientes sin ritmo: espacio, misterio, terror
        raiz = 45 + int(rng.integers(0, 7))
        if estilo == "espacio":
            t, g = 0.0, 0
            while t < dur:
                ch = acorde(raiz + 12, [0, 5, 3, 4][g % 4], ESCALA_MAYOR, 4)
                ambos(pad([hz(m) for m in ch], 8.5, 2.5, 5), t, 0.16)
                for k in range(5):
                    if rng.random() < 0.6:
                        ambos(pulsado(hz(ch[int(rng.integers(0, 4))] + 24), 2.5, 1.2), t + rng.uniform(0, 8), 0.06, pan=rng.uniform(-0.7, 0.7))
                t += 8
                g += 1
            mezcla = np.stack([reverb(c, 4.0, 0.55, rng) for c in (L, R)])
        elif estilo == "misterio":
            negra = 60 / rng.uniform(84, 96)
            t, g = 0.0, 0
            while t < dur:
                ch = acorde(raiz, [0, 5, 3, 4][g % 4], ESCALA_MENOR, 3)
                ambos(pad([hz(m - 12) for m in ch], 8 * negra, 1.5, 4), t, 0.12)
                for k in range(16):
                    ambos(pulsado(hz(ch[[0, 1, 2, 1][k % 4]] + 12 + (12 if k >= 8 else 0)), negra, 4), t + k * negra / 2, 0.1,
                          pan=0.3 if k % 2 else -0.3)
                for k in range(8):
                    ambos(charles(rng, 0.02) * (1 if k % 2 else 1.6), t + k * negra, 0.05)
                t += 8 * negra
                g += 1
            mezcla = np.stack([reverb(c, 2.5, 0.35, rng) for c in (L, R)])
        else:  # terror
            dron = sierra(hz(raiz - 24), n, 12, (0, 9, -9)) + 0.7 * sierra(hz(raiz - 23), n, 12, (0, 6))
            tt = np.arange(n) / SR
            dron = filtro(dron, hi=180) * (0.7 + 0.3 * np.sin(2 * np.pi * tt / 9))
            viento = filtro(rng.standard_normal(n), lo=300, hi=1400) * (0.5 + 0.5 * np.sin(2 * np.pi * tt / 7.3 + 1)) ** 2
            L += 0.5 * dron + 0.08 * viento
            R += 0.5 * dron + 0.08 * np.roll(viento, SR // 3)
            t = rng.uniform(4, 8)
            while t < dur:  # cuerdas disonantes que crecen
                cl = [hz(raiz + 12 + d) for d in (0, 1, 6)]
                ambos(pad(cl, 6, 4, 6), t, 0.1, pan=rng.uniform(-0.5, 0.5))
                t += rng.uniform(9, 14)
            t = rng.uniform(2, 5)
            while t < dur:  # latidos a ratos
                for k in range(int(rng.integers(4, 9))):
                    ambos(latido(0.9), t + k * 0.85, 0.5)
                t += rng.uniform(14, 22)
            mezcla = np.stack([reverb(c, 3.0, 0.4, rng) for c in (L, R)])
    largo = int(dur * SR)
    mezcla = mezcla[:, :largo]
    fade = np.ones(largo)
    fi, fo = int(0.8 * SR), int(2.0 * SR)
    fade[:fi] = np.linspace(0, 1, fi)
    fade[-fo:] = np.linspace(1, 0, fo)
    return rms_a(mezcla * fade, -20)


# ------------------------------------------------------------------ kit de efectos (como el de los reels)
def riser(rng, dur=1.4):
    n = int(dur * SR)
    t = np.arange(n) / SR
    u = t / dur
    tono = np.sin(2 * np.pi * np.cumsum(200 + 1400 * u ** 2) / SR)
    ruido = filtro(rng.standard_normal(n), lo=800, hi=9000)
    return (0.5 * tono + 0.5 * ruido) * u ** 2.5


def impacto(rng):
    n = int(1.4 * SR)
    t = np.arange(n) / SR
    chasquido = filtro(rng.standard_normal(n), lo=150, hi=5000) * np.exp(-t * 25)
    return reverb(golpe(rng, 1.4) + 0.6 * chasquido, 1.2, 0.25, rng)


def click(rng):
    n = int(0.03 * SR)
    t = np.arange(n) / SR
    return (filtro(rng.standard_normal(n), lo=2000, hi=9000) * 0.6 + np.sin(2 * np.pi * 2400 * t)) * np.exp(-t * 220)


def pop():
    n = int(0.09 * SR)
    t = np.arange(n) / SR
    return np.sin(2 * np.pi * np.cumsum(900 * np.exp(-t * 25) + 250) / SR) * np.exp(-t * 40)


def ding(rng):
    n = int(1.2 * SR)
    t = np.arange(n) / SR
    s = np.sin(2 * np.pi * 1568 * t) * np.exp(-t * 3.5) + 0.5 * np.sin(2 * np.pi * 2093 * t) * np.exp(-t * 4) + 0.25 * np.sin(2 * np.pi * 4186 * t) * np.exp(-t * 9)
    return reverb(s, 1.2, 0.3, rng)


def glitch(rng, dur=0.22):
    n = int(dur * SR)
    s = np.repeat(rng.uniform(-1, 1, n // 160 + 1), 160)[:n]
    corte = np.repeat(rng.random(n // 1200 + 1) > 0.35, 1200)[:n]
    return filtro(s * corte, lo=300) * 0.7


def sub(dur=0.9):
    n = int(dur * SR)
    t = np.arange(n) / SR
    return np.sin(2 * np.pi * np.cumsum(70 * np.exp(-t * 2.5) + 32) / SR) * np.exp(-t * 3.2)


def brillo(rng):
    s = np.zeros(int(1.3 * SR))
    for k, m in enumerate((84, 88, 91, 96)):
        poner(s, pulsado(hz(m), 0.9, 5), k * 0.06, 0.4)
    return reverb(s, 1.5, 0.45, rng)


def sirena(rng, dur=2.6):
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = 850 + 300 * np.sin(2 * np.pi * t / 1.3 - np.pi / 2)
    fase = 2 * np.pi * np.cumsum(f) / SR
    s = np.sin(fase) + 0.3 * np.sin(2 * fase) + 0.15 * np.sin(3 * fase)
    return reverb(filtro(s, lo=400, hi=3500) * env(n, 0.3, 0.6, sostener=dur - 0.6), 2.2, 0.5, rng)


def zumbido(rng, veces=2):
    """Móvil vibrando."""
    s = np.zeros(int((0.55 * veces) * SR))
    for k in range(veces):
        n = int(0.38 * SR)
        t = np.arange(n) / SR
        z = np.sign(np.sin(2 * np.pi * 150 * t)) * (0.6 + 0.4 * np.sin(2 * np.pi * 28 * t))
        poner(s, filtro(z, lo=80, hi=1200) * env(n, 0.01, 0.05, sostener=0.32), k * 0.55)
    return s


def golpes_puerta(rng):
    s = np.zeros(int(1.2 * SR))
    for k in range(3):
        n = int(0.18 * SR)
        t = np.arange(n) / SR
        g = (np.sin(2 * np.pi * 95 * t) + 0.6 * filtro(rng.standard_normal(n), lo=150, hi=1800)) * np.exp(-t * 28)
        poner(s, g, k * 0.28, 1.0 if k < 2 else 1.2)
    return reverb(s, 0.8, 0.25, rng)


# palabras de la narración que disparan un sonido
CLAVES = [(("alarma", "alerta", "sirena", "sirenas", "emergencia"), "sirena"), (("vibra", "vibrando", "vibración"), "zumbido"),
          (("grito", "gritos", "grita", "gritar", "chillido"), "grito"), (("explosión", "explota", "estalla", "disparo", "disparos", "choque"), "impacto"),
          (("corazón", "latido", "latidos"), "latido"), (("puerta", "llaman", "golpes"), "puerta"), (("récord", "récords", "millones"), "brillo")]


def _norm(p):
    return p.lower().strip(".,;:¡!¿?«»\"*_()")


def eventos(video, formato, dur):
    """Momentos del vídeo donde va un efecto: cortes, tarjetas, listas, final y palabras clave."""
    carpeta = AQUI / "palitos" / video.stem
    ev = []
    g3 = carpeta / "guion3d_cronometrado.json"
    if g3.exists():
        escenas = json.loads(g3.read_text(encoding="utf-8"))["escenas"]
        for i, e in enumerate(escenas):
            tj = e.get("tarjeta") or {}
            tipo = tj.get("tipo")
            if i:
                ev.append((e["inicio"], "corte"))
            if tipo == "portada":
                ev.append((e["inicio"] + 0.25, "portada"))
            elif tipo == "dato":
                ev.append((tj.get("t") or e["inicio"] + 0.4, "dato"))
            elif tipo in ("problema", "edificio"):
                ev.append((e["inicio"] + 0.2, "problema"))
            elif tipo == "final":
                ev.append((e["inicio"] + 0.15, "final"))
            for it in tj.get("items", []):
                if it.get("t") is not None:
                    ev.append((it["t"], "item"))
            for f in e.get("fichas", []):
                w = _norm(f.get("texto", ""))
                for claves, sonido in CLAVES:
                    if w in claves:
                        ev.append((f["ini"], sonido))
    else:
        for nombre in (f"storyboard_{formato}_cronometrado.json", "storyboard_serie_cronometrado.json",
                       "storyboard_short_cronometrado.json", "storyboard_largo_cronometrado.json"):
            f = carpeta / nombre
            if not f.exists():
                continue
            t = 0.0
            for i, sc in enumerate(json.loads(f.read_text(encoding="utf-8")).get("scenes", [])):
                d = float(sc.get("duration", 0))
                if i:
                    ev.append((t, "corte"))
                palabras = str(sc.get("caption", "")).split()
                for k, w in enumerate(palabras):
                    for claves, sonido in CLAVES:
                        if _norm(w) in claves:
                            ev.append((t + d * k / max(1, len(palabras)), sonido))
                t += d
            break
    if dur > 6:
        ev.append((max(0.0, dur - 1.6), "cierre"))
    return sorted(ev)


def efectos(estilo, dur, evs, rng):
    n = int(dur * SR)
    fx = np.zeros((2, n))
    suave = estilo in ("lofi", "espacio", "misterio")
    usados = {}

    def sonar(s, t, vol, pan=None, antes=0.0):
        pan = rng.uniform(-0.35, 0.35) if pan is None else pan
        poner(fx[0], s, t - antes, vol * (1 - max(0, pan)))
        poner(fx[1], s, t - antes, vol * (1 + min(0, pan)))

    ultimo_corte, k_corte = -9, 0
    for t, tipo in evs:
        if t > dur - 0.2:
            continue
        if tipo == "corte":
            if t - ultimo_corte < 1.3:
                continue
            ultimo_corte = t
            k_corte += 1
            if estilo == "terror" and k_corte % 3 == 0:
                sonar(stinger(rng), t, 0.3, antes=0.05)
            elif estilo == "synthwave" and k_corte % 4 == 0:
                sonar(glitch(rng), t, 0.2, antes=0.05)
            else:
                w = whoosh(rng)
                sonar(w, t, 0.13 if suave else 0.2, antes=len(w) / SR * 0.55)
        elif tipo == "portada":
            r = riser(rng, 1.2)
            sonar(r, t, 0.18, 0, antes=len(r) / SR)
            sonar(sub(), t, 0.45, 0)
            sonar(brillo(rng), t + 0.05, 0.12)
        elif tipo == "dato":
            sonar(pop(), t, 0.3)
            sonar(ding(rng) if estilo != "terror" else sub(), t + 0.05, 0.12 if estilo != "terror" else 0.4)
        elif tipo == "item":
            sonar(click(rng), t, 0.35)
            sonar(pop(), t, 0.14)
        elif tipo == "problema":
            sonar(stinger(rng) if estilo in ("terror", "misterio") else impacto(rng), t, 0.28, 0)
        elif tipo == "final":
            sonar(impacto(rng), t, 0.3, 0)
            sonar(brillo(rng), t + 0.1, 0.12)
        elif tipo == "cierre":
            sonar(sub(1.2), t, 0.3, 0)
        else:  # palabras clave (cada sonido como mucho una vez cada 12 s)
            if t - usados.get(tipo, -99) < 12:
                continue
            usados[tipo] = t
            if tipo == "sirena":
                sonar(sirena(rng), t, 0.16, rng.uniform(-0.5, 0.5))
            elif tipo == "zumbido":
                sonar(zumbido(rng), t, 0.3)
            elif tipo == "grito" and estilo in ("terror", "misterio"):
                g = grito(rng)
                sonar(g, t, 0.12)
            elif tipo == "impacto":
                sonar(impacto(rng), t, 0.3, 0)
            elif tipo == "latido":
                for k in range(4):
                    sonar(latido(0.9), t + k * 0.85, 0.35, 0)
            elif tipo == "puerta":
                sonar(golpes_puerta(rng), t, 0.35)
            elif tipo == "brillo":
                sonar(brillo(rng), t, 0.1)
    if estilo == "terror" and dur > 20 and "grito" not in usados:
        t = dur * rng.uniform(0.45, 0.7)
        g = grito(rng)
        poner(fx[0], g, t, 0.09)
        poner(fx[1], np.roll(g, SR // 50), t, 0.12)
    return fx


# ------------------------------------------------------------------ vídeo
def duracion(video):
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(video)],
                                capture_output=True, text=True).stdout.strip() or 0)


def ya_tiene(video):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format_tags=comment", "-of", "csv=p=0", str(video)],
                       capture_output=True, text=True)
    return "ambiente=" in r.stdout


def cortes_de(video, formato):
    """Instantes de los cambios de escena, sacados del guion cronometrado."""
    carpeta = AQUI / "palitos" / video.stem
    g3 = carpeta / "guion3d_cronometrado.json"
    if g3.exists():
        return [e["inicio"] for e in json.loads(g3.read_text(encoding="utf-8"))["escenas"]][1:]
    for nombre in (f"storyboard_{formato}_cronometrado.json", "storyboard_serie_cronometrado.json",
                   "storyboard_short_cronometrado.json", "storyboard_largo_cronometrado.json"):
        f = carpeta / nombre
        if f.exists():
            t, out = 0.0, []
            for sc in json.loads(f.read_text(encoding="utf-8")).get("scenes", []):
                t += float(sc.get("duration", 0))
                out.append(t)
            return out[:-1]
    return []


def elegir(meta, video):
    carpeta = (meta.get("carpeta") or "").lower()
    if carpeta in POR_CARPETA:
        return POR_CARPETA[carpeta]
    if meta.get("ambiente"):
        return meta["ambiente"]
    return "lofi"


def ambientar(video, ambiente=None, forzar=False):
    video = Path(video)
    if not forzar and ya_tiene(video):
        print(f"  (ya tiene música: {video.name})")
        return False
    meta_f = video.with_suffix(".json")
    meta = json.loads(meta_f.read_text(encoding="utf-8")) if meta_f.exists() else {}
    info_f = AQUI / "palitos" / video.stem / "info.json"
    if info_f.exists():
        meta = {**json.loads(info_f.read_text(encoding="utf-8")), **meta}
    estilo = ambiente or meta.get("ambiente_forzado") or elegir(meta, video)
    dur = duracion(video)
    formato = "short" if video.parent.name == "shorts" else "largo"
    semilla = int(hashlib.sha1(video.stem.encode()).hexdigest()[:8], 16)
    rng = np.random.default_rng(semilla)
    musica = componer(estilo, dur, rng)
    fx = efectos(estilo, dur, eventos(video, formato, dur), rng)
    nivel_musica = {"terror": 0.55, "misterio": 0.45, "synthwave": 0.42, "espacio": 0.45}.get(estilo, 0.38)
    if formato == "short":  # el dueño quiere oír la música y los efectos (antes la voz los tapaba)
        nivel_musica *= 1.5
        fx = fx * 1.7
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)

        def wav(nombre, x):
            x = np.clip(x, -1, 1)
            subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-", str(tmp / nombre)],
                           input=x.T.astype(np.float32).tobytes(), check=True)
        wav("musica.wav", musica)
        wav("fx.wav", fx)
        # voz del vídeo (ya normalizada) + música que se agacha cuando habla la voz + efectos
        filtro_c = (f"[0:a]aresample={SR},aformat=channel_layouts=stereo,asplit=2[v][sc];"
                    f"[1:a]volume={nivel_musica}[m];"
                    "[m][sc]sidechaincompress=threshold=0.04:ratio=3:attack=15:release=350:makeup=1[md];"
                    "[v][md][2:a]amix=inputs=3:normalize=0:duration=first,alimiter=limit=0.95[mix]")
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(video), "-i", str(tmp / "musica.wav"), "-i", str(tmp / "fx.wav"),
                        "-filter_complex", filtro_c, "-map", "[mix]", "-ar", str(SR), str(tmp / "mezcla.wav")], check=True)
        sys.path.insert(0, str(AQUI))
        import generar as G
        norm = G.normalizar(tmp / "mezcla.wav", tmp)
        salida = tmp / ("con_musica" + video.suffix)
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(video), "-i", str(norm), "-map", "0:v", "-map", "1:a",
                        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart",
                        "-metadata", f"comment=ambiente={estilo}", str(salida)], check=True)
        salida.replace(video)
    if meta_f.exists():
        m = json.loads(meta_f.read_text(encoding="utf-8"))
        m["ambiente"] = estilo
        meta_f.write_text(json.dumps(m, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"  🎵 música «{estilo}» y efectos: {video.name}")
    return True


def main():
    ap = argparse.ArgumentParser(description="Pone música de fondo y efectos propios (sin copyright) a un vídeo.")
    ap.add_argument("video", nargs="?")
    ap.add_argument("--ambiente", choices=["lofi", "espacio", "misterio", "terror", "aventura", "synthwave", "comedia"])
    ap.add_argument("--todos", action="store_true", help="todos los vídeos de output/ que aún no tengan música")
    ap.add_argument("--forzar", action="store_true", help="aunque ya tenga (¡se sumaría a la música anterior!)")
    args = ap.parse_args()
    if args.todos:
        for v in sorted((AQUI / "output").glob("*/*.mp4")):
            ambientar(v, args.ambiente, args.forzar)
    elif args.video:
        ambientar(args.video, args.ambiente, args.forzar)
    else:
        ap.print_help()


if __name__ == "__main__":
    main()
