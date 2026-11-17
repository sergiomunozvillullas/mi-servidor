# Generador de vídeos sin cara para YouTube

Vídeos de ciencia con **muñecos de palitos** (Sticklore) y **voz de IA** (edge-tts, voz
Álvaro). Todo gratis: no hay ninguna API de pago, ni claves, ni tarjeta.

```
python generar.py --tema "Los pulpos tienen tres corazones" --formato short
python generar.py --tema "Los pulpos tienen tres corazones" --formato largo
python generar.py --tema "Los pulpos tienen tres corazones" --formato ambos
```

| Formato | Tamaño | Duración | Escenas | Qué lleva |
|---|---|---|---|---|
| `short` | 1080×1920 | 25-30 s | 5 | Gancho grande arriba, dibujo centrado, subtítulos de 3 palabras con la que suena en amarillo |
| `largo` | 1920×1080 | 1-2 min | ~10 | Dibujo grande y la frase debajo |

Los vídeos salen en `output/shorts/` y `output/largos/`, cada uno con un `.txt` al lado con
el título, la descripción, las fuentes y el recordatorio de marcar «contenido generado con IA».

## 1. Instalar (solo la primera vez)

1. **Python 3.10 o más nuevo**: https://www.python.org/downloads/ (en Windows, marca
   «Add Python to PATH» al instalar).
2. **ffmpeg** (necesita libass, que ya viene en las versiones normales):
   - Windows: `winget install Gyan.FFmpeg` (y cierra y abre la terminal).
   - Mac: `brew install ffmpeg`. Linux: `sudo apt install ffmpeg`.
3. **Las librerías de Python y el navegador para grabar** (desde esta carpeta `youtube/`):

```
pip install -r requirements.txt
```

```
python -m playwright install chromium
```

Comprobar que todo está: `ffmpeg -version` y `python -c "import edge_tts, playwright, numpy"`
no deben dar error. La voz necesita internet (usa el servicio gratuito de voz de Microsoft Edge).

## 2. Hacer un vídeo nuevo

1. **Guion** (lo escribe Claude). Pídele, por ejemplo:
   > Hazme un short y un largo sobre «Por qué los flamencos son rosas» con Sticklore.

   Claude comprueba los datos y crea en `palitos/<tema>/`:
   - `storyboard_short.json` (5 escenas) y `storyboard_largo.json` (~10 escenas), en formato
     Sticklore (escenas con `caption` = narración, `actors` = muñecos, `props` = objetos).
   - `info.json`: `carpeta` (dónde sale en la app Cine), `gancho` (frase grande del short; lo que va entre `*asteriscos*` sale en
     amarillo), `titulo`, `descripcion` y `fuentes`.
2. **Generar**: `python generar.py --tema "Por qué los flamencos son rosas" --formato ambos`
   (el nombre de la carpeta sale del tema: minúsculas y guiones).
3. **Revisar** en la galería (abajo). Si algo no gusta, se cambia el guion y se vuelve a generar
   (la voz ya hecha se reutiliza, así que la segunda vez va más rápido).

## Formato «serie» (mini series narradas)

```
python generar.py --tema "Brote Z episodio 1" --formato serie
```

Vertical 1080×1920, de 40 a 90 s, al estilo de las mini series de TikTok: ficha de calendario arriba
(serie · episodio, DÍA y hora), tarjetas de **PROBLEMA**, **REGLA** (papel de libreta), **listas** que se
rellenan cuando la voz nombra cada cosa, **datos** grandes, el **corte del edificio** por pisos y un
**final** de suspense («EPISODIO 2 · ¿…?»). Subtítulos de 1-3 palabras en letra Anton que cortan en cada
signo de puntuación; en las frases, `*palabra*` sale en **amarillo** y `_palabra_` en **rojo**.
Las tarjetas y la ficha van en `palitos/<tema>/extras_serie.json` (ver `serie.py`).
La letra Anton está en `fuentes/` (licencia OFL).

## Motor 3D: estilos «PS2», «vector plano» y «3D explicativo»

```
python generar3d.py --tema "Niebla capitulo 1"
```

Lee `palitos/<tema>/guion3d.json` y graba con Three.js (librería 3D gratuita, licencia MIT, copiada en
`motor3d/vendor/`). Cada escena lleva su `texto` (narración, con `*amarillo*` y `_rojo_`), un `mundo` ya montado
(`carretera`, `pueblo`, `bosque`, `playa`, `estudio`, `espacio`…), `objetos` (personas articuladas con poses,
coches, palmeras, satélites, chips, ondas, flujos de partículas, texto 3D…), `camara` (posiciones y giros) y,
si hace falta, una `tarjeta`. Cualquier tiempo puede ser `"@palabra"`: aparece cuando la voz la dice.

