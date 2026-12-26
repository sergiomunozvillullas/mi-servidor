# Sistema del canal Universo Curioso ES (detalle completo; CLAUDE.md tiene el resumen)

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
- **Studio** (web → `/youtube`, `youtube_web.py` + `paginas/youtube_studio.html`, estilo Apple): cifras, gráfica,
  franjas, «Contenido» (Todo / **Listas** = las mismas listas del canal, como carpetas / Publicados / Programados /
  En cola). Lo subido se ve desde YouTube; lo de la cola, desde el MP4 de la rama `videos`. (La app Cine se quitó.)
  `info.json` lleva `"carpeta"` (curiosidades, ciencia, espacio, animales, misterio, terror, historia, aventura),
  que decide la lista. Publicar en la rama `videos` (`publicar.py`) NO es subir a YouTube: lo sube Actions.
- Formato **serie** (`--formato serie`, `youtube/serie.py`): mini series verticales narradas en 2ª persona (estilo
  «Brote zombi» de TikTok): ficha DÍA/hora, tarjetas problema/regla/lista/dato/edificio/final en
  `palitos/<tema>/extras_serie.json`, subtítulos Anton con `*amarillo*` y `_rojo_`. Serie hecha: «Brote Z»
  episodios 1-3 (carpeta terror). Historias originales; los consejos de supervivencia, siempre comprobados.
- **Motor 3D** (`youtube/generar3d.py` + `youtube/motor3d/`, Three.js): estilos `ps2`, `plano` (vector plano) y
  `explicativo` (3D horizontal) y `juguete` (muñecos 3D cabezones, chat, opciones A/B, titular Lilita One; serie
  «¿Qué harías?», `palitos/_series/que_harias.py`: cada dilema en 3 partes, franja `que_harias` 19:30, 1 parte al día). Guiones en `palitos/<tema>/guion3d.json`, generados por `palitos/_series/*.py`.
  Series hechas: «Niebla» (PS2, 3 capítulos, misterio), «Naufragio» (vector plano, 5 episodios, aventura) y
  «Tecnología por dentro» (3D explicativo, 10 vídeos de ~2 min, ciencia). Revisar siempre fotogramas: en vertical la
  cámara debe ir lejos (el campo horizontal es estrecho).
- **YouTube automático** (pedido por el usuario): **10 vídeos al día**: 6 Shorts verticales de 20-50 s y 4 largos
  horizontales de 2-12 min, en 10 franjas (manana 9:00 S, largo_manana 10:00 L, media_manana 11:00 S,
  largo_mediodia 12:00 L, mediodia 14:00 S serie, sobremesa 16:00 S, largo_tarde 17:00 L, tarde 19:00 S, noche 21:00
  L, trasnoche 22:30 S). `cola.json`, `publicados.json`, `estadisticas.json`, `playlists.json`, `tendencias.json` y
  `referencias.json` viven en la rama `videos`. GitHub Actions (`.github/workflows/youtube.yml` + `youtube/subir.py`,
  cada hora) programa con `publishAt` lo de hoy y mañana, sube la miniatura de diseño (`miniatura.py` →
  `<vídeo>.mini.jpg`), pone hashtags y descripción, mete cada vídeo en la lista de su carpeta, de su serie y «Shorts ⚡»,
  marca `containsSyntheticMedia`, guarda estadísticas y tendencias, y **borra el MP4 en cuanto YouTube lo ha
  procesado** (compactando la rama). Banner y descripción del canal: `youtube/canal/` + `canal.py` (se aplican solos
  una vez; el logo `canal/logo.png` se sube a mano en YouTube Studio, la API no deja).
  Conexión del canal y pausa: web → `/youtube` (secretos YT_CLIENT_ID/SECRET/REFRESH_TOKEN en GitHub; el permiso
  incluye `youtube` para listas y banner). La producción la hace una tarea programada de Claude (1 vez al día, 03:07, hora límite 07:40; gasta uso del plan de Claude: la ventana de 5 h empieza con el analista a las 03:04 y se cierra a las 07:55, para que el usuario tenga su límite entero a las 8)
  siguiendo `youtube/PRODUCTOR.md`, que primero mira `python youtube/analisis.py` (qué funciona) y `tendencias.json`.
- **Límite de YouTube**: el canal sube ~10 vídeos cada 24 h (`limite_diario` en `cola.json`; `subir.py` no se pasa).
  **GTA 6** (sale el 19/11/2026): 2 vídeos al día hasta el 1/12 (franjas `gta_1` 13:00 y `gta_2` 20:00, prioridad 1)
  y 1 al día después (`gta_2`); `sobremesa` apagada y `trasnoche` desde el 2/12. Guiones en `palitos/_series/gta6.py`
  (escenas 3D originales: nunca material de Rockstar). Carpeta/lista «Videojuegos 🎮» y «GTA 6 · Serie completa».
