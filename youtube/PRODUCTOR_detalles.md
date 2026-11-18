# Productor: detalles y ejemplos (consulta puntual; las instrucciones del día están en PRODUCTOR.md)

Lo lee la tarea programada que se lanza **una vez al día (03:07)**, para gastar menos uso de Claude (todo el trabajo automático cae entre las 03:00 y las 08:00, así a las 8 el dueño tiene su plan entero). Objetivo: que el canal «Universo Curioso ES»
publique **10 vídeos al día** (6 Shorts verticales de 20-50 s + 4 largos horizontales de 2 a 12 min), que cada
franja tenga siempre vídeos de sobra en la cola y que el canal **aprenda de sus estadísticas**.

La **subida** no la haces tú: la hace GitHub Actions (`.github/workflows/youtube.yml` + `youtube/subir.py`) con
lo que haya en la cola. Ese mismo proceso pone título, descripción, hashtags, miniatura de diseño, lista de
reproducción (carpeta y serie) y la marca de «contenido sintético». Tú **creas** vídeos nuevos y los encolas.

## Reglas que no se saltan nunca

- Nunca pagar nada (ni APIs, ni servicios de prueba con tarjeta). Voz: edge-tts. Nada de Higgsfield ni ComfyUI de pago.
- **No subas nada a YouTube tú directamente.** Solo `python youtube/publicar.py --tema "..." --franja ...`, que lo
  deja en la rama `videos`. El dueño del canal autorizó que esa rama se use así y que Actions publique desde ella.
- Siempre se marca como IA (lo hace `subir.py`); no lo quites ni lo disimules en títulos o descripciones.
- Datos **siempre comprobados** con búsquedas (dos fuentes fiables como mínimo); si hay dudas o fuentes que se
  contradicen, dilo con prudencia o elige otro dato. Las fuentes van en `info.json`.
- Historias de ficción **originales** (sin copiar personajes, tramas, nombres ni estética de nadie). Los consejos
  que contengan, reales y comprobados.
- **Política de YouTube de contenido repetitivo / producido en masa** (desmonetiza canales): cada vídeo tiene que
  aportar algo propio (guion escrito para ese tema, datos concretos, explicación clara). Nada de plantillas
  idénticas con solo el tema cambiado; varía estructura, gancho, estilo visual y duración.
- No repitas temas: mira `youtube/palitos/`, la carpeta `guiones/` de la rama `videos` y la lista de CLAUDE.md.
- Revisa SIEMPRE fotogramas antes de publicar (cámaras que tapan, textos cortados, escenas vacías) y también la
  miniatura `.mini.jpg`. Si algo falla, arréglalo y vuelve a grabar. Mejor un vídeo menos que uno roto.
- Sin silencios largos (el generador ya los recorta; no metas pausas artificiales).

## Las franjas normales (hora de Madrid)

| id | hora | qué va |
|---|---|---|
| `manana` | 09:00 | **Short** de curiosidad / dato en tendencia |
| `largo_manana` | 10:00 | **Largo** |
| `media_manana` | 11:00 | **Short** de ciencia, espacio, cuerpo humano… |
| `largo_mediodia` | 12:00 | **Largo** |
| `mediodia` | 14:00 | **Short** episodio de mini serie |
| `sobremesa` | 16:00 | **Short** de dato en tendencia (APAGADA por el límite de YouTube) |
| `largo_tarde` | 17:00 | **Largo** |
| `tarde` | 19:00 | **Short** de misterio, terror o supervivencia (o episodio de otra serie) |
| `noche` | 21:00 | **Largo** (el más trabajado del día) |
| `trasnoche` | 22:30 | **Short** de misterio / terror (desde el 2 de diciembre) |

- **Shorts: verticales 1080×1920, entre 20 y 50 segundos** (nunca más de 59 s).
- **Largos: horizontales 1920×1080, entre 2 y 12 minutos.** Ve rotando duraciones (unos de 2-4 min, otros de 6-10) y
  quédate con lo que mejor retenga según las estadísticas.

## ESPECIAL GTA 6 (pedido por el dueño)

GTA 6 sale el **jueves 19 de noviembre de 2026** (00:00 en la España peninsular, PS5 y Xbox Series).
**Límite de YouTube: el canal sube como máximo ~10 vídeos cada 24 h** (`limite_diario` en `cola.json`; `subir.py`
no se pasa). Por eso el reparto diario es:

