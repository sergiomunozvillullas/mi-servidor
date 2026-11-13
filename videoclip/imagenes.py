"""Imágenes hechas por IA de lo que dice la letra (escenario «historia»).

1. Junta la letra en escenas de unos segundos.
2. Una IA de texto convierte cada frase en la descripción de una imagen (en inglés, que las IAs de imagen
   entienden mejor): «En mi hombro un hada y un cuervo» → «a dark silhouette of a singer with a glowing fairy
   on one shoulder and a black crow on the other…».
      · Con HF_TOKEN (Hugging Face, gratis): una IA grande (Qwen 72B) por internet.
      · Sin clave: una IA pequeña (Qwen 2.5 1.5B) que corre en el propio ordenador de GitHub.
3. Una IA de imagen la pinta:
      · Con HF_TOKEN: FLUX.1-schnell (muy buena calidad, sin marca de agua, rápida).
      · Sin clave: Pollinations (gratis, con esperas entre imagen e imagen; se recorta su marca de agua).
      · Si nada responde: SD-Turbo en el propio ordenador de GitHub (más lento, pero nunca falla).
Guarda las imágenes en <carpeta>/imagenes/ y la lista en escenas.json para reutilizarlas en otras versiones.
"""
import importlib.util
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
          "rich colors, highly detailed, vertical composition, no text, no letters, no watermark")
PERSONAJE = "a mysterious young singer, often seen as a dark silhouette or from behind"
SISTEMA = (
    "You are the art director of a music video. You receive lines of a Spanish song. For each line, write ONE "
    "image description in English (max 35 words) that shows LITERALLY and visually what the line says: who "
    f"appears, which objects, where, and the light. The protagonist is always {PERSONAJE}. If the line is "
    "slang, vulgar or abstract, use a tasteful, clear visual metaphor instead. Never put written text in the "
    "image. Write only the description, nothing else.")
EJEMPLO = ("En mi hombro un hada y un cuervo",
           "a dark silhouette of a young singer seen from behind, a tiny glowing fairy sitting on the left shoulder "
           "and a black crow perched on the right shoulder, misty night street, neon backlight")
HF = "https://router.huggingface.co"
CABECERAS = {"User-Agent": "mi-servidor-videoclip/1.0"}


def escenas_de_letra(lineas, duracion, min_dur=3.4, max_escenas=11):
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


# --------------------------------------------------------------------------------------------
# 1) Descripciones
# --------------------------------------------------------------------------------------------

def _limpiar(texto):
    texto = re.sub(r"^\s*(\d+[.)]|[-*•])\s*", "", (texto or "").strip().split("\n")[0])
    return texto.strip(" \"'«»")[:400]


def _desc_hf(escenas):
    token = os.environ.get("HF_TOKEN")
    if not token:
        return None
    lista = "\n".join(f"{i + 1}. {e['texto']}" for i, e in enumerate(escenas))
    r = requests.post(f"{HF}/v1/chat/completions", timeout=120, headers={"Authorization": f"Bearer {token}"}, json={
        "model": "Qwen/Qwen2.5-72B-Instruct", "max_tokens": 2000, "temperature": 0.4,
        "messages": [{"role": "system", "content": SISTEMA + " Answer ONLY with a JSON array of strings, one per line."},
                     {"role": "user", "content": f"1. {EJEMPLO[0]}"},
                     {"role": "assistant", "content": json.dumps([EJEMPLO[1]])},
                     {"role": "user", "content": lista}]})
    contenido = r.json()["choices"][0]["message"]["content"]
    m = re.search(r"\[.*\]", contenido, re.S)
    lista = [_limpiar(x) for x in json.loads(m.group(0))] if m else []
    return lista if len(lista) >= len(escenas) else None


def _asegurar(*paquetes):
    faltan = [p for p in paquetes if importlib.util.find_spec(p) is None]
    if faltan:
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", *faltan], check=True)


