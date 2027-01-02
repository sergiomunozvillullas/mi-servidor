#!/usr/bin/env python3
"""Busca nichos de YouTube sin cara que pasen 3 filtros, con datos reales de la API de YouTube (en español).

    python youtube/nichos/nichos.py --salida resultado.json   (en GitHub Actions, con los secretos YT_*)

Por nicho: los 50 vídeos más vistos de los últimos 12 meses (1 búsqueda = 100 unidades de cuota) + sus vistas y los
suscriptores de sus canales (2 unidades más).
1. DEMANDA: vídeos con ≥ 50 mil vistas repartidos en ≥ 6 meses distintos y ningún mes con más del 50 % de las vistas
   (no es una moda de una semana), y ≥ 2 millones de vistas en total.
2. COMPETENCIA: como mucho 8 canales grandes (≥ 100 mil suscriptores) entre los 50 vídeos más vistos.
3. PRUEBA: al menos 1 vídeo con ≥ 100 mil vistas de un canal con < 1.000 suscriptores (se apunta también < 10.000).
Si se acaba la cuota de YouTube, guarda lo hecho y la próxima vez sigue donde se quedó.
"""
import argparse
import json
import os
import sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests

API = "https://www.googleapis.com/youtube/v3"
AQUI = Path(__file__).resolve().parent


def token():
    r = requests.post("https://oauth2.googleapis.com/token", timeout=30, data={
        "client_id": os.environ["YT_CLIENT_ID"], "client_secret": os.environ["YT_CLIENT_SECRET"],
        "refresh_token": os.environ["YT_REFRESH_TOKEN"], "grant_type": "refresh_token"})
    r.raise_for_status()
    return r.json()["access_token"]


class SinCuota(Exception):
    pass


def get(cab, ruta, **params):
    r = requests.get(f"{API}/{ruta}", headers=cab, params=params, timeout=60)
    if r.status_code == 403 and "quota" in r.text.lower():
        raise SinCuota(r.text[:200])
    r.raise_for_status()
    return r.json()


def analizar(cab, nicho):
    desde = (datetime.now(timezone.utc) - timedelta(days=365)).strftime("%Y-%m-%dT%H:%M:%SZ")
    res = get(cab, "search", part="snippet", q=nicho, type="video", maxResults=50, order="viewCount",
              publishedAfter=desde, relevanceLanguage="es", regionCode="ES")
    ids = [it["id"]["videoId"] for it in res.get("items", []) if it.get("id", {}).get("videoId")]
    if not ids:
        return {"nicho": nicho, "videos": 0}
    vids = get(cab, "videos", part="snippet,statistics", id=",".join(ids)).get("items", [])
    canales = list({v["snippet"]["channelId"] for v in vids})
    subs = {}
    for i in range(0, len(canales), 50):
        for c in get(cab, "channels", part="statistics,snippet", id=",".join(canales[i:i + 50])).get("items", []):
            st = c.get("statistics", {})
            subs[c["id"]] = (None if st.get("hiddenSubscriberCount") else int(st.get("subscriberCount", 0)), c["snippet"]["title"])
    por_mes, total, ejemplos, ejemplos10k = defaultdict(int), 0, [], []
    for v in vids:
        vistas = int(v.get("statistics", {}).get("viewCount", 0))
        total += vistas
        mes = v["snippet"]["publishedAt"][:7]
        if vistas >= 50_000:
            por_mes[mes] += vistas
        s, nombre = subs.get(v["snippet"]["channelId"], (None, ""))
        dato = {"titulo": v["snippet"]["title"][:90], "vistas": vistas, "canal": nombre, "subs": s,
                "url": f"https://youtu.be/{v['id']}"}
        if vistas >= 100_000 and s is not None and s < 1000:
            ejemplos.append(dato)
        elif vistas >= 100_000 and s is not None and s < 10_000:
            ejemplos10k.append(dato)
    grandes = sum(1 for s, _ in subs.values() if s and s >= 100_000)
    meses = len(por_mes)
    pico = max(por_mes.values()) / max(1, sum(por_mes.values())) if por_mes else 1
    demanda = meses >= 6 and pico <= 0.5 and total >= 2_000_000
    competencia = grandes <= 8
    prueba = bool(ejemplos)
    return {"nicho": nicho, "videos": len(vids), "vistas_total": total, "meses_con_exito": meses, "pico_mes": round(pico, 2),
            "canales": len(subs), "canales_grandes": grandes, "demanda": demanda, "competencia": competencia,
            "prueba": prueba, "pasa": demanda and competencia and prueba,
            "ejemplos": sorted(ejemplos, key=lambda d: -d["vistas"])[:3],
            "ejemplos_10k": sorted(ejemplos10k, key=lambda d: -d["vistas"])[:3]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--salida", required=True)
    a = ap.parse_args()
    salida = Path(a.salida)
    hechos = json.loads(salida.read_text(encoding="utf-8")) if salida.exists() else []
    ya = {h["nicho"] for h in hechos}
    nichos = [n.strip() for n in (AQUI / "nichos.txt").read_text(encoding="utf-8").splitlines() if n.strip()]
    cab = {"Authorization": f"Bearer {token()}"}
    for n in nichos:
        if n in ya:
            continue
        try:
            r = analizar(cab, n)
        except SinCuota as e:
            print(f"⛔ Se acabó la cuota de YouTube de hoy ({len(hechos)}/{len(nichos)} hechos). Seguirá mañana. {e}")
            break
        hechos.append(r)
        print(f"{'✅' if r.get('pasa') else '  '} {n}: D={r.get('demanda')} C={r.get('competencia')} P={r.get('prueba')} "
              f"· {r.get('vistas_total', 0):,} vistas · {r.get('canales_grandes')} grandes · {len(r.get('ejemplos', []))} pruebas")
        salida.write_text(json.dumps(hechos, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\nPASAN LOS 3 FILTROS: {sum(1 for h in hechos if h.get('pasa'))} de {len(hechos)}")


if __name__ == "__main__":
    sys.exit(main())
