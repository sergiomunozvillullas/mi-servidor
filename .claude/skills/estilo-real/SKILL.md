---
name: estilo-real
description: Hacer que un vídeo del canal se vea como la realidad. Antes de escribir el guion se investiga cómo es de verdad lo que se cuenta (fotos, vídeos y descripciones) y se imita con material real libre (NASA, NOAA, Pexels) o con el motor 3D en modo realista. Úsala para cualquier vídeo nuevo de YouTube (curiosidades, series, misterio, terror, GTA 6) cuando el dueño pida «estilo real», «como el de la NASA» o «más realista».
---

# Estilo real

Idea: **primero mirar cómo es de verdad, luego imitarlo.** Nada de inventarse el aspecto de un volcán, un pulpo,
una carretera de noche o Miami: se busca cómo se ve en la realidad y el vídeo se acerca todo lo posible a eso.

## 1. Investigar cómo se ve de verdad (2-3 búsquedas, no más)
- Busca fotos y vídeos del tema (WebSearch) y, si el dueño da una referencia, mírala con `/watch`.
- Apunta en `youtube/palitos/<slug>/referencia.md` una **ficha visual** de 5-8 líneas: colores dominantes, luz (hora del
  día, dura/suave), escala (qué tamaño tiene al lado de una persona), cómo se mueve, planos típicos (aéreo, macro,
  cámara en mano, desde un coche…), sonido ambiente, y 2-3 enlaces de referencia.

## 2. Elegir cómo hacerlo, según el tipo de vídeo
| Tipo | Cómo |
|---|---|
| Curiosidades, ciencia, espacio, animales, mar, cuerpo humano | **Realista con planos reales** (`realista.py`, `guion_real.json`), como el de la NASA |
| Series (isla, terror, misterio…) | Misma historia y tarjetas, sobre **planos reales** de Mixkit; 3D realista solo para planos sin personas |
| GTA 6 | **Planos reales de Miami/Florida** de Mixkit (`palitos/gta6-vice-city-existe-de-verdad` es el ejemplo) |
| Si no hay planos reales del tema | 3D realista |

### Planos reales (solo con licencia libre)
- **NASA** (`images-api.nasa.gov`, dominio público): espacio, la Tierra, cohetes, astronautas.
- **NOAA Ocean Exploration** (`oceanexplorer.noaa.gov`, dominio público): fondo marino y criaturas.
- **Mixkit** (`python youtube/mixkit.py "miami night" "jungle" …`, sin clave; licencia Mixkit: gratis en YouTube): ciudades,
  gente de lejos, coches, playas, selva, tormentas, bosques de noche… La fuente principal para series, curiosidades y GTA 6.
- **Pexels** (`api.pexels.com`, gratis) solo si el dueño añade su clave a los secretos del entorno.
  No uses clips en los que la protagonista sea una marca, un logotipo o una persona reconocible.
- Wikimedia Commons, Archive.org, USGS y NPS dan error 429/403 desde el entorno: no cuentes con ellos.
- Nunca: tráilers, capturas, gameplay, música ni vídeos de otros canales o empresas (Content ID y avisos de copyright).

### 3D realista (motor `generar3d.py`)
- En el guion: `"realista": true` (con estilo `explicativo` o `ps2`; `plano` no lo admite). Activa cielo físico con sol
  real, agua con reflejos, luz del entorno, sombras suaves, niebla atmosférica y viñeta de cámara.
- Por escena: `"luz"` (`dia`, `atardecer`, `noche`, `niebla`), `"solAltura"` (grados), `"solAzimut"`,
  `"densidadNiebla"`, `"colorNiebla"`, `"colorMar"`. Que la luz cuadre con la ficha visual (un atardecer de Miami es
  naranja y rosa; el mar del Pacífico, azul oscuro; una carretera de noche, casi negra con farolas).
- Cámara como en la realidad: lenta, a la altura de los ojos o desde un dron, con objetivos de 35-50 mm (`fov` 30-45);
  nada de giros rápidos ni de planos imposibles.
- Las personas del motor son muñecos: en 3D realista, enséñalas de lejos, a contraluz, de noche o con niebla, nunca
  en primer plano. El realismo lo dan el sitio, la luz y el movimiento.

## 3. GTA 6
- Lo que se puede: ciudad tropical original al atardecer y de noche (palmeras, neón, Art Déco, playas, cayos,
  pantanos), en 3D realista, y planos reales de Miami y Florida (la inspiración de Leonida) de Pexels.
- Lo que no: gameplay, capturas, tráilers, logotipos, portadas, la interfaz del juego (minimapa, estrellas de búsqueda)
  ni la música de Rockstar. Ni «para imitar», ni recortado, ni con efectos: aunque sea poco, el canal se expone a
  reclamaciones de Content ID y a avisos de copyright.
- Puedes **describir** lo que se ve en el juego (con fuente fiable) y recrear la idea con escenas propias.

## 4. Revisar contra la referencia
- Mira la hoja de revisión (`output/revision/<slug>.jpg`) al lado de la ficha visual: ¿la luz, los colores y la escala
  se parecen a la realidad? Si algo canta (cielo plano, agua de plástico, muñeco en primer plano), corrige y vuelve a
  grabar solo esa escena con `--solo`.
- Créditos del material real en `info.json` → `fuentes` y en la descripción.
