"""Serie «¿QUÉ HARÍAS?» (estilo juguete: muñecos 3D cabezones, chats y opciones A/B). Pedida por el dueño el 14/12.

Cada dilema son 3 vídeos: parte 1 = el contexto y la pregunta (la gente comenta A o B), parte 2 = qué pasa con la A,
parte 3 = qué pasa con la B. Historias de ficción originales, de todo tipo (pareja, trabajo, amigos, familia, dinero...).

    python palitos/_series/que_harias.py      -> escribe palitos/que-harias-<dilema>-parte-N/{guion3d,info}.json
"""
import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
SERIE = "¿Qué harías?"
NARRA = "es-ES-AlvaroNeural"      # narrador (te habla de tú)
ELLA_VOZ = "es-ES-ElviraNeural"
EL_VOZ = "es-MX-JorgeNeural"

# muñecos
TU = {"camisa": "#4cd48a", "pantalon": "#2f3e8f", "pelo": "#3a2416"}
ELLA = {"camisa": "#ff7eb6", "pantalon": "#3b4a8c", "pelo": "#7a4423", "peloLargo": True}
AMIGO = {"camisa": "#ffb547", "pantalon": "#4a3a8c", "pelo": "#1d1d1f", "gafas": True}
JEFE = {"camisa": "#6fa8ff", "pantalon": "#2b2b33", "pelo": "#8a8a8a", "gafas": True}
ABUELO = {"camisa": "#ffb547", "pantalon": "#55406b", "pelo": "#d9d9d9", "gafas": True}


def cam(dist=8.4, y=1.9, mira_y=1.1, x=0.0, dist2=None, x2=None):
    c = [{"t": 0, "pos": [x, y, dist], "mira": [x, mira_y, 0], "fov": 40}]
    if dist2 or x2 is not None:
        x2 = x if x2 is None else x2
        c.append({"t": 1, "pos": [x2, y, dist2 or dist], "mira": [x2, mira_y, 0], "fov": 40})
    return c


def p(quien, x, z=0.0, giro=0, **kw):
    d = {"tipo": "persona", "pos": [x, 0, z], "rot": [0, giro, 0], **quien}
    d.update(kw)
    return d


def mesa_cocina(qa, qb, pose_a="sentado", pose_b="sentado", a=None, b=None):
    """Dos muñecos sentados a la mesa redonda, de tres cuartos (a la izquierda, b a la derecha)."""
    ka, kb = a or {}, b or {}
    return [
        {"tipo": "silla", "pos": [-0.95, 0, -0.15], "rot": [0, 55, 0], "color": "#ffd84a"},
        {"tipo": "silla", "pos": [0.95, 0, -0.15], "rot": [0, -55, 0], "color": "#4aa3ff"},
        p(qa, -0.95, -0.15, 55, pose=pose_a, **ka), p(qb, 0.95, -0.15, -55, pose=pose_b, **kb),
        {"tipo": "mesa", "pos": [0, 0, 0.25], "radio": 0.62},
        {"tipo": "taza", "pos": [-0.25, 0.82, 0.3], "color": "#ff6b8a"}, {"tipo": "taza", "pos": [0.25, 0.82, 0.35], "color": "#4aa3ff"},
    ]


def escena(texto, objetos, titular, mundo="cocina", voz=NARRA, color="#ffd84a", **extra):
    e = {"texto": texto, "voz": voz, "mundo": mundo, "titular": titular, "colorTitular": color, "objetos": objetos, "camara": extra.pop("camara", cam())}
    e.update(extra)
    return e


def emoji(simbolo, x, y=2.45, z=0, t=0.0, hasta=2):
    return {"tipo": "vacio", "pos": [x, y, z], "etiqueta": simbolo, "etiquetaClase": "emoji", "etiquetaPos": [0, 0, 0], "etiquetaT": t, "etiquetaHasta": hasta}


def opciones(a, b, t_a=0.0, t_b=0.0, visto=False):
    return [{"letra": "A", "texto": a, "t": t_a, "visto": visto}, {"letra": "B", "texto": b, "t": t_b, "visto": visto}]


