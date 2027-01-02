#!/usr/bin/env python3
"""Canal 2 «El Mundo en 4 Horas»: cada 4 horas, las noticias más importantes del mundo en Shorts 100 % realistas.

    python youtube/noticias.py --rama rama-noticias [--max 4] [--sin-grabar]

1. Lee Google Noticias (España + Mundo + internacional en inglés) y se queda con lo publicado en las últimas ~4 h.
2. Importancia = cuántos medios cubren la noticia (las «agrupaciones» de Google Noticias) + si sale en varias secciones.
3. Una IA gratuita (Gemini, secreto GOOGLE_AI_KEY) elige las 4 más importantes y variadas, decide si alguna es MUY
   importante (entonces hace un 2.º vídeo con el contexto: «qué significa / por qué importa») y escribe cada guion SOLO
   con lo que dicen los titulares y resúmenes de los medios (nada inventado). Vídeos: 4 normalmente, 5-6 si hay bombazo.
4. Cada escena lleva vídeo REAL de Mixkit (búsqueda en inglés que propone la IA) con el estilo de cine del canal 1.
5. Encola cada vídeo como «fijo» para publicarse enseguida (subir.py lo sube con la hora de publicación).
Todo gratis: GitHub Actions + Google Noticias (RSS) + Gemini (capa gratuita) + Mixkit.
"""
import argparse
import email.utils
import html
import json
import os
import random
import re
import subprocess
import sys
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import mixkit  # noqa: E402

ZONA = ZoneInfo("Europe/Madrid")
FEEDS = {
    "portada_es": "https://news.google.com/rss?hl=es&gl=ES&ceid=ES:es",
    "mundo_es": "https://news.google.com/rss/headlines/section/topic/WORLD?hl=es&gl=ES&ceid=ES:es",
    "mundo_en": "https://news.google.com/rss/headlines/section/topic/WORLD?hl=en-US&gl=US&ceid=US:en",
    "portada_en": "https://news.google.com/rss?hl=en-US&gl=US&ceid=US:en",
}
MODELOS_RESERVA = ("gemini-3.7-flash", "gemini-3-flash", "gemini-2.5-flash", "gemini-2.5-flash-lite")


def modelos(clave):
    """Pregunta a Google qué modelos hay (los nombres cambian cada pocos meses) y ordena: flash más nuevo primero."""
    try:
        r = urllib.request.Request("https://generativelanguage.googleapis.com/v1beta/models?pageSize=200",
                                   headers={"x-goog-api-key": clave})
        ms = json.load(urllib.request.urlopen(r, timeout=30)).get("models", [])
    except Exception as e:
        aviso(f"  (no pude listar los modelos: {e})")
        return list(MODELOS_RESERVA)
    malos = ("image", "tts", "audio", "live", "embedding", "vision", "exp", "preview", "thinking", "robotics", "learnlm", "gemma")
    nombres = [m["name"].split("/")[-1] for m in ms if "generateContent" in m.get("supportedGenerationMethods", [])]
    buenos = [n for n in nombres if n.startswith("gemini") and not any(x in n for x in malos)]

    def nota(n):
        v = re.search(r"gemini-(\d+(?:\.\d+)?)", n)
        ver = float(v.group(1)) if v else 0
        tipo = 0 if "flash" in n and "lite" not in n else 1 if "lite" in n else 2  # flash > flash-lite > pro (cuota)
        return (tipo, -ver, len(n))
    flash = [n for n in sorted(buenos, key=nota) if "lite" not in n and "flash" in n][:4]
    lite = [n for n in sorted(buenos, key=nota) if "lite" in n][:3]
    orden = [x for par in zip(flash, lite + [None] * 4) for x in par if x] + [n for n in lite if n not in flash]  # alterna flash / lite
    orden = list(dict.fromkeys(orden))[:7]
    aviso(f"  modelos Gemini disponibles: {', '.join(orden) or 'ninguno'}")
    return orden or list(MODELOS_RESERVA)
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64)"}


def aviso(*a):
    print(*a, flush=True)


