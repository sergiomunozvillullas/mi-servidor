#!/usr/bin/env python3
"""Miniatura de diseño para YouTube: fotograma del vídeo + texto grande y llamativo.

    python miniatura.py output/largos/x.mp4 --texto "¿CÓMO *FUNCIONA* CHATGPT?"

Escribe <vídeo>.mini.jpg (1280x720 para largos, 720x1280 para shorts). En el texto, *palabra* sale en amarillo.
Si no se da texto, usa "miniatura" del info.json o el título acortado.
"""
import argparse
import html
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
FUENTES = AQUI / "fuentes"

PLANTILLA = """<!DOCTYPE html><html><head><meta charset="utf-8"><style>
@font-face {{ font-family: Anton; src: url("{anton}"); }}
html, body {{ margin: 0; width: {w}px; height: {h}px; overflow: hidden; background: #000; }}
.f {{ position: absolute; inset: 0; background: url("{img}") center / cover; transform: scale(1.04); filter: saturate(1.25) contrast(1.08); }}
.v {{ position: absolute; inset: 0; background: {degradado}; }}
.t {{ position: absolute; {pos} font-family: Anton, Impact, sans-serif; color: #fff; text-transform: uppercase; line-height: .98;
      font-size: {tam}px; letter-spacing: 1px; text-shadow: 0 0 2px #000, 0 6px 0 rgba(0,0,0,.55), 0 14px 40px rgba(0,0,0,.6);
      -webkit-text-stroke: {borde}px #000; paint-order: stroke fill; }}
.t b {{ color: #ffd21f; font-weight: 400; }}
.marca {{ position: absolute; {pos_marca} background: #ffd21f; color: #102349; font-family: Anton, sans-serif; font-size: {tam_marca}px;
      padding: 6px 16px; border-radius: 10px; letter-spacing: 1px; transform: rotate(-3deg); box-shadow: 0 8px 22px rgba(0,0,0,.4); }}
</style></head><body><div class="f"></div><div class="v"></div><div class="t">{texto}</div><div class="marca">{marca}</div></body></html>"""


def texto_por_defecto(info, titulo):
    if info.get("miniatura"):
        return info["miniatura"]
    t = re.split(r"\s*[|·]\s*", titulo)[0]
    t = re.sub(r"[\U0001F300-\U0001FAFF☀-➿]", "", t).strip()
    palabras = t.split()
    if len(palabras) > 6:
        t = " ".join(palabras[:6]) + "…"
    return t


def fotograma_limpio(video, destino):
    """Redibuja con el motor 3D un instante con acción (sin subtítulos ni rótulos). False si el vídeo no es del motor 3D."""
    cfg_f = AQUI / "palitos" / video.stem / "guion3d_cronometrado.json"
    if not cfg_f.exists():
        return False
    import generar3d as G3
    cfg = json.loads(cfg_f.read_text(encoding="utf-8"))
    escenas = cfg["escenas"]
    con_accion = [s for s in escenas if not s.get("tarjeta") and s.get("objetos")]
    if not con_accion:
        return False
    total = escenas[-1]["inicio"] + escenas[-1]["duracion"]
    sc = min(con_accion, key=lambda s: abs(s["inicio"] - total * 0.4))
    T = sc["inicio"] + sc["duracion"] * 0.62
    from playwright.sync_api import sync_playwright
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        plantilla = (G3.MOTOR / "motor.html").read_text(encoding="utf-8")
        (tmp / "pagina.html").write_text(plantilla.replace("__W__", str(cfg["W"])).replace("__H__", str(cfg["H"]))
                                         .replace("__ESTILO__", cfg["estilo"]).replace("__CONFIG__", json.dumps(cfg, ensure_ascii=False).replace("<", "\\u003c")),
                                         encoding="utf-8")
        args = ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"] if sys.platform.startswith("linux") else []
        with sync_playwright() as p:
            try:
                nav = p.chromium.launch(args=args)
            except Exception:
                nav = p.chromium.launch(executable_path="/opt/pw-browsers/chromium", args=args)
            pag = nav.new_page(viewport={"width": cfg["W"], "height": cfg["H"]})
            pag.route("http://motor.local/**", G3.servir(tmp))
            pag.goto("http://motor.local/pagina.html")
            pag.wait_for_function("window.listo === true && typeof window.capas === 'function'", timeout=60000)
            pag.add_style_tag(content="#seccion,#marca,#ficha,#dialogo,#hud,#capa,#rotulos,#ruido{display:none!important}")
            pag.evaluate("t => window.pintar(t)", T)
            pag.evaluate("t => window.pintar(t)", T)
            pag.screenshot(path=str(destino), type="jpeg", quality=92)
            nav.close()
    return True


