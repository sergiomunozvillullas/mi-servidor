"""Genera los guiones de la mini serie «NAUFRAGIO» (vector plano, 5 episodios).

    python palitos/_series/naufragio.py     -> escribe palitos/naufragio-episodio-N/{guion3d,info}.json
"""
import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
TU = {"camisa": "#e8833a", "pantalon": "#2d4a6b", "pelo": "#3a2516", "piel": "#e8b48a"}
LEO = {"camisa": "#3fa35a", "pantalon": "#5a4a3a", "pelo": "#1d1d1f", "piel": "#b9825c", "peloLargo": False}
CIELO, NOCHE = "#9fd8f2", "#24305a"
TINTE_NOCHE = "rgba(70,90,170,0.55)"


def cam(x=0, zoom=8.5, mira_y=0.9, x2=None, zoom2=None):
    c = [{"t": 0, "pos": [x, mira_y, 20], "mira": [x, mira_y, 0], "zoom": zoom}]
    if x2 is not None or zoom2 is not None:
        x2 = x if x2 is None else x2
        c.append({"t": 1, "pos": [x2, mira_y, 20], "mira": [x2, mira_y, 0], "zoom": zoom2 or zoom})
    return c


def persona(quien, x, z=0, **kw):
    d = {"tipo": "persona", "pos": [x, 0.2, z], **(TU if quien == "tu" else LEO)}
    d.update(kw)
    return d


def playa(texto, objetos, camara=None, noche=False, **extra):
    e = {"texto": texto, "mundo": "playa", "cielo": NOCHE if noche else CIELO, "colorMar": "#2f6fa8" if noche else "#3aa4d9",
         "camara": camara or cam(), "objetos": objetos}
    if noche:
        e["tinte"] = TINTE_NOCHE
    e.update(extra)
    return e


def tarjeta(texto, tj, **extra):
    return {"texto": texto, "mundo": "vacio", "tarjeta": tj, **extra}


PALMA = lambda x, z=-1.5, alto=4.2: {"tipo": "palmera", "pos": [x, 0.2, z], "alto": alto}
SOL = {"tipo": "esfera", "radio": 0.9, "color": "#ffd34d", "pos": [2.6, 7.5, -30]}
LUNA = {"tipo": "esfera", "radio": 0.6, "color": "#f2f2e0", "pos": [-2.2, 7.6, -30]}
NUBE = lambda x, y=6.5: {"tipo": "nube", "pos": [x, y, -25], "flota": 0.15}

EPISODIOS = []

