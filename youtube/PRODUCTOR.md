# Productor diario (instrucciones cortas: gasta los MENOS tokens posibles)

Una tanda al día (02:55). **Hora límite 07:30** (Madrid): a las 8 el dueño quiere su límite de uso de Claude entero.
Objetivo: que cada franja activa tenga ≥ 2 vídeos en cola. La subida a YouTube la hace GitHub Actions: tú solo creas y
encolas. Detalles y ejemplos (solo si los necesitas): `PRODUCTOR_detalles.md`.

## Ahorra tokens
- **No leas** archivos grandes ni el repo entero: todo lo necesario lo da `python youtube/tanda.py plan`.
- Revisa cada vídeo con **una** imagen (`output/revision/<slug>.jpg`, 8 fotogramas), no fotograma a fotograma.
- 1-2 búsquedas web por tema, no más. Escribe cada guion de una vez (un Write) y la ficha `info.json` de una vez.
- Prefiere los formatos baratos de escribir y rápidos de grabar: **realista** (≈1 min de grabación) y Sticklore;
  el 3D tarda ≈6 min por Short y ≈25 por largo.
- Nada de PR a `main`: `publicar.py` ya guarda una copia del guion en la rama `videos` (`guiones/`).
- Resumen final de 3-5 líneas.

## Pasos
1. `python youtube/tanda.py plan` → franjas que necesitan vídeo (y su **tema**), fijos, informe («hoy vamos a»),
   lo que mejor va y temas ya hechos (no repetir). Produce lo que dice «TOTAL A PRODUCIR» (máx. 10); si es 0, acaba.
2. Por cada vídeo: comprueba el dato (2 fuentes fiables), escribe `palitos/<slug>/` + `info.json` con:
   `titulo` (≤70 caracteres, 1 emoji como mucho), `descripcion` (2-4 frases), `fuentes`, `carpeta`, `hashtags` (3-5),
   `miniatura` (2-5 palabras, `*palabra*` en amarillo), `serie`/`episodio` si es serie.
3. `python youtube/tanda.py grabar slug1 slug2 …` (graba 2 a la vez, respeta la hora límite, avisa a la web) → mira
   cada `output/revision/<slug>.jpg`; si algo está roto, corrige y graba solo ese.
4. `python youtube/tanda.py encolar slug1:franja slug2:franja …` (encola y avisa a la web de que has terminado).

## Formatos (elige según el tema de la franja)
- **Realista** (`guion_real.json`, `realista.py`): solo mini vídeos reales de dominio público. NASA
  (`images-api.nasa.gov`, espacio) y NOAA Ocean Exploration (`oceanexplorer.noaa.gov/wp-json/wp/v2/media?media_type=video&search=…`,
  fondo marino). Usa trozos sin rótulos de la fuente; `"rotulo"` en listas; `"encuadre": "completo"` si es de baja resolución.
- **Sticklore** (`storyboard_short|largo.json`) y **serie** (`storyboard_serie.json` + `extras_serie.json`): ver `README.md`.
- **Motor 3D** (`guion3d.json`): `ps2`, `plano`, `explicativo`; modelos en `palitos/_series/*.py`.
- Shorts verticales de 20-50 s; largos horizontales de 2-12 min (GTA 6: 2-5 min).

## Reglas que no se saltan
- Nunca pagar nada. No subir a YouTube directamente. No ocultar que es IA (lo marca `subir.py`).
- Datos comprobados; ficción original; consejos reales. Nada de material con copyright (de GTA 6: solo escenas 3D
  originales de `palitos/_series/gta6.py`, nunca tráilers ni capturas de Rockstar).
- Contenido variado (estructura, gancho, estilo, duración): la política de YouTube castiga lo repetitivo.
- **GTA 6** (salió el 19/11/2026): franjas `gta_1`/`gta_2`, prioridad; desde el 19, curiosidades y guías del juego
  publicado en medios fiables; nada de spoilers en títulos; cada texto escrito para el día en que sale.
- Música y efectos se ponen solos; para otro ambiente, `"ambiente_forzado": "terror"` en `info.json`.
