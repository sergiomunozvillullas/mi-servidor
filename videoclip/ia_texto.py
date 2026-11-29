"""Preguntar a una IA de texto una respuesta corta por cada frase de la letra.

  · Con HF_TOKEN: Qwen 2.5 72B por internet (todas las frases de una vez, en JSON).
  · Sin clave: Qwen 2.5 1.5B en el propio ordenador, frase a frase, reutilizando el cálculo de las
    instrucciones (caché) para que vaya rápido.
Devuelve una lista de textos (o None en las frases sin respuesta), o None si ninguna IA respondió.
"""
import copy
import json
import os
import re

import imagenes
import progreso


def _gemini(textos, sistema, ejemplos):
    """Gemini gratis (la misma clave que el canal de noticias: secreto GOOGLE_AI_KEY)."""
    clave = os.environ.get("GOOGLE_AI_KEY")
    if not clave:
        return None
    ej = "\n".join(f"{i + 1}. {e} -> {s}" for i, (e, s) in enumerate(ejemplos))
    prompt = (f"{sistema}\n\nEjemplos:\n{ej}\n\nAnswer ONLY with a JSON array of strings, one per line, same order.\n\n"
              + "\n".join(f"{i + 1}. {t}" for i, t in enumerate(textos)))
    cuerpo = {"contents": [{"parts": [{"text": prompt}]}],
              "generationConfig": {"temperature": 0.4, "responseMimeType": "application/json"}}
    base = "https://generativelanguage.googleapis.com/v1beta/models"
    try:  # los nombres de los modelos cambian: se pregunta cuáles hay (flash primero, como en las noticias)
        ms = imagenes.requests.get(base + "?pageSize=200", headers={"x-goog-api-key": clave}, timeout=20).json()["models"]
        malos = ("image", "tts", "audio", "live", "embedding", "vision", "exp", "preview", "thinking", "robotics", "gemma")
        nombres = [m["name"].split("/")[-1] for m in ms if "generateContent" in m.get("supportedGenerationMethods", [])]
        nombres = [n for n in nombres if n.startswith("gemini") and not any(x in n for x in malos)]

        def nota(n):
            v = re.search(r"gemini-(\d+(?:\.\d+)?)", n)
            return (0 if "flash" in n and "lite" not in n else 1 if "lite" in n else 2, -(float(v.group(1)) if v else 0))
        modelos = sorted(nombres, key=nota)[:4] or ["gemini-2.5-flash"]
    except Exception as e:  # noqa: BLE001
        print(f"[ia] No pude listar los modelos de Gemini: {str(e)[:100]}", flush=True)
        modelos = ["gemini-2.5-flash", "gemini-2.5-flash-lite"]
    for m in modelos:
        try:
            r = imagenes.requests.post(f"{base}/{m}:generateContent", json=cuerpo, headers={"x-goog-api-key": clave},
                                       timeout=45)
            datos = r.json()
            if "candidates" not in datos:
                raise RuntimeError(str(datos.get("error", datos))[:120])
            lista = json.loads(datos["candidates"][0]["content"]["parts"][0]["text"])
            lista = [str(x).strip() for x in lista]
            if len(lista) >= len(textos):
                return lista[:len(textos)]
        except Exception as e:  # noqa: BLE001
            print(f"[ia] Gemini {m} no pudo: {str(e)[:100]}", flush=True)
    return None