# ---------------------------------------------------------------------------------------------------------------- dilemas
DILEMAS = []

# 1 · El móvil (idea del dueño)
A_MOVIL, B_MOVIL = "«Es mi privacidad» y no se lo enseñas", "Se lo enseñas"
CHAT_MOVIL = [{"lado": "izq", "quien": "Laura (trabajo)", "texto": "¿Has acabado el informe? 😅", "visto": True},
              {"lado": "der", "texto": "Casi… mañana el jefe nos mata 😂", "visto": True},
              {"lado": "izq", "quien": "Laura (trabajo)", "texto": "Jajaja tranqui, yo te cubro 🙌", "visto": True}]
DILEMAS.append(dict(
    slug="movil", titulo="Tu pareja te pide ver el móvil", a=A_MOVIL, b=B_MOVIL,
    partes=[
        # ------------------------------------------------ parte 1: el contexto
        [
            escena("Estás en casa, escribiendo a una compañera del trabajo… y se te escapa una sonrisa.",
                   mesa_cocina(TU, ELLA, "sentado_movil", "sentado", a={"movil": True, "cara": "feliz"}, b={"mirada": [-1, 0]}),
                   ["¿QUÉ HARÍAS", "TÚ?"],
                   chat=[{**CHAT_MOVIL[2], "visto": False, "t": "@escribiendo"}]),
            escena("¿Con quién hablas tanto? Enséñamelo.", mesa_cocina(TU, ELLA, "sentado_movil", "sentado",
                   a={"movil": True, "cara": "sorpresa"}, b={"cara": "serio", "habla": True, "mirada": [-1, 0]}) + [emoji("❓", 0.95, 2.4)],
                   ["TU PAREJA QUIERE", "VER TU MÓVIL"], voz=ELLA_VOZ, color="#ff6fa8"),
            escena("¿Qué haces? A: le dices que es tu privacidad y no se lo enseñas. B: se lo enseñas.",
                   mesa_cocina(TU, ELLA, "sentado_movil", "sentado", a={"movil": True, "cara": "serio", "mirada": [1, 0]}, b={"cara": "serio"}),
                   ["¿QUÉ HARÍAS", "TÚ?"], opciones=opciones(A_MOVIL, B_MOVIL, "@privacidad", "@B"), cuenta=3),
            escena("Comenta A o B. En la parte dos verás qué pasa con la A… y en la parte tres, con la B.",
                   [p(TU, -0.7, giro=10, pose="pensar", movil=True), p(ELLA, 0.7, giro=-10, pose="brazos_cruzados"), emoji("🤔", -0.7), emoji("😒", 0.7)],
                   ["COMENTA", "A O B 👇"], mundo="teatro", opciones=opciones(A_MOVIL, B_MOVIL, visto=True), camara=cam(7.6)),
        ],
        # ------------------------------------------------ parte 2: la A
        [
            escena("Elegiste la A: le dices que el móvil es tu privacidad.",
                   [p(TU, -0.7, giro=10, pose="confiado", movil=True), p(ELLA, 0.7, giro=-10, pose="sorpresa")],
                   ["ELEGISTE", "LA A"], mundo="teatro", color="#4cff8a", opciones=opciones(A_MOVIL, B_MOVIL, visto=True), elegida="A", elegidaT=0.2, camara=cam(7.6)),
            escena("Si no tienes nada que esconder, ¿por qué no me lo enseñas?",
                   [p(TU, -0.8, giro=30, pose="movil", movil=True, cara="serio"), p(ELLA, 0.8, giro=-30, pose="enfadado", habla=True), emoji("😠", 0.8)],
                   ["«SI NO ESCONDES NADA…", "ENSÉÑAMELO»"], voz=ELLA_VOZ, color="#ff6fa8"),
            escena("Tú le explicas que no escondes nada: que confiar también es no tener que revisar el móvil del otro.",
                   [p(TU, -0.8, giro=30, pose="explicar", movil=True, habla=True, cara="serio"), p(ELLA, 0.8, giro=-30, pose="brazos_cruzados")],
                   ["TU PUNTO:", "LA PRIVACIDAD"], color="#4cff8a"),
            escena("Pues a mí me hace sentir que me ocultas algo.",
                   [p(TU, -0.8, giro=30, pose="manos_arriba", cara="triste"), p(ELLA, 0.8, giro=-30, pose="triste", habla=True), emoji("💔", 0.8)],
                   ["ELLA SE SIENTE", "APARTADA"], voz=ELLA_VOZ, color="#ff6fa8"),
            escena("Los dos tenéis parte de razón: la privacidad importa… pero la confianza se cuida hablando, no escondiendo.",
                   [{"tipo": "sofa", "pos": [0, 0, -0.6]}, p(TU, -0.45, -0.3, 10, pose="sentado", cara="serio"), p(ELLA, 0.45, -0.3, -10, pose="sentado", cara="serio")],
                   ["NADIE GANA", "SI NADIE ESCUCHA"], mundo="salon", camara=cam(7.4)),
            escena("¿Tú habrías defendido tu privacidad? Comenta, y mira la parte tres: qué pasa si se lo enseñas.",
                   [p(TU, -0.7, giro=10, pose="pensar"), p(ELLA, 0.7, giro=-10, pose="brazos_cruzados"), emoji("🤔", -0.7)],
                   ["¿HICISTE BIEN?", "COMENTA 👇"], mundo="teatro", opciones=opciones(A_MOVIL, B_MOVIL, visto=True), elegida="A", camara=cam(7.6)),
        ],
        # ------------------------------------------------ parte 3: la B
        [
            escena("Elegiste la B: le das el móvil.",
                   [p(TU, -0.7, giro=10, pose="explicar", movil=True), p(ELLA, 0.7, giro=-10, pose="sorpresa")],
                   ["ELEGISTE", "LA B"], mundo="teatro", color="#ff6fa8", opciones=opciones(A_MOVIL, B_MOVIL, visto=True), elegida="B", elegidaT=0.2, camara=cam(7.6)),
            escena("Ella lee la conversación: el informe, el jefe… y un par de bromas.",
                   mesa_cocina(TU, ELLA, "sentado", "sentado_movil", a={"cara": "serio", "mirada": [1, 0]}, b={"movil": True, "cara": "serio"}),
                   ["ELLA LEE", "EL CHAT"], chat=[{**m, "visto": False, "t": round(0.15 + 0.22 * k, 2)} for k, m in enumerate(CHAT_MOVIL)]),
            escena("Vale, es trabajo. Pero… ¿por qué os reís tanto?",
                   mesa_cocina(TU, ELLA, "sentado", "sentado_movil", a={"cara": "sorpresa"}, b={"movil": True, "cara": "enfadado", "habla": True}) + [emoji("🤨", 0.95, 2.4)],
                   ["«¿Y TANTAS", "RISAS?»"], voz=ELLA_VOZ, color="#ff6fa8"),
            escena("Le cuentas que es una compañera con la que te llevas bien, nada más. Y ella se queda tranquila.",
                   mesa_cocina(TU, ELLA, "sentado", "sentado", a={"cara": "feliz", "habla": True}, b={"cara": "feliz"}) + [{"tipo": "corazon", "pos": [0, 2.3, 0], "esc": 0.35, "aparece": "@tranquila", "flota": 0.05}],
                   ["LA CALMA", "VUELVE"], color="#4cff8a"),
            escena("Pero ojo: si enseñar el móvil se vuelve una obligación, el problema no es el móvil. Es la confianza.",
                   [p(TU, -0.7, giro=10, pose="senalar_arriba"), p(ELLA, 0.7, giro=-10, pose="pensar")],
                   ["OJO:", "LA CONFIANZA NO SE REVISA"], mundo="teatro", camara=cam(7.6), color="#ffd84a"),
            escena("¿Y tú? ¿A o B? Comenta y sigue la serie para el próximo dilema.",
                   [p(TU, -0.7, giro=10, pose="saludar"), p(ELLA, 0.7, giro=-10, pose="saludar"), emoji("👇", 0, 2.6)],
                   ["¿A O B?", "COMENTA 👇"], mundo="teatro", opciones=opciones(A_MOVIL, B_MOVIL, visto=True), camara=cam(7.6)),
        ],
    ]))


