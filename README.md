# Mi servidor

- **App web** (`app.py`): se publica en Render y se actualiza sola con cada cambio en GitHub.
- **Tarea automática** (`automatizaciones/tarea.py`): GitHub Actions la ejecuta todos los días a las 8:00 UTC.
  Cambia la hora en `.github/workflows/tarea-automatica.yml` (formato cron) o ejecútala a mano en la pestaña **Actions**.

## Probar en tu PC

```
pip install -r requirements.txt
python app.py
```
y abre http://localhost:5000

## Nota sobre Render gratis
Si nadie visita la app durante ~15 minutos se duerme; la siguiente visita tarda unos segundos en despertarla.

## 🎬 Videoclips para TikTok (`/videoclip`)

Subes un trozo de tu canción desde `/videoclip` y, sin hacer nada más:
1. Se separa la voz de la música (Demucs) y **Whisper saca la letra** con el tiempo de cada palabra
   (si pegas tu letra, sale tal cual y solo se sincroniza).
2. Se crea un **vídeo vertical 1080×1920** con la letra en subtítulos, en uno de dos estilos:
   - **Aesthetic tipo Pinterest** (por defecto): clips de chicas/ambiente de Pexels (o tus propios clips y fotos)
     que cambian en los golpes de la canción, con zoom lento, filtro de película, grano y letra fina en cursiva.
     Necesita el secreto `PEXELS_API_KEY` en GitHub (gratis en pexels.com/api).
   - La letra va **animada (videolyrics)** con 12 estilos: chat de móvil, notificaciones en la pantalla de
     bloqueo, nota del móvil, buscador, reproductor de música, pósits, polaroids, ventanas retro Y2K, neón,
     máquina de escribir, pantalla completa y cámara que viaja. Por defecto, **mezcla**: cambia de estilo
     cada 2-3 frases (en la web eliges qué estilos entran).
   - **Escenarios dibujados** (sin clips): lago donde la letra se refleja en el agua, paisaje al atardecer,
     lluvia en la ventana con luces de ciudad y viaje por la galaxia. "Sorpresa" elige uno al azar.
   - En cada vídeo hecho hay un botón **🎲 Generar otro estilo** (reutiliza el audio y la letra, no repite
     Whisper) y **📤 Subir este a TikTok** para publicar la versión que más te guste.
   - **Visualizador de música**: espectro circular, pulsos en cada beat y partículas.
3. Se **sube a TikTok** con tu texto y hashtags (o a tus borradores).

El trabajo pesado lo hace GitHub Actions (`.github/workflows/videoclip.yml` + carpeta `videoclip/`);
las canciones y los vídeos se guardan en la rama `canciones`.
Para conectar TikTok sigue los pasos de `/videoclip/tiktok`.

Probar en tu PC sin TikTok: `pip install -r videoclip/requirements.txt` y
`python videoclip/generar.py carpeta-con-audio`.

## 🎹 Estudio Ritmo (`/p/8200/`)

Estudio de música en el navegador que arranca solo en su propio puerto (8200) junto al servidor.
Se abre desde el panel o en `https://<tu-web>/p/8200/` (la primera vez queda **privado** con tu contraseña;
puedes hacerlo público con el candado del panel).

- **Secuenciador de canales**: bombo, caja, palmas, charles, tom, cencerro y sintes (bajo, lead, pluck, pad,
  piano eléctrico, sub 808), todo generado por código. También puedes **subir tus propias muestras**.
- **Piano roll** por canal, **patrones** (16/32/64 pasos), **playlist** para montar la canción,
  **mezclador** de 8 pistas + master con graves/agudos, eco, reverb, panorama y vúmetros.
- Pestaña **🎼 Melodías**: eliges tonalidad (Do…Si) y escala (mayor, menor, pentatónicas, blues, modos…) y la
  rejilla solo muestra notas de esa escala. Sintetizador con presets (piano, pluck, lead, supersaw, pad, campana,
  flauta, chip 8-bit, bajo) y deslizadores (onda, brillo, forma, vibrato, eco, reverb). «🎲 Idea» crea una melodía
  y «Pasar al estudio» la convierte en canal + patrón.
- BPM, swing, metrónomo, grabación con el teclado del ordenador y **exportar a WAV**.
- Los proyectos y las muestras se guardan en `~/mi-espacio/estudio` (y de ahí a GitHub con el resto).
- Cambia el puerto con la variable `ESTUDIO_PUERTO`. Código en `estudio/` y `estudio_lanzador.py`.