# ---------------------------------------------------------------- 1
EPISODIOS.append(dict(
    n=1, titulo="La orilla", final="¿QUIÉN ANDA AHÍ?",
    descripcion="Día 1: despiertas solo en una isla. Lo que es real: la «regla del tres» de los supervivientes (unos 3 minutos sin aire, 3 horas sin refugio con frío o calor extremos, 3 días sin agua y 3 semanas sin comida; es una regla aproximada) y que el refugio se monta por encima de la marca de la marea alta.",
    escenas=[
        playa("Abres los ojos. Arena caliente, olor a sal... y ni rastro del _barco_.",
              [persona("tu", -0.6, pose="tumbado", anim=[{"t": 0.55, "pose": "sorpresa"}]), PALMA(1.8), SOL, NUBE(-2)],
              dia="DÍA 1", hora="7:10 a. m."),
        playa("Del crucero solo queda una *mochila* que la marea ha dejado a tus pies.",
              [persona("tu", -0.9, pose="senalar", rot=[0, 60, 0]), {"tipo": "caja", "tam": [0.6, 0.55, 0.3], "color": "#c0392b", "redondo": True, "pos": [0.7, 0.2, 0.3], "aparece": "@mochila"}, PALMA(2.2), SOL],
              camara=cam(0, 7.5)),
        tarjeta("Primer problema: el _sol_. A mediodía, la arena quema.", {"tipo": "problema", "n": 1, "titulo": "EL SOL", "icono": "☀️"}, hora="12:30 p. m."),
        tarjeta("Los supervivientes usan la regla del tres: *tres minutos* sin aire, *tres horas* sin refugio con calor o frío extremos, *tres días* sin agua y *tres semanas* sin comida.",
                {"tipo": "lista", "titulo": "LA REGLA DEL TRES", "color": "azul", "items": [
                    {"texto": "Sin aire", "valor": "3 min", "en": "minutos"}, {"texto": "Sin refugio (extremo)", "valor": "3 h", "en": "horas"},
                    {"texto": "Sin agua", "valor": "3 días", "en": "días"}, {"texto": "Sin comida", "valor": "3 sem.", "en": "semanas"}]}),
        playa("Así que lo primero no es comer. Es la _sombra_.",
              [persona("tu", -1.6, anim=[{"t": 0.1, "pos": [0.9, 0.2, -0.6], "dur": 0.6}, {"t": 0.8, "pose": "confiado"}]), PALMA(1.6), SOL],
              camara=cam(0, 8)),
        tarjeta("Regla número *uno*: monta el refugio por encima de la línea de algas y conchas. Hasta ahí sube la _marea_.",
                {"tipo": "regla", "n": 1, "texto": "Monta el refugio por encima de la línea de algas: hasta ahí sube la marea."}),
        playa("Con ramas y hojas de palmera levantas un techo. No es un hotel, pero da *sombra*.",
              [persona("tu", -1.2, pose="cargar"), PALMA(-2.6), PALMA(2.4),
               {"tipo": "cilindro", "radio": 0.06, "alto": 2.2, "color": "#8a6a45", "pos": [0.4, 0.2, -0.5], "rot": [0, 0, 25], "aparece": 0.15},
               {"tipo": "cilindro", "radio": 0.06, "alto": 2.2, "color": "#8a6a45", "pos": [1.6, 0.2, -0.5], "rot": [0, 0, -25], "aparece": 0.3},
               {"tipo": "caja", "tam": [2.2, 0.12, 1.4], "color": "#3fa35a", "pos": [1.0, 2.1, -0.5], "apoyado": False, "aparece": "@techo"}, SOL],
              camara=cam(0, 8)),
        playa("Al caer la noche, algo se mueve entre las _palmeras_.",
              [persona("tu", -0.4, pose="miedo"), PALMA(-2.4), PALMA(1.9), PALMA(2.9, -3, 3.6), LUNA,
               {"tipo": "esfera", "radio": 0.08, "color": "#ffd34d", "pos": [2.3, 1.0, -1.2], "aparece": 0.5},
               {"tipo": "esfera", "radio": 0.08, "color": "#ffd34d", "pos": [2.55, 1.0, -1.2], "aparece": 0.5}],
              noche=True, hora="9:40 p. m.", camara=cam(0, 8, 0.9, 0.6, 7)),
        tarjeta("En el episodio *dos*: ¿quién anda _ahí_?", {"tipo": "final", "titulo": "EPISODIO 2", "pregunta": "¿QUIÉN ANDA AHÍ?"}),
    ]))

