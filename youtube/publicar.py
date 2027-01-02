#!/usr/bin/env python3
"""Copia los vídeos generados a la rama «videos» de GitHub para verlos en la web (/youtube → Contenido) y para la cola de YouTube.

    python publicar.py                              # todos los vídeos de output/
    python publicar.py --tema "Los pulpos tienen tres corazones"
    python publicar.py --quitar "Los pulpos tienen tres corazones"

Esto NO sube nada a YouTube: solo los guarda en tu repositorio para revisarlos desde el móvil.
Usa git con tus credenciales de siempre (las del repositorio).
"""

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

AQUI = Path(__file__).resolve().parent
SALIDA = AQUI / "output"
RAMA = "videos"
EXTENSIONES = (".mp4", ".json", ".jpg", ".txt")
LIMITE_MB = 95  # GitHub no admite archivos de más de 100 MB

sys.path.insert(0, str(AQUI))
from generar import slug  # noqa: E402


def git(*args, cwd, check=True):
    r = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)
    if check and r.returncode != 0:
        sys.exit(f"ERROR de git ({' '.join(args)}):\n{r.stderr.strip()}")
    return r


def main():
    ap = argparse.ArgumentParser(description="Publica los vídeos en la rama «videos» (web y cola de YouTube).")
    ap.add_argument("--tema", help="publicar solo los vídeos de este tema")
    ap.add_argument("--quitar", help="quitar de la app los vídeos de este tema")
    ap.add_argument("--franja",
                    help="además, ponerlo al final de la cola de YouTube de esa franja (cola.json)")
    args = ap.parse_args()

    origen = git("remote", "get-url", "origin", cwd=AQUI).stdout.strip()
    with tempfile.TemporaryDirectory(prefix="videos_") as t:
        tmp = Path(t)
        existe = git("ls-remote", "--exit-code", "--heads", origen, RAMA, cwd=AQUI, check=False).returncode == 0
        if existe:
            git("clone", "--quiet", "--depth", "1", "--branch", RAMA, origen, str(tmp), cwd=AQUI)
        else:
            git("init", "--quiet", cwd=tmp)
            git("checkout", "--quiet", "--orphan", RAMA, cwd=tmp)
            git("remote", "add", "origin", origen, cwd=tmp)
            (tmp / "README.md").write_text(
                "# Vídeos para revisar\n\nRama con los vídeos generados por `youtube/generar.py`.\n"
                "La web (/youtube) los muestra por listas; GitHub Actions los sube a YouTube y borra el MP4.\n", encoding="utf-8")

        cambios = []
        if args.quitar:
            s = slug(args.quitar)
            for f in list(tmp.glob(f"*/{s}.*")):
                f.unlink()
                cambios.append(f"quitado {f.parent.name}/{f.name}")
        else:
            solo = slug(args.tema) if args.tema else None
            pub_f = tmp / "publicados.json"  # lo que ya está en YouTube no vuelve a GitHub (su MP4 ya se borró)
            ya_subidos = {p["ruta"] for p in json.loads(pub_f.read_text(encoding="utf-8"))} if pub_f.exists() else set()
            for formato in ("shorts", "largos"):
                for f in sorted((SALIDA / formato).glob("*")) if (SALIDA / formato).exists() else []:
                    if f.suffix not in EXTENSIONES or (solo and f.name.split(".")[0] != solo):
                        continue
                    if f.suffix == ".mp4" and f"{formato}/{f.stem}" in ya_subidos:
                        continue
                    if f.stat().st_size > LIMITE_MB * 1e6:
                        print(f"  me salto {f.name}: pesa más de {LIMITE_MB} MB")
                        continue
                    destino = tmp / formato / f.name
                    destino.parent.mkdir(exist_ok=True)
                    if f.suffix == ".json" and destino.exists():  # conservar lo que añadió el publicador de YouTube
                        viejo = json.loads(destino.read_text(encoding="utf-8"))
                        nuevo = json.loads(f.read_text(encoding="utf-8"))
                        for k in ("youtube", "youtube_url", "publicar"):
                            if k in viejo:
                                nuevo[k] = viejo[k]
                        texto = json.dumps(nuevo, ensure_ascii=False, indent=1)
                        if destino.read_text(encoding="utf-8") != texto:
                            destino.write_text(texto, encoding="utf-8")
                            cambios.append(f"{formato}/{f.name}")
                        continue
                    if not destino.exists() or destino.read_bytes() != f.read_bytes():
                        shutil.copy2(f, destino)
                        cambios.append(f"{formato}/{f.name}")

        if args.franja and args.tema:
            s = slug(args.tema)
            cola_f = tmp / "cola.json"
            if not cola_f.exists():
                sys.exit("No hay cola.json en la rama «videos».")
            cola = json.loads(cola_f.read_text(encoding="utf-8"))
            franja = next((f for f in cola["franjas"] if f["id"] == args.franja), None)
            if not franja:
                sys.exit(f"No existe la franja «{args.franja}». Hay: " + ", ".join(f["id"] for f in cola["franjas"]))
            for formato in ("shorts", "largos"):
                ruta = f"{formato}/{s}"
                if (tmp / f"{ruta}.mp4").exists() and ruta not in franja["videos"]:
                    franja["videos"].append(ruta)
                    cambios.append(f"cola {args.franja} ← {ruta}")
            cola_f.write_text(json.dumps(cola, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
            guion = AQUI / "palitos" / s  # copia del guion, para tenerlo guardado junto al vídeo
            if guion.exists():
                destino = tmp / "guiones" / s
                shutil.copytree(guion, destino, dirs_exist_ok=True, ignore=shutil.ignore_patterns("voz", "*_cronometrado.json"))
        # registro de actividad (lo muestra la web): vídeos renderizados que quedan en GitHub
        nuevos = [c for c in cambios if c.endswith(".mp4") and not c.startswith("quitado")]
        if nuevos or args.quitar:
            reg_f = tmp / "registro.json"
            reg = json.loads(reg_f.read_text(encoding="utf-8")) if reg_f.exists() else []
            ahora = datetime.now(timezone.utc).isoformat(timespec="seconds")
            for c in nuevos:
                ruta = c[:-4]
                meta_f = tmp / f"{ruta}.json"
                titulo = json.loads(meta_f.read_text(encoding="utf-8")).get("titulo", ruta) if meta_f.exists() else ruta
                cola_f = tmp / "cola.json"
                fr = next((f for f in (json.loads(cola_f.read_text(encoding="utf-8"))["franjas"] if cola_f.exists() else []) if ruta in f["videos"]), None)
                reg.append({"t": ahora, "tipo": "cola", "ruta": ruta,
                            "texto": f"«{titulo}» renderizado y en cola ({fr.get('nombre', fr['id'])}" + ("" if fr["hora"] in fr.get("nombre", "") else f", {fr['hora']}") + ")" if fr else f"«{titulo}» renderizado (solo en GitHub, sin subir)"})
            if args.quitar:
                reg.append({"t": ahora, "tipo": "borrado", "ruta": None, "texto": f"Quitado de GitHub: {args.quitar}"})
            reg_f.write_text(json.dumps(reg[-600:], ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        git("add", "-A", cwd=tmp)
        if not git("status", "--porcelain", cwd=tmp).stdout.strip():
            print("No hay nada nuevo que publicar.")
            return
        mensaje = ("Quitar " + args.quitar) if args.quitar else f"Publicar {len(cambios)} archivos de vídeo"
        git("-c", "user.name=generador-videos", "-c", "user.email=generador-videos@localhost",
            "commit", "--quiet", "-m", mensaje, cwd=tmp)
        for intento in range(4):
            r = git("push", "--quiet", "origin", f"HEAD:{RAMA}", cwd=tmp, check=False)
            if r.returncode == 0:
                break
            if intento == 3:
                sys.exit(f"ERROR al subir a GitHub:\n{r.stderr.strip()}")
            git("pull", "--quiet", "--rebase", "origin", RAMA, cwd=tmp, check=False)
        for c in cambios:
            print("  " + c)
        print(f"Listo: {len(cambios)} archivos en la rama «{RAMA}». Aparecen en la web (/youtube) en ~1 minuto.")


if __name__ == "__main__":
    main()
