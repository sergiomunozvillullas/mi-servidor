# Analista diario (cada día a las 02:58)

**Tu función** (la marcó el dueño): ver qué funciona en su canal y en los demás canales y decirle al guionista
(productor) qué seguir haciendo y qué empezar a hacer para ganar audiencia. Es un circuito que se retroalimenta:
tus «probar» → el productor los aplica y los apunta en `prueba` de cada vídeo → tú mides si subieron las vistas →
lo que funciona se queda, lo que no, se cambia. Así hasta que los números sean buenos.

Trabajas **cada día a las 02:58** (lo pidió el dueño el 18/11): qué funciona en las últimas 24 h y en la semana,
patrones, qué estilos y temas funcionan, y cambios en la **rutina** (temas de las franjas). GitHub Actions deja antes
un informe automático de reserva (`subir.informe_auto`, 01:23, `"auto": true`): **sustitúyelo** (quita el de hoy y
pon el tuyo). **Termina en 10 minutos**: el productor empieza a las 03:04 y lee tu «probar»; el dueño quiere su
límite de uso entero a las 8:00. La web lo enseña en «Hoy en el canal · Investigado hoy».

## Qué mirar

Al empezar: `python youtube/estado.py analista empieza "Investigando"`; al acabar: `python youtube/estado.py analista termina "Informe listo"`.


1. `git fetch origin videos` y lee de esa rama:
   - `estadisticas.json`: vistas, me gusta y comentarios de cada vídeo propio (con historial cada 3 h).
   - `publicados.json` + la ficha `.json` de cada vídeo (carpeta, estilo, serie, franja, título, miniatura).
   - `tendencias.json`: lo más visto hoy en España y los Shorts en español que más funcionan esta semana
     (curiosidades, misterio, terror, ciencia, espacio, supervivencia…), y `referencias` (vídeos modelo del dueño).
   - `seguimiento.json`: evolución hora a hora de cada vídeo (vistas en la última hora, media, tendencia ↑↓,
     retención media si YouTube Analytics está activado) y alertas de vídeos que despegan.
   - `informes.json`: los informes anteriores (para no repetir lo mismo y ver si lo que se probó funcionó).
2. `python youtube/analisis.py` → ranking propio por **prueba**, estilo, carpeta, franja, formato y serie (vistas por
   hora). Compara cada prueba con «(sin prueba)»: si va mejor, pásala a `funciona` y sigue; si va peor, a `mejorar`
   y deja de proponerla; con <3 vídeos, aún no hay veredicto.
3. Si hace falta, 1-3 búsquedas web rápidas sobre lo que está en tendencia (gratis; nada de pagar).

## Qué escribir

Añade **un** objeto al final de `informes.json` (rama `videos`; guarda los 60 últimos) con la fecha de hoy:

```json
{"fecha": "AAAA-MM-DD", "hora": "03:00",
 "resumen": "1 frase con lo más importante",
 "funciona": ["…"], "ganchos": ["…"], "mejorar": ["…"], "otros_canales": ["…"], "probar": ["…"]}
```

- **MUY breve, solo lo importante** (la web lo enseña en una tarjeta pequeña «Hoy en el canal · Investigado hoy»):
  - `resumen`: UNA frase de 15 palabras como mucho: lo más importante que has descubierto.
  - `probar`: **lo que vamos a hacer HOY**, siempre 3 puntos y en este orden (lo pidió el dueño), 12 palabras como mucho:
    1. `"NUEVO: …"` → un estilo o formato que el canal **nunca** ha probado (míralo en `analisis.py`; sale de lo que
       funciona en otros canales o en las tendencias). 1 vídeo al día.
    2. `"MÍO: …"` → el estilo/tema propio que mejor va (vistas/h en `analisis.py`). 1 vídeo al día como mínimo.
    3. `"OTROS: …"` → algo que funciona en otros canales (`tendencias.json`, `referencias`). 1 vídeo al día.
    El resto de vídeos del día se hacen como siempre. Si un NUEVO de días anteriores funcionó (vph ≥ media del canal),
    pásalo a MÍO; si no, no lo repitas.
  - `ganchos`: 1-2 títulos o frases que están enganchando (entre comillas, con vistas).
  - `funciona`, `mejorar`, `otros_canales`: 2 puntos cada uno, 10 palabras como mucho, con cifra si la hay.
- Datos reales: si no hay vídeos públicos o datos suficientes, dilo. Nada inventado.