# ---------------------------------------------------------------- 2
EPISODIOS.append(dict(
    n=2, titulo="El agua", final="¿DE QUIÉN SON LAS HUELLAS?",
    descripcion="Día 2: la sed. Lo que es real: el agua de mar deshidrata más, porque tiene más sal de la que los riñones pueden eliminar y para expulsarla gastan más agua de la que bebiste. En una isla, el agua segura sale de la lluvia, del rocío y de los cocos verdes (con moderación).",
    escenas=[
        playa("Lo que se movía era un *cangrejo*. Pero esta mañana tienes un problema peor: la _sed_.",
              [persona("tu", -0.8, pose="triste"), {"tipo": "esfera", "radio": 0.22, "color": "#e2533a", "pos": [1.2, 0.35, 0.4], "anim": [{"t": 0.2, "pos": [2.6, 0.35, 0.4], "dur": 0.5}]}, PALMA(2), SOL],
              dia="DÍA 2", hora="8:05 a. m."),
        tarjeta("Segundo problema: el _agua_.", {"tipo": "problema", "n": 2, "titulo": "EL AGUA", "icono": "💧"}),
        playa("El mar está ahí mismo. Millones de litros. Y es muy _tentador_.",
              [persona("tu", 0, pose="pensar", rot=[0, 180, 0])], camara=cam(0, 9, 1.2, 0, 7)),
        tarjeta("Pero el agua de mar tiene más sal de la que tus riñones pueden eliminar. Para quitarla gastan más agua de la que bebiste. Te deshidrata _más_.",
                {"tipo": "dato", "icono": "🌊", "grande": "¡NO!", "pequeno": "el agua de mar te deshidrata más", "en": "deshidrata"}),
        playa("La solución está en lo alto de las palmeras: los *cocos verdes* llevan agua dentro.",
              [persona("tu", -0.9, pose="senalar_arriba"), PALMA(0.8, -0.8, 4.4), {"tipo": "esfera", "radio": 0.22, "color": "#5fae3a", "pos": [1.25, 4.3, -0.4], "late": [0.12, 6], "aparece": "@cocos"}],
              camara=cam(0, 9, 1.8)),
        tarjeta("Regla número *dos*: el agua de coco, a sorbos y con _moderación_.",
                {"tipo": "regla", "n": 2, "texto": "El agua de coco, a sorbos y con moderación."}),
        tarjeta("En una isla, el agua segura sale de tres sitios: la *lluvia*, el *rocío* de las hojas al amanecer y los *cocos*.",
                {"tipo": "lista", "titulo": "AGUA SEGURA EN UNA ISLA", "color": "azul", "items": [
                    {"texto": "Lluvia (con hojas de embudo)", "en": "lluvia"}, {"texto": "Rocío de las hojas", "en": "rocío"}, {"texto": "Cocos verdes", "en": "cocos"}]}),
        playa("Por la tarde, el cielo se pone negro. Llueve. Haces un embudo con hojas grandes y llenas la mochila de *agua*.",
              [persona("tu", -0.6, pose="brazos_arriba"), PALMA(2), {"tipo": "nube", "pos": [0, 6.2, -6], "color": "#7d8794", "esc": 1.4},
               {"tipo": "particulas", "cuantas": 500, "radio": 6, "alto": 8, "tam": 0.05, "lluvia": 9, "color": "#cfe3ff", "pos": [0, 0, 2]}],
              cielo="#7d8ea3", hora="5:20 p. m."),
        playa("Y entonces, en la arena mojada, ves _huellas_ de pies descalzos. No son tuyas.",
              [persona("tu", -1.4, pose="sorpresa", rot=[0, 90, 0])] + [{"tipo": "caja", "tam": [0.22, 0.02, 0.36], "color": "#c9a86e", "pos": [x, 0.2, z], "aparece": 0.1 + k * 0.08}
                                                                       for k, (x, z) in enumerate([(-0.2, 0.6), (0.4, 0.2), (1.0, 0.6), (1.6, 0.2), (2.2, 0.6)])],
              cielo="#8fb7cf", camara=cam(0.3, 6.5, 0.6)),
        tarjeta("En el episodio *tres*: ¿de quién son las _huellas_?", {"tipo": "final", "titulo": "EPISODIO 3", "pregunta": "¿DE QUIÉN SON LAS HUELLAS?"}),
    ]))

