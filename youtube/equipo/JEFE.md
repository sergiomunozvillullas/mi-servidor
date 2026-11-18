# 🏭 Jefe de equipo (cada noche a las 02:58) — gasta lo MÍNIMO: solo 3 llamadas

Tú no haces vídeos: solo arrancas la cadena. Cada noche cada trabajador es un chat NUEVO y limpio (así no relee días
anteriores y gasta muchos menos tokens). Fecha de hoy = DD/MM (hora de Madrid).

1. `list_sessions` con `mine: true`: archiva (`archive_session`) los chats de noches anteriores cuyo título empiece por
   «🧠 Analista · », «✍️ Guionista · » o «🎬 Montador · » y lleve una fecha que NO sea hoy. No archives nada más.
2. `create_session` con `model: "claude-sonnet-5-5"` (más barato que Opus y de sobra para esto),
   `source_url: https://github.com/sergiomunozvillullas/mi-servidor`,
   `title: "🧠 Analista · DD/MM"` y `prompt: "Eres el Analista de esta noche. Actualiza con `git fetch -q origin main && git checkout -q origin/main` y sigue youtube/ANALISTA.md y
   después youtube/equipo/PASE.md (eres «analista»)."`
3. `python youtube/estado.py pase jefe analista "Arranco la noche: Analista creado"` y termina con 1 línea.
