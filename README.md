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

App para **hacer beats** en el navegador (estilo iPhone, negro y rojo) que arranca sola en el puerto 8200.
Se abre desde el panel o en `https://<tu-web>/p/8200/` (es **privada** con tu contraseña; el candado del panel
la hace pública).

- **🔒 Tonalidad bloqueada**: eliges nota y escala y la melodía, los acordes y el bajo **solo** pueden usar esas notas.
- **Beat**: kits Trap / Boom bap / House / Lo-fi, 16 pasos con redobles ×2 ×3 (mantén pulsado), groove y «🎲 Ritmo».
- **Melodía**: rejilla con solo las notas de la escala, pads para tocar, «🎲 Idea» y sintetizador con presets
  (Pluck, Campana, Lead, Flauta, Piano, Supersaw, Chip) y ajustes (brillo, golpe, entrada, cola, grosor, vibrato,
  distorsión, espacio, eco…).
- **Acordes**: 4 compases con los 7 acordes de la escala, ideas de progresiones, estilo (largos, golpes, arpegio)
  y **bajo 808** que sigue a los acordes (y al bombo) solo.
- **Mezcla** por partes y **Canción**: 4 escenas (A–D) que se ordenan para montar el tema.
- Deshacer, guardar en el servidor (`~/mi-espacio/estudio`) y exportar a WAV.
- Cambia el puerto con la variable `ESTUDIO_PUERTO`. Código en `estudio/` y `estudio_lanzador.py`.