# 2 · La cartera (calle)
A_CART, B_CART = "Te la quedas: nadie te ha visto", "La devuelves"
CALLE = dict(mundo="calle", camara=cam(8.0, mira_y=1.05))
DILEMAS.append(dict(
    slug="cartera", titulo="Encuentras una cartera con 200 €", a=A_CART, b=B_CART,
    partes=[
        [
            escena("Vas por el parque y, junto a un banco, ves una cartera. Dentro hay doscientos euros.",
                   [p(TU, -0.3, 0.6, 20, pose="sorpresa"), {"tipo": "caja", "tam": [0.3, 0.06, 0.22], "color": "#7a4a2a", "redondo": True, "pos": [0.5, 0, 0.9]},
                    emoji("💶", 0.5, 1.0, 0.9, t="@doscientos")], ["ENCUENTRAS", "200 €"], color="#4cff8a", **CALLE),
            escena("Miras a tu alrededor. No hay nadie. Solo un DNI de un tal Manuel… y el dinero.",
                   [p(TU, -0.2, 0.6, 0, pose="cargar", cara="serio", anim=[{"t": 0.3, "mira": -60}, {"t": 0.6, "mira": 60}, {"t": 0.85, "mira": 0}])],
                   ["NADIE", "TE VE"], **CALLE),
            escena("¿Qué haces? A: te la quedas, nadie te ha visto. B: la devuelves.",
                   [p(TU, 0, 0.6, 0, pose="pensar", cara="serio"), emoji("🤔", 0, 2.4, 0.6)],
                   ["¿QUÉ HARÍAS", "TÚ?"], opciones=opciones(A_CART, B_CART, "@quedas", "@B"), cuenta=3, **CALLE),
            escena("Comenta A o B. En la parte dos, qué pasa si te la quedas… y en la tres, si la devuelves.",
                   [p(TU, 0, giro=0, pose="pensar"), emoji("💭", 0)], ["COMENTA", "A O B 👇"], mundo="teatro",
                   opciones=opciones(A_CART, B_CART, visto=True), camara=cam(7.6)),
        ],
        [
            escena("Elegiste la A: te guardas la cartera.", [p(TU, 0, pose="confiado")], ["ELEGISTE", "LA A"], mundo="teatro", color="#4cff8a",
                   opciones=opciones(A_CART, B_CART, visto=True), elegida="A", elegidaT=0.2, camara=cam(7.6)),
            escena("Esa noche no paras de pensar en Manuel. ¿Y si ese dinero era para el alquiler?",
                   [{"tipo": "cama", "pos": [0, 0, -0.6]}, p(TU, 0, -0.4, 0, pose="sentado", cara="triste"), emoji("😟", 0, 2.4)],
                   ["NO PEGAS", "OJO"], mundo="dormitorio", camara=cam(7.6), color="#ff6fa8"),
            escena("Al día siguiente ves un cartel en el parque: «Perdí mi cartera. Era el dinero de mi nieta».",
                   [p(TU, -0.5, 0.6, 30, pose="sorpresa"), {"tipo": "caja", "tam": [0.9, 1.2, 0.06], "color": "#ffffff", "pos": [0.7, 0.9, 0], "apoyado": False,
                    "etiqueta": "¡SE BUSCA CARTERA!", "etiquetaPos": [0, 0.8, 0], "etiquetaT": 0.1}], ["EL CARTEL", "DEL PARQUE"], **CALLE),
            escena("Doscientos euros no valen esa sensación. Y en España, quedarte algo que te has encontrado no es «suerte»: lo que aparece se devuelve o se lleva a objetos perdidos.",
                   [p(TU, 0, 0.4, 0, pose="triste")], ["NO ERA", "SUERTE"], **CALLE),
            escena("¿Te la habrías quedado? Comenta y mira la parte tres: qué pasa si la devuelves.",
                   [p(TU, 0, pose="pensar"), emoji("🤔", 0)], ["¿HICISTE BIEN?", "COMENTA 👇"], mundo="teatro",
                   opciones=opciones(A_CART, B_CART, visto=True), elegida="A", camara=cam(7.6)),
        ],
        [
            escena("Elegiste la B: buscas al dueño.", [p(TU, 0, pose="saludar")], ["ELEGISTE", "LA B"], mundo="teatro", color="#ff6fa8",
                   opciones=opciones(A_CART, B_CART, visto=True), elegida="B", elegidaT=0.2, camara=cam(7.6)),
            escena("Llevas la cartera a la policía local. Al rato, te llama Manuel: un señor mayor, emocionado.",
                   [p(TU, -0.8, 0.3, 30, pose="telefono", movil=True, habla=True), p(ABUELO, 0.8, 0.3, -30, pose="sorpresa")],
                   ["MANUEL", "TE LLAMA"], **CALLE),
            escena("¡Era el regalo de mi nieta! Muchísimas gracias, de verdad.",
                   [p(TU, -0.8, 0.3, 30, pose="de_pie", cara="feliz"), p(ABUELO, 0.8, 0.3, -30, pose="brazos_arriba", habla=True),
                    {"tipo": "corazon", "pos": [0, 2.4, 0.3], "esc": 0.35, "aparece": 0.3, "flota": 0.05}],
                   ["«¡ERA EL REGALO", "DE MI NIETA!»"], voz=EL_VOZ, color="#ff6fa8", **CALLE),
            escena("Dato: según el Código Civil, si nadie reclama lo que entregas en dos años, pasa a ser tuyo. Y si aparece el dueño, puedes recibir una recompensa.",
                   [p(TU, 0, pose="explicar")], ["DATO:", "2 AÑOS"], mundo="teatro", camara=cam(7.6)),
            escena("¿Y tú? ¿A o B? Comenta y sigue la serie para el próximo dilema.",
                   [p(TU, 0, pose="saludar"), emoji("👇", 0, 2.6)], ["¿A O B?", "COMENTA 👇"], mundo="teatro",
                   opciones=opciones(A_CART, B_CART, visto=True), camara=cam(7.6)),
        ],
    ]))