- **Hasta el 1 de diciembre**: **2 vídeos de GTA 6 al día** (franjas `gta_1` 13:00 y `gta_2` 20:00) + 8 normales
  (la franja `sobremesa` está apagada y `trasnoche` empieza el 2 de diciembre).
- **Desde el 2 de diciembre**: **1 vídeo de GTA 6 al día** (`gta_2`, 20:00) + 9 normales. Seguimos con lo de siempre.
- Las franjas GTA tienen **prioridad 1**: se suben antes que las normales, también las de mañana (`subir.py` las programa
  primero, así el cupo de ~10 diarias nunca deja un día sin GTA). Mantén siempre **al menos 2 vídeos GTA en cola**. Cada una admite Short (20-50 s) o largo
  (2-5 min): alterna, y mira en `analisis.py` qué funciona mejor.
- **Ojo con las fechas en el texto**: escribe cada guion para el día en que va a salir (no «sale este jueves» en un
  vídeo que se publica después del lanzamiento).

- **Antes del 19**: novedades, cuenta atrás, lanzamiento, horarios, precio, protagonistas, Leonida, historia, récords.
  **Desde el 19**: cosas del juego ya publicado: curiosidades, secretos, guías y trucos para empezar, lugares, vehículos,
  récords de ventas, notas de la crítica, easter eggs… **solo lo que esté publicado en medios fiables** (busca, cita
  fuentes en `info.json`; si es un rumor o un descubrimiento de jugadores sin confirmar, dilo así). Nada de spoilers del
  final en títulos ni miniaturas; si un vídeo tiene spoilers, avísalo en los primeros segundos.
- **Imágenes**: escenas 3D **originales** (`palitos/_series/gta6.py`: avenida tropical al atardecer o de noche,
  playa, mapa esquemático de Leonida, tarjetas de datos y listas). **Nunca** tráilers, capturas, logotipos ni música de
  Rockstar ni de otros canales: no hay clips de GTA 6 «sin copyright»; todo es de Rockstar/Take-Two y puede traer
  reclamaciones de Content ID o avisos de copyright al canal. Tampoco imites el estilo de las portadas oficiales.
- **Cómo hacerlos**: añade vídeos a `VIDEOS` en `palitos/_series/gta6.py` (slug `gta6-…`, `formato` vertical u
  horizontal), ejecútalo y graba con `python youtube/generar3d.py --tema "gta6 …"`. Varía escenas y estructura entre
  vídeos (no la misma plantilla siempre). Shorts 20-50 s; largos 2-5 min (~330-700 palabras).
- Carpeta `videojuegos`, serie `GTA 6` (lista «GTA 6 · Serie completa»), hashtags `#gta6 #gtavi …`, y miniatura con
  un texto corto y potente.
- Encola con `python youtube/publicar.py --tema "gta6 …" --franja gta_1` (o `gta_2`).

## Rutina: ninguna franja vacía

- Cada franja de `cola.json` tiene su **`tema`** (formato + temática fija: «10:00 largo 3D ¿Cómo funciona…?», «19:00 Short
  de misterio»…). Haz los vídeos de cada franja **según su tema**: así el canal tiene una estructura reconocible.
- **Ninguna franja activa puede quedarse sin vídeo.** Primero rellena las que tienen 0, luego las que tienen 1, hasta
  que todas tengan al menos `minimo_por_franja` (2). Solo después, adelanta trabajo.
- Si aun así una franja se vacía, `subir.py` le presta un vídeo de la franja con más del mismo tipo (red de seguridad,
  no la norma).
- El **analista** puede cambiar el `tema` de una franja cuando las estadísticas lo justifiquen (lo dice en el informe y
  deja `tema_motivo`). Tú sigue siempre el tema que haya en `cola.json`.

## Estilo REALISTA (aprobado por el dueño, en prueba)

