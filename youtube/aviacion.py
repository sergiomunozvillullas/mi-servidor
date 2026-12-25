#!/usr/bin/env python3
"""Canal 3 «Caja Negra» (aviación): accidentes aéreos explicados y curiosidades de aviones. Gratis y sin Claude.

    python youtube/aviacion.py --rama rama-aviacion --shorts 3 --largos 1 --horas 12:30,15:00,17:30 --hora-largo 13:45

1. Elige los siguientes temas de youtube/canal3/temas.txt que aún no se han hecho (alterna accidentes y aviones).
2. Lee el artículo de Wikipedia en español de cada tema (los datos salen de ahí: nada inventado).
3. La IA gratuita (Gemini) escribe el guion SOLO con ese texto: Shorts verticales de 30-50 s y largos horizontales de 3-5 min.
4. Vídeo real de archivo (Mixkit) con el estilo de cine, música y efectos; se programan a las horas dadas.
"""
import argparse
import json
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import noticias as N  # noqa: E402  (reutiliza Gemini, Mixkit y avisos)

UA = {"User-Agent": "CajaNegraBot/1.0 (canal educativo; contacto por GitHub)"}


def temas(rama=None):
    out = []
    lineas = (AQUI / "canal3" / "temas.txt").read_text(encoding="utf-8").splitlines()
    if rama and (rama / "temas_extra.txt").exists():  # los que inventa Gemini cuando se acaban
        lineas += (rama / "temas_extra.txt").read_text(encoding="utf-8").splitlines()
    for l in lineas:
        if l.strip() and not l.startswith("#") and "|" in l:
            tipo, titulo = l.split("|", 1)
            out.append((tipo.strip(), titulo.strip()))
    return out


def rellenar_temas(rama, todos, ya):
    """Si quedan pocos temas, Gemini propone más (artículos reales de Wikipedia ES, se comprueban uno a uno)."""
    hechos = sorted({t for t, _ in ya} | {t[1] for t in todos})
    pr = ("Dame 30 títulos EXACTOS de artículos de la Wikipedia en español sobre aviación: mitad accidentes o incidentes "
          "aéreos reales (tipo 'accidente'), mitad aviones, aeropuertos, pioneros o curiosidades técnicas (tipo 'avion'). "
          "NO repitas ninguno de estos: " + "; ".join(hechos)[:12000] +
          '\nResponde SOLO JSON: {"temas": [{"tipo": "accidente|avion", "titulo": "..."}]}')
    try:
        nuevos = N.gemini(pr).get("temas", [])
    except (RuntimeError, SystemExit) as e:
        N.aviso(f"  (no pude pedir temas nuevos: {str(e)[:80]})")
        return
    vistos = {t.lower() for t in hechos}
    ok = []
    for n in nuevos:
        tit, tipo = str(n.get("titulo", "")).strip(), n.get("tipo")
        if tipo not in ("accidente", "avion") or not tit or tit.lower() in vistos:
            continue
        try:
            existe = wikipedia(tit)[1]
        except Exception as e:  # un tema que no se puede comprobar se salta; no para la tanda
            N.aviso(f"  (tema saltado, Wikipedia no respondió: {tit[:60]} {str(e)[:60]})")
            continue
        if existe:
            ok.append(f"{tipo}|{tit}")
            vistos.add(tit.lower())
    if ok:
        with open(rama / "temas_extra.txt", "a", encoding="utf-8") as f:
            f.write("\n".join(ok) + "\n")
        N.aviso(f"  + {len(ok)} temas nuevos añadidos")