# 3 · El mérito (oficina)
A_MER, B_MER = "Lo dices delante de todos", "Hablas con él a solas"
OFI = dict(mundo="oficina", camara=cam(8.2))
DILEMAS.append(dict(
    slug="merito", titulo="Un compañero presenta tu idea como suya", a=A_MER, b=B_MER,
    partes=[
        [
            escena("Llevas una semana con una idea para tu empresa. Se la cuentas a Dani, tu compañero.",
                   [p(TU, -0.8, 0.3, 30, pose="explicar", habla=True), p(AMIGO, 0.8, 0.3, -30, pose="pensar"), emoji("💡", -0.8)],
                   ["TU GRAN", "IDEA"], **OFI),
            escena("En la reunión, Dani se levanta… y presenta tu idea como suya. Y al jefe le encanta.",
                   [p(AMIGO, -0.8, 0.3, 20, pose="senalar_arriba", habla=True), p(JEFE, 0.8, 0.3, -20, pose="celebrar"), p(TU, 0, -1.2, 0, pose="sorpresa"), emoji("😱", 0, 2.2, -1.2)],
                   ["¡TE HA ROBADO", "LA IDEA!"], color="#ff6fa8", **OFI),
            escena("¿Qué haces? A: lo dices delante de todos. B: hablas con él a solas.",
                   [p(TU, 0, 0.3, 0, pose="enfadado"), emoji("😤", 0, 2.4, 0.3)], ["¿QUÉ HARÍAS", "TÚ?"],
                   opciones=opciones(A_MER, B_MER, "@delante", "@B"), cuenta=3, **OFI),
            escena("Comenta A o B. En la parte dos verás qué pasa con la A… y en la tres, con la B.",
                   [p(TU, -0.7, giro=10, pose="enfadado"), p(AMIGO, 0.7, giro=-10, pose="confiado")], ["COMENTA", "A O B 👇"], mundo="teatro",
                   opciones=opciones(A_MER, B_MER, visto=True), camara=cam(7.6)),
        ],
        [
            escena("Elegiste la A: te levantas en plena reunión.", [p(TU, 0, pose="senalar")], ["ELEGISTE", "LA A"], mundo="teatro", color="#4cff8a",
                   opciones=opciones(A_MER, B_MER, visto=True), elegida="A", elegidaT=0.2, camara=cam(7.6)),
            escena("Perdona, Dani, pero esa idea te la conté yo el lunes.",
                   [p(TU, -0.8, 0.3, 20, pose="senalar", habla=True, cara="enfadado"), p(AMIGO, 0.8, 0.3, -20, pose="sorpresa"), p(JEFE, 0, -1.2, 0, pose="pensar")],
                   ["«ESA IDEA", "ES MÍA»"], color="#4cff8a", **OFI),
            escena("Silencio. Dani lo niega, y el jefe no sabe a quién creer. La reunión se vuelve incómoda.",
                   [p(TU, -0.8, 0.3, 20, pose="brazos_cruzados", cara="enfadado"), p(AMIGO, 0.8, 0.3, -20, pose="manos_arriba", habla=True), p(JEFE, 0, -1.2, 0, pose="triste"), emoji("😬", 0, 2.2, -1.2)],
                   ["UN SILENCIO", "MUY INCÓMODO"], color="#ff6fa8", **OFI),
            escena("Por suerte, guardaste el correo donde le explicabas la idea. Con eso, el jefe lo tiene claro. Pero el ambiente con Dani ya no será el mismo.",
                   [p(TU, -0.8, 0.3, 20, pose="telefono", movil=True), p(JEFE, 0.8, 0.3, -20, pose="explicar", habla=True)],
                   ["LA PRUEBA:", "TU CORREO"], color="#4cff8a", **OFI),
            escena("¿Lo habrías dicho delante de todos? Comenta y mira la parte tres: la opción B.",
                   [p(TU, 0, pose="pensar"), emoji("🤔", 0)], ["¿HICISTE BIEN?", "COMENTA 👇"], mundo="teatro",
                   opciones=opciones(A_MER, B_MER, visto=True), elegida="A", camara=cam(7.6)),
        ],
        [
            escena("Elegiste la B: esperas a que acabe la reunión.", [p(TU, 0, pose="brazos_cruzados")], ["ELEGISTE", "LA B"], mundo="teatro", color="#ff6fa8",
                   opciones=opciones(A_MER, B_MER, visto=True), elegida="B", elegidaT=0.2, camara=cam(7.6)),
            escena("Oye, Dani: la idea era mía. ¿Por qué no dijiste que era de los dos?",
                   [p(TU, -0.8, 0.3, 30, pose="explicar", habla=True, cara="serio"), p(AMIGO, 0.8, 0.3, -30, pose="triste")],
                   ["CARA", "A CARA"], **OFI),
            escena("Dani se pone rojo. Te pide perdón: se puso nervioso y se le fue de las manos.",
                   [p(TU, -0.8, 0.3, 30, pose="brazos_cruzados"), p(AMIGO, 0.8, 0.3, -30, pose="triste", habla=True), emoji("😳", 0.8)],
                   ["DANI PIDE", "PERDÓN"], color="#4cff8a", **OFI),
            escena("Al día siguiente, Dani le cuenta al jefe que la idea es tuya. Sin gritos, y sin perder a un compañero.",
                   [p(AMIGO, -0.8, 0.3, 20, pose="senalar", habla=True), p(JEFE, 0.8, 0.3, -20, pose="saludar"), p(TU, 0, -1.2, 0, pose="celebrar")],
                   ["EL MÉRITO", "VUELVE A TI"], color="#4cff8a", **OFI),
            escena("¿Y tú? ¿A o B? Comenta y sigue la serie para el próximo dilema.",
                   [p(TU, -0.7, giro=10, pose="saludar"), p(AMIGO, 0.7, giro=-10, pose="saludar"), emoji("👇", 0, 2.6)], ["¿A O B?", "COMENTA 👇"], mundo="teatro",
                   opciones=opciones(A_MER, B_MER, visto=True), camara=cam(7.6)),
        ],
    ]))