Además de la animación, se pueden hacer vídeos con **mini vídeos reales** encadenados (nada de fotos fijas):
`python youtube/realista.py --tema "…"` con `palitos/<slug>/guion_real.json` (ver la cabecera de `realista.py`).
Fuentes de dominio público: **NASA** (`images-api.nasa.gov`, espacio) y **NOAA Ocean Exploration**
(`oceanexplorer.noaa.gov/wp-json/wp/v2/media?media_type=video&search=…`, fondo marino). Usa solo trozos SIN rótulos
ni créditos de la fuente (mira una hoja de fotogramas segundo a segundo antes), pon `"rotulo"` para listas numeradas y
`"encuadre": "completo"` para clips de poca resolución en Shorts. Créditos en la descripción. Mezcla este estilo con
la animación y compara en `analisis.py` (estilo `realista`).

## HORA LÍMITE: 07:40 (hora de Madrid)

El dueño usa Claude desde las 8:00 y quiere tener su límite de uso entero. La ventana de uso empieza con el analista
(03:31) y se cierra a las 07:55. **Mira la hora (`TZ=Europe/Madrid date +%H:%M`) antes de empezar cada vídeo**: si son
las 07:40 o más, no empieces otro; termina el que estés haciendo, encola lo hecho, ejecuta
`python youtube/estado.py productor termina "…"` y acaba. Lo que falte se hace la noche siguiente.

## Pasos

**Avisa a la web de lo que haces** (los bichitos de la oficina se despiertan con esto):
`python youtube/estado.py productor empieza "Haciendo 4 vídeos: …"` al empezar, por cada vídeo
`python youtube/estado.py productor paso guion "«Título»"` (y `animacion`, `voz`, `musica`, `miniatura` al llegar a
cada parte) y `python youtube/estado.py productor termina "4 vídeos en cola"` al acabar (también si algo falla).


1. Preparación: `pip install -q -r youtube/requirements.txt` (si no está). Comprueba la voz con una frase corta.
2. **Mira qué funciona** (antes de decidir temas):
   - **Último informe diario** (lo escribe el analista a las 03:31, ver `ANALISTA.md`):
     `git show origin/videos:informes.json` → aplica sus puntos «probar» y «mejorar» en los vídeos de hoy.
   - **Seguimiento hora a hora**: `git show origin/videos:seguimiento.json` → si un vídeo «despega» (alertas) o tiene
     buena retención, haz más de ese tema/formato; si la retención es baja, acorta y engancha antes.
   - `python youtube/analisis.py` → ranking de estilo, carpeta, franja, formato y serie por vistas/hora.
   - `git fetch origin videos && git show origin/videos:tendencias.json` → lo más visto hoy en España y los
     Shorts en español que más funcionan esta semana (curiosidades, misterio, terror, ciencia, espacio,
     supervivencia…), con títulos, etiquetas y vistas. `referencias` = vídeos que el dueño quiere de modelo
     (fíjate en su gancho, su ritmo y su duración).
   - Con eso, decide: **más** de lo que da más vistas/hora (estilo, carpeta y tipo de gancho), **menos** de lo
     que va peor, y siempre **1 de cada 5 vídeos prueba algo nuevo** (otro estilo, nicho o formato) para seguir
     aprendiendo. Mientras haya pocos datos (menos de ~15 vídeos publicados), reparte estilos a partes iguales.
   - Apunta en 2-3 líneas tu decisión en el resumen final («esta semana van mejor los shorts de terror PS2…»).
3. **Cuánto hace falta**: lee `cola.json` y `publicados.json` de la rama `videos`
   (`git show origin/videos:cola.json`). En cola = los de cada franja que no están en `publicados.json`.
   Produce **de una vez, en la única tanda del día, hasta 10 vídeos** (aunque el aviso de la tarea diga «hasta 4»),
   los necesarios para que todas las franjas activas tengan al menos 2 en cola, por orden de urgencia:
   - Franja con 0-1 en cola: primero. Con 2: 1 si sobra tiempo. Con 3 o más: nada.
   - Los largos tardan más en grabarse: si vas justo de tiempo, prioriza que ninguna franja se quede a cero.