# ------------------------------------------------------------------ 1-2. noticias + importancia
def leer_feed(url):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
            raiz = ET.fromstring(r.read())
    except Exception as e:
        aviso(f"  (no pude leer {url[:60]}…: {e})")
        return []
    items = []
    for it in raiz.iter("item"):
        desc = it.findtext("description") or ""
        titulares = [html.unescape(re.sub("<[^>]+>", "", t)).strip() for t in re.findall(r"<a [^>]*>(.*?)</a>", desc)]
        medios = [html.unescape(m).strip() for m in re.findall(r"<font[^>]*>(.*?)</font>", desc)]
        try:
            fecha = email.utils.parsedate_to_datetime(it.findtext("pubDate"))
        except Exception:
            continue
        titulo = html.unescape(it.findtext("title") or "")
        items.append({"titulo": titulo, "enlace": it.findtext("link"), "fecha": fecha, "fuente": it.findtext("source") or "",
                      "titulares": titulares or [titulo], "medios": sorted(set(medios + [it.findtext("source") or ""]) - {""})})
    return items


def palabras(t):
    return {w for w in re.findall(r"[a-záéíóúñü0-9]{4,}", t.lower())}


def candidatas(horas=4.5):
    ahora = datetime.now(timezone.utc)
    grupos = []
    for seccion, url in FEEDS.items():
        for n in leer_feed(url):
            if ahora - n["fecha"] > timedelta(hours=horas):
                continue
            p = palabras(" ".join(n["titulares"]))
            # misma noticia en otra sección: muchas palabras en común (no solo 3 sueltas, que juntaba noticias distintas)
            g = next((g for g in grupos if len(p & g["p0"]) >= 4 and len(p & g["p0"]) / max(1, min(len(p), len(g["p0"]))) >= 0.35), None)
            if g:
                g["secciones"].add(seccion)
                g["medios"] |= set(n["medios"])
                g["titulares"] += [t for t in n["titulares"] if t not in g["titulares"]]
                g["enlaces"].append(n["enlace"])
            else:
                grupos.append({"titulo": n["titulo"], "titulares": list(n["titulares"]), "medios": set(n["medios"]),
                               "medios_ppal": list(n["medios"]), "secciones": {seccion}, "enlaces": [n["enlace"]], "p0": p,
                               "fecha": n["fecha"]})
    for g in grupos:
        g["importancia"] = len(g["medios"]) + 3 * (len(g["secciones"]) - 1)
    grupos.sort(key=lambda g: -g["importancia"])
    return grupos


# ------------------------------------------------------------------ 3. Gemini elige y escribe
def gemini(prompt):
    clave = os.environ.get("GOOGLE_AI_KEY")
    if not clave:
        sys.exit("Falta el secreto GOOGLE_AI_KEY (web → Studio → «Activar IA gratis para noticias»).")
    cuerpo = json.dumps({"contents": [{"parts": [{"text": prompt}]}],
                         "generationConfig": {"temperature": 0.4, "responseMimeType": "application/json"}}).encode()
    ultimo = None
    mods = modelos(clave)
    muertos = set()
    for ronda in range(5):  # 5 rondas: si Google está saturado (503 por la tarde), espera cada vez más y vuelve a probar
        for m in [x for x in mods if x not in muertos]:
            try:
                r = urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent",
                                           data=cuerpo, headers={"Content-Type": "application/json", "x-goog-api-key": clave})
                texto = json.load(urllib.request.urlopen(r, timeout=180))["candidates"][0]["content"]["parts"][0]["text"]
                res = json.loads(texto)
                if not isinstance(res, dict):  # a veces devuelve una lista suelta: se reintenta
                    raise ValueError(f"respuesta no es un objeto JSON: {type(res).__name__}")
                return res
            except Exception as e:  # cuota agotada, saturado o modelo no disponible: probamos el siguiente
                ultimo = e
                if "404" in str(e):
                    muertos.add(m)  # ese modelo ya no existe: no insistir
                aviso(f"  (intento {ronda + 1}, Gemini {m} falló: {str(e)[:120]})")
        if ronda < 4:
            time.sleep(60 * (ronda + 1))
    raise RuntimeError(str(ultimo))


