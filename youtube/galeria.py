#!/usr/bin/env python3
"""Galería local para revisar los vídeos ANTES de subir nada a YouTube.

    python galeria.py            ->  abre http://localhost:8090
    python galeria.py --puerto 9000

Muestra los shorts y los largos de output/, su ficha (título, descripción, fuentes)
y el progreso del vídeo que se esté generando en ese momento. No sube nada a ningún sitio.
"""

import argparse
import html
import json
import mimetypes
import re
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

AQUI = Path(__file__).resolve().parent
SALIDA = AQUI / "output"

PAGINA = """<!DOCTYPE html>
<html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Galería de vídeos</title>
<style>
 :root { --bg:#f4f5f7; --card:#fff; --text:#16181d; --soft:#5d6472; --line:#d9dce2; --accent:#1a5fd0; }
 @media (prefers-color-scheme: dark) { :root { --bg:#121418; --card:#1c1f25; --text:#e8eaef; --soft:#9aa2b1; --line:#2e333c; --accent:#7fb0ff; } }
 body { margin:0; background:var(--bg); color:var(--text); font-family:system-ui,-apple-system,"Segoe UI",sans-serif; }
 .wrap { max-width:1200px; margin:0 auto; padding:20px 16px 40px; }
 h1 { font-size:1.4rem; margin:0 0 4px; } h2 { font-size:1.1rem; margin:28px 0 12px; }
 .sub { color:var(--soft); margin:0 0 16px; }
 #progreso { background:var(--card); border:1px solid var(--line); border-radius:12px; padding:12px 16px; }
 .barra { height:10px; background:var(--line); border-radius:5px; overflow:hidden; margin-top:8px; }
 .barra i { display:block; height:100%; background:var(--accent); width:0; transition:width .5s; }
 .grid { display:grid; gap:16px; grid-template-columns:repeat(auto-fill,minmax(280px,1fr)); }
 .grid.largos { grid-template-columns:repeat(auto-fill,minmax(420px,1fr)); }
 .card { background:var(--card); border:1px solid var(--line); border-radius:12px; overflow:hidden; }
 video { width:100%; display:block; background:#000; }
 .short video { aspect-ratio:9/16; } .largo video { aspect-ratio:16/9; }
 .info { padding:10px 14px 14px; } .info b { display:block; margin-bottom:4px; }
 .meta { color:var(--soft); font-size:.85rem; }
 details { margin-top:8px; font-size:.85rem; } pre { white-space:pre-wrap; margin:6px 0 0; font-family:inherit; }
 a { color:var(--accent); } .vacio { color:var(--soft); }
 @media (max-width:500px) { .grid.largos { grid-template-columns:1fr; } }
</style></head>
<body><main class="wrap">
<h1>Galería de vídeos</h1>
<p class="sub">Revisión local. Desde aquí no se sube nada a YouTube.</p>
<div id="progreso">Comprobando si hay algún vídeo generándose…</div>
<h2>Shorts (1080×1920)</h2><div class="grid">__SHORTS__</div>
<h2>Largos (1920×1080)</h2><div class="grid largos">__LARGOS__</div>
</main>
<script>
 var ultimo = null;
 function pintar(p) {
   var el = document.getElementById("progreso");
   if (!p || !p.fase) { el.textContent = "No se está generando nada ahora mismo."; return; }
   var viejo = (Date.now() / 1000 - p.actualizado) > 120;
   if (p.fase === "terminado" || viejo) {
     el.innerHTML = "Último generado: <b></b> (" + (p.formato || "") + ")";
     el.querySelector("b").textContent = p.tema || "";
     if (ultimo && ultimo !== "terminado" && p.fase === "terminado") location.reload();
   } else {
     var pct = p.fotogramas ? Math.round(100 * p.fotograma / p.fotogramas) : 0;
     el.innerHTML = "<div>Generando ahora: <b></b> · " + p.formato + " · " + p.fase +
       (p.fotogramas ? " · " + pct + " % · quedan ~" + p.quedan_s + " s" : "") +
       "</div><div class='barra'><i style='width:" + pct + "%'></i></div>";
     el.querySelector("b").textContent = p.tema || "";
   }
   ultimo = p.fase;
 }
 function mirar() { fetch("/progreso.json?" + Date.now()).then(function (r) { return r.json(); })
   .then(pintar).catch(function () {}); }
 mirar(); setInterval(mirar, 2000);
</script>
</body></html>"""