4. **Qué hacer en cada tipo**:
   - **Shorts** (`manana`, `media_manana`, `sobremesa`, `tarde`, `trasnoche`): gancho en el primer segundo (pregunta o
     afirmación imposible, con *palabra* resaltada), 20-50 s, final que invite a comentar o a ver el siguiente. Formatos: Sticklore
     `--formato short` (ver CLAUDE.md y `youtube/README.md`), motor 3D vertical `plano` o `ps2`
     (`generar3d.py`, guion en `palitos/<tema>/guion3d.json`), o `--formato serie` para un relato en 2ª persona.
     Temas: lo que esté en tendencia y encaje con el canal (ciencia, espacio, animales, cuerpo humano, historia,
     misterios reales, supervivencia), siempre con el dato comprobado.
   - **Serie** (`mediodia`, y `tarde` si hay otra serie en marcha): si hay una serie a medias en la cola, continúa en orden; si no, crea una **serie nueva
     de 5 episodios** (historia original, ficha DÍA/hora o capítulo, cada episodio acaba con gancho al
     siguiente y mezcla la historia con un consejo o dato real). Alterna estilos entre series: `--formato serie`
     (palitos), motor 3D `ps2` y motor 3D `plano`. En `info.json` pon `"serie"` y `"episodio"`: así `subir.py`
     crea la lista «<Serie> · Serie completa» y mete los 5 capítulos en orden.
   - **Largos** (`largo_manana`, `largo_mediodia`, `largo_tarde`, `noche`): 2 a 12 min, horizontal. Varía:
     explicativo 3D («cómo funciona…», modelo: `palitos/_series/tecnologia.py`), Sticklore largo
     (`--formato largo`, escribiendo ~20-80 escenas para llegar a 3-10 min), recopilatorio («7 datos sobre…»),
     misterio real narrado, o historia original por capítulos en `plano`/`ps2` horizontal. Estructura: gancho
     fuerte en 5 s, promesa («al final te cuento…»), secciones con tarjetas, datos en pantalla, resumen y
     anuncio del siguiente. Si hay una serie de largos (p. ej. «Tecnología por dentro»), puedes seguirla, pero
     no llenes todas las franjas de largos con la misma serie.
5. **Ficha completa en `palitos/<slug>/info.json`** (la usan miniatura, descripción, hashtags y listas):
   - `gancho` (con *palabra* resaltada), `titulo` (≤ 70 caracteres, atractivo pero sin engañar, 1 emoji como
     mucho), `descripcion` (2-4 frases con el dato y su contexto), `fuentes`,
   - `carpeta` (curiosidades, ciencia, espacio, animales, misterio, terror, historia, aventura): también decide
     la lista de reproducción,
   - `serie` y `episodio` si es una serie,
   - `hashtags`: 3-5 específicos del tema (sin `#shorts`, que se añade solo), p. ej. `["#pulpos", "#animales", "#datoscuriosos"]`,
   - `miniatura`: texto corto en mayúsculas para la miniatura (2-5 palabras, `*palabra*` sale en amarillo), distinto
     del título: «¿POR QUÉ *NO SE CAE*?», «DÍA 3: *LA RADIO*»,
   - `estilo` si quieres forzarlo (si no, se detecta: `palitos`, `serie-palitos`, `palitos-largo`, `ps2`, `plano`, `explicativo`).
6. Graba (`python youtube/generar.py …` o `python youtube/generar3d.py --tema …`). Se crean solos el MP4, la ficha,
   el fotograma y la miniatura `.mini.jpg`. Revisa fotogramas **y la miniatura**, corrige. Para rehacer solo
   ficha y miniatura: `python youtube/generar.py --tema "…" --formato … --solo-ficha`.
   La música de fondo y los efectos se ponen solos al grabar (`ambiente.py`, según la carpeta). Escucha/revisa
   que no tapen la voz; si un vídeo pide otro ambiente, añade `"ambiente_forzado": "terror"` (u otro) en su
   `info.json`. Para que suenen efectos especiales, la narración puede nombrarlos (alarma, vibra, grito, puerta…).
7. Encola: `python youtube/publicar.py --tema "<tema>" --franja <id de la tabla>`.
   Para series, encola los episodios en orden.
8. Guarda en `main` lo nuevo de `youtube/palitos/` (guiones e `info.json`; nunca la carpeta `voz/` ni `output/`)
   con un commit en una rama `claude/…` y una PR que fusionas tú mismo si solo toca `youtube/palitos/`.
9. Resumen final corto: qué vídeos has hecho y para qué franja, cuántos quedan en cada una, qué has aprendido de
   las estadísticas y qué vas a probar. Si algo no se pudo hacer (voz caída, error de grabación), dilo claramente.
