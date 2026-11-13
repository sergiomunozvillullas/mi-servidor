"""Objetos 3D creados por IA a partir de lo que dice la letra (escenario «mundo3d»).

Nada de listas de palabras fijas: para cada frase
  1. Una IA de texto lee la letra y decide QUÉ aparece y CÓMO se mueve:
       «En mi hombro un hada y un cuervo» → «a black crow» · vuela · 3
       «Me ahogo en tu recuerdo»          → «a glowing jellyfish» · flota · 2   (metáfora visual)
  2. Una IA de imagen pinta ese objeto solo, en el centro, sobre fondo negro.
  3. La IA de profundidad (Depth Anything) calcula su volumen; con eso se recorta del fondo y se le da relieve.
  4. Al hacer el vídeo, tresde.Figura lo mueve en 3D (gira con perspectiva, vuela, cae, flota…).
Se guarda en <carpeta>/objetos/ (objetos.json + NN.png con transparencia + NN.prof.png) para reutilizarlo.
"""
import json
import os
import re
import shutil

import numpy as np
from PIL import Image

import imagenes
import progreso

MOVIMIENTOS = ["vuela", "flota", "cae", "sube", "gira", "late", "aparece"]
MAX_OBJETOS = 6
ESTILO_OBJ = ("single isolated object centered, whole object visible with space around it, nothing else, 3d render, "
              "octane, glossy, soft studio light, colorful rim light, plain dark background, no text, no watermark")

SISTEMA = (
    "You direct the 3D animations of a music video. You receive lines of a Spanish song. For EACH line choose ONE "
    "concrete thing that can be shown as a single 3D object floating on screen and that represents literally what "
    "the line talks about (an animal, an object, a plant, an element...). If the line is abstract, vulgar or slang, "
    "choose a beautiful visual metaphor (e.g. sadness -> a cracked glass heart, money -> a stack of gold coins, "
    "time -> a vintage pocket watch). Never choose a person or a body part, never text. Also choose how it moves: "
    + ", ".join(MOVIMIENTOS) + " (vuela = flies across the screen, flota = floats, cae = falls, sube = rises, "
    "gira = spins, late = pulses with the beat, aparece = comes from far away) and how many copies (1-5; "
    "birds, petals, coins or butterflies look good in groups).")
EJEMPLO_ENTRADA = ["En mi hombro un hada y un cuervo", "Ya no me quedan lágrimas", "Brindo por ti con champán"]
EJEMPLO_SALIDA = [{"objeto": "a black crow with spread wings", "mov": "vuela", "n": 3},
                  {"objeto": "a single crystal teardrop", "mov": "cae", "n": 4},
                  {"objeto": "a champagne glass with bubbles", "mov": "gira", "n": 1}]


def _normalizar(x):
    if not isinstance(x, dict):
        return None
    obj = re.sub(r"\s+", " ", str(x.get("objeto") or x.get("object") or "")).strip(" .\"'")[:80]
    if not obj or re.search(r"\b(text|texts|word|words|letter|letters|sign|logo|message|note|book cover)\b", obj, re.I):
        return None  # nada de letras pintadas por la IA (salen garabatos)
    mov = str(x.get("mov") or x.get("movimiento") or "flota").lower().strip()
    mov = mov if mov in MOVIMIENTOS else "flota"
    try:
        n = max(1, min(5, int(x.get("n") or x.get("cantidad") or 1)))
    except (TypeError, ValueError):
        n = 1
    return {"objeto": obj, "mov": mov, "n": n}


def _plan_hf(textos):
    token = os.environ.get("HF_TOKEN")
    if not token:
        return None
    lista = "\n".join(f"{i + 1}. {t}" for i, t in enumerate(textos))
    ej = "\n".join(f"{i + 1}. {t}" for i, t in enumerate(EJEMPLO_ENTRADA))
    r = imagenes.requests.post(
        f"{imagenes.HF}/v1/chat/completions", timeout=120, headers={"Authorization": f"Bearer {token}"}, json={
            "model": "Qwen/Qwen2.5-72B-Instruct", "max_tokens": 2500, "temperature": 0.5,
            "messages": [{"role": "system", "content": SISTEMA + ' Answer ONLY with a JSON array with one object '
                          '{"objeto": "...in English...", "mov": "...", "n": 1} per line, in the same order.'},
                         {"role": "user", "content": ej},
                         {"role": "assistant", "content": json.dumps(EJEMPLO_SALIDA)},
                         {"role": "user", "content": lista}]})
    m = re.search(r"\[.*\]", r.json()["choices"][0]["message"]["content"], re.S)
    plan = [_normalizar(x) for x in json.loads(m.group(0))] if m else []
    return plan if len(plan) >= len(textos) else None