def wikipedia(titulo, max_chars=9000):
    """Texto del artículo de Wikipedia en español (si el título exacto no existe, el primer resultado de búsqueda)."""
    def q(**p):
        url = "https://es.wikipedia.org/w/api.php?" + urllib.parse.urlencode({"format": "json", **p})
        for intento in range(4):  # Wikipedia limita las peticiones (429) o se satura (5xx): espera y vuelve a probar
            try:
                return json.load(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30))
            except urllib.error.HTTPError as e:
                if e.code not in (429, 500, 502, 503, 504) or intento == 3:
                    raise
                time.sleep(10 * (intento + 1))
    for t in (titulo, None):
        if t is None:
            hits = q(action="query", list="search", srsearch=titulo, srlimit=1).get("query", {}).get("search", [])
            if not hits:
                return None, None
            t = hits[0]["title"]
        pages = q(action="query", prop="extracts", explaintext=1, redirects=1, titles=t)["query"]["pages"]
        pg = next(iter(pages.values()))
        texto = pg.get("extract", "")
        if texto and len(texto) > 400:
            texto = re.split(r"\n== (Véase también|Referencias|Enlaces externos|Notas|Bibliografía) ==", texto)[0]
            return pg["title"], texto[:max_chars]
    return None, None


PROMPT = """Eres el guionista de «Caja Negra», un canal de YouTube en español sobre aviación (accidentes aéreos explicados
y curiosidades de aviones). Escribe UN vídeo {formato} sobre «{titulo}» usando SOLO los datos de este artículo de Wikipedia
(nada inventado; si un dato no está, no lo digas):

---
{texto}
---

{instrucciones}
Tono: documental, serio y respetuoso con las víctimas (nada de morbo), frases cortas para leer en voz alta (números
pequeños en letra). Gancho fuerte en la primera frase. Termina con «{cierre}».
Para cada escena: una búsqueda EN INGLÉS de 1-3 palabras para vídeo de stock REAL y genérico (p. ej. «airplane cockpit»,
«jet takeoff», «airport night», «clouds from plane», «air traffic control», «ocean storm»; nunca nombres de aerolíneas
ni marcas) y un «rotulo» corto en MAYÚSCULAS (2-5 palabras: fecha, lugar, cifra clave…).

Responde SOLO con JSON:
{{"slug": "minusculas-con-guiones", "titulo": "≤70 caracteres, gancho con 1 emoji como mucho",
  "descripcion": "3-4 frases con los hechos", "hashtags": ["#aviacion", "..."], "miniatura": "2-4 PALABRAS con *una* resaltada",
  "escenas": [{{"texto": "...", "busqueda": "...", "rotulo": "...", "destello": false}}]}}"""

CORTO = ("Short vertical de 40-60 segundos (110-150 palabras, 8-11 escenas) contado como MINI HISTORIA, no como dato suelto: "
         "1) GANCHO en la 1.ª frase (pregunta o hecho que sorprende: «¿Sabías que…?», «Este avión…»); "
         "2) la historia en orden: quiénes (tripulación, pasajeros), dónde y el momento en que todo cambia, con tensión; "
         "3) GIRO o revelación (la causa, el detalle que nadie esperaba), marcada con \"destello\": true en esa escena; "
         "4) cierre que vuelve a la historia y deja una pregunta. Todo sacado del artículo, nada inventado.")
LARGO = ("Vídeo largo horizontal de 3 a 5 minutos (450-750 palabras, 18-30 escenas): "
         "{guia}")
GUIA = {"accidente": "contexto del vuelo, qué pasó minuto a minuto, causa según la investigación, víctimas y "
                     "supervivientes si el artículo lo dice, y qué cambió en la aviación después.",
        "avion": "origen, cómo funciona o por qué es especial, récords, anécdotas y su legado."}