- **Vídeos REALISTAS** (aprobado por el usuario): `youtube/realista.py` + `palitos/<slug>/guion_real.json`: SOLO mini
  vídeos reales encadenados (nada de fotos fijas) de fuentes de dominio público: NASA (`images-api.nasa.gov`) y NOAA
  Ocean Exploration (`oceanexplorer.noaa.gov/wp-json/wp/v2/media?media_type=video&search=…`). Usar trozos SIN rótulos de
  la fuente, `"rotulo"` para listas, `"encuadre": "completo"` para clips de baja resolución. Hechos: «16 amaneceres»
  (ISS), «pulpo a 7.000 m» y «7 criaturas del fondo del mar» (largo). Wikimedia Commons da 429 desde aquí.
- **Fijos**: `cola.json` → `"fijos": [{"ruta","fecha","hora"}]` publica un vídeo concreto a un día y hora concretos, antes
  que las franjas (respeta el límite diario). El 18/11 el usuario eligió «3 GTA + 3 realistas» (no el 80 % GTA).
- **Rutina**: cada franja de `cola.json` tiene `tema` fijo (lo puede cambiar el analista según estadísticas, con
  `tema_motivo`); `minimo_por_franja` = 2 y ninguna franja activa puede quedar a 0 (el productor rellena primero las
  vacías; `subir.prestado()` presta un vídeo del mismo tipo como red de seguridad).
- La web (Studio) tiene «Actividad» (`registro.json` de la rama `videos`, lo escriben `subir.py` y `publicar.py`) y
  colores por estado: morado programado, verde subido, rojo eliminado, gris oculto, azul solo en GitHub.
- Próximamente (el usuario lo pidió para después): subir los mismos vídeos a TikTok e Instagram, y 2 canales de
  YouTube más.
- **Seguimiento cada hora** (Actions, gratis): `subir.seguimiento()` escribe `seguimiento.json` (vistas última hora,
  media, tendencia, retención de YouTube Analytics si el permiso `yt-analytics.readonly` y la API están activos) y
  registra alertas 🔥 cuando un vídeo despega. Las tareas de Claude (analista 03:04 y productor 03:07, 1 vez al día, hasta 10 vídeos, hora límite 07:40) se
  lanzan DENTRO de sesiones fijas con el repo («🏭 Productor de vídeos» y «🧠 Analista del canal»); las sesiones nuevas
  sin repositorio no pueden trabajar.
- **Informe diario** (pedido por el usuario): tarea programada a las 03:04 (Madrid) que sigue `youtube/ANALISTA.md` y
  añade a `informes.json` (rama `videos`) un informe breve: funciona, ganchos, mejorar, otros canales, probar. La web lo
  muestra en blanco y negro y el productor aplica sus «probar». La web también muestra el top de vídeos (vistas/hora),
  la actividad (3 últimas + hoja con todo) y flechas para mover las franjas en el ordenador.
- **Oficina** (arriba del Studio, inspirada en un TikTok del usuario): un bichito pixelado por cada proceso real
  (Tendencias, Analista, Guionista, Animador, Voz, Músico, Miniaturas, Publicador, Estadísticas). Teclea cuando su
  tarea está en marcha (informe 03:04, productor 03:07, Actions cada hora a las :23 UTC) y duerme si
  espera; cinta con los vídeos en cola. Si se cambian horarios de tareas, actualizar `PRODUCTOR` en el HTML.
- **Música y efectos** (`youtube/ambiente.py`, pedido por el usuario): todo vídeo nuevo sale con música de fondo
  SINTETIZADA aquí (sin copyright; distinta en cada vídeo) según su carpeta: lofi (curiosidades/ciencia/animales/
  historia), espacio, misterio, terror (dron, latidos, viento, stingers, grito lejano), aventura, synthwave
  (videojuegos/GTA), comedia; y un kit de efectos sincronizado con el guion como en los reels de referencia (whoosh en
  cortes, riser+sub en portada, pop+ding en datos, click en listas, impacto final, y palabras que disparan sonido:
  alarma→sirena, vibra→móvil, grito, explosión, latidos, puerta, récords→brillo). Ducking bajo la voz y -14 LUFS.
  Lo llama `generar.escribir_meta`; `python youtube/ambiente.py --todos` para los ya hechos. Risas de comedia: no hay
  sintetizadas (sonarían falsas).
- La voz (edge-tts) necesita `speech.platform.bing.com` en la red del entorno (ya añadido).
- Nunca pagar nada, no subir a YouTube sin que lo pida, y marcar siempre «contenido generado con IA».
- Temas ya hechos: Venus (día más largo que el año), por qué el cielo es azul, plátanos radiactivos,
  los pulpos tienen tres corazones, los flamencos no nacen rosas, un rayo es 5 veces más caliente que el Sol.
