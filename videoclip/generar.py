"""Canción -> letra con tiempos -> vídeo animado al ritmo -> (opcional) TikTok.

Uso:  python videoclip/generar.py canciones/mi-cancion
La carpeta tiene el audio (audio.mp3/.wav/.m4a…), opcionalmente portada.jpg y config.json:
{
  "titulo": "Sergio — Mi canción",          texto pequeño arriba del vídeo
  "letra": "primera línea\\nsegunda…",       opcional: tu letra; si está, se usa tal cual (solo se sincroniza)
  "descripcion": "Nuevo tema 🔥",            texto del post de TikTok
  "hashtags": "#musica #cantante #parati",
  "inicio": 0, "duracion": 0,                para recortar el trozo (0 = todo)
  "estilo": "estetico",                      estetico (clips tipo Pinterest) o musica (visualizador)
  "tematica": "chica aesthetic",             temática de los clips (o tus clips en la carpeta clips/)
  "escena": "clips",                         mundo3d, historia, clips (Pexels/tuyos), lago, paisaje, lluvia, galaxia o sorpresa
  "origen": "",                              carpeta de otra canción: reusa su audio, letra y clips
  "filtro": "calido",                        calido, suave, noche, bn
  "letra_animada": "mezcla",                 mezcla, chat, notificaciones, notas, buscador, reproductor, postits,
                                             polaroid, ventanas, neon, maquina, pantalla, camara, aleatorio, clasica
  "paleta": "neon",                          (estilo musica) neon, atardecer, oceano, fuego, verde, rosa
  "idioma": "es", "modelo": "large-v3", "separar_voz": true,
  "publicar": true, "modo": "directo", "privacidad": "PUBLIC_TO_EVERYONE"
}
Deja en la carpeta: video.mp4, letra.srt, letra.json, descripcion.txt y resultado.json.
"""
import glob
import json
import os
import shutil
import subprocess
import sys
import traceback
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import progreso  # noqa: E402
# animacion, audio y letra se cargan solo cuando hay que crear un vídeo (subir a TikTok no los necesita)

EXT_AUDIO = (".mp3", ".wav", ".m4a", ".aac", ".ogg", ".flac", ".opus", ".mp4", ".mov", ".webm")


def buscar_audio(carpeta):
    for r in sorted(glob.glob(os.path.join(carpeta, "*"))):
        n = os.path.basename(r).lower()
        if n.endswith(EXT_AUDIO) and not n.startswith("video") and not n.startswith("_"):
            return r
    raise SystemExit(f"No hay ningún audio en {carpeta}")


def texto_post(cfg):
    tags = []
    for t in (cfg.get("hashtags") or "").replace(",", " ").split():
        t = t if t.startswith("#") else f"#{t}"
        if t.lower() not in (x.lower() for x in tags):
            tags.append(t)
    return " ".join(x for x in [(cfg.get("descripcion") or "").strip(), " ".join(tags)] if x)


def asegurar_tamano(video, duracion, max_mb=90):
    """GitHub no admite archivos de más de 100 MB: si el vídeo pasa de max_mb, se recomprime para que quepa."""
    mb = os.path.getsize(video) / 1e6
    if mb <= max_mb:
        return
    kbps = int((max_mb * 8000 * 0.92) / max(duracion, 1)) - 192
    print(f"[video] Pesa {mb:.0f} MB: lo recomprimo a {kbps} kbps para que quepa en GitHub", flush=True)
    progreso.informar(95, "Comprimiendo el vídeo…", forzar=True)
    tmp = video + ".tmp.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", video, "-c:v", "libx264", "-preset", "medium",
                    "-b:v", f"{kbps}k", "-maxrate", f"{kbps}k", "-bufsize", f"{2 * kbps}k", "-pix_fmt", "yuv420p",
                    "-c:a", "copy", "-movflags", "+faststart", tmp], check=True)
    os.replace(tmp, video)


