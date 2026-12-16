# mi-servidor

Usuario no programador: responder siempre en español. Nunca pagar nada (ni APIs ni pruebas con tarjeta).
**Estilo obligatorio (skill `breve`)**: sin relleno, frases de 3-6 palabras, herramientas primero, resultado, parar. No narrar.
Ahorrar tokens: no leer archivos grandes enteros si no hace falta; el detalle de cada sistema está en su documento.

## Videoclips (Editor TikTok de subtítulos)
- `videoclip_web.py` (web) y `videoclip/` (GitHub Actions). Canciones en la rama `canciones`.
- Estilos de referencia: `videoclip/estilos_referencia.md` («un vídeo con mis lyrics con el estilo X» → esa ficha).
- Ver vídeos: skill `/watch`.
  (no hay GPU y gastaban tokens); se reactivan con `git mv` si algún día hay GPU gratis.

## Herramientas de vídeo (10/12)
- Skills HyperFrames, ffmpeg-skill, animate, OpenMontage y Blender 3D con MCP: ver `herramientas/LEEME.md`
  (Blender: `bash herramientas/blender/arrancar.sh`).

## YouTube sin cara «Universo Curioso ES» (detalle completo: `youtube/SISTEMA.md`)
- Producción: **`youtube/PRODUCTOR.md`** (corto) + **`python youtube/tanda.py plan|grabar|encolar`**. Formatos:
  Sticklore (`generar.py`), serie (`serie.py`), motor 3D (`generar3d.py`: ps2/plano/explicativo) y **realista**
  (`realista.py`: mini vídeos reales de NASA/NOAA, dominio público). Serie «¿Qué harías?» (14/12): estilo `juguete`
  del motor 3D, dilemas en 3 partes (`palitos/_series/que_harias.py`, franja `que_harias`). Música y efectos propios: `ambiente.py`.
- Cola y datos en la rama `videos` (`cola.json` con franjas, `tema`, `fijos`; `publicados.json`, `estadisticas.json`,
  `seguimiento.json`, `informes.json`, `registro.json`, `estado.json`). `publicar.py` encola (NO sube a YouTube).
- GitHub Actions (`youtube.yml` + `subir.py`, cada hora, gratis): sube con `publishAt`, miniaturas, listas,
  estadísticas, seguimiento, tendencias; borra el MP4 al procesarse. Tope propio: 20 subidas/24 h por canal (desde 24/11; antes 10).
- Informe diario automático y gratis (`subir.informe_auto`, 01:23). Tareas de Claude (gastan plan; ventana 02:58-07:58 para
  que el usuario tenga el plan entero a las 8): productor diario 03:04 (hora límite 07:30) y análisis diario 02:58 (cada día manda 3 «probar»: 1 vídeo NUEVO estilo nunca probado, ≥1 MÍO que funciona, 1 de OTROS canales; el resto normal; y decide la `hora` de cada franja en `cola.json` según `analisis.py`)
  (`ANALISTA.md`), cadena de chats NUEVOS cada noche: el «🏭 Jefe de equipo» (02:58) crea «🧠 Analista · DD/MM» → «✍️ Guionista» → «🎬 Montador»
  (`youtube/equipo/*.md`; se pasan un resumen con `estado.py pase`, que la web enseña en la oficina).
- Respuestas automáticas a comentarios desde el 04/12 (`youtube/comentarios.py`, Gemini, máx. 15/pasada, salta spam) en los 4 canales.
- Web Studio (`/youtube`: `youtube_web.py` + `paginas/youtube_studio.html`): oficina de bichitos, cifras, actividad,
  informe, franjas, listas. Render (srv-dbpkhfqfngtc73fmj68g) despliega `main`.
- GTA 6 (salió el 19/11/2026): franjas `gta_1`/`gta_2` hasta el 1/12, luego 1 al día; solo escenas 3D originales.
- Reglas: datos comprobados, ficción original, marcar siempre IA, sin material con copyright, contenido variado.
- Próximamente (pedido): TikTok e Instagram.

## Canal 2 «El Mundo en 4 Horas» (noticias, 100 % realista, gratis)
- `youtube/noticias.py` + `.github/workflows/noticias.yml` (cada 4 h): Google Noticias (RSS) → importancia por nº de medios →
  Gemini gratis (secreto `GOOGLE_AI_KEY`, se activa desde la web) elige 4 (5-6 si hay bombazo) y escribe → Mixkit + `realista.py`
  → `subir.py` (fijos con `"ahora": true`). Datos en la rama `noticias`; llave `YT2_REFRESH_TOKEN`; identidad en `youtube/canal2/`.
- Cada tanda también 1 largo horizontal 2-5 min («Últimas 4 horas»; +1 «A fondo» si hay bombazo). Noticias sin subir >8 h se descartan.
- Domingos 17:37: resumen de la semana (`noticias.py --semanal`, largo horizontal 2-5 min) para las 20:00.
- Web Studio con selector de canal (`?canal=2`) y un cuadrado por canal abajo. No gasta plan de Claude.

## Canal 3 «Caja Negra» (aviación, gratis, sin Claude)
- Nicho elegido con `youtube/nichos/` (pasa demanda + competencia + prueba). `youtube/aviacion.py` + `.github/workflows/aviacion.yml`
  (08:17 y 15:17): tema de `youtube/canal3/temas.txt` → artículo de Wikipedia ES → Gemini escribe solo con eso → Mixkit + `realista.py`.
  3 Shorts + 1 largo por tanda, programados a horas fijas. Rama `aviacion`; llave `YT3_REFRESH_TOKEN`; identidad `youtube/canal3/`.

## Canal 4 «Trazo Vivo» (animación 3D, dilemas «¿Qué harías?»)
- `.github/workflows/animacion.yml` (cada hora) + `subir.py`: publica la cola de la rama `animacion` (franja `que_harias`, 19:30).
  Llave `YT4_REFRESH_TOKEN`; identidad `youtube/canal4/` (banner, logo y descripción ya puestos a mano el 15/12).
- 4 historias a la vez (16/12): franjas `que_harias`, `_2`, `_3`, `_4` (19:30, 12:30, 15:30, 21:30), 1 parte de cada al día.
  Rutina diaria (05:23 UTC, gratis): `youtube/trazo.py` — a cada franja con ≤1 parte pendiente, Gemini le inventa un dilema
  y se graban sus 3 partes (estilo juguete). La serie se movió del canal 1 al 4 el 15/12 (11 partes ya salieron también en el canal 1).
