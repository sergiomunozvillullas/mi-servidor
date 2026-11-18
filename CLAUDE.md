# mi-servidor

Usuario no programador: responder siempre en español, paso a paso. Nunca pagar nada (ni APIs ni pruebas con tarjeta).
Ahorrar tokens: no leer archivos grandes enteros si no hace falta; el detalle de cada sistema está en su documento.

## claude-free (Claude Code con IAs gratuitas)
- Comando `claude-free` en la terminal del panel: FreeLLMAPI bajo demanda en 127.0.0.1:3001 (se apaga al salir).
  Código `claude_free/claude-free` + `claude_free.py`; detalle en el README. Claves en Render: `GOOGLE_AI_KEY`,
  `OPENROUTER_API_KEY`. Datos en `~/.servidor/freellmapi`. El Estudio Ritmo se quitó para ahorrar memoria.
- Interfaz web `/claude-free` (`claude_free_web.py` + `paginas/claude_free.html`): `claude -p --resume` por mensaje,
  stream-json por WebSocket; conversaciones en `~/.servidor/claude-free` (compartidas con la terminal).
- ☁️ Traer de la nube (`claude_nube.py`): login OAuth en `~/.cache/claude-cuenta`, lista vía `/v1/sessions`
  y `claude --teleport <id> -p` con `ANTHROPIC_BASE_URL` a `/claude-free/sin-ia` (no gasta plan).

## Videoclips (Editor TikTok de subtítulos)
- `videoclip_web.py` (web) y `videoclip/` (GitHub Actions). Canciones en la rama `canciones`.
- Estilos de referencia: `videoclip/estilos_referencia.md` («un vídeo con mis lyrics con el estilo X» → esa ficha).
- Ver vídeos: skill `/watch`. Skills de vídeo con GPU (open-higgsfield, MIT) desactivadas en `.claude/skills-desactivadas/`
  (no hay GPU y gastaban tokens); se reactivan con `git mv` si algún día hay GPU gratis.

## YouTube sin cara «Antes de Dormir» (detalle completo: `youtube/SISTEMA.md`)
- Producción: **`youtube/PRODUCTOR.md`** (corto) + **`python youtube/tanda.py plan|grabar|encolar`**. Formatos:
  Sticklore (`generar.py`), serie (`serie.py`), motor 3D (`generar3d.py`: ps2/plano/explicativo) y **realista**
  (`realista.py`: mini vídeos reales de NASA/NOAA, dominio público). Música y efectos propios: `ambiente.py`.
- Cola y datos en la rama `videos` (`cola.json` con franjas, `tema`, `fijos`; `publicados.json`, `estadisticas.json`,
  `seguimiento.json`, `informes.json`, `registro.json`, `estado.json`). `publicar.py` encola (NO sube a YouTube).
- GitHub Actions (`youtube.yml` + `subir.py`, cada hora, gratis): sube con `publishAt`, miniaturas, listas,
  estadísticas, seguimiento, tendencias; borra el MP4 al procesarse. Límite de YouTube ~10 subidas/24 h.
- Informe diario automático y gratis (`subir.informe_auto`, 01:23). Tareas de Claude (gastan plan; ventana 02:45-07:45 para
  que el usuario tenga el plan entero a las 8): productor diario 02:55 (hora límite 07:30) y análisis semanal domingo 02:45
  (`ANALISTA.md`), dentro de las sesiones fijas «🏭 Productor» y «🧠 Analista».
- Web Studio (`/youtube`: `youtube_web.py` + `paginas/youtube_studio.html`): oficina de bichitos, cifras, actividad,
  informe, franjas, listas. Render (srv-dbpkhfqfngtc73fmj68g) despliega `main`.
- GTA 6 (salió el 19/11/2026): franjas `gta_1`/`gta_2` hasta el 1/12, luego 1 al día; solo escenas 3D originales.
- Reglas: datos comprobados, ficción original, marcar siempre IA, sin material con copyright, contenido variado.
- Próximamente (pedido): TikTok, Instagram y 2 canales más de YouTube.
