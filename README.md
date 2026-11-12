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
2. Se crea un **vídeo vertical 1080×1920** animado al ritmo (espectro, pulsos en cada beat, partículas)
   con **subtítulos tipo karaoke**.
3. Se **sube a TikTok** con tu texto y hashtags (o a tus borradores).

El trabajo pesado lo hace GitHub Actions (`.github/workflows/videoclip.yml` + carpeta `videoclip/`);
las canciones y los vídeos se guardan en la rama `canciones`.
Para conectar TikTok sigue los pasos de `/videoclip/tiktok`.

Probar en tu PC sin TikTok: `pip install -r videoclip/requirements.txt` y
`python videoclip/generar.py carpeta-con-audio`.
