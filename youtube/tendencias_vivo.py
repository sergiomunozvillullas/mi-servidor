#!/usr/bin/env python3
"""Tendencias en directo de YouTube (sin clave, gratis): lo más visto de la semana en Shorts en español.

    python youtube/tendencias_vivo.py                 # temas por defecto
    python youtube/tendencias_vivo.py "cuerpo humano" "animales"
Para el analista: ejecútalo y mira qué títulos, duraciones y temas se repiten.
"""
import json
import re
import sys
import urllib.parse
import requests

TEMAS = ["curiosidades", "datos curiosos", "por qué", "qué pasaría si", "cuerpo humano", "animales increíbles",
         "naturaleza rara", "ciencia", "espacio", "supervivencia", "terror leyenda", "navidad"]
# sp: ordenar por visualizaciones + esta semana + vídeo + menos de 4 min
SP = "CAMSBggDEAEYAQ%253D%253D"


def buscar(tema):
    url = "https://www.youtube.com/results?search_query=" + urllib.parse.quote(tema + " shorts") + "&sp=" + SP + "&gl=ES&hl=es"
    h = requests.get(url, headers={"Accept-Language": "es-ES,es;q=0.9", "User-Agent": "Mozilla/5.0"}, timeout=30).text
    m = re.search(r"var ytInitialData = (\{.*?\});</script>", h, re.S)
    if not m:
        return []
    out = []
    def rec(o):
        if isinstance(o, dict):
            if "videoRenderer" in o:
                v = o["videoRenderer"]
                g = lambda k: (v.get(k, {}).get("simpleText") or "".join(r.get("text", "") for r in v.get(k, {}).get("runs", [])))
                out.append({"titulo": g("title"), "vistas": g("viewCountText"), "dur": g("lengthText") or v.get("lengthText", {}).get("simpleText", ""),
                            "canal": g("ownerText"), "hace": g("publishedTimeText")})
            else:
                for x in o.values():
                    rec(x)
        elif isinstance(o, list):
            for x in o:
                rec(x)
    rec(json.loads(m.group(1)))
    return out


if __name__ == "__main__":
    for t in (sys.argv[1:] or TEMAS):
        print("##", t)
        for v in buscar(t)[:5]:
            print(f"  {v['vistas']:>22} | {v['dur']:>6} | {v['hace']:<14} | {v['titulo'][:70]} | {v['canal'][:25]}")
