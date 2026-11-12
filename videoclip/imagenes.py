"""Imágenes hechas por IA de lo que dice la letra (escenario «historia»).

1. Junta la letra en escenas de unos segundos.
2. Una IA de texto convierte cada frase en la descripción de una imagen (en inglés, que las IAs de imagen
   entienden mejor): «En mi hombro un hada y un cuervo» → «silhouette of a person with a fairy on one shoulder
   and a crow on the other…».
3. Una IA de imagen la dibuja (Pollinations/Flux: gratis y sin clave). Si no responde, se usa SD-Turbo en el
   propio ordenador de GitHub (más lento y algo peor, pero nunca falla por internet).
Guarda las imágenes en <carpeta>/imagenes/ y la lista en escenas.json para reutilizarlas en otras versiones.
"""
import json
import os
import re
import subprocess
import sys
import time
import urllib.parse

import requests

import progreso

ESTILO = ("cinematic music video still, moody dreamy atmosphere, dramatic soft lighting, film grain, "
          "rich colors, highly detailed, vertical 9:16 composition, no text, no letters, no watermark")
PERSONAJE = "the same mysterious young singer, often seen as a dark silhouette or from behind"
INSTRUCCIONES = (
    "Eres director de arte de videoclips. Te paso la letra de una canción en español, frase a frase. "
    "Para CADA frase escribe en INGLÉS la descripción de UNA imagen (máx. 35 palabras) que muestre de forma "
    "literal y visual lo que dice la frase, como un plano de videoclip: quién aparece, qué objetos, dónde y "
    f"con qué luz. El protagonista es siempre {PERSONAJE}. Si la frase es abstracta o emocional, usa una "
    "metáfora visual clara. Nada de texto escrito en la imagen. Responde SOLO con un array JSON de strings, "
    "uno por frase y en el mismo orden, sin explicaciones.")
CABECERAS = {"User-Agent": "mi-servidor-videoclip/1.0"}


def escenas_de_letra(lineas, duracion, min_dur=2.6, max_escenas=14):
    """Junta frases para que cada imagen dure al menos unos segundos."""
    escenas = []
    for l in lineas:
        if escenas and l.inicio - escenas[-1]["inicio"] < min_dur:
            escenas[-1]["texto"] += " / " + l.texto
        else:
            escenas.append({"inicio": round(l.inicio, 2), "texto": l.texto})
    while len(escenas) > max_escenas:  # demasiadas: se juntan las dos más cortas seguidas
        fines = [e["inicio"] for e in escenas[1:]] + [duracion]
        k = min(range(len(escenas) - 1), key=lambda i: fines[i] - escenas[i]["inicio"])
        escenas[k]["texto"] += " / " + escenas.pop(k + 1)["texto"]
    if not escenas:
        escenas = [{"inicio": 0.0, "texto": "a lonely singer under neon lights at night"}]
    escenas[0]["inicio"] = 0.0
    return escenas


def _json_lista(texto, n):
    m = re.search(r"\[.*\]", texto or "", re.S)
    if not m:
        return None
    try:
        lista = json.loads(m.group(0))
    except ValueError:
        return None
    lista = [str(x).strip() for x in lista if str(x).strip()]
    return lista if len(lista) >= n else None


def pedir_descripciones(escenas, titulo=""):
    """Pide a una IA de texto la descripción visual de cada escena. Si no hay IA, usa la frase tal cual."""
    contenido = INSTRUCCIONES + (f"\n\nTítulo: {titulo}" if titulo else "") + "\n\nLetra:\n" + "\n".join(
        f"{i + 1}. {e['texto']}" for i, e in enumerate(escenas))
    intentos = [
        lambda: requests.post("https://text.pollinations.ai/openai", timeout=120, headers=CABECERAS,
                              json={"model": "openai", "messages": [{"role": "user", "content": contenido}],
                                    "seed": 7}).json()["choices"][0]["message"]["content"],
        lambda: requests.post("https://text.pollinations.ai/", timeout=120, headers=CABECERAS,
                              json={"messages": [{"role": "user", "content": contenido}], "seed": 7}).text,
        lambda: requests.get("https://text.pollinations.ai/" + urllib.parse.quote(contenido[:3500]),
                             timeout=120, headers=CABECERAS).text,
    ]
    for n, pedir in enumerate(intentos, 1):
        try:
            lista = _json_lista(pedir(), len(escenas))
            if lista:
                print(f"[imagenes] Descripciones de la IA (intento {n}).", flush=True)
                return lista[:len(escenas)]
        except Exception as e:  # noqa: BLE001
            print(f"[imagenes] La IA de texto no respondió (intento {n}): {e}", flush=True)
        time.sleep(3)
    print("[imagenes] Uso la propia letra como descripción.", flush=True)
    return [f"music video scene that illustrates the Spanish lyric «{e['texto']}», {PERSONAJE}" for e in escenas]


