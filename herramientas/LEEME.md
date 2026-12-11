# Herramientas para hacer vídeos (instaladas el 10/12/2026, las pidió el dueño)

Skills (en `.claude/skills/`, se cargan solas en cada sesión):
- **hyperframes**, hyperframes-cli, media-use, style-sampling, reverse-any-video, slideshow — HeyGen HyperFrames
  (Apache-2.0): vídeo hecho con HTML → MP4 (`npx hyperframes`). Solo herramientas locales gratis: nada de cuenta HeyGen de pago.
- **ffmpeg-skill** (MIT): 41 herramientas de edición con FFmpeg (`python3 .claude/skills/ffmpeg-skill/scripts/<x>.py`).
- **animate** (delphi-ai): animaciones web (React/Framer Motion), útil para composiciones HTML.
- **openmontage-*** (OpenMontage, AGPL-3.0): Remotion, Manim, Three.js, Lottie, edición y análisis con ffmpeg.
  Se han quitado las que solo funcionan con servicios de pago (ElevenLabs, HeyGen, Flux…).

Blender 3D + **MCP for Blender** (ahujasid, GPL-3.0; `herramientas/blender/addon.py`):
1. `bash herramientas/blender/arrancar.sh` (instala Blender 4.0 si falta y lo abre sin pantalla, puerto 9876).
2. Con MCP: el servidor `blender` de `.mcp.json` (`uvx mcp-for-blender`) da las herramientas `mcp__blender__*`
   en las sesiones que empiezan con Blender ya abierto.
3. Sin MCP: `python3 herramientas/blender/blender.py codigo '<python de bpy>'` o `archivo script.py` (render con EEVEE/Cycles en CPU).
Reglas de siempre: nada de pago, nada con copyright, marcar IA.
