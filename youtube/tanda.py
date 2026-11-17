#!/usr/bin/env python3
"""Tanda diaria en 3 órdenes (para que el productor gaste pocos tokens: todo lo mecánico lo hace este script).

    python youtube/tanda.py plan                         # qué falta: franjas, fijos, informe, seguimiento, temas hechos
    python youtube/tanda.py grabar slug1 slug2 …         # graba (2 a la vez) y hace output/revision/<slug>.jpg
    python youtube/tanda.py encolar slug1:franja slug2:franja …   # a la cola de YouTube + avisa a la web

Cada slug es una carpeta de youtube/palitos/ con guion_real.json (realista), guion3d.json (motor 3D) o
storyboard_short|largo|serie.json (Sticklore / serie). La hora límite (07:30 Madrid) se respeta sola en «grabar».
"""
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

AQUI = Path(__file__).resolve().parent
PALITOS, SALIDA = AQUI / "palitos", AQUI / "output"
LIMITE = "07:30"
ZONA = ZoneInfo("Europe/Madrid")


def sh(*a, **kw):
    return subprocess.run(list(map(str, a)), capture_output=True, text=True, cwd=AQUI, **kw)


def rama(nombre, defecto):
    r = sh("git", "show", f"origin/videos:{nombre}")
    try:
        return json.loads(r.stdout) if r.returncode == 0 else defecto
    except ValueError:
        return defecto


def estado(*a):
    sh(sys.executable, "estado.py", "productor", *a)


# ------------------------------------------------------------------ plan
def plan():
    sh("git", "fetch", "-q", "origin", "videos")
    cola, pub = rama("cola.json", {}), rama("publicados.json", [])
    ya = {p["ruta"] for p in pub}
    hoy = datetime.now(ZONA).date().isoformat()
    minimo = cola.get("minimo_por_franja", 2)
    print(f"HOY {hoy} · límite diario {cola.get('limite_diario', 10)} · mínimo {minimo} por franja\n\nFRANJAS (activas):")
    faltan = 0
    for f in sorted(cola.get("franjas", []), key=lambda f: f["hora"]):
        if not (f.get("desde", "0000") <= hoy <= f.get("hasta", "9999")):
            continue
        n = len([v for v in f["videos"] if v not in ya])
        falta = max(0, minimo - n)
        faltan += falta
        print(f"  {'⚠' if falta else ' '} {f['hora']} {f['id']:<15} en cola {n}  {'FALTAN ' + str(falta) if falta else '':<9} · {f.get('tema', '')}")
    fijos = [x for x in cola.get("fijos", []) if x["ruta"] not in ya]
    if fijos:
        print("\nFIJOS pendientes:", ", ".join(f"{x['fecha']} {x['hora']} {x['ruta']}" for x in fijos))
    inf = rama("informes.json", [])
    if inf:
        r = inf[-1]
        print(f"\nINFORME {r.get('fecha')}: {r.get('resumen', '')}\n  HOY VAMOS A: " + " | ".join(r.get("probar", [])))
    seg = rama("seguimiento.json", {}).get("videos", {})
    if seg:
        top = sorted(seg.items(), key=lambda kv: -kv[1].get("media_h", 0))[:5]
        print("\nLO QUE MEJOR VA (vistas/h · retención):")
        for ruta, v in top:
            print(f"  {v.get('media_h', 0):>7} v/h · {v.get('retencion_pct', '–')} % · {v.get('titulo', ruta)[:60]}")
    en_rama = sh("git", "ls-tree", "--name-only", "origin/videos", "guiones/").stdout.split()
    hechos = sorted({p.name for p in PALITOS.iterdir() if p.is_dir() and not p.name.startswith("_")} | {x.split("/")[-1] for x in en_rama})
    print(f"\nTEMAS YA HECHOS ({len(hechos)}, no repetir): " + ", ".join(hechos))
    print(f"\nTOTAL A PRODUCIR HOY: {faltan} vídeos (máx. 10). Hora límite {LIMITE}.")


# ------------------------------------------------------------------ grabar
def tipo_de(slug):
    c = PALITOS / slug
    if (c / "guion_real.json").exists():
        return "realista", [sys.executable, "realista.py", "--tema", slug.replace("-", " ")]
    if (c / "guion3d.json").exists():
        return "3d", [sys.executable, "generar3d.py", "--tema", slug.replace("-", " ")]
    for f in ("serie", "short", "largo"):
        if (c / f"storyboard_{f}.json").exists():
            return f, [sys.executable, "generar.py", "--tema", slug.replace("-", " "), "--formato", f]
    return None, None


def hoja(slug):
    """Una sola imagen con 8 fotogramas del vídeo (el productor revisa esto, no el vídeo entero)."""
    vids = [p for p in (SALIDA / "shorts" / f"{slug}.mp4", SALIDA / "largos" / f"{slug}.mp4") if p.exists()]
    if not vids:
        return None
    v = max(vids, key=lambda p: p.stat().st_mtime)
    dur = float(sh("ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", v).stdout.strip() or 1)
    destino = SALIDA / "revision" / f"{slug}.jpg"
    destino.parent.mkdir(parents=True, exist_ok=True)
    ancho = 240 if "shorts" in str(v) else 360
    sh("ffmpeg", "-loglevel", "error", "-y", "-i", v, "-vf", f"fps=8/{dur:.2f},scale={ancho}:-1,tile=8x1", "-frames:v", "1", destino)
    return destino, dur


def grabar_uno(slug):
    if datetime.now(ZONA).strftime("%H:%M") >= LIMITE and datetime.now(ZONA).hour < 9:
        return slug, "⛔ no empezado (hora límite)", None
    tipo, cmd = tipo_de(slug)
    if not cmd:
        return slug, "✗ sin guion", None
    estado("paso", "animacion" if tipo in ("3d", "serie", "short", "largo") else "animacion", f"«{slug}»")
    log = SALIDA / "revision" / f"{slug}.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    r = subprocess.run(cmd, cwd=AQUI, stdout=open(log, "w"), stderr=subprocess.STDOUT)
    if r.returncode:
        return slug, f"✗ error (mira {log.relative_to(AQUI)}: " + log.read_text()[-300:].replace("\n", " ") + ")", None
    h = hoja(slug)
    return slug, f"✓ {tipo} {h[1]:.0f} s" if h else "✓", h[0] if h else None


def grabar(slugs):
    estado("empieza", f"Grabando {len(slugs)} vídeos")
    with ThreadPoolExecutor(2) as ex:  # 4 núcleos: 2 vídeos a la vez
        for slug, res, img in ex.map(grabar_uno, slugs):
            print(f"{slug}: {res}" + (f"\n   revisar: {img}" if img else ""))


# ------------------------------------------------------------------ encolar
def encolar(pares):
    for par in pares:
        slug, franja = par.split(":")
        r = sh(sys.executable, "publicar.py", "--tema", slug.replace("-", " "), "--franja", franja)
        print(f"{slug} → {franja}: " + (r.stdout.strip().splitlines() or [r.stderr.strip()[-200:]])[-1])
    estado("termina", f"{len(pares)} vídeos en cola")


if __name__ == "__main__":
    orden = sys.argv[1] if len(sys.argv) > 1 else ""
    if orden == "plan":
        plan()
    elif orden == "grabar" and len(sys.argv) > 2:
        grabar(sys.argv[2:])
    elif orden == "encolar" and len(sys.argv) > 2:
        encolar(sys.argv[2:])
    else:
        sys.exit(__doc__)