# 4 · El préstamo (salón)
A_PRE, B_PRE = "Se los dejas: es tu mejor amigo", "Le dices que no"
SAL = dict(mundo="salon", camara=cam(8.2))
DILEMAS.append(dict(
    slug="prestamo", titulo="Tu mejor amigo te pide 500 €", a=A_PRE, b=B_PRE,
    partes=[
        [
            escena("Tu mejor amigo viene a casa. Te pide quinientos euros… y todavía te debe cien de la última vez.",
                   [{"tipo": "sofa", "pos": [0, 0, -0.6]}, p(TU, -0.45, -0.3, 10, pose="sentado", cara="serio"), p(AMIGO, 0.45, -0.3, -10, pose="sentado", habla=True), emoji("💸", 0.45, 2.3, -0.3)],
                   ["TE PIDE", "500 €"], color="#4cff8a", **SAL),
            escena("Porfa, es urgente. Te lo devuelvo el mes que viene, te lo juro.",
                   [{"tipo": "sofa", "pos": [0, 0, -0.6]}, p(TU, -0.45, -0.3, 10, pose="sentado", cara="serio"), p(AMIGO, 0.45, -0.3, -10, pose="sentado", cara="triste", habla=True)],
                   ["«TE LO DEVUELVO,", "TE LO JURO»"], voz=EL_VOZ, color="#ff6fa8", **SAL),
            escena("¿Qué haces? A: se los dejas, es tu mejor amigo. B: le dices que no.",
                   [p(TU, 0, 0.3, 0, pose="pensar"), emoji("🤔", 0, 2.4, 0.3)], ["¿QUÉ HARÍAS", "TÚ?"],
                   opciones=opciones(A_PRE, B_PRE, "@dejas", "@B"), cuenta=3, **SAL),
            escena("Comenta A o B. En la parte dos verás qué pasa con la A… y en la tres, con la B.",
                   [p(TU, -0.7, giro=10, pose="pensar"), p(AMIGO, 0.7, giro=-10, pose="triste")], ["COMENTA", "A O B 👇"], mundo="teatro",
                   opciones=opciones(A_PRE, B_PRE, visto=True), camara=cam(7.6)),
        ],
        [
            escena("Elegiste la A: le haces una transferencia.", [p(TU, 0, pose="telefono", movil=True)], ["ELEGISTE", "LA A"], mundo="teatro", color="#4cff8a",
                   opciones=opciones(A_PRE, B_PRE, visto=True), elegida="A", elegidaT=0.2, camara=cam(7.6)),
            escena("Pasa un mes. Y otro. Cada vez que sacas el tema, él cambia de conversación.",
                   [p(TU, -0.8, 0.3, 30, pose="explicar", habla=True), p(AMIGO, 0.8, 0.3, -30, pose="telefono", movil=True), emoji("🙄", 0.8)],
                   ["PASAN", "LOS MESES"], color="#ff6fa8", **SAL),
            escena("Ya no quedáis tanto. No por el dinero… sino por lo incómodo que es pedirlo.",
                   [p(TU, 0, 0.3, 0, pose="triste")], ["LO QUE MÁS", "DUELE"], color="#ff6fa8", **SAL),
            escena("Un consejo que se repite mucho: presta solo lo que puedas permitirte no recuperar.",
                   [p(TU, 0, pose="senalar_arriba")], ["CONSEJO:", "PRESTA SIN CONTAR CON ÉL"], mundo="teatro", camara=cam(7.6)),
            escena("¿Se los habrías dejado? Comenta y mira la parte tres: qué pasa si le dices que no.",
                   [p(TU, 0, pose="pensar"), emoji("🤔", 0)], ["¿HICISTE BIEN?", "COMENTA 👇"], mundo="teatro",
                   opciones=opciones(A_PRE, B_PRE, visto=True), elegida="A", camara=cam(7.6)),
        ],
        [
            escena("Elegiste la B: le dices que no.", [p(TU, 0, pose="brazos_cruzados")], ["ELEGISTE", "LA B"], mundo="teatro", color="#ff6fa8",
                   opciones=opciones(A_PRE, B_PRE, visto=True), elegida="B", elegidaT=0.2, camara=cam(7.6)),
            escena("Venga, ¿en serio? Pensaba que eras mi amigo.",
                   [p(TU, -0.8, 0.3, 30, pose="manos_arriba", cara="triste"), p(AMIGO, 0.8, 0.3, -30, pose="enfadado", habla=True), emoji("😠", 0.8)],
                   ["«PENSABA QUE ERAS", "MI AMIGO»"], voz=EL_VOZ, color="#ff6fa8", **SAL),
            escena("Le explicas que no es por desconfianza: que primero quieres que te devuelva los cien.",
                   [p(TU, -0.8, 0.3, 30, pose="explicar", habla=True), p(AMIGO, 0.8, 0.3, -30, pose="brazos_cruzados")], ["TU", "RAZÓN"], color="#4cff8a", **SAL),
            escena("Una semana después, aparece con los cien euros y una pizza. Os reís del mal rato. La amistad sigue intacta.",
                   [{"tipo": "mesa", "pos": [0, 0, 0.2], "radio": 0.6}, p(TU, -0.9, 0, 40, pose="celebrar"), p(AMIGO, 0.9, 0, -40, pose="celebrar"), emoji("🍕", 0, 1.3, 0.3)],
                   ["DEUDA", "SALDADA 🍕"], color="#4cff8a", **SAL),
            escena("¿Y tú? ¿A o B? Comenta y sigue la serie para el próximo dilema.",
                   [p(TU, -0.7, giro=10, pose="saludar"), p(AMIGO, 0.7, giro=-10, pose="saludar"), emoji("👇", 0, 2.6)], ["¿A O B?", "COMENTA 👇"], mundo="teatro",
                   opciones=opciones(A_PRE, B_PRE, visto=True), camara=cam(7.6)),
        ],
    ]))


