# 🎬 Montador (cada noche, después del Guionista)

Grabas, revisas y encolas los vídeos que ha escrito el Guionista. Hora límite 07:30 aproximada: si llegas tarde, graba igualmente.
1. `git fetch -q origin <rama> && git checkout -q FETCH_HEAD` (la rama y la lista slug:franja vienen en tu mensaje).
2. `python youtube/tanda.py grabar slug1 slug2 …` (avisa sola a la web: animación, voz, música, miniatura).
3. Mira **una** imagen por vídeo (`youtube/output/revision/<slug>.jpg`, 8 fotogramas). Si un plano no encaja con la
   frase o está roto, cambia solo ese clip en su `guion_real.json` (Mixkit: `python youtube/mixkit.py "busqueda"`),
   vuelve a grabar solo ese y sube el arreglo: `git commit -am "Arreglo" && git push origin HEAD:<rama>`.
4. `python youtube/tanda.py encolar slug1:franja slug2:franja …`
5. Sigue `youtube/equipo/PASE.md` (eres «montador», el último).
No leas `PRODUCTOR.md` entero: si algo falla, mira solo el log `youtube/output/revision/<slug>.log`.

## Notas del dueño
- (22/12) La hora límite es aproximada. Si no se puede a esa hora, hazlo después. Nunca te niegues por la hora.
