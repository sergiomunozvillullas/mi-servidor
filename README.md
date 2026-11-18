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

## 🆓 claude-free: Claude con IAs gratuitas cuando se acaba tu plan

Cuando se te acaben los tokens de Claude, abre la **terminal del panel** (también desde el móvil) y escribe:

```
claude-free
```

Se abre Claude Code igual que siempre, pero usando IAs gratuitas (Gemini, Nemotron, Qwen…) a través de
[FreeLLMAPI](https://github.com/tashfeenahmed/freellmapi). **No gasta tu plan de Claude.**

- **Se activa** escribiendo `claude-free`. **Se desactiva** saliendo de Claude (`/exit` o Ctrl+C dos veces):
  FreeLLMAPI se apaga solo al salir y el servidor vuelve a gastar la misma memoria de siempre.
- Solo funciona **dentro de esta terminal**. La app de Claude del móvil/web siempre usa tu plan de Claude:
  cuando se te renueve, simplemente vuelve a usar la app.
- La primera vez (y tras cada reinicio de Render) descarga FreeLLMAPI y Claude Code en `~/.cache` (1-2 minutos).
- Otros usos: `claude-free --estado`, `claude-free --apagar` (si se quedó encendido), `claude-free --actualizar`,
  `claude-free --web` (te da el enlace a la interfaz).

### Interfaz tipo app (`/claude-free`)

Si prefieres una pantalla como la de la app en vez de la terminal, abre **`/claude-free`** (botón **✳️ Claude gratis**
en el panel y en la barra de la terminal; `claude-free` también te da el enlace al arrancar). Funciona en el móvil.

- Conversaciones a la izquierda (las mismas que en la terminal: puedes empezar en una y seguir en la otra), chat en el
  centro y, plegadas, las herramientas que usa Claude con su resultado. Botón ■ para parar una respuesta.
- Arriba eliges qué puede hacer sin preguntarte: **🔒 Seguro** (lee y edita archivos) o **⚡ Total** (también ejecuta
  comandos). La web no puede pedirte permiso a mitad de una respuesta como la terminal.
- Trabaja en tu carpeta del servidor. Las IAs se encienden al escribir y se apagan solas tras 15 minutos sin usarla.
- Las conversaciones se guardan en `~/.servidor/claude-free` (rama `datos`) al terminar cada respuesta, así que
  sobreviven a los reinicios (las de la terminal, en el guardado de cada 5 minutos).
- **☁️ Traer de la nube** (botón ☁️ arriba o en la barra lateral): conectas tu cuenta de Claude (enlace + código
  que pegas tú), ves tus sesiones de claude.ai/code y con **Traer** se copian aquí **sin gastar plan**; luego
  las sigues con las IAs gratis, con todo lo hablado. La original de tu cuenta no cambia. El inicio de sesión
  se guarda solo en `~/.cache/claude-cuenta` (no va a GitHub) y se borra con cada reinicio de Render.
  Solo se pueden traer sesiones de `mi-servidor` o de repositorios públicos. Código: `claude_nube.py`.
- Código: `claude_free_web.py` (servidor) y `paginas/claude_free.html` (la página).
- Usa primero la IA más lista disponible y, si se le acaba el cupo, pasa a la siguiente. Solo usa modelos que
  saben usar herramientas.

**Claves (una sola vez)**: en Render → *Environment* añade `GOOGLE_AI_KEY` (de aistudio.google.com/apikey) y
`OPENROUTER_API_KEY` (de openrouter.ai/keys). Sin ellas solo hay IAs sin registro, mucho peores.
Los ajustes de FreeLLMAPI se guardan en `~/.servidor/freellmapi` (rama `datos`); su puerto (3001) es siempre privado.

**Memoria**: el plan gratis de Render tiene 512 MB y claude-free usa unos 300 MB mientras está abierto. Si Render
llegara a reiniciarse, vuelve a abrir la terminal y escribe `claude-free` otra vez.
Código: `claude_free/claude-free` (el comando; la terminal lo usa directamente desde el código) y `claude_free.py`.
