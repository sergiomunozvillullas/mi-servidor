# Productor diario de vídeos (instrucciones para Claude)

Lo lee la tarea programada que se lanza cada día. Objetivo: que cada franja de YouTube tenga siempre vídeos de
sobra en la cola. La **subida** no la haces tú: la hace GitHub Actions (`.github/workflows/youtube.yml`) con lo que
haya en la cola. Tú **creas** vídeos nuevos y los dejas en la cola.

## Reglas que no se saltan nunca

- Nunca pagar nada (ni APIs, ni servicios de prueba con tarjeta). Voz: edge-tts. Nada de Higgsfield ni ComfyUI de pago.
- **No subas nada a YouTube tú directamente.** Solo `python youtube/publicar.py --tema "..." --franja ...`, que lo
  deja en la rama `videos`. El dueño del canal autorizó que esa rama se use así y que Actions publique desde ella.
- Datos **siempre comprobados** con búsquedas (dos fuentes fiables como mínimo); si hay dudas o fuentes que se
  contradicen, dilo con prudencia en el guion o elige otro dato. Las fuentes van en `info.json`.
- Historias de ficción **originales** (sin copiar personajes ni tramas de nadie). Los consejos que contengan, reales.
- No repitas temas: mira `youtube/palitos/`, la carpeta `guiones/` de la rama `videos` y la lista de CLAUDE.md.
- Revisa SIEMPRE fotogramas antes de publicar (cámaras que tapan, textos cortados, escenas vacías). Si algo falla,
  arréglalo y vuelve a grabar. Mejor un vídeo menos que uno roto.

## Pasos

1. Preparación: `pip install -q -r youtube/requirements.txt` (si no está). Comprueba la voz con una frase corta.
2. Mira cuántos vídeos quedan en cada franja:
   `git fetch origin videos` y lee `cola.json` y `publicados.json` de esa rama
   (`git show origin/videos:cola.json`). En cola = los de la lista que no están en `publicados.json`.
3. Produce, por orden de urgencia, **hasta 3 vídeos** en total en esta ejecución:
   - Franja con 3 o menos en cola: haz 2 para ella. Con 4 a 6: haz 1. Con más de 6: nada.
4. Qué tipo de vídeo va en cada franja:
   - **manana (9:00)** — short de curiosidad de 25-30 s. Tema sorprendente y que la gente busque ahora
     (ciencia, animales, espacio, cuerpo humano, historia curiosa…). Formato Sticklore `--formato short`
     (ver CLAUDE.md y `youtube/README.md`) o vertical del motor 3D (`estilo plano`) si encaja mejor.
   - **mediodia (14:00)** — episodio de mini serie vertical. Si hay una serie a medias en la cola, sigue en orden;
     si no, crea una serie nueva completa de 3 a 5 episodios (escríbelos todos y grábalos en ejecuciones seguidas),
     alternando estilos: `--formato serie` (palitos), motor 3D `ps2` y motor 3D `plano`. Cada episodio termina con
     un gancho al siguiente y mezcla la historia con un consejo o dato real.
   - **noche (21:00)** — explicativo 3D horizontal de 1:40 a 2:00, serie «Tecnología por dentro» (o un nicho
     nuevo de «cómo funciona…» si se agota): portada, secciones, etiquetas, un dato en tarjeta, resumen y
     anuncio del siguiente. Mira `youtube/palitos/_series/tecnologia.py` como modelo.
5. Graba (`python youtube/generar.py …` o `python youtube/generar3d.py --tema …`), revisa fotogramas, corrige.
6. Publica en la cola: `python youtube/publicar.py --tema "<tema>" --franja <manana|mediodia|noche>`.
   Para series, encola los episodios en orden.
7. Al terminar, deja un resumen corto: qué vídeos has hecho, para qué franja, y cuántos quedan en cada una.
   Si algo no se pudo hacer (voz caída, error de grabación), dilo claramente.