def crear(video, texto, marca="UNIVERSO CURIOSO"):
    video = Path(video)
    vertical = video.parent.name == "shorts"
    w, h = (720, 1280) if vertical else (1280, 720)
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(video)],
                                   capture_output=True, text=True).stdout.strip() or 10)
        foto = tmp / "f.jpg"
        if not fotograma_limpio(video, foto):
          subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-ss", f"{dur * 0.38:.2f}", "-i", str(video), "-frames:v", "1",
                        "-q:v", "2", str(foto)], check=True)
        cuerpo = html.escape(texto).replace("\n", "<br>")
        cuerpo = re.sub(r"\*(.+?)\*", r"<b>\1</b>", cuerpo)
        largo = len(re.sub(r"\*", "", texto))
        if vertical:
            tam = 120 if largo < 22 else 96 if largo < 40 else 80
            pos = "left: 40px; right: 40px; top: 120px; text-align: center;"
            deg = "linear-gradient(180deg, rgba(0,0,0,.65) 0%, rgba(0,0,0,0) 45%, rgba(0,0,0,.35) 100%)"
            pos_marca = "left: 50%; bottom: 90px; margin-left: -150px;"
        else:
            tam = 118 if largo < 18 else 96 if largo < 32 else 80
            pos = "left: 56px; top: 50%; transform: translateY(-50%); width: 760px;"
            deg = "linear-gradient(90deg, rgba(10,24,64,.95) 0%, rgba(16,35,73,.78) 38%, rgba(16,35,73,.15) 68%, rgba(0,0,0,0) 85%), radial-gradient(circle at 80% 50%, rgba(0,0,0,0) 40%, rgba(0,0,0,.35) 100%)"
            pos_marca = "left: 56px; bottom: 44px;"
        pagina = tmp / "m.html"
        pagina.write_text(PLANTILLA.format(anton=(FUENTES / "Anton-Regular.ttf").as_uri(), w=w, h=h, img=foto.as_uri(), degradado=deg,
                                           pos=pos, tam=tam, borde=max(3, tam // 26), texto=cuerpo, pos_marca=pos_marca,
                                           tam_marca=30 if vertical else 28, marca=html.escape(marca)), encoding="utf-8")
        from playwright.sync_api import sync_playwright
        destino = video.with_suffix(".mini.jpg")
        with sync_playwright() as p:
            try:
                nav = p.chromium.launch()
            except Exception:
                nav = p.chromium.launch(executable_path="/opt/pw-browsers/chromium")
            pag = nav.new_page(viewport={"width": w, "height": h})
            pag.goto(pagina.as_uri())
            pag.evaluate("document.fonts.ready.then(() => true)")
            pag.screenshot(path=str(destino), type="jpeg", quality=90)
            nav.close()
    return destino


def main():
    ap = argparse.ArgumentParser(description="Miniatura de diseño para un vídeo.")
    ap.add_argument("video")
    ap.add_argument("--texto")
    args = ap.parse_args()
    video = Path(args.video)
    meta_f = video.with_suffix(".json")
    meta = json.loads(meta_f.read_text(encoding="utf-8")) if meta_f.exists() else {}
    texto = args.texto or texto_por_defecto(meta, meta.get("titulo", video.stem))
    print(crear(video, texto))


if __name__ == "__main__":
    sys.exit(main())
