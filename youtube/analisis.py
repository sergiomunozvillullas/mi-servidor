#!/usr/bin/env python3
"""¿Qué funciona mejor en el canal? Ranking por prueba (del informe), estilo, carpeta, franja, formato y serie.

    python youtube/analisis.py            # tabla legible
    python youtube/analisis.py --json     # lo mismo en JSON (para el productor)

Lee de la rama «videos» (sin descargar los MP4): publicados.json, estadisticas.json y la ficha .json de cada vídeo.
La métrica principal es «vistas por hora desde que se publicó» (así un vídeo de ayer y uno de hace una semana se
pueden comparar). También cuenta el % de me gusta y comentarios por cada 100 vistas.
"""
import argparse
import json
import subprocess
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

MADRID = ZoneInfo("Europe/Madrid")

AQUI = Path(__file__).resolve().parent
RAMA = "origin/videos"


def git_show(ruta):
    r = subprocess.run(["git", "show", f"{RAMA}:{ruta}"], cwd=AQUI, capture_output=True, text=True)
    return json.loads(r.stdout) if r.returncode == 0 and r.stdout.strip() else None


def datos():
    subprocess.run(["git", "fetch", "-q", "origin", "videos"], cwd=AQUI, capture_output=True)
    pub = git_show("publicados.json") or []
    est = (git_show("estadisticas.json") or {}).get("videos", {})
    ahora = datetime.now(timezone.utc)
    filas = []
    for p in pub:
        cuando = datetime.fromisoformat(p["publicar_local"])
        if cuando > ahora:
            continue  # aún programado
        s = est.get(p.get("youtube"), {})
        meta = git_show(p["ruta"] + ".json") or {}
        horas = max(1.0, (ahora - cuando).total_seconds() / 3600)
        vistas = s.get("vistas", 0)
        filas.append({
            "ruta": p["ruta"], "titulo": meta.get("titulo", p["ruta"]), "url": p.get("url"),
            "hora": cuando.astimezone(MADRID).strftime("%H:00"),
            "formato": "short" if p["ruta"].startswith("shorts/") else "largo",
            "estilo": meta.get("estilo", "?"), "carpeta": meta.get("carpeta", "?"), "franja": p.get("franja", "?"),
            "serie": meta.get("serie") or "(suelto)", "prueba": meta.get("prueba") or "(sin prueba)",
            "tipo": (meta.get("prueba") or "normal").split(":")[0].strip().upper() if ":" in (meta.get("prueba") or "") else "normal", "horas": round(horas, 1), "vistas": vistas,
            "vph": round(vistas / horas, 2), "megusta": s.get("megusta", 0), "comentarios": s.get("comentarios", 0),
            "interaccion": round(100 * (s.get("megusta", 0) + 2 * s.get("comentarios", 0)) / vistas, 1) if vistas else 0.0,
        })
    return filas


def horas_otros():
    """A qué hora (Madrid) se publicaron los Shorts en español que más funcionan esta semana (tendencias.json)."""
    ten = git_show("tendencias.json") or {}
    g = defaultdict(list)
    for lista in ten.get("shorts_semana", {}).values():
        for x in lista[:10]:
            if x.get("publicado"):
                h = datetime.fromisoformat(x["publicado"].replace("Z", "+00:00")).astimezone(MADRID).strftime("%H:00")
                g[h].append(x.get("vistas", 0))
    return sorted(({"hora": h, "videos": len(v), "vistas_media": int(sum(v) / len(v))} for h, v in g.items()),
                  key=lambda x: -x["videos"] * x["vistas_media"])


def agrupar(filas, clave):
    g = defaultdict(list)
    for f in filas:
        g[f[clave]].append(f)
    out = []
    for k, fs in g.items():
        out.append({"valor": k, "videos": len(fs), "vph_media": round(sum(f["vph"] for f in fs) / len(fs), 2),
                    "vistas": sum(f["vistas"] for f in fs),
                    "interaccion_media": round(sum(f["interaccion"] for f in fs) / len(fs), 1)})
    return sorted(out, key=lambda x: -x["vph_media"])


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    filas = datos()
    res = {"publicados": len(filas), "por": {c: agrupar(filas, c) for c in ("tipo", "prueba", "hora", "estilo", "carpeta", "franja", "formato", "serie")},
           "horas_otros_canales": horas_otros(), "mejores": sorted(filas, key=lambda f: -f["vph"])[:8], "peores": sorted(filas, key=lambda f: f["vph"])[:5]}
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=1))
        return
    if not filas:
        print("Todavía no hay vídeos publicados con estadísticas. Usa la variedad de estilos y vuelve a mirar en unos días.")
        return
    print(f"Vídeos ya publicados: {len(filas)}  (métrica: vistas por hora desde su publicación)\n")
    for c, grupos in res["por"].items():
        print(f"— Por {c}:")
        for g in grupos:
            print(f"   {g['valor']:<28} {g['videos']:>3} vídeos · {g['vph_media']:>7} vistas/h · {g['interaccion_media']:>5}% interacción")
        print()
    print("— Horas (Madrid) a las que publicaron los Shorts top de otros canales esta semana:")
    for h in res["horas_otros_canales"][:8]:
        print(f"   {h['hora']}  {h['videos']:>3} vídeos · {h['vistas_media']:>10} vistas de media")
    print()
    print("— Mejores vídeos:")
    for f in res["mejores"]:
        print(f"   {f['vph']:>7} v/h · {f['vistas']:>6} vistas · {f['estilo']}/{f['carpeta']} · {f['titulo']}")
    print("\n— Peores vídeos:")
    for f in res["peores"]:
        print(f"   {f['vph']:>7} v/h · {f['vistas']:>6} vistas · {f['estilo']}/{f['carpeta']} · {f['titulo']}")


if __name__ == "__main__":
    sys.exit(main())