def escribir():
    hechos = []
    for d in DILEMAS:
        for n, escenas in enumerate(d["partes"], 1):
            slug = f"que-harias-{d['slug']}-parte-{n}"
            carpeta = RAIZ / slug
            carpeta.mkdir(exist_ok=True)
            for i, sc in enumerate(escenas):
                sc.setdefault("id", f"e{i}")
            guion = {"estilo": "juguete", "formato": "vertical", "parte": f"PARTE {n}/3", "escenas": escenas}
            (carpeta / "guion3d.json").write_text(json.dumps(guion, ensure_ascii=False, indent=1), encoding="utf-8")
            que = ["el dilema", f"opción A: {d['a']}", f"opción B: {d['b']}"][n - 1]
            info = {"carpeta": "historias", "serie": SERIE, "episodio": n, "tema": slug.replace("-", " "),
                    "titulo": f"¿Qué harías? {d['titulo']} · Parte {n}/3 🤔",
                    "descripcion": (f"Parte {n} de 3 ({que}). Comenta qué elegirías: A o B. Historia de ficción animada; "
                                    "personajes inventados."),
                    "fuentes": ""}
            (carpeta / "info.json").write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")
            hechos.append(slug)
    return hechos


if __name__ == "__main__":
    for s in escribir():
        print("escrito", s)