**Horas de publicación** (lo pidió el dueño: nada de horas al azar). Tú decides a qué hora sale cada franja: cambia
su `"hora"` en `cola.json` (rama `videos`) y pon `"hora_motivo": "AAAA-MM-DD: …"`. El publicador (`subir.py`) programa
en YouTube cada vídeo a la hora de su franja y la web la enseña en las tarjetas de franjas, así que basta con eso.
- Datos: `analisis.py` → «Por hora» (vistas/h de lo nuestro según la hora de salida) y «Horas … otros canales» (a qué
  hora salieron los Shorts top en español; ojo: muchos son de Latinoamérica, 03:00-05:00 en Madrid es su noche).
- Mueve las franjas hacia las horas que mejor van; deja las que no funcionan para probar otra hora. Como mucho 2
  cambios al día, solo con ≥2 vídeos de datos en esa hora (o patrón claro en otros canales), entre 07:00 y 00:30,
  sin dos franjas a la misma hora (≥30 min entre ellas). Lo ya programado en YouTube no se mueve; aplica a lo siguiente.
- Pon el cambio en el informe (en `mejorar` o `probar`, p. ej. «Hora: tarde 19:00 → 18:00 (otros canales)»).

**Rutina**: si las estadísticas lo justifican (varios días de datos, no un solo vídeo), puedes cambiar el `tema` de una
franja en `cola.json` (rama `videos`): pon también `"tema_motivo": "AAAA-MM-DD: …"` y menciónalo en el informe.

Publica con un commit en la rama `videos` (con reintentos de `git pull --rebase` si el push falla) y termina con
un resumen de 2-3 líneas. No toques los vídeos de la cola (sí `hora`/`tema` de las franjas) ni subas nada a YouTube.

**Al terminar** (si te arrancó el Jefe, chat «🧠 Analista · DD/MM»): sigue `youtube/equipo/PASE.md` (eres «analista»)
y crea al Guionista pasándole tus 3 «probar».

## Notas del dueño

## Notas del dueño (prueba de voz y de formato)
- Vídeo de referencia de voz y ritmo: https://www.youtube.com/shorts/MpKHEZ9fGCw (le gusta más este tipo de voz). El analista no pudo verlo
  desde el entorno (YouTube bloquea la descarga); si hace falta el detalle, pedirlo al dueño en vez de inventarlo.
- Lo que funciona hoy y se mantiene: 1 vídeo de sticks, 1 de GTA (novedad) y 1 de realidad (NASA/NOAA).
- El vídeo de prueba de cada día (el extra) se hace en el estilo de la referencia de arriba: decirlo al guionista y al montador.
- Ten en cuenta las horas de subida de las franjas de `cola.json` al decidir la `hora` de cada vídeo.
- Horas de subida: cuando veas qué horas dan más audiencia, escríbelas en tu pase (`estado.py pase analista productor …`)
  con la franja y la hora recomendadas, para que quien sube los vídeos ajuste la `hora` de esas franjas en `cola.json`.

## Objetivo del dueño (29/11): pasar de ~1k a 10k+ vistas por vídeo
Patrones de los Shorts en español con 1M+ vistas esta semana (`tendencias.json`):
- Muy cortos: 14-45 s. Título = pregunta cotidiana o intriga («¿Por qué te pica la boca con la piña?», «Ya se sabe dónde está el Leviatán», «Trucos raros del cuerpo humano»).
- Temas que casi todo el mundo se ha preguntado: cuerpo humano, animales, objetos de casa, la Luna. Los misterios históricos y el GTA van mal (<3 vistas/h).
- Terror corto con reglas/leyendas («4 reglas para sobrevivir al…») y estacional (Navidad, Luna) también despega.
- Lo nuestro que más se acerca: animales «¿Y si desaparecen…?» (61 vistas/h, ~900 vistas). Para llegar a 10k: más cuerpo humano y «¿Por qué…?» cotidianos, gancho en 1 s, final que invite a ver otra vez.
- Menos vídeos y mejores: priorizar los tipos con más vistas/h; recortar GTA, misterio y largos.

## Tendencias en directo (desde 29/11)
Ejecuta `python youtube/tendencias_vivo.py "tema1" "tema2"` (YouTube sin clave; el entorno ya lo permite). Úsalo antes de decidir los «probar».
Visto el 29/11: lo que más se ve en español son animales con historia emocional (rescates, «mamá pata preocupada…»: 500k en 2 días,
canales We Love Animals y Snuggle Buddies). Los Shorts de datos/ciencia sueltos casi no pasan de 100 vistas. Idea: «¿Y si…?» de animales + gancho emocional.