# ---------------------------------------------------------------- 3
EPISODIOS.append(dict(
    n=3, titulo="El fuego", final="¿DÓNDE ESTÁ EL BOTE?",
    descripcion="Día 3: no estás solo. Lo que es real: el triángulo del fuego (todo fuego necesita calor, combustible y oxígeno; si falta uno, se apaga) y el orden para encenderlo: primero yesca, luego astillas y al final leña gruesa.",
    escenas=[
        playa("Sigues las huellas hasta las rocas. Allí hay un chico tiritando. Se llama *Leo*, y también iba en el barco.",
              [persona("tu", -1.5, pose="sorpresa", rot=[0, 90, 0]), persona("leo", 1.2, pose="miedo", rot=[0, -90, 0]),
               {"tipo": "roca", "tam": 0.9, "pos": [2.2, 0.2, -0.8]}, {"tipo": "roca", "tam": 0.6, "pos": [0.4, 0.2, -1.2]}],
              dia="DÍA 3", hora="9:15 a. m."),
        tarjeta("Leo está helado, y aquí las noches son largas. Necesitáis _fuego_.", {"tipo": "problema", "n": 3, "titulo": "EL FUEGO", "icono": "🔥"}),
        tarjeta("Todo fuego necesita tres cosas: *calor*, *combustible* y *oxígeno*. Si falta una, se _apaga_.",
                {"tipo": "lista", "titulo": "EL TRIÁNGULO DEL FUEGO", "color": "rojo", "items": [
                    {"texto": "Calor", "en": "calor"}, {"texto": "Combustible", "en": "combustible"}, {"texto": "Oxígeno", "en": "oxígeno"}]}),
        tarjeta("Y se enciende de menos a más: primero la *yesca*, fibra de coco bien seca. Luego *astillas*. Y solo al final, *leña* gruesa.",
                {"tipo": "lista", "titulo": "DE MENOS A MÁS", "color": "azul", "items": [
                    {"texto": "Yesca: fibra de coco seca", "en": "yesca"}, {"texto": "Astillas", "en": "astillas"}, {"texto": "Leña gruesa", "en": "leña"}]}),
        playa("Frotas un palo contra una tabla seca. Minutos. Te arden las manos. Y por fin, _humo_.",
              [persona("tu", -0.5, pose="frotar"), persona("leo", 1.3, pose="agachado", rot=[0, -90, 0]),
               {"tipo": "particulas", "cuantas": 40, "radio": 0.25, "alto": 1.2, "tam": 0.09, "color": "#d9d9d9", "pos": [0.25, 0.4, 0.3], "aparece": "@humo"}],
              hora="6:40 p. m.", cielo="#f2b68a", camara=cam(0.3, 6.5, 0.7)),
        playa("Al anochecer, una *llama*. Leo sonríe por primera vez desde el naufragio.",
              [persona("tu", -1.3, pose="sentado", rot=[0, 60, 0]), persona("leo", 1.4, pose="sentado", rot=[0, -60, 0]), {"tipo": "fogata", "pos": [0, 0.2, 0.4], "aparece": "@llama"}, LUNA],
              noche=True, hora="8:30 p. m.", camara=cam(0, 7, 0.7)),
        tarjeta("Regla número *tres*: no dejes que el fuego se apague. Encenderlo cuesta mucho más que _mantenerlo_.",
                {"tipo": "regla", "n": 3, "texto": "No dejes que el fuego se apague: encenderlo cuesta mucho más que mantenerlo."}),
        playa("Pero esa noche, Leo dice algo raro: _vi al capitán subirse a un bote_ antes del hundimiento.",
              [persona("tu", -1.3, pose="sorpresa", rot=[0, 60, 0]), persona("leo", 1.4, pose="explicar", rot=[0, -60, 0]), {"tipo": "fogata", "pos": [0, 0.2, 0.4]}, LUNA],
              noche=True, camara=cam(0.6, 7, 0.9, 1.2, 5.5)),
        tarjeta("En el episodio *cuatro*: ¿dónde está el _bote_?", {"tipo": "final", "titulo": "EPISODIO 4", "pregunta": "¿DÓNDE ESTÁ EL BOTE?"}),
    ]))

