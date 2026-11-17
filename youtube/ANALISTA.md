# Analista diario (informe de las 00:00)

Lo lee la tarea programada que se lanza cada día a las 00:00 (hora de Madrid). Objetivo: un **informe muy breve**
de qué funciona, qué engancha y qué mejorar, para que el canal mejore día a día. Lo muestra la web
(`/youtube` → «Informe diario», en blanco y negro) y lo usa el productor (`PRODUCTOR.md`).

## Qué mirar

1. `git fetch origin videos` y lee de esa rama:
   - `estadisticas.json`: vistas, me gusta y comentarios de cada vídeo propio (con historial cada 3 h).
   - `publicados.json` + la ficha `.json` de cada vídeo (carpeta, estilo, serie, franja, título, miniatura).
   - `tendencias.json`: lo más visto hoy en España y los Shorts en español que más funcionan esta semana
     (curiosidades, misterio, terror, ciencia, espacio, supervivencia…), y `referencias` (vídeos modelo del dueño).
   - `informes.json`: los informes anteriores (para no repetir lo mismo y ver si lo que se probó funcionó).
2. `python youtube/analisis.py` → ranking propio por estilo, carpeta, franja, formato y serie (vistas por hora).
3. Si hace falta, 1-3 búsquedas web rápidas sobre lo que está en tendencia (gratis; nada de pagar).

## Qué escribir

Añade **un** objeto al final de `informes.json` (rama `videos`; guarda los 60 últimos) con la fecha de hoy:

```json
{"fecha": "AAAA-MM-DD", "hora": "00:00",
 "resumen": "1 frase con lo más importante",
 "funciona": ["…"], "ganchos": ["…"], "mejorar": ["…"], "otros_canales": ["…"], "probar": ["…"]}
```

- Cada punto **muy breve** (máx. ~12 palabras), concreto y con cifra si la hay. 3-4 puntos por apartado.
- `funciona`: lo que mejor va en el canal (vistas/hora, retención si la hay) y en las tendencias.
- `ganchos`: títulos o primeras frases que están enganchando (propios o de otros, entre comillas, con vistas).
- `mejorar`: qué cambiar en nuestros vídeos (gancho, duración, miniatura, título, ritmo, sonido…).
- `otros_canales`: formatos o ideas que funcionan en otros canales (sin copiar contenido, solo el formato).
- `probar`: 2-3 cosas concretas para los vídeos de mañana (el productor las lee).
- Datos reales: si no hay vídeos públicos o datos suficientes, dilo. Nada inventado.

Publica con un commit en la rama `videos` (con reintentos de `git pull --rebase` si el push falla) y termina con
un resumen de 2-3 líneas. No toques la cola ni subas nada a YouTube.