def montar(v, tipo, formato, titulo_wiki):
    base = re.sub(r"[^a-z0-9-]+", "-", v.get("slug", titulo_wiki).lower()).strip("-") or "caja-negra"
    slug = f"cn-{base}"[:60].rstrip("-")
    c = AQUI / "palitos" / slug
    c.mkdir(parents=True, exist_ok=True)
    usados, escenas = set(), []
    for i, e in enumerate(v.get("escenas", [])):
        url = N.clip_para(e.get("busqueda", "airplane"), usados, reserva=("airplane", "airport", "clouds from plane"))
        if not url:
            continue
        clip = {"tipo": "video", "url": url, "desde": 1, "velocidad": 0.8}
        if e.get("rotulo"):
            clip["rotulo"] = N.recortar(e["rotulo"])
            clip["rotulo_color"] = "0xd97706"  # ámbar de cabina
        if e.get("destello"):
            clip["destello"] = True
        if i in (0, len(v["escenas"]) - 1):
            clip["fundido"] = True
        escenas.append({"texto": e["texto"], "clip": clip})
    if not escenas:
        return None
    guion = {"formato": formato, "cine": True, "titulo": "Caja Negra",
             "creditos": "Imágenes de archivo: Mixkit (licencia gratuita). No son imágenes reales de los hechos.", "escenas": escenas}
    (c / "guion_real.json").write_text(json.dumps(guion, ensure_ascii=False, indent=1), encoding="utf-8")
    url_wiki = "https://es.wikipedia.org/wiki/" + urllib.parse.quote(titulo_wiki.replace(" ", "_"))
    info = {"carpeta": "accidentes" if tipo == "accidente" else "aviones", "tema": slug.replace("-", " "),
            "titulo": v["titulo"][:70],
            "descripcion": v["descripcion"] + " Imágenes de archivo (Mixkit): no son imágenes reales de los hechos.",
            "fuentes": [f"Wikipedia – {titulo_wiki} {url_wiki}"],
            "hashtags": (v.get("hashtags") or ["#aviacion", "#cajanegra"])[:5], "miniatura": v.get("miniatura", "CAJA *NEGRA*"),
            "estilo": "cine", "ambiente_forzado": "misterio" if tipo == "accidente" else "aventura"}
    (c / "info.json").write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding="utf-8")
    return slug


