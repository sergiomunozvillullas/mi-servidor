#!/usr/bin/env python3
"""Pone la identidad fija del canal: descripción, palabras clave, país, idioma y banner.

Lo lanza a mano el flujo «YouTube: identidad del canal» (.github/workflows/youtube-canal.yml).
El logo (foto de perfil) no se puede cambiar con la API de YouTube: se sube a mano desde YouTube Studio
(youtube/canal/logo.png).
"""
import os
import sys
from pathlib import Path

import requests

AQUI = Path(__file__).resolve().parent / os.environ.get("CANAL_DIR", "canal")  # canal2 = El Mundo en 4 Horas
API = "https://www.googleapis.com/youtube/v3"
PALABRAS = '"antes de dormir" curiosidades misterio terror "datos curiosos" "sabías que" "historias de terror" "gta 6" series shorts'
NOMBRE = (AQUI / "nombre.txt").read_text(encoding="utf-8").strip() if (AQUI / "nombre.txt").exists() else "Antes de Dormir"
if (AQUI / "palabras.txt").exists():
    PALABRAS = (AQUI / "palabras.txt").read_text(encoding="utf-8").strip()  # YouTube puede no dejar cambiar el nombre por la API: entonces se cambia en YouTube Studio


def token():
    r = requests.post("https://oauth2.googleapis.com/token", timeout=30, data={
        "client_id": os.environ["YT_CLIENT_ID"], "client_secret": os.environ["YT_CLIENT_SECRET"],
        "refresh_token": os.environ["YT_REFRESH_TOKEN"], "grant_type": "refresh_token"})
    r.raise_for_status()
    return r.json()["access_token"]


def main():
    cab = {"Authorization": f"Bearer {token()}"}
    canal = requests.get(f"{API}/channels?part=id,brandingSettings&mine=true", headers=cab, timeout=30).json()["items"][0]
    print("Canal:", canal["brandingSettings"]["channel"].get("title"), canal["id"])
    # 1) banner
    banner = AQUI / "banner.png"
    r = requests.post("https://www.googleapis.com/upload/youtube/v3/channelBanners/insert?uploadType=media",
                      headers={**cab, "Content-Type": "image/png"}, data=banner.read_bytes(), timeout=120)
    if r.status_code != 200:
        sys.exit(f"El banner no se pudo subir ({r.status_code}): {r.text[:300]}\n"
                 "¿Has vuelto a conectar YouTube con el permiso para gestionar el canal?")
    url_banner = r.json()["url"]
    # 2) descripción, palabras clave, país, idioma y banner
    marca = canal.get("brandingSettings", {})
    marca.setdefault("channel", {})
    marca["channel"].update(description=(AQUI / "descripcion.txt").read_text(encoding="utf-8").strip(),
                            keywords=PALABRAS, country="ES", defaultLanguage="es", title=NOMBRE)
    marca["image"] = {"bannerExternalUrl": url_banner}
    r = requests.put(f"{API}/channels?part=brandingSettings", headers={**cab, "Content-Type": "application/json"}, timeout=30,
                     json={"id": canal["id"], "brandingSettings": marca})
    if r.status_code != 200:  # si el nombre no se puede cambiar por la API, se pone el resto igualmente
        marca["channel"].pop("title", None)
        r = requests.put(f"{API}/channels?part=brandingSettings", headers={**cab, "Content-Type": "application/json"}, timeout=30,
                         json={"id": canal["id"], "brandingSettings": marca})
        print("ℹ️ El nombre se cambia a mano: YouTube Studio → Personalización → Información básica → Nombre")
    if r.status_code != 200:
        sys.exit(f"No se pudo actualizar el canal ({r.status_code}): {r.text[:300]}")
    print("✅ Descripción, palabras clave y banner puestos.")
    print("ℹ️ El logo se sube a mano: YouTube Studio → Personalización → Imagen de perfil → youtube/canal/logo.png")


if __name__ == "__main__":
    main()