def _hf(textos, sistema, ejemplos):
    token = os.environ.get("HF_TOKEN")
    if not token:
        return None
    mensajes = [{"role": "system", "content": sistema + " Answer ONLY with a JSON array of strings, one per line, "
                                                        "in the same order."}]
    if ejemplos:
        mensajes += [{"role": "user", "content": "\n".join(f"{i + 1}. {e}" for i, (e, _) in enumerate(ejemplos))},
                     {"role": "assistant", "content": json.dumps([s for _, s in ejemplos], ensure_ascii=False)}]
    mensajes.append({"role": "user", "content": "\n".join(f"{i + 1}. {t}" for i, t in enumerate(textos))})
    r = imagenes.requests.post(f"{imagenes.HF}/v1/chat/completions", timeout=120,
                               headers={"Authorization": f"Bearer {token}"},
                               json={"model": "Qwen/Qwen2.5-72B-Instruct", "max_tokens": 2500, "temperature": 0.4,
                                     "messages": mensajes})
    m = re.search(r"\[.*\]", r.json()["choices"][0]["message"]["content"], re.S)
    lista = [str(x).strip() for x in json.loads(m.group(0))] if m else []
    return lista[:len(textos)] if len(lista) >= len(textos) else None


def _local(textos, sistema, ejemplos, max_tokens, aviso):
    imagenes._asegurar("transformers", "accelerate")
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer
    torch.set_num_threads(os.cpu_count() or 4)
    nombre = "Qwen/Qwen2.5-1.5B-Instruct"
    tok = AutoTokenizer.from_pretrained(nombre)
    modelo = AutoModelForCausalLM.from_pretrained(nombre, dtype=torch.float32)
    previo = [{"role": "system", "content": sistema + " Answer with ONE short line, nothing else."}]
    for e, s in ejemplos:
        previo += [{"role": "user", "content": e}, {"role": "assistant", "content": s}]
    ids_previo = tok.apply_chat_template(previo, return_tensors="pt", return_dict=True)["input_ids"]
    cache = None
    try:
        with torch.no_grad():
            cache = modelo(ids_previo, use_cache=True).past_key_values
    except Exception as e:  # noqa: BLE001
        print(f"[ia] Sin caché ({e})", flush=True)
    copias = {s.lower() for _, s in ejemplos}
    salida = []
    for i, t in enumerate(textos):
        progreso.informar(56 + 3 * i / len(textos), f"{aviso} ({i + 1} de {len(textos)})…")
        entrada = tok.apply_chat_template(previo + [{"role": "user", "content": t}], add_generation_prompt=True,
                                          return_tensors="pt", return_dict=True)
        largo = entrada["input_ids"].shape[1]
        extra = {}
        if cache is not None and torch.equal(entrada["input_ids"][0, :ids_previo.shape[1]], ids_previo[0]):
            extra["past_key_values"] = copy.deepcopy(cache)
        with torch.no_grad():
            try:
                gen = modelo.generate(**entrada, **extra, max_new_tokens=max_tokens, do_sample=False,
                                      pad_token_id=tok.eos_token_id)
            except Exception as e:  # noqa: BLE001
                if not extra:
                    raise
                print(f"[ia] La caché no funcionó ({e}); sigo sin ella", flush=True)
                cache = None
                gen = modelo.generate(**entrada, max_new_tokens=max_tokens, do_sample=False,
                                      pad_token_id=tok.eos_token_id)
        r = tok.decode(gen[0][largo:], skip_special_tokens=True).split("\n")[0].strip(" .\"'")
        salida.append(None if not r or r.lower() in copias else r)  # la IA pequeña a veces copia el ejemplo
    del modelo
    return salida


def por_linea(textos, sistema, ejemplos=(), max_tokens=24, aviso="La IA está leyendo tu letra", local=True):
    opciones = [("Gemini", lambda: _gemini(textos, sistema, ejemplos)),
                ("Hugging Face (Qwen 72B)", lambda: _hf(textos, sistema, ejemplos))]
    if local:  # la IA pequeña en el propio ordenador tarda: algunos estilos prefieren no esperarla
        opciones.append(("Qwen 2.5 en local", lambda: _local(textos, sistema, ejemplos, max_tokens, aviso)))
    for nombre, pedir in opciones:
        try:
            r = pedir()
            if r and sum(1 for x in r if x) >= max(1, len(textos) // 2):
                print(f"[ia] Respuestas hechas con {nombre}.", flush=True)
                return r
        except Exception as e:  # noqa: BLE001
            print(f"[ia] {nombre} no pudo: {e}", flush=True)
    return None
