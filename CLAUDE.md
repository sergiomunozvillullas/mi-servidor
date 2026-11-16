# mi-servidor

## Videoclips (Editor TikTok de subtítulos)

- Código: `videoclip_web.py` (web) y `videoclip/` (lo que corre en GitHub Actions: `generar.py`, `estetico.py`,
  `letras.py`, `escenas.py`…). Las canciones viven en la rama `canciones`.
- **Estilos de referencia guardados**: `videoclip/estilos_referencia.md`. Si el usuario pide «un vídeo con mis
  lyrics con el estilo X» (póster verde, notas tipográficas, Apple blur, mixed media VFX, interfaz de móvil…),
  implementarlo según esa ficha y generarlo.
- Skill para ver vídeos: `/watch` (`.claude/skills/watch`). TikTok está permitido en la red del entorno.
