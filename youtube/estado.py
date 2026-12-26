#!/usr/bin/env python3
"""Avisa a la web de qué está haciendo el equipo (para que los bichitos de la oficina se despierten de verdad).

    python youtube/estado.py productor empieza "Haciendo 4 vídeos: GTA 6, misterio…"
    python youtube/estado.py productor paso guion|animacion|voz|musica|miniatura "«Título del vídeo»"
    python youtube/estado.py productor termina "4 vídeos en cola"
    python youtube/estado.py analista empieza / termina
    python youtube/estado.py pase analista guionista "Le paso 3 ideas: …"   # lo que un chat le pasa al siguiente
    python youtube/estado.py aviso montador "No pude grabar 2 vídeos: …" <id>  # algo IMPORTANTE para el dueño («!» roja)

Escribe estado.json en la rama «videos» (la web lo lee). Si algo falla, no rompe nada: solo avisa.
"""
import json
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

AQUI = Path(__file__).resolve().parent


def git(*a, cwd):
    return subprocess.run(["git", *a], cwd=cwd, capture_output=True, text=True)


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    if sys.argv[1] == "aviso":  # aviso <rol> "texto" [session_id] → «!» roja en la cabeza de su bichito en la web
        if len(sys.argv) < 4:
            sys.exit(__doc__)
        return guardar("equipo.json", lambda eq: (eq + [{"t": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                                                       "de": sys.argv[2], "para": "dueño", "texto": sys.argv[3][:300], "importante": True,
                                                       **({"chat": sys.argv[4]} if len(sys.argv) > 4 else {})}])[-40:],
                       [], f"Aviso importante de {sys.argv[2]}")
    if sys.argv[1] == "pase":  # pase <de> <para> "texto" → equipo.json (la web lo enseña como una conversación)
        if len(sys.argv) < 5:
            sys.exit(__doc__)
        return guardar("equipo.json", lambda eq: (eq + [{"t": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                                                       "de": sys.argv[2], "para": sys.argv[3], "texto": sys.argv[4][:300],
                                                       **({"chat": sys.argv[5]} if len(sys.argv) > 5 else {})}])[-40:],
                       [], f"Pase: {sys.argv[2]} → {sys.argv[3]}")
    quien, que = sys.argv[1], sys.argv[2]
    paso = sys.argv[3] if que == "paso" and len(sys.argv) > 3 else None
    texto = sys.argv[4] if paso and len(sys.argv) > 4 else (sys.argv[3] if not paso and len(sys.argv) > 3 else "")
    origen = git("remote", "get-url", "origin", cwd=AQUI).stdout.strip()
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        if git("clone", "-q", "--depth", "1", "--branch", "videos", origen, str(tmp), cwd=AQUI).returncode:
            print("(no pude avisar a la web)")
            return
        f = tmp / "estado.json"
        est = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
        ahora = datetime.now(timezone.utc).isoformat(timespec="seconds")
        e = est.get(quien, {})
        if que == "empieza":
            e = {"trabajando": True, "desde": ahora, "texto": texto, "paso": None, "t": ahora}
        elif que == "paso":
            e.update(trabajando=True, paso=paso, texto=texto or e.get("texto", ""), t=ahora)
        else:
            e.update(trabajando=False, paso=None, texto=texto or e.get("texto", ""), t=ahora, hasta=ahora)
        est[quien] = e
        f.write_text(json.dumps(est, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        git("add", "estado.json", cwd=tmp)
        git("-c", "user.name=equipo", "-c", "user.email=equipo-automatico@users.noreply.github.com", "commit", "-qm", f"Estado: {quien} {que} {paso or ''}".strip(), cwd=tmp)
        for _ in range(4):
            if git("push", "-q", "origin", "HEAD:videos", cwd=tmp).returncode == 0:
                print(f"✓ web avisada: {quien} {que} {paso or ''}")
                return
            git("pull", "-q", "--rebase", "origin", "videos", cwd=tmp)
        print("(no pude avisar a la web)")


def guardar(nombre, cambiar, defecto, mensaje):
    """Cambia un JSON de la rama «videos» (con reintentos) y lo sube."""
    origen = git("remote", "get-url", "origin", cwd=AQUI).stdout.strip()
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        if git("clone", "-q", "--depth", "1", "--branch", "videos", origen, str(tmp), cwd=AQUI).returncode:
            print("(no pude avisar a la web)")
            return
        for _ in range(4):
            f = tmp / nombre
            datos = json.loads(f.read_text(encoding="utf-8")) if f.exists() else defecto
            f.write_text(json.dumps(cambiar(datos), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
            git("add", nombre, cwd=tmp)
            git("-c", "user.name=equipo", "-c", "user.email=equipo-automatico@users.noreply.github.com", "commit", "-qm", mensaje, cwd=tmp)
            if git("push", "-q", "origin", "HEAD:videos", cwd=tmp).returncode == 0:
                print(f"✓ web avisada: {mensaje}")
                return
            git("fetch", "-q", "origin", "videos", cwd=tmp)
            git("reset", "-q", "--hard", "origin/videos", cwd=tmp)
        print("(no pude avisar a la web)")


if __name__ == "__main__":
    main()