def subir_tiktok(video, texto, cfg, resultado):
    if not all(os.environ.get(k) for k in ("TIKTOK_CLIENT_KEY", "TIKTOK_CLIENT_SECRET", "TIKTOK_REFRESH_TOKEN")):
        resultado["tiktok"] = {"error": "Faltan los secretos de TikTok en GitHub: no se ha subido."}
    else:
        import tiktok
        try:
            resultado["tiktok"] = tiktok.subir(video, texto, cfg.get("modo", "directo"),
                                               cfg.get("privacidad", "PUBLIC_TO_EVERYONE"))
        except Exception as e:  # noqa: BLE001 - el vídeo ya está hecho; apuntamos el fallo
            resultado["tiktok"] = {"error": str(e)}
    print(f"[tiktok] {resultado['tiktok']}", flush=True)


def main(carpeta):
    cfg_ruta = os.path.join(carpeta, "config.json")
    cfg = json.load(open(cfg_ruta, encoding="utf-8")) if os.path.exists(cfg_ruta) else {}
    resultado = {"empezado": datetime.now(timezone.utc).isoformat(timespec="seconds"), "ok": False,
                 "archivo": cfg.get("archivo") or "", "origen": cfg.get("origen") or ""}
    progreso.configurar(carpeta)
    progreso.informar(13, "Empezando…", forzar=True)

    def guardar():
        with open(os.path.join(carpeta, "resultado.json"), "w", encoding="utf-8") as f:
            json.dump(resultado, f, ensure_ascii=False, indent=2)

    # "Generar otro estilo": usa el audio, la letra y los clips de otra carpeta (no repite Whisper)
    fuente_dir = carpeta
    if cfg.get("origen"):
        fuente_dir = os.path.join(os.path.dirname(carpeta), os.path.basename(cfg["origen"]))
        previo = os.path.join(fuente_dir, "letra.json")
        propia = os.path.join(carpeta, "letra.json")  # si la has editado, se usa la tuya
        if os.path.exists(previo) and not os.path.exists(propia):
            shutil.copy(previo, propia)
            cfg["reusar_letra"] = True

    if cfg.get("solo_publicar"):  # subir a TikTok un vídeo ya hecho, sin volver a crearlo
        hecho = os.path.join(os.path.dirname(carpeta), os.path.basename(cfg["solo_publicar"]))
        try:
            previo = json.load(open(os.path.join(hecho, "resultado.json"), encoding="utf-8"))
        except (OSError, ValueError):
            previo = {}
        texto = texto_post(cfg)
        with open(os.path.join(carpeta, "descripcion.txt"), "w", encoding="utf-8") as f:
            f.write(texto + "\n")
        resultado.update(ok=True, video_de=previo.get("video_de") or os.path.basename(hecho), texto=texto,
                         escena=previo.get("escena"), letra_animada=previo.get("letra_animada"),
                         letra=previo.get("letra"))
        progreso.informar(50, "Subiendo a TikTok…", forzar=True)
        subir_tiktok(os.path.join(os.path.dirname(carpeta), resultado["video_de"], "video.mp4"), texto, cfg, resultado)
        resultado["terminado"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
        guardar()
        progreso.informar(100, "¡Listo!", forzar=True, fin=True, ok=True)
        return

    import animacion
    import audio as analisis_audio
    import letra as mod_letra

    try:
        original = buscar_audio(fuente_dir)
        clip = os.path.join(carpeta, "_clip.wav")
        cmd = ["ffmpeg", "-y", "-loglevel", "error"]
        if float(cfg.get("inicio") or 0) > 0:
            cmd += ["-ss", str(cfg["inicio"])]
        cmd += ["-i", original]
        if float(cfg.get("duracion") or 0) > 0:
            cmd += ["-t", str(cfg["duracion"])]
        subprocess.run(cmd + ["-vn", "-ac", "2", "-ar", "44100", clip], check=True)

        print("[1/3] Analizando el ritmo…", flush=True)
        progreso.informar(14, "Analizando el ritmo…", forzar=True)
        a = analisis_audio.analizar(clip)
        resultado.update(duracion=round(a.duracion, 2), bpm=round(a.bpm, 1))
        print(f"      {a.duracion:.1f} s, {a.bpm:.0f} BPM, {len(a.beats)} beats", flush=True)

        print("[2/3] Sacando la letra…", flush=True)
        json_previo = os.path.join(carpeta, "letra.json")
        if cfg.get("reusar_letra") and os.path.exists(json_previo):
            lineas = mod_letra.desde_json(json.load(open(json_previo, encoding="utf-8")))
        else:
            lineas = mod_letra.obtener_lineas(clip, a.duracion, letra=cfg.get("letra"),
                                              idioma=cfg.get("idioma", "es"), modelo=cfg.get("modelo", "large-v3"),
                                              usar_demucs=cfg.get("separar_voz", True))
        with open(os.path.join(carpeta, "letra.srt"), "w", encoding="utf-8") as f:
            f.write(mod_letra.a_srt(lineas))
        with open(json_previo, "w", encoding="utf-8") as f:
            json.dump(mod_letra.a_json(lineas), f, ensure_ascii=False, indent=1)
        resultado["letra"] = "\n".join(l.texto for l in lineas)
        if cfg.get("solo_letra"):  # paso 1: solo la letra, para revisarla antes de crear el vídeo
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", clip, "-c:a", "libmp3lame", "-b:a", "128k",
                            os.path.join(carpeta, "fragmento.mp3")], check=False)  # para escucharlo mientras la revisas
            os.remove(clip)
            resultado.update(ok=True, fase="letra")
            print("      Letra lista: se revisa en la web y luego se crea el vídeo.", flush=True)
            return

        print("[3/3] Creando el vídeo…", flush=True)
        progreso.informar(55, "Preparando la animación…", forzar=True)
        portadas = [p for p in glob.glob(os.path.join(fuente_dir, "portada.*"))
                    if p.lower().endswith((".jpg", ".jpeg", ".png", ".webp"))]
        video = os.path.join(carpeta, "video.mp4")
        semilla = int(cfg.get("semilla") or sum(map(ord, carpeta)))
        resultado["semilla"] = semilla
        import escenas
        import estetico
        escena = cfg.get("escena") or "clips"
        if escena == "sorpresa":  # un escenario al azar
            opciones = ["pro"] * 6 + list(escenas.ESCENAS) + ["historia"]  # editor profesional: lo más probable
            if estetico.clips_propios(fuente_dir) or os.environ.get("PEXELS_API_KEY"):
                opciones += ["clips", "clips"]
            escena = __import__("random").Random(semilla).choice(opciones)
        if escena == "juegos":  # «Juegos aleatorios»: uno de todos los juegos que hay
            escena = __import__("random").Random(semilla).choice(escenas.JUEGOS)
            print(f"      Juego elegido al azar: {escena}", flush=True)
        resultado["escena"] = escena
        resultado["letra_animada"] = cfg.get("letra_animada", "mezcla")
        print(f"      Escenario: {escena} · letra: {resultado['letra_animada']}", flush=True)
        estetica = "chicas" if escena == "chicas" else cfg.get("estetica", "")
        if escena == "chicas":  # «Chicas»: el realista con chicas, hyperpop, gótico, Pinterest y focos
            escena = "realista"
        pro = escena in ("pro", "realista")  # editor profesional: vídeo real según la letra, montado al ritmo
        clips_pro = puntos_pro = efectos_pro = None
        if pro:
            import profesional
            clips_pro = estetico.clips_propios(fuente_dir) or None
            resultado["material"] = "tus clips" if clips_pro else ""
            if not clips_pro:
                progreso.informar(56, "Buscando planos de vídeo reales para tu letra…", forzar=True)
                try:
                    clips_pro, puntos_pro, efectos_pro = profesional.material(lineas, a, os.path.join(carpeta, "_clips"), semilla,
                                                                 cfg.get("tematica", ""), cine=escena == "realista",
                                                                 estetica=estetica)
                    resultado["material"] = ("vídeos reales (" + ("Pexels" if os.environ.get("PEXELS_API_KEY")
                                                                    else "Mixkit") + ")") if clips_pro else ""
                except Exception as e:  # noqa: BLE001
                    print(f"[pro] No pude traer vídeos: {e}", flush=True)
            if not clips_pro:  # sin vídeos: fotos realistas hechas por IA, con movimiento de cámara
                print("[pro] Sin PEXELS_API_KEY: uso imágenes realistas de IA con movimiento de cámara.", flush=True)
                resultado["material"] = "imágenes de IA con movimiento"
        modo_letra = cfg.get("letra_animada", "pro" if pro else "mezcla")
        if escena == "realista":  # vídeo real; la letra combina estilos (uno distinto en cada frase)
            modo_letra = "combinado"
        if cfg.get("estilo", "estetico") == "musica":
            animacion.renderizar(a, lineas, clip, video, paleta=cfg.get("paleta", "neon"),
                                 titulo=cfg.get("titulo", ""), portada=portadas[0] if portadas else None,
                                 semilla=semilla)
        elif escena in ("app", "tipografia", "poster", "urbano", "rojo"):  # estilos que pintan la pantalla entera con la letra
            estetico.renderizar(a, lineas, clip, video, [], titulo=cfg.get("titulo", ""), escena=escena,
                                minusculas=cfg.get("minusculas", False), modo_letra=escena, semilla=semilla,
                                portada=portadas[0] if portadas else None, artista=cfg.get("artista", ""))
        elif escena == "gameplay":  # tu vídeo de un juego de fondo, seguido, con la letra encima
            fondos = [p for p in glob.glob(os.path.join(fuente_dir, "fondo.*"))
                      if p.lower().endswith((".mp4", ".mov", ".webm", ".m4v", ".mkv"))]
            if not fondos:
                raise RuntimeError("No hay vídeo de fondo: sube tu grabación del juego.")
            progreso.informar(60, "Poniendo tu vídeo de fondo…", forzar=True)
            n = max(1, min(8, int(a.duracion // 6)))  # trozos solo para hacerlo en paralelo (el vídeo va seguido)
            estetico.renderizar(a, lineas, clip, video, fondos, titulo=cfg.get("titulo", ""),
                                minusculas=cfg.get("minusculas", False),
                                modo_letra=cfg.get("letra_animada") or "pro", semilla=semilla,
                                puntos=[a.duracion * k / n for k in range(n)], juego=True)
        elif pro and clips_pro:
            progreso.informar(70, "Montando el vídeo como un editor…", forzar=True)
            estetico.renderizar(a, lineas, clip, video, clips_pro, titulo=cfg.get("titulo", ""),
                                minusculas=cfg.get("minusculas", False), modo_letra=modo_letra,
                                modos_mezcla=cfg.get("modos_mezcla") or None, semilla=semilla,
                                puntos=puntos_pro, pro=True, cine=escena == "realista", efectos_plano=efectos_pro)
            shutil.rmtree(os.path.join(carpeta, "_clips"), ignore_errors=True)
        elif escena in ("historia", "pro"):  # imágenes hechas por IA de lo que dice la letra
            import imagenes
            dir_img = os.path.join(carpeta, "imagenes")
            lista = None
            if fuente_dir != carpeta and not cfg.get("nuevas_imagenes"):
                lista = imagenes.reutilizar(fuente_dir, dir_img)
                if not lista:  # quizá la versión anterior (no el original) ya las tenía
                    todas = glob.glob(os.path.join(os.path.dirname(carpeta), "*", "imagenes", "escenas.json"))
                    for otra in sorted(todas, reverse=True):  # las más nuevas primero
                        if os.path.dirname(os.path.dirname(otra)) == carpeta:
                            continue
                        cfg_otra = os.path.join(os.path.dirname(os.path.dirname(otra)), "config.json")
                        try:
                            o = json.load(open(cfg_otra, encoding="utf-8")).get("origen")
                        except (OSError, ValueError):
                            continue
                        if o == os.path.basename(fuente_dir):
                            lista = imagenes.reutilizar(os.path.dirname(os.path.dirname(otra)), dir_img)
                            if lista:
                                break
            if not lista:
                lista = imagenes.crear(lineas, a.duracion, dir_img, cfg.get("titulo", ""), semilla)
            if not lista:
                raise RuntimeError("No se pudo crear ninguna imagen de la letra.")
            resultado["escenas"] = [{"texto": e["texto"], "prompt": e["prompt"], "ia": e.get("ia", "")} for e in lista]
            import movimiento
            progreso.informar(70, "Calculando la profundidad de cada escena (para moverse dentro de ellas)…", forzar=True)
            resultado["profundidad"] = movimiento.calcular_profundidades([os.path.join(dir_img, e["imagen"]) for e in lista])
            estetico.renderizar(a, lineas, clip, video, [os.path.join(dir_img, e["imagen"]) for e in lista],
                                titulo=cfg.get("titulo", ""), filtro=cfg.get("filtro", "calido"),
                                minusculas=cfg.get("minusculas", True),
                                modo_letra=modo_letra,
                                modos_mezcla=cfg.get("modos_mezcla") or None, semilla=semilla,
                                puntos=[e["inicio"] for e in lista], mov3d=True, pro=pro)
        elif escena in escenas.ESCENAS:
            lista_obj, dir_obj = None, os.path.join(carpeta, "objetos")
            if escena == "mundo3d":  # la IA lee la letra y crea los objetos 3D que salen en cada frase
                import objetos
                try:
                    if fuente_dir != carpeta and not cfg.get("nuevas_imagenes"):
                        lista_obj = objetos.reutilizar(fuente_dir, dir_obj)
                    if not lista_obj:
                        lista_obj = objetos.crear(lineas, a.duracion, dir_obj, semilla)
                except Exception as e:  # noqa: BLE001
                    print(f"[objetos] No se pudieron crear: {e}", flush=True)
                resultado["objetos"] = [{"texto": o.get("texto", ""), "objeto": o["objeto"], "mov": o["mov"]}
                                        for o in lista_obj or []]
            estetico.renderizar(a, lineas, clip, video, [], titulo=cfg.get("titulo", ""),
                                objetos=lista_obj, dir_objetos=dir_obj,
                                minusculas=cfg.get("minusculas", True), escena=escena,
                                modo_letra=cfg.get("letra_animada", "mezcla"),
                                modos_mezcla=cfg.get("modos_mezcla") or None, semilla=semilla)
        else:
            clips = estetico.clips_propios(fuente_dir)
            if not clips:
                progreso.informar(55, "Buscando clips aesthetic…", forzar=True)
                n = len(estetico.cortes(a)) - 1
                clips = estetico.clips_pexels(cfg.get("tematica") or "chica aesthetic", min(n, 14),
                                              os.path.join(carpeta, "_clips"), semilla)
            estetico.renderizar(a, lineas, clip, video, clips, titulo=cfg.get("titulo", ""),
                                filtro=cfg.get("filtro", "calido"), minusculas=cfg.get("minusculas", True),
                                modo_letra=cfg.get("letra_animada", "mezcla"),
                                modos_mezcla=cfg.get("modos_mezcla") or None,
                                semilla=semilla)
            shutil.rmtree(os.path.join(carpeta, "_clips"), ignore_errors=True)
        os.remove(clip)
        asegurar_tamano(video, a.duracion)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{a.duracion * 0.35:.2f}", "-i", video,
                        "-frames:v", "1", "-vf", "scale=360:-2", "-q:v", "4",
                        os.path.join(carpeta, "miniatura.jpg")], check=False)
        texto = texto_post(cfg)
        with open(os.path.join(carpeta, "descripcion.txt"), "w", encoding="utf-8") as f:
            f.write(texto + "\n")
        resultado.update(ok=True, video="video.mp4", texto=texto)

        if cfg.get("publicar"):
            progreso.informar(96, "Subiendo a TikTok…", forzar=True)
            subir_tiktok(video, texto, cfg, resultado)
    except Exception as e:  # noqa: BLE001
        resultado["error"] = f"{type(e).__name__}: {e}"
        traceback.print_exc()
    finally:
        resultado["terminado"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
        guardar()
        progreso.informar(100 if resultado["ok"] else progreso.actual(),
                          ("📝 Letra lista: revísala y crea el vídeo" if resultado.get("fase") == "letra" else "¡Listo!")
                          if resultado["ok"] else f"Falló: {resultado.get('error', '')[:200]}",
                          forzar=True, fin=True, ok=resultado["ok"])
    if not resultado["ok"]:
        sys.exit(1)


if __name__ == "__main__":
    main(sys.argv[1].rstrip("/"))
