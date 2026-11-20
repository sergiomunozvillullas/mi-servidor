# Productor diario (instrucciones cortas: gasta los MENOS tokens posibles)

Una tanda al día (03:04). **Hora límite 07:30** (Madrid): a las 8 el dueño quiere su límite de uso de Claude entero.
Objetivo: que cada franja activa tenga ≥ 2 vídeos en cola. La subida a YouTube la hace GitHub Actions: tú solo creas y
encolas. Detalles y ejemplos (solo si los necesitas): `PRODUCTOR_detalles.md`.

## Ahorra tokens
- **No leas** archivos grandes ni el repo entero: todo lo necesario lo da `python youtube/tanda.py plan`.
- Revisa cada vídeo con **una** imagen (`output/revision/<slug>.jpg`, 8 fotogramas), no fotograma a fotograma.
- 1-2 búsquedas web por tema, no más. Escribe cada guion de una vez (un Write) y la ficha `info.json` de una vez.
- Realista graba en ≈1 min; la cinemática 3D de GTA, ≈10 min por Short (hazla mientras escribes los demás).
- Nada de PR a `main`: `publicar.py` ya guarda una copia del guion en la rama `videos` (`guiones/`).
- Resumen final de 3-5 líneas.

## Pasos
1. `python youtube/tanda.py plan` → franjas que necesitan vídeo (y su **tema**), fijos, informe («hoy vamos a»),
   lo que mejor va y temas ya hechos (no repetir). Produce lo que dice «TOTAL A PRODUCIR» (máx. 10); si es 0, acaba.
2. Por cada vídeo: comprueba el dato (2 fuentes fiables), escribe `palitos/<slug>/` + `info.json` con:
   `titulo` (≤70 caracteres, 1 emoji como mucho), `descripcion` (2-4 frases), `fuentes`, `carpeta`, `hashtags` (3-5),
   `miniatura` (2-5 palabras, `*palabra*` en amarillo), `serie`/`episodio` si es serie, y `prueba`: el punto de
   «HOY VAMOS A» que aplica ese vídeo, copiado tal cual (así el analista mide si funcionó; vacío si ninguno).
   **Reparto de cada día** (lo pidió el dueño): 1 vídeo con el punto «NUEVO» (estilo nunca probado), ≥1 con «MÍO» (lo
   nuestro que funciona) y 1 con «OTROS» (lo que funciona en otros canales); el resto, como siempre. Empieza por esos 3.
3. `python youtube/tanda.py grabar slug1 slug2 …` (graba 2 a la vez, respeta la hora límite, avisa a la web) → mira
   cada `output/revision/<slug>.jpg`; si algo está roto, corrige y graba solo ese.
4. `python youtube/tanda.py encolar slug1:franja slug2:franja …` (encola y avisa a la web de que has terminado).

## Estilo del canal (desde el 17/11/2026, lo pidió el dueño): REALISTA Y DE CINE, nada de monigotes
Copia el estilo de sus vídeos de referencia (`referencias_vistas/` en la rama `videos`): bandas negras de cine, color
de película (contraste, poco saturado), grano, cámara lenta, planos bonitos y tranquilos, un título pequeño con letras
separadas al empezar, música y efectos. Lo hacen solos `"cine": true` (por defecto en realista) + `"titulo"`.
- **Vídeos normales → formato realista** (vídeo real de NASA/NOAA/Mixkit). Usa `"velocidad": 0.6-0.8` en planos tranquilos
  (cámara lenta) y `"fundido": true` en 2-4 cambios clave. Sticklore y monigotes: ya no, salvo que el dueño lo pida.
- **GTA 6 → cinemática con vídeo REAL** (lo eligió el dueño; el 3D no parecía GTA): planos reales de Miami (Vice City
  está inspirada en Miami), neones, autopistas de noche, deportivos, sirenas, atracos… de **Mixkit** (gratis, sin clave):
  `python youtube/mixkit.py "miami" "police car" …` → mira `output/revision/mixkit_<busqueda>.jpg` y copia las url al
  `guion_real.json` (ejemplo: `palitos/gta6-lucia-la-clave-de-gta-6/`). **Estilo elegido por el dueño: el de la cinemática de Lucía**:
  `"tono": "neon"`, noche, neón rojo/morado, personaje con chaqueta de cuero, coches y aparcamientos oscuros, cámara
  lenta (búsquedas que funcionan: «neon car», «woman walking at night», «police car», «miami», «highway night»). La voz cuenta datos reales del juego; nunca
  digas que las imágenes son del juego (descripción: «Imágenes reales de Mixkit: no son del juego ni de Rockstar»).
  Nada de tráilers, capturas, música ni personajes de Rockstar. Mixkit vale también para otros temas (ciudades, gente…).

## Formatos (elige según el tema de la franja)
- **Realista** (`guion_real.json`, `realista.py`): solo mini vídeos reales libres. NASA
  (`images-api.nasa.gov`, espacio) y NOAA Ocean Exploration (`oceanexplorer.noaa.gov/wp-json/wp/v2/media?media_type=video&search=…`,
  fondo marino). Para ciudad, gente, coches o naturaleza que no sea NASA/NOAA: Mixkit (`mixkit.py`). Usa trozos sin rótulos de la fuente; `"rotulo"` en listas; `"encuadre": "completo"` si es de baja resolución.
- **Sticklore** (`storyboard_short|largo.json`) y **serie** (`storyboard_serie.json` + `extras_serie.json`): ver `README.md`.
- **Motor 3D** (`guion3d.json`): `ps2`, `plano`, `explicativo`; modelos en `palitos/_series/*.py`.
- **Canal «Universo Curioso ES» 🌙** (desde el 18/11): 9 Shorts verticales de 20-50 s y **1 solo largo al día** (franja `noche`,
  21:30, 3-10 min, misterio o recopilación «para ver antes de dormir»): los largos sacaban 1-2 vistas y los Shorts 600-1.100.
  Lo que más funciona: series de misterio/terror (Brote Z, Niebla) y datos impactantes. 

## Reglas que no se saltan
- Nunca pagar nada. No subir a YouTube directamente. No ocultar que es IA (lo marca `subir.py`).
- Datos comprobados; ficción original; consejos reales. Nada de material con copyright (de GTA 6: solo escenas 3D
  originales de `palitos/_series/gta6.py`, nunca tráilers ni capturas de Rockstar).
- Contenido variado (estructura, gancho, estilo, duración): la política de YouTube castiga lo repetitivo.
- **GTA 6** (salió el 19/11/2026): franjas `gta_1`/`gta_2`, prioridad; desde el 19, curiosidades y guías del juego
  publicado en medios fiables; nada de spoilers en títulos; cada texto escrito para el día en que sale.
- Música y efectos se ponen solos; para otro ambiente, `"ambiente_forzado": "terror"` en `info.json`.

## Miniserie fija (pedido del dueño, 20/11)
- La franja `mediodia` (14:00) es SIEMPRE un episodio de miniserie ANIMADA (serie.py / motor 3D plano, terror o aventura).
- Cada miniserie dura **5 capítulos** exactos. Al acabar los 5, empieza otra serie nueva (tema distinto) sin hueco.
- Estado: Naufragio 5/5 ✔ · Brote Z 4/5 (falta ep. 5: «¿qué te pide a cambio?») · Niebla 3 (cerrada) → siguiente serie nueva tras Brote Z.
- Cada día el guionista deja ≥1 episodio listo en `mediodia`.