def _plan_local(textos):
    """IA pequeña (Qwen 2.5 1.5B) en el propio ordenador: frase a frase, en formato «objeto | movimiento | n»."""
    imagenes._asegurar("transformers", "accelerate")
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer
    torch.set_num_threads(os.cpu_count() or 4)
    nombre = "Qwen/Qwen2.5-1.5B-Instruct"
    tok = AutoTokenizer.from_pretrained(nombre)
    modelo = AutoModelForCausalLM.from_pretrained(nombre, dtype=torch.float32)
    sistema = SISTEMA + (" Answer with ONE short line in this exact format: object in English (max 6 words) | "
                         "movement")
    ejemplos = []
    for e, x in zip(EJEMPLO_ENTRADA, EJEMPLO_SALIDA):
        ejemplos += [{"role": "user", "content": e}, {"role": "assistant", "content": f"{x['objeto']} | {x['mov']}"}]
    previo = [{"role": "system", "content": sistema}, *ejemplos]
    # la parte común (instrucciones + ejemplos) se calcula una sola vez y se reutiliza en cada frase
    ids_previo = tok.apply_chat_template(previo, return_tensors="pt", return_dict=True)["input_ids"]
    cache = None
    try:
        import copy
        with torch.no_grad():
            cache = modelo(ids_previo, use_cache=True).past_key_values
    except Exception as e:  # noqa: BLE001
        print(f"[objetos] Sin caché de la IA ({e})", flush=True)
    copiados = {x["objeto"].lower() for x in EJEMPLO_SALIDA}
    plan = []
    for i, t in enumerate(textos):
        progreso.informar(56 + 3 * i / len(textos), f"La IA está pensando qué animar en la frase {i + 1} de {len(textos)}…")
        entrada = tok.apply_chat_template(previo + [{"role": "user", "content": t}], add_generation_prompt=True,
                                          return_tensors="pt", return_dict=True)
        largo = entrada["input_ids"].shape[1]
        extra = {}
        if cache is not None and torch.equal(entrada["input_ids"][0, :ids_previo.shape[1]], ids_previo[0]):
            extra["past_key_values"] = copy.deepcopy(cache)
        with torch.no_grad():
            try:
                gen = modelo.generate(**entrada, **extra, max_new_tokens=18, do_sample=False,
                                      pad_token_id=tok.eos_token_id)
            except Exception as e:  # noqa: BLE001
                if not extra:
                    raise
                print(f"[objetos] La caché no funcionó ({e}); sigo sin ella", flush=True)
                cache, extra = None, {}
                gen = modelo.generate(**entrada, max_new_tokens=18, do_sample=False, pad_token_id=tok.eos_token_id)
        partes = [p.strip() for p in tok.decode(gen[0][largo:], skip_special_tokens=True).split("\n")[0].split("|")]
        mov = (partes[1] if len(partes) > 1 else "flota").lower().strip(" .")
        x = _normalizar({"objeto": partes[0] if partes else "", "mov": mov,
                         "n": {"vuela": 3, "cae": 4, "sube": 4}.get(mov, 1)})
        if x and x["objeto"].lower() in copiados and not any(w in t.lower() for w in ("cuervo", "lágrima", "champ")):
            x = None  # la IA pequeña a veces repite el ejemplo: mejor nada que algo que no pega
        plan.append(x)
    del modelo
    return plan