PROMPT = """Eres el editor de «El Mundo en 4 Horas», un canal de YouTube de noticias en español (Shorts verticales).
Hora actual en España: {hora}. Estas son las noticias de las últimas 4 horas, ordenadas por cuántos medios las cubren
(«importancia»). Para cada una tienes los titulares de varios medios: es TODA la información que puedes usar.

{lista}

Ya publicadas hoy (NO repitas el mismo tema salvo novedad importante): {hechas}

TAREA:
1. Elige las {n} noticias MÁS IMPORTANTES para el mundo (no cotilleos ni deportes salvo algo histórico), variadas
   (no todas del mismo país o tema) y que se entiendan para un público español.
2. Marca "muy_importante": true SOLO si es un hecho excepcional (guerra o alto el fuego, catástrofe con muchas víctimas,
   atentado grave, muerte de un líder mundial, decisión histórica…). Como mucho {max_extra}. Para esas, añade un 2.º vídeo
   de contexto: qué significa, por qué importa o qué puede pasar ahora (sin especular: solo lo que dicen los medios).
3. Escribe cada guion SOLO con datos de los titulares dados. Nada inventado: si no sabes una cifra, no la pongas.
   Tono serio y neutral, frases cortas para leer en voz alta (números en letra si son pequeños). 7-10 escenas, 40-55 s.
   ESTRUCTURA (que no sea solo el dato y corte): 1) GANCHO en la 1.ª frase (pregunta o hecho que sorprende);
   2) MINI HISTORIA: cuéntalo como un relato (dónde, quién, qué momento clave, qué pasó después), solo con lo de los
   titulares; 3) POR QUÉ IMPORTA o qué viene ahora (según los medios); 4) CIERRE con una pregunta al espectador y
   «Esto es El Mundo en 4 Horas». Marca "destello": true en la escena del dato más fuerte (solo una).
4. Para cada escena da una búsqueda EN INGLÉS de 1-3 palabras para encontrar vídeo de stock REAL y genérico que ilustre
   la frase (p. ej. «parliament», «missiles night», «flood rescue», «stock market», «hospital», «protest crowd»,
   «world map», «oil tanker»). Nunca nombres de personas ni marcas. Y un «rotulo» corto en MAYÚSCULAS (2-5 palabras).

Responde SOLO con JSON:
{{"videos": [{{"noticia": <número de la lista>, "muy_importante": false, "tipo": "noticia" | "contexto",
  "slug": "minusculas-con-guiones-max-60", "titulo": "≤70 caracteres, claro, 1 emoji como mucho",
  "descripcion": "2-3 frases con los hechos", "hashtags": ["#noticias", "..."], "miniatura": "2-4 PALABRAS con *una* resaltada",
  "escenas": [{{"texto": "...", "busqueda": "...", "rotulo": "...", "destello": false}}]}}]}}"""


def armar_prompt(grupos, hechas, n=4, max_extra=1):
    lista = "\n".join(f"{i + 1}. [importancia {g['importancia']}, {len(g['medios'])} medios] " + " | ".join(g["titulares"][:6])
                      for i, g in enumerate(grupos[:18]))
    hora = datetime.now(ZONA).strftime("%d/%m/%Y %H:%M")
    return PROMPT.format(hora=hora, lista=lista, hechas="; ".join(hechas[-30:]) or "ninguna", n=n, max_extra=max_extra)


# ------------------------------------------------------------------ 4. vídeo real
def recortar(t, n=28):
    """Rótulo de como mucho n letras, cortado por palabras enteras."""
    t = t.strip()
    return t if len(t) <= n else (t[:n].rsplit(" ", 1)[0] or t[:n])


def palabras_guion(v):
    return sum(len(e.get("texto", "").split()) for e in v.get("escenas", []))


def con_largo_minimo(prompt, minimo, intentos=2):
    """Pide el guion y, si sale corto (Gemini suele quedarse corto en los largos), le pide que lo alargue."""
    v = gemini(prompt)
    for _ in range(intentos):
        n = palabras_guion(v)
        if n >= minimo:
            break
        aviso(f"    (guion corto: {n} palabras; pido que lo alargue a {minimo}+)")
        v2 = gemini(prompt + f"\n\nIMPORTANTE: tu primera versión tenía solo {n} palabras. Escribe la versión COMPLETA con "
                    f"{minimo}-{int(minimo * 1.5)} palabras y {max(18, minimo // 25)}-30 escenas, usando muchos más detalles "
                    "del material (sin inventar nada). Mismo formato JSON.")
        if palabras_guion(v2) > n:
            v = v2
    return v


