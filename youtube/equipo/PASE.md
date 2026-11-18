# Cómo pasar el trabajo al siguiente (el último paso de cada trabajador)

Cadena de cada noche: 🧠 analista → ✍️ guionista → 🎬 montador. Cada uno es un chat NUEVO: el siguiente solo sabe lo que
tú le escribas en su `prompt`, así que pásale lo justo (nada de copiar informes enteros). Fecha = DD/MM (Madrid).

1. Deja el resumen para la web (1 frase, ≤ 20 palabras, lo que le pasas) con el id de tu chat (`get_session` sin
   argumentos → `id`), para que el dueño pueda abrir tu chat desde la oficina:
   `python youtube/estado.py pase <tú> <siguiente> "…" <tu_session_id>`
2. Crea al siguiente con `create_session` (`model: "claude-sonnet-5-5"`, `source_url: https://github.com/sergiomunozvillullas/mi-servidor`):
   - analista → `title: "✍️ Guionista · DD/MM"`, `prompt: "Eres el Guionista de esta noche. Actualiza con `git fetch -q origin main && git checkout -q origin/main` y sigue
     youtube/equipo/GUIONISTA.md. Ideas del analista para hoy: <tus 3 «probar» tal cual>"`
   - guionista → `title: "🎬 Montador · DD/MM"`, `prompt: "Eres el Montador de esta noche. Sigue youtube/equipo/MONTADOR.md.
     Rama con los guiones: <rama>. Vídeos (slug:franja): <lista>. Avisos: <solo si hay algo raro>"`
   - montador → nadie (eres el último): `python youtube/estado.py productor termina "<N> vídeos en cola"`.
3. **Solo si hay algo IMPORTANTE para el dueño** (algo que no pudiste hacer, un error que necesita que decida él, una duda
   que bloquea, algo que ha ido muy bien o muy mal), avísale y le saldrá una «!» roja en tu bichito de la web:
   `python youtube/estado.py aviso <tú> "qué pasa y qué necesitas de él (≤ 25 palabras)" <tu_session_id>`. Nada de avisos de rutina.
4. Termina con 1-2 líneas. Si el dueño te escribe en este chat para cambiar algo **para siempre**, apúntalo en tu
   archivo de instrucciones (sección «Notas del dueño» al final), súbelo a `main` y díselo.