def tarjetas(carpeta, clase):
    d = SALIDA / carpeta
    videos = sorted(d.glob("*.mp4"), key=lambda p: p.stat().st_mtime, reverse=True) if d.exists() else []
    if not videos:
        return '<p class="vacio">Todavía no hay vídeos.</p>'
    out = []
    for v in videos:
        ficha = v.with_suffix(".txt")
        texto = ficha.read_text(encoding="utf-8") if ficha.exists() else ""
        m = re.search(r"TÍTULO:\n(.+)", texto)
        titulo = m.group(1) if m else v.stem
        cuando = time.strftime("%d/%m/%Y %H:%M", time.localtime(v.stat().st_mtime))
        mb = v.stat().st_size / 1e6
        url = f"/output/{carpeta}/{v.name}?v={int(v.stat().st_mtime)}"
        out.append(
            f'<div class="card {clase}"><video controls preload="metadata" src="{html.escape(url)}#t=1.5"></video>'
            f'<div class="info"><b>{html.escape(titulo)}</b>'
            f'<span class="meta">{cuando} · {mb:.1f} MB · <a href="{html.escape(url)}" download>descargar</a></span>'
            f'<details><summary>Ficha para YouTube</summary><pre>{html.escape(texto)}</pre></details></div></div>')
    return "".join(out)


class Manejador(SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        ruta = unquote(urlparse(self.path).path)
        if ruta in ("/", "/index.html"):
            cuerpo = PAGINA.replace("__SHORTS__", tarjetas("shorts", "short")).replace(
                "__LARGOS__", tarjetas("largos", "largo")).encode("utf-8")
            return self.enviar(200, "text/html; charset=utf-8", cuerpo)
        if ruta == "/progreso.json":
            f = SALIDA / "progreso.json"
            cuerpo = f.read_bytes() if f.exists() else b"{}"
            return self.enviar(200, "application/json", cuerpo)
        if ruta.startswith("/output/"):
            f = (AQUI / ruta.lstrip("/")).resolve()
            if SALIDA.resolve() in f.parents and f.is_file():
                return self.archivo(f)
        self.enviar(404, "text/plain; charset=utf-8", "No encontrado".encode())

    def enviar(self, codigo, tipo, cuerpo):
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(cuerpo)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(cuerpo)

    def archivo(self, f):
        """Sirve el vídeo admitiendo 'Range' para poder adelantar/retroceder."""
        tam = f.stat().st_size
        tipo = mimetypes.guess_type(f.name)[0] or "application/octet-stream"
        if tipo.startswith("text/"):
            tipo += "; charset=utf-8"
        ini, fin, codigo = 0, tam - 1, 200
        m = re.match(r"bytes=(\d*)-(\d*)", self.headers.get("Range", ""))
        if m and tam:
            if m.group(1):
                ini = int(m.group(1))
                fin = int(m.group(2)) if m.group(2) else tam - 1
            else:
                ini = max(0, tam - int(m.group(2) or 0))
            fin = min(fin, tam - 1)
            codigo = 206
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(fin - ini + 1))
        if codigo == 206:
            self.send_header("Content-Range", f"bytes {ini}-{fin}/{tam}")
        self.end_headers()
        try:
            with open(f, "rb") as fh:
                fh.seek(ini)
                resto = fin - ini + 1
                while resto > 0:
                    trozo = fh.read(min(1 << 16, resto))
                    if not trozo:
                        break
                    self.wfile.write(trozo)
                    resto -= len(trozo)
        except (BrokenPipeError, ConnectionResetError):
            pass


def main():
    ap = argparse.ArgumentParser(description="Galería local para revisar los vídeos generados.")
    ap.add_argument("--puerto", type=int, default=8090)
    args = ap.parse_args()
    SALIDA.mkdir(exist_ok=True)
    srv = ThreadingHTTPServer(("0.0.0.0", args.puerto), Manejador)
    print(f"Galería en http://localhost:{args.puerto}  (Ctrl+C para cerrar)")
    srv.serve_forever()


if __name__ == "__main__":
    main()