_CACHE_MIXKIT = {}


def clip_para(busqueda, usados, reserva=("world news", "city night")):
    """Un clip de Mixkit para la escena. Si no queda ninguno sin usar, repite uno (mejor repetir plano que perder la frase)."""
    vistos = []
    for q in (busqueda, " ".join(busqueda.split()[:1]), *reserva):
        if q not in _CACHE_MIXKIT:
            try:
                _CACHE_MIXKIT[q] = mixkit.buscar(q, maximo=8)[1]
            except Exception:
                _CACHE_MIXKIT[q] = []
        clips = _CACHE_MIXKIT[q]
        vistos += clips
        libres = [c for c in clips if c[0] not in usados]
        if libres:
            c = random.choice(libres[:4])
            usados.add(c[0])
            return c[2]
    return random.choice(vistos)[2] if vistos else None


def montar(v, grupo, carpeta_palitos, formato="vertical", titulo_cine=None):
    base = re.sub(r"[^a-z0-9-]+", "-", v["slug"].lower()).strip("-") or "noticia"
    # 60 caracteres EN TOTAL (como hace realista.py con el tema): si no, la carpeta no se encuentra
    slug = f"{datetime.now(ZONA):%m%d-%H}-{base}"[:60].rstrip("-")
    c = carpeta_palitos / slug
    c.mkdir(parents=True, exist_ok=True)
    usados, escenas = set(), []
    for i, e in enumerate(v["escenas"]):
        url = clip_para(e.get("busqueda", "news"), usados)
        if not url:
            continue
        clip = {"tipo": "video", "url": url, "desde": 1, "velocidad": 0.85}
        if e.get("rotulo"):
            clip["rotulo"] = recortar(e["rotulo"])
            clip["rotulo_color"] = "0xc8102e"  # rojo informativo
        if i in (0, len(v["escenas"]) - 1):
            clip["fundido"] = True
        if e.get("destello"):
            clip["destello"] = True
        escenas.append({"texto": e["texto"], "clip": clip})
    if not escenas:  # sin ningún clip real: no se puede grabar, mejor saltarla que romper la tanda
        return None
    guion = {"formato": formato, "cine": True, "titulo": titulo_cine or ("Última hora" if v.get("tipo") != "contexto" else "Contexto"),
             "creditos": "Imágenes de archivo: Mixkit (licencia gratuita). No son imágenes de los hechos.", "escenas": escenas}
    (c / "guion_real.json").write_text(json.dumps(guion, ensure_ascii=False, indent=1), encoding="utf-8")
    medios = grupo.get("medios_ppal", [])[:5]  # solo los medios de ESA noticia (los de su agrupación en Google Noticias)
    info = {"carpeta": "noticias", "tema": slug.replace("-", " "), "titulo": v["titulo"][:70],
            "descripcion": v["descripcion"] + (" Según " + ", ".join(medios) + "." if medios else "") +
            " Imágenes de archivo (Mixkit): no son imágenes reales de los hechos.",
            "fuentes": [f"Google Noticias – {t}" for t in grupo["titulares"][:3]] + [u for u in grupo["enlaces"][:2] if u],
            "hashtags": (v.get("hashtags") or ["#noticias", "#ultimahora"])[:5], "miniatura": v.get("miniatura", "ÚLTIMA *HORA*"),
            "estilo": "noticias", "ambiente_forzado": "misterio"}
    (c / "info.json").write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding="utf-8")
    return slug


# ------------------------------------------------------------------ 5. encolar
def extra_gta(rama):
    """Vídeo extra de GTA VI: 1 por tanda, solo en las 3 primeras tandas (youtube/canal2/extras_gta.json)."""
    f = AQUI / "canal2" / "extras_gta.json"
    c = rama / "extras_gta_hechos.json"
    if not f.exists():
        return None
    n = json.loads(c.read_text(encoding="utf-8"))["n"] if c.exists() else 0
    lista = json.loads(f.read_text(encoding="utf-8"))
    return (n, lista[n]) if n < len(lista) else None