| `estilo` | Formato | Cómo se ve |
|---|---|---|
| `ps2` | vertical | Poca resolución, polígonos planos, niebla, cuadro de diálogo que se escribe con la voz, pantallas de «CONSEJO» |
| `plano` | vertical | Ilustración en vector plano por capas, ficha DÍA/hora, tarjetas y subtítulos Anton |
| `explicativo` | horizontal 1920×1080 | 3D limpio con sombras, etiquetas, secciones, datos y subtítulos abajo |

Las series largas se escriben con un pequeño programa en `palitos/_series/` (por ejemplo
`python palitos/_series/tecnologia.py`), que genera los `guion3d.json`. `--solo 0,3` graba solo esas escenas
para probar.

## 3. Ver los vídeos antes de subir nada: la app «Cine»

Interfaz al estilo Apple con los vídeos ordenados en **carpetas** (Curiosidades, Ciencia, Espacio,
Animales, Misterio, Terror, Historia). Cada vídeo abre una hoja con el reproductor, la descripción,
las fuentes y botones para descargar y copiar el título o la descripción.

- **En tu web** (Render): panel → «Tus apps» → **🍿 Cine** (`/p/8300/`, privada con tu contraseña).
  Para que un vídeo aparezca ahí, publícalo en la rama `videos` de GitHub:

```
python publicar.py --tema "Los pulpos tienen tres corazones"
```

  (`python publicar.py` sin nada publica todos; `--quitar "tema"` lo quita de la app.) Esto **no** sube
  nada a YouTube: solo lo guarda en tu repositorio para revisarlo desde el móvil.
- **En tu ordenador**: `python cine.py` y abre http://localhost:8300 (lee la carpeta `output/`).

La carpeta de cada vídeo se elige con `"carpeta"` en `palitos/<tema>/info.json`
(`curiosidades`, `ciencia`, `espacio`, `animales`, `misterio`, `terror` o `historia`; cualquier otro
nombre crea una carpeta nueva). Si cambias la carpeta de un vídeo ya hecho, no hace falta grabarlo otra
vez: `python generar.py --tema "..." --formato ambos --solo-ficha` y vuelve a publicarlo.

### La galería sencilla (con barra de progreso)

```
python galeria.py
```

Abre http://localhost:8090 : salen todos los shorts y largos con su ficha para YouTube, y una
barra con el progreso del vídeo que se esté generando. **No sube nada a ningún sitio.**

## YouTube automático (3 vídeos al día)

1. **Conectar el canal (una vez):** en tu web → panel → **📺 YouTube automático**. La página explica cómo crear,
   gratis, el proyecto de Google Cloud y luego pulsas «Conectar con YouTube».
2. **Publicación:** GitHub Actions (`.github/workflows/youtube.yml`) se ejecuta dos veces al día y programa en
   YouTube los vídeos de hoy y mañana: 🌅 9:00, ☀️ 14:00 y 🌙 21:00 (hora de Madrid). Se suben como privados con
   fecha de publicación, marcados como contenido generado con IA, y YouTube los hace públicos a su hora.
3. **Limpieza:** 3 días después de publicarse, el MP4 se borra de la rama `videos` (queda la ficha con el enlace
   a YouTube) y la rama se compacta para liberar espacio.
4. **Producción:** una tarea diaria de Claude crea vídeos nuevos y los mete en la cola (`PRODUCTOR.md`):
   `python publicar.py --tema "..." --franja manana|mediodia|noche`.
5. **Pausa:** botón ⏸ en la página de YouTube (crea el archivo `pausa` en la rama `videos`).

## Cómo funciona por dentro

1. Valida el guion con el validador oficial de Sticklore (`sticklore/scripts/render.py check`).
2. Voz: edge-tts `es-ES-AlvaroNeural`, velocidad `+8%`, con `boundary="WordBoundary"` para
   saber cuándo suena cada palabra. Se guarda en `palitos/<tema>/voz/` para no repetirla.
3. **Sin silencios**: se recorta el silencio del principio y del final de cada frase, cualquier
   pausa interna se acorta a 0,22 s como máximo, y cada escena dura exactamente
   *0,12 s + frase + 0,28 s*. Todos los tiempos de la animación (apariciones, gestos, paseos)
   se estiran o encogen en proporción.
4. Graba la animación fotograma a fotograma a 30 fps con Playwright (Chromium sin ventana) y
   ffmpeg la junta con la voz normalizada a −14 LUFS (`loudnorm`, dos pasadas). En el short,
   los subtítulos se queman con libass (archivo ASS).

`sticklore/` es una copia del plugin Sticklore (licencia MIT, ver `sticklore/LICENSE`) para que
los vídeos salgan iguales en cualquier ordenador, tenga o no el plugin instalado.

## Reglas del canal

- Nunca pagar nada (ni APIs ni pruebas con tarjeta).
- No subir a YouTube sin que lo pida el dueño del canal.
- Al subir, marcar siempre «contenido alterado o sintético» = Sí (voz y animación hechas con IA).
- Datos siempre comprobados; las fuentes van en `info.json` y en la descripción.