# ---------------------------------------------------------------- 4
EPISODIOS.append(dict(
    n=4, titulo="La corriente", final="¿OS VERÁN?",
    descripcion="Día 4: una corriente de resaca. Lo que es real (NOAA): una corriente de resaca no te hunde, te aleja de la orilla, y puede ser más rápida que un nadador olímpico. No nades contra ella: nada en paralelo a la orilla y, si te cansas, flota y pide ayuda.",
    escenas=[
        playa("Al amanecer, Leo cree ver el bote del capitán al otro lado de la bahía. Y se lanza al _agua_.",
              [persona("leo", -1.5, rot=[0, 90, 0], anim=[{"t": 0.45, "pos": [3.5, 0.2, 0], "dur": 0.5, "correr": True}]), {"tipo": "balsa", "pos": [2.5, 1.5, -5], "esc": 0.35}],
              dia="DÍA 4", hora="7:30 a. m.", camara=cam(0.5, 9)),
        playa("Pero a mitad de camino, el mar le arrastra hacia _dentro_. Es una corriente de resaca.",
              [persona("leo", -1.5, pose="miedo", pos=[-1.5, -0.6, 0], anim=[{"t": 0.2, "pos": [1.8, -0.6, 0], "dur": 0.8, "lineal": True}]),
               {"tipo": "flujo", "puntos": [[-2.5, 0.3, 2.5], [0, 0.3, 2.5], [2.5, 0.3, 2.5]], "color": "#ffffff", "cuantas": 12, "tam": 0.08, "velocidad": 0.6}],
              enAgua=0.4, camara=cam(0, 8)),
        tarjeta("Cuarto problema: la _corriente_.", {"tipo": "problema", "n": 4, "titulo": "LA RESACA", "icono": "🌊"}),
        tarjeta("Una corriente de resaca no te hunde: te _aleja_ de la orilla. Y puede ir más rápido que un *nadador olímpico*.",
                {"tipo": "dato", "icono": "🏊", "grande": "TE ALEJA", "pequeno": "no te hunde", "en": "aleja"}),
        tarjeta("Si te atrapa una: *no* nades contra ella. Nada en *paralelo* a la orilla. Y si te cansas, *flota* y pide ayuda.",
                {"tipo": "lista", "titulo": "SI TE ATRAPA UNA RESACA", "color": "rojo", "items": [
                    {"texto": "No nades contra ella", "en": "contra"}, {"texto": "Nada en paralelo a la orilla", "en": "paralelo"}, {"texto": "Si te cansas: flota y pide ayuda", "en": "flota"}]}),
        playa("Le gritas: ¡en *paralelo* a la orilla! Leo obedece y, unos metros más allá, la corriente le _suelta_.",
              [persona("leo", -1.2, pose="remar", pos=[-1.2, -0.6, 0], rot=[0, 90, 0], anim=[{"t": 0.35, "pos": [1.6, -0.6, 0], "dur": 0.5}])],
              enAgua=0.4, camara=cam(0, 8)),
        playa("Llega agotado, pero vivo. Y trae algo en la mano: una *bengala* del bote.",
              [persona("tu", -1.2, pose="confiado", rot=[0, 60, 0]), persona("leo", 0.9, pose="cargar", rot=[0, -60, 0]),
               {"tipo": "cilindro", "radio": 0.07, "alto": 0.5, "color": "#e23b2e", "pos": [0.65, 1.05, 0.35], "rot": [70, 0, 0], "aparece": "@bengala"}],
              hora="11:00 a. m.", camara=cam(0, 6.5, 0.8)),
        playa("Esa noche, en el horizonte, aparecen las luces de un _barco_.",
              [persona("tu", -0.8, pose="senalar", rot=[0, 160, 0]), persona("leo", 0.6, pose="sorpresa", rot=[0, 180, 0]), {"tipo": "fogata", "pos": [-2.2, 0.2, 0.5]},
               {"tipo": "barco", "pos": [2.2, 1.25, -5], "esc": 0.28, "aparece": "@luces"}, LUNA],
              noche=True, hora="10:50 p. m.", camara=cam(0, 9, 1.2)),
        tarjeta("En el último episodio: ¿os _verán_?", {"tipo": "final", "titulo": "EPISODIO 5", "pregunta": "¿OS VERÁN?"}),
    ]))