def planificar(textos):
    """[{objeto, mov, n} o None] por cada texto, decidido por la IA."""
    for nombre, pedir in (("Hugging Face (Qwen 72B)", _plan_hf), ("Qwen 2.5 en local", _plan_local)):
        try:
            plan = pedir(textos)
            if plan and sum(1 for p in plan if p) >= max(1, len(textos) // 2):
                print(f"[objetos] Plan de animaciones hecho con {nombre}.", flush=True)
                return plan[:len(textos)]
        except Exception as e:  # noqa: BLE001
            print(f"[objetos] {nombre} no pudo: {e}", flush=True)
    return None


# --------------------------------------------------------------------------------------------
# Recortar el objeto del fondo negro usando su profundidad
# --------------------------------------------------------------------------------------------

_rembg = {}


def _alfa_ia(img):
    """Máscara del objeto con una IA de quitar fondos (rembg · IS-Net). None si no está disponible."""
    try:
        if "s" not in _rembg:
            os.environ.setdefault("U2NET_HOME", os.path.expanduser("~/.cache/huggingface/u2net"))
            imagenes._asegurar("rembg", "onnxruntime")
            from rembg import new_session
            _rembg["s"] = new_session("isnet-general-use")
        from rembg import remove
        return np.asarray(remove(Image.fromarray(img), session=_rembg["s"], only_mask=True).convert("L"),
                          np.float32) / 255
    except Exception as e:  # noqa: BLE001
        print(f"[objetos] Sin IA de recorte ({e}); recorto con la profundidad.", flush=True)
        _rembg["s"] = None
        return None


def recortar(ruta_img, ruta_prof, ruta_png):
    """Deja solo el objeto (con transparencia) y su relieve. Devuelve False si no se distingue nada."""
    import cv2
    img = np.asarray(Image.open(ruta_img).convert("RGB"))
    prof = np.asarray(Image.open(ruta_prof).convert("L").resize((img.shape[1], img.shape[0])), np.float32) / 255
    lum = img.max(axis=2).astype(np.float32) / 255
    ia = _alfa_ia(img) if _rembg.get("s", 1) is not None else None
    if ia is not None:
        mascara = (ia > 0.5).astype(np.uint8)
    else:  # objeto = lo que está cerca (profundidad) y no es el negro del fondo
        cerca = prof > max(0.18, float(np.percentile(prof, 35)))
        mascara = ((lum > 0.07) & cerca).astype(np.uint8)
    mascara = cv2.morphologyEx(mascara, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    n, etiquetas, stats, _ = cv2.connectedComponentsWithStats(mascara)
    area_total = mascara.shape[0] * mascara.shape[1]
    grandes = [k for k in range(1, n) if stats[k, cv2.CC_STAT_AREA] > 0.01 * area_total]
    if not grandes:
        return False
    mascara = np.isin(etiquetas, grandes).astype(np.uint8)
    mascara = cv2.morphologyEx(mascara, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
    area = mascara.sum() / area_total
    if area < 0.02 or area > 0.85:  # nada, o la IA pintó un fondo entero
        return False
    if ia is not None:
        alfa = np.clip((ia - 0.3) / 0.55, 0, 1) * cv2.dilate(mascara, np.ones((7, 7), np.uint8))
    else:
        alfa = cv2.GaussianBlur(mascara.astype(np.float32), (0, 0), 1.6)
        alfa = np.clip(alfa * 1.6 - 0.3, 0, 1) * np.clip(lum * 6, 0, 1) ** 0.5  # bordes suaves, sin halo negro
    ys, xs = np.where(alfa > 0.05)
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    pad = 12
    y0, x0 = max(0, y0 - pad), max(0, x0 - pad)
    y1, x1 = min(img.shape[0], y1 + pad), min(img.shape[1], x1 + pad)
    rgba = np.dstack([img, (alfa * 255).astype(np.uint8)])[y0:y1, x0:x1]
    figura = Image.fromarray(rgba, "RGBA")
    escala = 560 / max(figura.size)
    if escala < 1:
        figura = figura.resize((int(figura.width * escala), int(figura.height * escala)), Image.LANCZOS)
    figura.save(ruta_png)
    p = Image.fromarray((prof[y0:y1, x0:x1] * mascara[y0:y1, x0:x1] * 255).astype(np.uint8)).resize(figura.size)
    p.save(os.path.splitext(ruta_png)[0] + ".prof.png")
    return True


# --------------------------------------------------------------------------------------------
# Todo junto
# --------------------------------------------------------------------------------------------

def _agrupar(lineas, duracion, min_dur=3.2, max_grupos=12):
    """Junta trozos de frase cortos: cada objeto tiene que durar unos segundos y entenderse la frase entera."""
    grupos = []
    for l in lineas:
        if grupos and (l.inicio - grupos[-1][0].inicio < min_dur or len(grupos[-1][-1].texto.split()) < 3):
            grupos[-1].append(l)
        else:
            grupos.append([l])
    while len(grupos) > max_grupos:
        fines = [g[0].inicio for g in grupos[1:]] + [duracion]
        k = min(range(len(grupos) - 1), key=lambda i: fines[i] - grupos[i][0].inicio)
        grupos[k] += grupos.pop(k + 1)
    return grupos


def crear(lineas, duracion, carpeta, semilla=0):
    """Devuelve [{inicio, fin, objeto, mov, n, imagen}] (las frases que se quedan sin objeto no salen)."""
    if not lineas:
        return []
    os.makedirs(carpeta, exist_ok=True)
    progreso.informar(56, "La IA está leyendo tu letra para decidir qué animar…", forzar=True)
    grupos = _agrupar(lineas, duracion)
    plan = planificar([" ".join(l.texto for l in g) for g in grupos])
    if not plan:
        print("[objetos] Ninguna IA de texto respondió: solo habrá las animaciones 3D por palabras.", flush=True)
        return []
    # mismos objetos → misma imagen; como mucho MAX_OBJETOS distintos (los que más salen primero)
    claves = {}
    for p in plan:
        if p:
            claves[p["objeto"].lower()] = claves.get(p["objeto"].lower(), 0) + 1
    elegidos = sorted(claves, key=lambda k: -claves[k])[:MAX_OBJETOS]
    hechos = {}
    elegidos.sort(key=lambda k: next(i for i, p in enumerate(plan) if p and p["objeto"].lower() == k))
    for i, clave in enumerate(elegidos):
        progreso.informar(59 + 9 * i / len(elegidos), f"Creando el objeto 3D {i + 1} de {len(elegidos)}: {clave}…",
                          forzar=True)
        ruta = os.path.join(carpeta, f"{i + 1:02d}_ia.jpg")
        prompt = f"{clave}"
        for ia, pintar in (("flux", imagenes._flux_hf), ("pollinations", imagenes._pollinations),
                           ("sd-turbo", imagenes._sd_turbo)):
            ancho = 512 if ia == "sd-turbo" else 768
            if pintar(prompt, ruta, semilla + i, estilo=ESTILO_OBJ, ancho=ancho, alto=ancho):
                print(f"[objetos] {i + 1:02d} «{clave}» pintado con {ia}", flush=True)
                hechos[clave] = ruta
                break
    if not hechos:
        return []
    import movimiento
    progreso.informar(68, "Dando volumen a los objetos (profundidad)…", forzar=True)
    movimiento.calcular_profundidades(list(hechos.values()))
    figuras = {}
    for clave, ruta in hechos.items():
        png = ruta.replace("_ia.jpg", ".png")
        try:
            if recortar(ruta, movimiento.ruta_profundidad(ruta), png):
                figuras[clave] = os.path.basename(png)
            else:
                print(f"[objetos] «{clave}»: no se pudo separar del fondo; se descarta", flush=True)
        except Exception as e:  # noqa: BLE001
            print(f"[objetos] «{clave}»: {e}", flush=True)
    lista = []
    hechas = list(figuras)
    for k, (g, p) in enumerate(zip(grupos, plan)):
        if not p or p["objeto"].lower() not in figuras:  # frase sin objeto propio: se reutiliza uno ya creado
            if not hechas:
                continue
            otro = hechas[k % len(hechas)]
            base = next(x for x in plan if x and x["objeto"].lower() == otro)
            p = {**base, "mov": MOVIMIENTOS[(k * 3) % len(MOVIMIENTOS)]}
            p["n"] = {"vuela": 3, "cae": 4, "sube": 4}.get(p["mov"], 1)
        sig = grupos[k + 1][0].inicio if k + 1 < len(grupos) else duracion
        fin = min(duracion, max(g[0].inicio + 2.6, min(sig + 0.3, g[-1].fin + 1.8)))
        lista.append({"inicio": round(max(0.0, g[0].inicio - 0.25), 2), "fin": round(fin, 2),
                      "texto": " ".join(l.texto for l in g), **p, "imagen": figuras[p["objeto"].lower()]})
    with open(os.path.join(carpeta, "objetos.json"), "w", encoding="utf-8") as f:
        json.dump(lista, f, ensure_ascii=False, indent=1)
    for ruta in hechos.values():  # la imagen original ya no hace falta (se queda el recorte)
        for r in (ruta, movimiento.ruta_profundidad(ruta)):
            if os.path.exists(r):
                os.remove(r)
    return lista


def reutilizar(carpeta_origen, carpeta_destino):
    lista = os.path.join(carpeta_origen, "objetos", "objetos.json")
    if not os.path.exists(lista):
        return None
    datos = json.load(open(lista, encoding="utf-8"))
    if not datos:
        return None
    os.makedirs(carpeta_destino, exist_ok=True)
    for nombre in os.listdir(os.path.dirname(lista)):
        shutil.copy(os.path.join(carpeta_origen, "objetos", nombre), os.path.join(carpeta_destino, nombre))
    return datos