def encolar(rama, slugs, carpeta="shorts", hora_fija=None, desde_min=15):
    cola_f = rama / "cola.json"
    cola = json.loads(cola_f.read_text(encoding="utf-8")) if cola_f.exists() else {}
    cola.setdefault("zona", "Europe/Madrid")
    cola.setdefault("limite_diario", 10)
    cola.setdefault("franjas", [])
    fijos = cola.setdefault("fijos", [])
    # noticias que llevan más de 8 h esperando (por el tope diario): ya están viejas → fuera de la cola y del disco
    pub_f = rama / "publicados.json"
    ya = {x["ruta"] for x in json.loads(pub_f.read_text(encoding="utf-8"))} if pub_f.exists() else set()
    limite = datetime.now(ZONA) - timedelta(hours=8)
    for f in [f for f in fijos if f.get("ahora") and f["ruta"] not in ya]:
        try:
            cuando = datetime.strptime(f"{f['fecha']} {f['hora']}", "%Y-%m-%d %H:%M").replace(tzinfo=ZONA)
        except ValueError:
            continue
        if cuando < limite:
            fijos.remove(f)
            for x in (rama / f["ruta"]).parent.glob(Path(f["ruta"]).name + ".*"):
                x.unlink()
            aviso(f"    (descartada por vieja, sin subir: {f['ruta']})")
    hora = datetime.now(ZONA) + timedelta(minutes=desde_min)
    for i, s in enumerate(slugs):
        mp4 = AQUI / "output" / carpeta / f"{s}.mp4"
        if not mp4.exists():
            continue
        destino = rama / carpeta
        destino.mkdir(exist_ok=True)
        for f in mp4.parent.glob(f"{s}.*"):
            (destino / f.name).write_bytes(f.read_bytes())
        t = hora + timedelta(minutes=20 * i)  # escalonados para que no salgan todos a la vez
        if hora_fija:  # p. ej. el resumen semanal: domingo a las 20:00
            fijos.append({"ruta": f"{carpeta}/{s}", "fecha": datetime.now(ZONA).strftime("%Y-%m-%d"), "hora": hora_fija})
        else:
            fijos.append({"ruta": f"{carpeta}/{s}", "fecha": t.strftime("%Y-%m-%d"), "hora": t.strftime("%H:%M"), "ahora": True})
    cola_f.write_text(json.dumps(cola, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


# ------------------------------------------------------------------ largos de cada tanda (1, o 2 si hay bombazo)
PROMPT_LARGO = """Eres el editor de «El Mundo en 4 Horas» (noticias en español). Hora en España: {hora}. Escribe UN vídeo
LARGO horizontal de 2 a 5 minutos (300-650 palabras, 14-28 escenas). Tipo: {tipo}.

{material}

Reglas: SOLO datos que aparezcan en estos titulares (nada inventado ni especulaciones; si algo no está claro, no lo digas).
Tono serio y neutral, frases cortas para leer en voz alta. Empieza con un gancho fuerte. Cierra con «Esto es El Mundo en
4 Horas. Suscríbete para no perderte nada». Para cada escena: búsqueda EN INGLÉS de 1-3 palabras para vídeo de stock real
y genérico (sin personas ni marcas concretas) y un «rotulo» corto en MAYÚSCULAS (2-5 palabras).

Responde SOLO con JSON:
{{"slug": "minusculas-con-guiones", "titulo": "≤70 caracteres, 1 emoji como mucho", "descripcion": "3-4 frases con los hechos",
  "hashtags": ["#noticias", "..."], "miniatura": "2-4 PALABRAS con *una* resaltada",
  "escenas": [{{"texto": "...", "busqueda": "...", "rotulo": "..."}}]}}"""


def largos(grupos, videos):
    """Largos horizontales de la tanda: siempre el resumen de las últimas 4 horas; y, si hay una noticia muy importante,
    otro a fondo sobre ella. Devuelve los slugs grabados."""
    hora = datetime.now(ZONA).strftime("%d/%m/%Y %H:%M")
    pedidos = [("«Las noticias de las últimas 4 horas»: las 5-8 más importantes, de más a menos importante",
                "\n".join(f"{i + 1}. [{len(g['medios'])} medios] " + " | ".join(g["titulares"][:5]) for i, g in enumerate(grupos[:10])),
                {"titulares": [g["titulo"] for g in grupos[:3]], "enlaces": [], "medios_ppal": []}, "Últimas 4 horas")]
    gordo = next((v for v in videos if v.get("muy_importante")), None)
    if gordo:
        g = grupos[max(0, min(len(grupos) - 1, int(gordo.get("noticia", 1)) - 1))]
        relacionados = [x for x in grupos if x is not g and len(palabras(" ".join(x["titulares"])) & g["p0"]) >= 3][:3]
        material = "Noticia principal (titulares de varios medios):\n" + "\n".join("- " + t for t in g["titulares"][:10]) + \
            ("\nRelacionadas:\n" + "\n".join("- " + t for x in relacionados for t in x["titulares"][:3]) if relacionados else "")
        pedidos.append(("«A fondo»: explica bien esta noticia muy importante (qué ha pasado, contexto que den los medios, "
                        "reacciones y qué se sabe ahora)", material, g, "A fondo"))
    hechos = []
    for tipo, material, grupo, cabecera in pedidos:
        try:
            v = con_largo_minimo(PROMPT_LARGO.format(hora=hora, tipo=tipo, material=material), 380)
        except (RuntimeError, SystemExit) as e:
            aviso(f"    (largo «{cabecera}» sin guion: {str(e)[:100]})")
            continue
        v["slug"] = "largo-" + re.sub(r"[^a-z0-9-]+", "-", v.get("slug", cabecera).lower()).strip("-")
        slug = montar(v, grupo, AQUI / "palitos", formato="horizontal", titulo_cine=cabecera)
        if not slug:
            continue
        r = subprocess.run([sys.executable, "realista.py", "--tema", slug.replace("-", " ")], cwd=AQUI)
        aviso(f"    largo «{v.get('titulo', '')[:60]}»: {'ok' if r.returncode == 0 else 'fallo'}")
        if r.returncode == 0:
            hechos.append((slug, v.get("titulo", "")))
    return hechos


# ------------------------------------------------------------------ resumen semanal (cada domingo, 20:00)
PROMPT_SEMANA = """Eres el editor de «El Mundo en 4 Horas» (noticias en español). Hoy es domingo {hoy}. Esta semana el canal
contó estas noticias (título · resumen). Es TODA la información que puedes usar:

{lista}

Escribe UN vídeo largo horizontal «Resumen de la semana»: las 6-8 noticias más importantes de la semana, de la más a la
menos importante, agrupando las que son del mismo tema. 2 a 5 minutos (400-700 palabras en total), 18-30 escenas.
Tono serio y neutral, frases cortas para leer en voz alta. Nada inventado ni especulaciones. Empieza con un gancho
(«Esta semana…»), cierra con «Esto ha sido el resumen de la semana de El Mundo en 4 Horas. Nos vemos el domingo que viene».
Para cada escena: búsqueda EN INGLÉS de 1-3 palabras para vídeo de stock real y genérico (sin nombres de personas ni
marcas) y un «rotulo» corto en MAYÚSCULAS (2-5 palabras; en la primera escena de cada noticia, el tema).

Responde SOLO con JSON:
{{"slug": "resumen-semana-...", "titulo": "≤70 caracteres, 1 emoji como mucho", "descripcion": "3-4 frases con las noticias",
  "hashtags": ["#noticias", "#resumensemanal", "..."], "miniatura": "2-4 PALABRAS con *una* resaltada",
  "escenas": [{{"texto": "...", "busqueda": "...", "rotulo": "..."}}]}}"""


def semanal(rama):
    hechas = json.loads((rama / "hechas.json").read_text(encoding="utf-8")) if (rama / "hechas.json").exists() else []
    hace7 = datetime.now(timezone.utc) - timedelta(days=7)
    semana = [h for h in hechas if datetime.fromisoformat(h["t"]) >= hace7 and not h.get("slug", "").startswith("resumen")]
    filas = []
    for h in semana:
        meta = rama / "shorts" / f"{h.get('slug', '')}.json"
        d = json.loads(meta.read_text(encoding="utf-8")).get("descripcion", "") if meta.exists() else ""
        filas.append(f"- {h['titulo']} · {d[:300]}")
    aviso(f"Resumen semanal con {len(filas)} noticias de la semana")
    if len(filas) < 3:
        aviso("Muy pocas noticias esta semana: no hay resumen.")
        return
    v = gemini(PROMPT_SEMANA.format(hoy=datetime.now(ZONA).strftime("%d/%m/%Y"), lista="\n".join(filas[-60:])))
    v["slug"] = "resumen-" + re.sub(r"[^a-z0-9-]+", "-", v.get("slug", "semana").lower()).strip("-")
    grupo = {"titulares": [h["titulo"] for h in semana[:3]], "enlaces": [], "medios_ppal": []}
    slug = montar(v, grupo, AQUI / "palitos", formato="horizontal", titulo_cine="Resumen de la semana")
    if not slug:
        return
    info_f = AQUI / "palitos" / slug / "info.json"
    info = json.loads(info_f.read_text(encoding="utf-8"))
    info["fuentes"] = ["Noticias de la semana publicadas en el canal (cada una cita sus medios)"]
    info_f.write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding="utf-8")
    r = subprocess.run([sys.executable, "realista.py", "--tema", slug.replace("-", " ")], cwd=AQUI)
    if r.returncode:
        return
    encolar(rama, [slug], carpeta="largos", hora_fija="20:00")
    hechas.append({"t": datetime.now(timezone.utc).isoformat(timespec="minutes"), "titulo": v["titulo"], "slug": slug})
    (rama / "hechas.json").write_text(json.dumps(hechas[-200:], ensure_ascii=False, indent=1), encoding="utf-8")
    (rama / "pase_equipo.json").write_text(json.dumps({"t": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "de": "noticias", "para": "dueño", "texto": f"Resumen de la semana listo para las 20:00: {v['titulo'][:60]}"},
        ensure_ascii=False), encoding="utf-8")
    aviso(f"LISTO: resumen semanal «{v['titulo']}» para hoy a las 20:00.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rama", required=True, help="carpeta con la rama «noticias» descargada")
    ap.add_argument("--max", type=int, default=4)
    ap.add_argument("--sin-grabar", action="store_true", help="solo elegir y escribir (para probar)")
    ap.add_argument("--semanal", action="store_true", help="vídeo largo con el resumen de la semana (domingos, 20:00)")
    a = ap.parse_args()
    rama = Path(a.rama)
    if a.semanal:
        return semanal(rama)
    hechas_f = rama / "hechas.json"
    hechas = json.loads(hechas_f.read_text(encoding="utf-8")) if hechas_f.exists() else []
    aviso("1/4 Leyendo Google Noticias…")
    grupos = candidatas()
    aviso(f"    {len(grupos)} noticias en las últimas 4 h; las 5 primeras:")
    for g in grupos[:5]:
        aviso(f"    · [{g['importancia']}] {g['titulo'][:90]}")
    if not grupos:
        return
    aviso("2/4 La IA elige y escribe…")
    prompt = armar_prompt(grupos, [h["titulo"] for h in hechas], n=a.max)
    guion_f, pendiente_f = rama / "guiones_claude.json", rama / "pendiente.json"
    try:
        res = gemini(prompt)
        pendiente_f.unlink(missing_ok=True)
    except RuntimeError as e:
        aviso(f"Gemini no respondió tras 3 intentos: {str(e)[:150]}")
        if guion_f.exists():  # los escribió Claude (tarea programada) a partir del pendiente
            res = json.loads(guion_f.read_text(encoding="utf-8"))
            aviso("Usando los guiones escritos por Claude.")
            guion_f.unlink()
        else:  # sin guiones: los deja pendientes para que Claude los escriba en la próxima hora
            pendiente_f.write_text(json.dumps({"t": datetime.now(timezone.utc).isoformat(timespec="minutes"),
                                               "prompt": prompt}, ensure_ascii=False), encoding="utf-8")
            aviso("Guiones pendientes: los escribe Claude en la próxima ejecución.")
            return
    videos = res.get("videos", [])[: a.max + 2]
    for v in videos:
        aviso(f"    {'🔴' if v.get('muy_importante') else '·'} {v.get('tipo')}: {v.get('titulo')}")
    aviso("3/4 Montando con vídeo real…")
    slugs = []
    for v in videos:
        g = grupos[max(0, min(len(grupos) - 1, int(v.get("noticia", 1)) - 1))]
        slug = montar(v, g, AQUI / "palitos")
        if not slug:
            aviso(f"    (saltada, sin clips reales: {v.get('titulo', '')[:60]})")
            continue
        if a.sin_grabar:
            slugs.append(slug)
            continue
        r = subprocess.run([sys.executable, "realista.py", "--tema", slug.replace("-", " ")], cwd=AQUI)
        if r.returncode == 0:
            slugs.append(slug)
        hechas.append({"t": datetime.now(timezone.utc).isoformat(timespec="minutes"), "titulo": v["titulo"], "slug": slug})
    if a.sin_grabar:
        aviso("Guiones escritos (sin grabar):", ", ".join(slugs))
        return
    ex = None if a.sin_grabar else extra_gta(rama)
    if ex:  # vídeo extra de GTA VI (solo en las 3 primeras tandas)
        n, v = ex
        g = {"medios_ppal": [], "titulares": [], "enlaces": v.get("fuentes", [])[:2]}
        slug = montar(v, g, AQUI / "palitos", titulo_cine=v.get("cabecera"))
        r = subprocess.run([sys.executable, "realista.py", "--tema", slug.replace("-", " ")], cwd=AQUI)
        if r.returncode == 0:
            slugs.append(slug)
            (rama / "extras_gta_hechos.json").write_text(json.dumps({"n": n + 1}), encoding="utf-8")
        aviso(f"Extra GTA VI {n + 1}: {'ok' if r.returncode == 0 else 'fallo'}")
    aviso("3b/4 Vídeos largos (2-5 min)…")
    hechos_largos = largos(grupos, videos)
    aviso("4/4 Encolando…")
    encolar(rama, [x[0] for x in hechos_largos], carpeta="largos", desde_min=25)  # los largos, entre los Shorts
    encolar(rama, slugs)
    for slug, titulo in hechos_largos:
        hechas.append({"t": datetime.now(timezone.utc).isoformat(timespec="minutes"), "titulo": titulo, "slug": slug})
    hechas_f.write_text(json.dumps(hechas[-200:], ensure_ascii=False, indent=1), encoding="utf-8")
    (rama / "registro.json").exists() or (rama / "registro.json").write_text("[]", encoding="utf-8")
    reg = json.loads((rama / "registro.json").read_text(encoding="utf-8"))
    reg.append({"t": datetime.now(timezone.utc).isoformat(timespec="seconds"), "tipo": "cola", "ruta": None,
                "texto": f"Noticias: {len(slugs)} vídeos nuevos ({', '.join(v['titulo'][:40] for v in videos[:6])})"})
    (rama / "registro.json").write_text(json.dumps(reg[-500:], ensure_ascii=False, indent=1), encoding="utf-8")
    (rama / "pase_equipo.json").write_text(json.dumps({"t": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "de": "noticias", "para": "dueño", "texto": f"{len(slugs)} Shorts + {len(hechos_largos)} largos: " + " · ".join(v["titulo"][:38] for v in videos[:6]),
        **({"importante": True, "texto": f"⚠️ Solo salieron {len(slugs)} de {len(videos)} vídeos: mira el registro en GitHub (Noticias)"}
           if len(slugs) < len(videos) else {})},
        ensure_ascii=False), encoding="utf-8")  # el flujo lo añade a la conversación del equipo (rama «videos»)
    aviso(f"LISTO: {len(slugs)} vídeos de noticias en cola.")


if __name__ == "__main__":
    main()