# ---------------------------------------------------------------- 5
EPISODIOS.append(dict(
    n=5, titulo="La señal", final="FIN",
    descripcion="Día 5, el final: hay que conseguir que os vean. Lo que es real: tres señales clásicas de rescate son escribir SOS muy grande en el suelo, hacer destellos con un espejo o un metal al sol y, de día, echar hojas verdes al fuego para hacer mucho humo.",
    escenas=[
        playa("El barco está lejos, y solo tenéis *una* bengala. Si la usáis mal, no habrá otra.",
              [persona("tu", -0.9, pose="pensar"), persona("leo", 0.8, pose="brazos_cruzados", rot=[0, -30, 0]), {"tipo": "barco", "pos": [2.6, 1.25, -5], "esc": 0.28}],
              dia="DÍA 5", hora="6:10 a. m.", cielo="#f6c08f"),
        tarjeta("Último problema: que os _vean_.", {"tipo": "problema", "n": 5, "titulo": "QUE OS VEAN", "icono": "🆘"}),
        tarjeta("Hay tres señales que se ven desde muy lejos: un *SOS* gigante en el suelo, destellos con un *espejo* y mucho *humo*.",
                {"tipo": "lista", "titulo": "SEÑALES DE RESCATE", "color": "rojo", "items": [
                    {"texto": "SOS gigante en la arena", "en": "sos"}, {"texto": "Destellos con espejo o metal", "en": "espejo"}, {"texto": "Humo espeso (hojas verdes)", "en": "humo"}]}),
        playa("Escribís *SOS* con piedras, tan grande que se lea desde un avión.",
              [persona("tu", -2.2, pose="cargar"), persona("leo", 2.4, pose="agachado"),
               {"tipo": "texto3d", "texto": "SOS", "color": "#5a5550", "ancho": 6, "tamLetra": 230, "pos": [0, 0.25, 0.5], "rot": [-90, 0, 0], "aparece": "@sos"}],
              camara=[{"t": 0, "pos": [0, 14, 12], "mira": [0, 0, 0], "zoom": 8}, {"t": 1, "pos": [0, 18, 8], "mira": [0, 0, 0], "zoom": 9}], mundo="vacio", cielo="#f0d9a8", colorSuelo="#f0d9a8"),
        playa("Echáis hojas verdes al fuego y sale muchísimo humo, *espeso*: de día se ve mucho más que una llama.",
              [persona("leo", -1.3, pose="cargar"), {"tipo": "fogata", "pos": [0.3, 0.2, 0]},
               {"tipo": "particulas", "cuantas": 160, "radio": 0.7, "alto": 7, "tam": 0.35, "color": "#8d939c", "op": 0.85, "pos": [0.3, 1, 0], "aparece": "@hojas"}],
              camara=cam(0, 10, 2.5)),
        playa("Con la tapa metálica de la mochila, hacéis *destellos* hacia el barco.",
              [persona("tu", 0, pose="senalar", rot=[0, 180, 0]), {"tipo": "esfera", "radio": 0.12, "color": "#ffffff", "pos": [0, 1.45, -0.6], "late": [0.6, 14]},
               {"tipo": "barco", "pos": [2, 1.4, -5], "esc": 0.3}], camara=cam(0, 8)),
        playa("Y el barco cambia de *rumbo*. Ahora sí: Leo enciende la _bengala_.",
              [persona("tu", -1, pose="celebrar"), persona("leo", 0.8, pose="brazos_arriba"),
               {"tipo": "esfera", "radio": 0.25, "color": "#ff3b2e", "pos": [0.75, 3.0, 0], "aparece": "@bengala", "late": [0.25, 18]},
               {"tipo": "barco", "pos": [3, 1.25, -5], "esc": 0.28, "anim": [{"t": 0.1, "pos": [1.6, 1.0, -5], "esc": 0.45, "dur": 0.9}]}],
              hora="7:30 a. m."),
        playa("Una lancha llega a la orilla. Después de *cinco días*, volvéis a casa.",
              [persona("tu", -1, pose="saludar"), persona("leo", 0.4, pose="celebrar"), {"tipo": "balsa", "pos": [2.6, 0.05, 2.5], "vela": False, "esc": 0.9}, SOL],
              hora="9:00 a. m."),
        tarjeta("Fin de Naufragio. ¿Qué serie quieres que hagamos ahora? Déjalo en los _comentarios_.",
                {"tipo": "final", "titulo": "FIN", "pregunta": "¿QUÉ SERIE QUIERES AHORA?", "aviso": "DÉJALO EN LOS COMENTARIOS"}),
    ]))

FUENTES = {
    1: ["Wikipedia – Rule of threes (survival) https://en.wikipedia.org/wiki/Rule_of_threes_(survival)"],
    2: ["NOAA – Can humans drink seawater? https://oceanservice.noaa.gov/facts/drinksw.html"],
    3: ["Wikipedia – Fire triangle https://en.wikipedia.org/wiki/Fire_triangle"],
    4: ["NOAA / National Weather Service – Rip current safety https://www.weather.gov/safety/ripcurrent",
        "NOAA – How to survive a rip current https://www.nhc.noaa.gov/rip-currents/survive.html"],
    5: ["Field & Stream – Ways to signal for help in the wilderness https://www.fieldandstream.com/survival/ways-to-signal-for-help-in-the-wilderness", "Colorado Parks & Wildlife – Survival signals https://cpw.state.co.us/learn/Pages/SurvivalSignal.aspx"],
}

for ep in EPISODIOS:
    n = ep["n"]
    carpeta = RAIZ / f"naufragio-episodio-{n}"
    carpeta.mkdir(exist_ok=True)
    for i, sc in enumerate(ep["escenas"]):
        sc.setdefault("id", f"e{i}")
    guion = {"estilo": "plano", "insignia": f"NAUFRAGIO · EPISODIO {n}", "escenas": ep["escenas"]}
    (carpeta / "guion3d.json").write_text(json.dumps(guion, ensure_ascii=False, indent=1), encoding="utf-8")
    info = {"carpeta": "aventura", "serie": "Naufragio", "episodio": n, "tema": f"Naufragio episodio {n}",
            "titulo": f"NAUFRAGIO · Episodio {n}: {ep['titulo']} 🏝️",
            "descripcion": "Mini serie de supervivencia en vector plano (ficción). " + ep["descripcion"],
            "fuentes": FUENTES[n]}
    (carpeta / "info.json").write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")
    print("escrito", carpeta.name, len(ep["escenas"]), "escenas")