def _pollinations(prompt, ruta, semilla, ancho=864, alto=1536):
    url = ("https://image.pollinations.ai/prompt/" + urllib.parse.quote(f"{prompt}, {ESTILO}")
           + f"?width={ancho}&height={alto}&seed={semilla}&nologo=true&model=flux&enhance=false")
    for intento in range(3):
        try:
            r = requests.get(url, timeout=180, headers=CABECERAS)
            if r.status_code == 200 and r.headers.get("content-type", "").startswith("image") and len(r.content) > 15000:
                with open(ruta, "wb") as f:
                    f.write(r.content)
                return True
            print(f"[imagenes] Pollinations respondió {r.status_code} ({len(r.content)} bytes)", flush=True)
        except Exception as e:  # noqa: BLE001
            print(f"[imagenes] Pollinations falló: {e}", flush=True)
        time.sleep(6 * (intento + 1))
    return False


_sd = {}


def _sd_turbo(prompt, ruta, semilla):
    """Plan B: SD-Turbo en el propio ordenador (CPU). Se instala solo la primera vez que hace falta."""
    try:
        if "pipe" not in _sd:
            import importlib.util
            if importlib.util.find_spec("diffusers") is None:
                subprocess.run([sys.executable, "-m", "pip", "install", "-q", "diffusers", "transformers",
                                "accelerate"], check=True)
            import torch
            from diffusers import AutoPipelineForText2Image
            pipe = AutoPipelineForText2Image.from_pretrained("stabilityai/sd-turbo", torch_dtype=torch.float32)
            pipe.set_progress_bar_config(disable=True)
            _sd["pipe"], _sd["torch"] = pipe, torch
        img = _sd["pipe"](prompt=f"{prompt}, {ESTILO}"[:300], num_inference_steps=2, guidance_scale=0.0,
                          width=512, height=896,
                          generator=_sd["torch"].Generator().manual_seed(int(semilla))).images[0]
        img.save(ruta, quality=90)
        return True
    except Exception as e:  # noqa: BLE001
        print(f"[imagenes] SD-Turbo tampoco pudo: {e}", flush=True)
        return False


def crear(lineas, duracion, carpeta_destino, titulo="", semilla=0):
    """Crea las imágenes. Devuelve la lista de escenas [{inicio, texto, prompt, imagen}] (solo las que salieron)."""
    os.makedirs(carpeta_destino, exist_ok=True)
    escenas = escenas_de_letra(lineas, duracion)
    progreso.informar(56, f"Imaginando {len(escenas)} escenas para tu letra…", forzar=True)
    prompts = pedir_descripciones(escenas, titulo)
    hechas = []
    for i, (e, prompt) in enumerate(zip(escenas, prompts)):
        progreso.informar(57 + 13 * i / len(escenas), f"Pintando la escena {i + 1} de {len(escenas)}…", forzar=True)
        ruta = os.path.join(carpeta_destino, f"{i + 1:02d}.jpg")
        print(f"[imagenes] {i + 1:02d} «{e['texto'][:50]}» → {prompt[:110]}", flush=True)
        ok = _pollinations(prompt, ruta, semilla + i) or _sd_turbo(prompt, ruta, semilla + i)
        if ok:
            hechas.append({**e, "prompt": prompt, "imagen": os.path.basename(ruta)})
    if hechas:
        hechas[0]["inicio"] = 0.0
    with open(os.path.join(carpeta_destino, "escenas.json"), "w", encoding="utf-8") as f:
        json.dump(hechas, f, ensure_ascii=False, indent=1)
    return hechas


def reutilizar(carpeta_origen, carpeta_destino):
    """Copia las imágenes de otra versión de la misma canción (para no volver a pintarlas)."""
    import shutil
    lista = os.path.join(carpeta_origen, "imagenes", "escenas.json")
    if not os.path.exists(lista):
        return None
    escenas = json.load(open(lista, encoding="utf-8"))
    if not escenas:
        return None
    os.makedirs(carpeta_destino, exist_ok=True)
    for e in escenas:
        shutil.copy(os.path.join(carpeta_origen, "imagenes", e["imagen"]), os.path.join(carpeta_destino, e["imagen"]))
    shutil.copy(lista, os.path.join(carpeta_destino, "escenas.json"))
    return escenas