def hueco_libre(fijos, fecha, hora):
    """La hora pedida si está libre y falta ≥ 50 min; si no, la siguiente media hora libre (10:00-23:30, si no, mañana)."""
    from datetime import timedelta
    ocupadas = {(f["fecha"], f["hora"]) for f in fijos}
    t = datetime.strptime(f"{fecha} {hora}", "%Y-%m-%d %H:%M").replace(tzinfo=N.ZONA)
    minimo = datetime.now(N.ZONA) + timedelta(minutes=50)
    for _ in range(96):
        if t >= minimo and (t.strftime("%Y-%m-%d"), t.strftime("%H:%M")) not in ocupadas and 10 <= t.hour <= 23:
            return t.strftime("%Y-%m-%d"), t.strftime("%H:%M")
        t += timedelta(minutes=30)
    return t.strftime("%Y-%m-%d"), t.strftime("%H:%M")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rama", required=True)
    ap.add_argument("--shorts", type=int, default=3)
    ap.add_argument("--largos", type=int, default=1)
    ap.add_argument("--horas", default="12:30,15:00,17:30", help="horas de los Shorts")
    ap.add_argument("--hora-largo", default="20:00")
    a = ap.parse_args()
    rama = Path(a.rama)
    hechos_f = rama / "hechos.json"
    hechos = json.loads(hechos_f.read_text(encoding="utf-8")) if hechos_f.exists() else []
    ya = {(h["tema"], h["formato"]) for h in hechos}
    todos = temas(rama)
    if sum((t[1], "vertical") not in ya for t in todos) < 15:
        rellenar_temas(rama, todos, ya)
        todos = temas(rama)
    # alterna accidentes y aviones; cada tema sirve para 1 Short y 1 largo
    pend = {f: [t for t in todos if (t[1], f) not in ya] for f in ("vertical", "horizontal")}
    def orden(xs):  # accidente, avión, accidente, avión…
        acc, avi = [t for t in xs if t[0] == "accidente"], [t for t in xs if t[0] == "avion"]
        mezcla = [x for par in zip(acc, avi) for x in par]
        return mezcla + [t for t in xs if t not in mezcla]
    # se preparan temas de reserva: si uno falla (Gemini saturado, sin artículo…), se usa el siguiente
    trabajos = [(t, "vertical") for t in orden(pend["vertical"])[:a.shorts + 3]] + \
               [(t, "horizontal") for t in [x for x in orden(pend["horizontal"]) if x[0] == "accidente"][:a.largos + 2]]
    hechos_fmt = {"vertical": 0, "horizontal": 0}
    objetivo = {"vertical": a.shorts, "horizontal": a.largos}
    horas = a.horas.split(",")
    cola_f = rama / "cola.json"
    cola = json.loads(cola_f.read_text(encoding="utf-8")) if cola_f.exists() else {"zona": "Europe/Madrid", "limite_diario": 10, "franjas": []}
    fijos = cola.setdefault("fijos", [])
    hoy = datetime.now(N.ZONA).strftime("%Y-%m-%d")
    hechos_ok, k = [], 0
    for (tipo, titulo), formato in trabajos:
        if hechos_fmt[formato] >= objetivo[formato]:
            continue
        titulo_wiki, texto = wikipedia(titulo)
        if not texto:
            N.aviso(f"  (sin artículo de Wikipedia: {titulo})")
            continue
        instr = CORTO if formato == "vertical" else LARGO.format(guia=GUIA[tipo])
        cierre = "Sígueme para más historias de aviación" if formato == "vertical" else \
            "Esto es Caja Negra. Suscríbete para más historias de aviación"
        try:
            pr = PROMPT.format(formato="corto" if formato == "vertical" else "largo", titulo=titulo_wiki, texto=texto,
                               instrucciones=instr, cierre=cierre)
            v = N.gemini(pr) if formato == "vertical" else N.con_largo_minimo(pr, 450)
        except (RuntimeError, SystemExit) as e:
            N.aviso(f"  (Gemini falló en {titulo}: {str(e)[:100]})")
            continue
        slug = montar(v, tipo, formato, titulo_wiki)
        if not slug:
            continue
        r = subprocess.run([sys.executable, "realista.py", "--tema", slug.replace("-", " ")], cwd=AQUI)
        carpeta = "shorts" if formato == "vertical" else "largos"
        mp4 = AQUI / "output" / carpeta / f"{slug}.mp4"
        N.aviso(f"  {'✓' if r.returncode == 0 and mp4.exists() else '✗'} {carpeta}: {v.get('titulo')}")
        if r.returncode or not mp4.exists():
            continue
        (rama / carpeta).mkdir(exist_ok=True)
        for f in mp4.parent.glob(f"{slug}.*"):
            (rama / carpeta / f.name).write_bytes(f.read_bytes())
        hora = a.hora_largo if formato == "horizontal" else horas[min(k, len(horas) - 1)]
        k += formato == "vertical"
        fecha, hora = hueco_libre(fijos, hoy, hora)
        fijos.append({"ruta": f"{carpeta}/{slug}", "fecha": fecha, "hora": hora})
        hechos.append({"t": datetime.now(timezone.utc).isoformat(timespec="minutes"), "tema": titulo, "formato": formato,
                       "slug": slug, "titulo": v.get("titulo", "")})
        hechos_ok.append(v.get("titulo", ""))
        hechos_fmt[formato] += 1
    cola_f.write_text(json.dumps(cola, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    hechos_f.write_text(json.dumps(hechos, ensure_ascii=False, indent=1), encoding="utf-8")
    (rama / "pase_equipo.json").write_text(json.dumps({"t": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "de": "aviacion", "para": "dueño", "texto": f"Caja Negra: {len(hechos_ok)} vídeos: " + " · ".join(t[:35] for t in hechos_ok),
        **({"importante": True, "texto": f"⚠️ Caja Negra: solo {len(hechos_ok)} de {a.shorts + a.largos} vídeos (mira GitHub)"}
           if len(hechos_ok) < a.shorts + a.largos else {})}, ensure_ascii=False), encoding="utf-8")
    N.aviso(f"LISTO: {len(hechos_ok)} vídeos de Caja Negra programados.")


if __name__ == "__main__":
    main()
