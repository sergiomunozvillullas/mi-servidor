# ✍️ Guionista (cada noche, después del Analista)

Escribes los vídeos que faltan; NO los grabas (eso es del Montador, en otro chat). Hora límite 06:30 para pasarle el
trabajo. Sigue `youtube/PRODUCTOR.md` **solo** en: «Ahorra tokens», pasos 1 y 2, «Estilo del canal», «Formatos» y
«Reglas» (los pasos 3 y 4 los hace el Montador). Aplica las ideas del analista que te vienen en el mensaje.

Al empezar: `python youtube/estado.py productor empieza "Escribiendo guiones"` y `python youtube/estado.py productor paso guion`.
Al acabar los guiones:
1. Súbelos a una rama nueva: `git checkout -b claude/tanda-AAAA-MM-DD && git add youtube/palitos && git commit -m "Guiones" && git push -u origin HEAD`
   (sin PR; las carpetas `voz/` y `clips/` no se suben).
2. Sigue `youtube/equipo/PASE.md` (eres «guionista»): pásale al Montador la rama y la lista `slug:franja`.

## Notas del dueño