def _desc_local(escenas):
    """IA pequeña (Qwen 2.5, 1.5B) en el propio ordenador: tarda ~1-2 min, sin internet ni claves."""
    _asegurar("transformers", "accelerate")
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer
    torch.set_num_threads(os.cpu_count() or 4)
    nombre = "Qwen/Qwen2.5-1.5B-Instruct"
    tok = AutoTokenizer.from_pretrained(nombre)
    modelo = AutoModelForCausalLM.from_pretrained(nombre, dtype=torch.float32)
    salida = []
    for i, e in enumerate(escenas):
        progreso.informar(56 + 3 * i / len(escenas), f"Imaginando la escena {i + 1}…")
        mensajes = [{"role": "system", "content": SISTEMA},
                    {"role": "user", "content": EJEMPLO[0]}, {"role": "assistant", "content": EJEMPLO[1]},
                    {"role": "user", "content": e["texto"].replace(" / ", ". ")}]
        entrada = tok.apply_chat_template(mensajes, add_generation_prompt=True, return_tensors="pt",
                                          return_dict=True)
        largo = entrada["input_ids"].shape[1]
        with torch.no_grad():
            gen = modelo.generate(**entrada, max_new_tokens=70, do_sample=False, repetition_penalty=1.1,
                                  pad_token_id=tok.eos_token_id)
        salida.append(_limpiar(tok.decode(gen[0][largo:], skip_special_tokens=True)))
    del modelo
    return salida


def pedir_descripciones(escenas, titulo=""):
    """Descripción visual de cada escena. Si ninguna IA responde, se usa la propia frase."""
    for nombre, pedir in (("Hugging Face (Qwen 72B)", _desc_hf), ("Qwen 2.5 en local", _desc_local)):
        try:
            lista = pedir(escenas)
            if lista and all(lista[:len(escenas)]):
                print(f"[imagenes] Descripciones hechas con {nombre}.", flush=True)
                return lista[:len(escenas)]
        except Exception as e:  # noqa: BLE001
            print(f"[imagenes] {nombre} no pudo: {e}", flush=True)
    print("[imagenes] Uso la propia letra como descripción.", flush=True)
    return [f"music video scene that illustrates the Spanish lyric «{e['texto']}», {PERSONAJE}" for e in escenas]


# --------------------------------------------------------------------------------------------
# 2) Imágenes
# --------------------------------------------------------------------------------------------

def _es_imagen(r):
    return r.status_code == 200 and r.headers.get("content-type", "").startswith("image") and len(r.content) > 15000


def _flux_hf(prompt, ruta, semilla, estilo=ESTILO, ancho=768, alto=1344):
    token = os.environ.get("HF_TOKEN")
    if not token:
        return False
    for intento in range(3):
        try:
            r = requests.post(f"{HF}/hf-inference/models/black-forest-labs/FLUX.1-schnell", timeout=180,
                              headers={"Authorization": f"Bearer {token}", "Accept": "image/jpeg"},
                              json={"inputs": f"{prompt}, {estilo}",
                                    "parameters": {"width": ancho, "height": alto, "num_inference_steps": 4,
                                                   "seed": int(semilla)}})
            if _es_imagen(r):
                with open(ruta, "wb") as f:
                    f.write(r.content)
                return True
            print(f"[imagenes] FLUX (Hugging Face) respondió {r.status_code}: {r.text[:160]}", flush=True)
            if r.status_code in (401, 402, 403):
                return False
        except Exception as e:  # noqa: BLE001
            print(f"[imagenes] FLUX falló: {e}", flush=True)
        time.sleep(10 * (intento + 1))
    return False


_ultima_pollinations = [0.0]


