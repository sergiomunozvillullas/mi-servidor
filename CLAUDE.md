# mi-servidor

## Videoclips (Editor TikTok de subtítulos)

- Código: `videoclip_web.py` (web) y `videoclip/` (lo que corre en GitHub Actions: `generar.py`, `estetico.py`,
  `letras.py`, `escenas.py`…). Las canciones viven en la rama `canciones`.
- **Estilos de referencia guardados**: `videoclip/estilos_referencia.md`. Si el usuario pide «un vídeo con mis
  lyrics con el estilo X» (póster verde, notas tipográficas, Apple blur, mixed media VFX, interfaz de móvil…),
  implementarlo según esa ficha y generarlo.
- Skill para ver vídeos: `/watch` (`.claude/skills/watch`). TikTok está permitido en la red del entorno.
- **open-higgsfield-skills** (mojomast, MIT, 37 skills en `.claude/skills/`, licencias en
  `.claude/skills/_open-higgsfield-skills/`): `video-director` y compañía generan vídeo con modelos abiertos (FLUX, LTX,
  Wan…) en un servidor **ComfyUI con GPU** (propio, Google Colab o alojado). Este entorno no tiene GPU. Antes de usar
  Colab u otro servicio, avisar de si cuesta dinero (Colab de pago gasta "compute units"): el usuario nunca paga.

## YouTube sin cara (Universo Curioso ES)

- Código en `youtube/`: `generar.py --tema "..." --formato short|largo|ambos` y `galeria.py` (puerto 8090 para
  revisar los vídeos antes de subir). Guía completa en `youtube/README.md`.
- Si el usuario pide un vídeo sobre un tema: comprobar los datos (buscar fuentes), escribir en
  `youtube/palitos/<slug-del-tema>/` `storyboard_short.json` (5 escenas, ~25-30 s, composición compacta entre
  x≈250 y x≈1000 para que el recorte vertical salga grande), `storyboard_largo.json` (~10 escenas, 1-2 min) en
  formato Sticklore (`youtube/sticklore/`) e `info.json` (gancho con *palabra* resaltada, titulo, descripcion,
  fuentes); validar con `python sticklore/scripts/render.py check`, generar y mirar fotogramas.
- App **Cine** (`youtube/cine.py` + `cine.html`, estilo Apple, por carpetas): en Render la arranca `cine_lanzador.py`
  en el puerto 8300 (fila 🍿 en «Tus apps», privada por defecto) y lee los vídeos de la rama `videos`; se publican
  con `python youtube/publicar.py --tema "..."`. `info.json` lleva `"carpeta"` (curiosidades, ciencia, espacio,
  animales, misterio, terror, historia). Publicar en la rama `videos` NO es subir a YouTube.
- Formato **serie** (`--formato serie`, `youtube/serie.py`): mini series verticales narradas en 2ª persona (estilo
  «Brote zombi» de TikTok): ficha DÍA/hora, tarjetas problema/regla/lista/dato/edificio/final en
  `palitos/<tema>/extras_serie.json`, subtítulos Anton con `*amarillo*` y `_rojo_`. Serie hecha: «Brote Z»
  episodios 1-3 (carpeta terror). Historias originales; los consejos de supervivencia, siempre comprobados.
- **Motor 3D** (`youtube/generar3d.py` + `youtube/motor3d/`, Three.js): estilos `ps2`, `plano` (vector plano) y
  `explicativo` (3D horizontal). Guiones en `palitos/<tema>/guion3d.json`, generados por `palitos/_series/*.py`.
  Series hechas: «Niebla» (PS2, 3 capítulos, misterio), «Naufragio» (vector plano, 5 episodios, aventura) y
  «Tecnología por dentro» (3D explicativo, 10 vídeos de ~2 min, ciencia). Revisar siempre fotogramas: en vertical la
  cámara debe ir lejos (el campo horizontal es estrecho).
- **YouTube automático** (pedido por el usuario): 3 vídeos al día (🌅 9:00 short de curiosidad, ☀️ 14:00 episodio de
  serie, 🌙 21:00 explicativo). `cola.json` y `publicados.json` viven en la rama `videos`. GitHub Actions
  (`.github/workflows/youtube.yml` + `youtube/subir.py`) programa con `publishAt` lo de hoy y mañana, marca
  `containsSyntheticMedia`, y borra el MP4 de la rama 3 días después de publicarse (compactando la rama).
  Conexión del canal y pausa: web → `/youtube` (`youtube_web.py`; secretos YT_CLIENT_ID/SECRET/REFRESH_TOKEN en
  GitHub). La producción diaria la hace una tarea programada de Claude siguiendo `youtube/PRODUCTOR.md`
  (encola con `publicar.py --tema … --franja …`).
- La voz (edge-tts) necesita `speech.platform.bing.com` en la red del entorno (ya añadido).
- Nunca pagar nada, no subir a YouTube sin que lo pida, y marcar siempre «contenido generado con IA».
- Temas ya hechos: Venus (día más largo que el año), por qué el cielo es azul, plátanos radiactivos,
  los pulpos tienen tres corazones, los flamencos no nacen rosas, un rayo es 5 veces más caliente que el Sol.