def _pollinations(prompt, ruta, semilla, estilo=ESTILO, ancho=720, alto=1280):
    """Gratis y sin clave, pero sin cuenta solo deja una imagen cada cierto tiempo: se espera lo necesario."""
    url = ("https://image.pollinations.ai/prompt/" + urllib.parse.quote(f"{prompt}, {estilo}")
           + f"?width={ancho}&height={alto}&seed={semilla}&nologo=true&model=flux&referrer=mi-servidor")
    for espera in (0, 35, 55, 75):
        hueco = 38 - (time.time() - _ultima_pollinations[0])  # pausa mínima (con menos responde 402)
        time.sleep(max(espera, hueco, 0))
        try:
            r = requests.get(url, timeout=180, headers=CABECERAS)
            _ultima_pollinations[0] = time.time()
            if _es_imagen(r):
                with open(ruta, "wb") as f:
                    f.write(r.content)
                _quitar_marca(ruta)
                return True
            print(f"[imagenes] Pollinations respondió {r.status_code}; espero y repito", flush=True)
        except Exception as e:  # noqa: BLE001
            print(f"[imagenes] Pollinations falló: {e}", flush=True)
    return False


def _quitar_marca(ruta):
    """Pollinations pone «pollinations.ai» abajo a la derecha: se recorta esa franja."""
    from PIL import Image
    img = Image.open(ruta).convert("RGB")
    w, h = img.size
    img.crop((0, 0, w, int(h * 0.94))).save(ruta, quality=92)


_sd = {}


def _sd_turbo(prompt, ruta, semilla, estilo=ESTILO, ancho=512, alto=896):
    """Plan B: SD-Turbo en el propio ordenador (CPU). Lento, pero no depende de internet."""
    try:
        if "pipe" not in _sd:
            _asegurar("diffusers", "transformers", "accelerate")
            import torch
            from diffusers import AutoPipelineForText2Image
            torch.set_num_threads(os.cpu_count() or 4)
            pipe = AutoPipelineForText2Image.from_pretrained("stabilityai/sd-turbo", torch_dtype=torch.float32)
            pipe.set_progress_bar_config(disable=True)
            _sd["pipe"], _sd["torch"] = pipe, torch
        img = _sd["pipe"](prompt=f"{prompt}, {estilo}"[:300], num_inference_steps=2, guidance_scale=0.0,
                          width=ancho, height=alto,
                          generator=_sd["torch"].Generator().manual_seed(int(semilla))).images[0]
        img.save(ruta, quality=90)
        return True
    except Exception as e:  # noqa: BLE001
        print(f"[imagenes] SD-Turbo tampoco pudo: {e}", flush=True)
        return False


def crear(lineas, duracion, carpeta_destino, titulo="", semilla=0):
    """Crea las imágenes. Devuelve la lista de escenas [{inicio, texto, prompt, imagen, ia}] (solo las que salieron)."""
    os.makedirs(carpeta_destino, exist_ok=True)
    escenas = escenas_de_letra(lineas, duracion)
    progreso.informar(56, f"Imaginando {len(escenas)} escenas para tu letra…", forzar=True)
    prompts = pedir_descripciones(escenas, titulo)
    hechas = []
    for i, (e, prompt) in enumerate(zip(escenas, prompts)):
        progreso.informar(59 + 11 * i / len(escenas), f"Pintando la escena {i + 1} de {len(escenas)}…", forzar=True)
        ruta = os.path.join(carpeta_destino, f"{i + 1:02d}.jpg")
        print(f"[imagenes] {i + 1:02d} «{e['texto'][:50]}» → {prompt[:140]}", flush=True)
        for ia, pintar in (("flux", _flux_hf), ("pollinations", _pollinations), ("sd-turbo", _sd_turbo)):
            if pintar(prompt, ruta, semilla + i):
                hechas.append({**e, "prompt": prompt, "imagen": os.path.basename(ruta), "ia": ia})
                print(f"[imagenes]    pintada con {ia}", flush=True)
                break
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
        prof = os.path.splitext(e["imagen"])[0] + ".prof.png"  # su profundidad (si ya se calculó)
        if os.path.exists(os.path.join(carpeta_origen, "imagenes", prof)):
            shutil.copy(os.path.join(carpeta_origen, "imagenes", prof), os.path.join(carpeta_destino, prof))
    shutil.copy(lista, os.path.join(carpeta_destino, "escenas.json"))
    return escenas
