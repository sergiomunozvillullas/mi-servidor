"""Canal 4 «Trazo Vivo»: rutina automática de la serie «¿Qué harías?» (gratis, sin Claude).

4 historias a la vez (pedido del dueño 16/12): 4 franjas (que_harias, _2, _3, _4), cada una publica 1 parte al día de
su historia; así cada día sale la parte N de 4 historias y cada 3 días empiezan 4 nuevas. Cuando una franja se queda
sin historia pendiente, Gemini (gratis) inventa un dilema nuevo para ella
de la vida real (pareja, trabajo, amigos, familia, dinero, vecinos…), se montan sus 3 partes con el estilo «juguete»
del motor 3D (contexto + pregunta A/B, qué pasa con la A, qué pasa con la B) y se ponen en la cola en orden.

    python youtube/trazo.py --rama rama-animacion [--forzar]
"""
import argparse
import json
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
sys.path.insert(0, str(AQUI / "palitos" / "_series"))
import noticias as N  # noqa: E402  (Gemini gratis con reintentos)
import que_harias as Q  # noqa: E402  (muñecos, escenas y opciones del estilo juguete)

LUGARES = ("cocina", "salon", "oficina", "calle", "dormitorio")
POSES = ("de_pie", "explicar", "senalar", "pensar", "sorpresa", "triste", "enfadado", "brazos_cruzados", "confiado",
         "celebrar", "saludar", "manos_arriba", "movil", "telefono", "abrazo")
CARAS = ("feliz", "triste", "serio", "sorpresa", "enfadado")
# quién es el otro personaje: aspecto y voz
OTROS = {
    "mujer": ({"camisa": "#ff7eb6", "pantalon": "#3b4a8c", "pelo": "#7a4423", "peloLargo": True}, Q.ELLA_VOZ),
    "hombre": ({"camisa": "#ffb547", "pantalon": "#4a3a8c", "pelo": "#1d1d1f"}, Q.EL_VOZ),
    "chica_joven": ({"camisa": "#b08cff", "pantalon": "#2f3e8f", "pelo": "#e0a040", "peloLargo": True, "coleta": True}, Q.ELLA_VOZ),
    "chico_joven": ({"camisa": "#6fd3ff", "pantalon": "#2b2b33", "pelo": "#5a3a22", "gorra": "#ff5a6e"}, Q.EL_VOZ),
    "mayor_mujer": ({"camisa": "#c99aff", "pantalon": "#55406b", "pelo": "#d9d9d9", "peloLargo": True, "gafas": True}, Q.ELLA_VOZ),
    "mayor_hombre": ({"camisa": "#6fa8ff", "pantalon": "#2b2b33", "pelo": "#d9d9d9", "gafas": True}, Q.EL_VOZ),
}

PROMPT = """Escribe UN dilema nuevo para la serie de YouTube Shorts «¿Qué harías?» (canal «Trazo Vivo», animación 3D, España).
Situación cotidiana y realista en la que el espectador («tú») debe elegir entre A y B. Tema distinto de estos ya hechos: {hechos}.
Varía mucho: pareja, trabajo, amigos, familia, dinero, vecinos, estudios, compras, redes sociales, viajes… Nada de violencia,
sexo, drogas, política ni marcas. Las dos opciones deben ser defendibles: que la gente discuta en comentarios.
Personajes: «tú» (lo cuenta un narrador hablándote de tú) y UN personaje más.

Devuelve SOLO este JSON:
{{"slug": "dos-o-tres-palabras-sin-acentos", "titulo": "frase corta del dilema (máx. 50 letras)",
  "lugar": "uno de {lugares}", "otro": {{"nombre": "nombre propio", "tipo": "uno de {tipos}"}},
  "a": "opción A (máx. 40 letras)", "b": "opción B (máx. 40 letras)",
  "contexto": [ESCENA, ESCENA, ESCENA],
  "pregunta": "¿Qué haces? A: … B: …   (la pregunta dicha en voz alta, con «A:» y «B:»)",
  "parte_a": [ESCENA, ESCENA, ESCENA, ESCENA],
  "parte_b": [ESCENA, ESCENA, ESCENA, ESCENA]}}
ESCENA = {{"habla": "narrador" u "otro", "texto": "1-2 frases (máx. 22 palabras); si habla el otro, sus palabras exactas",
  "titular": ["LÍNEA 1 CORTA", "LÍNEA 2 CORTA"], "pose_tu": "una de {poses}", "pose_otro": "una de {poses}",
  "cara_tu": "una de {caras}", "cara_otro": "una de {caras}", "emoji": "un emoji o vacío",
  "chat": [opcional: hasta 3 mensajes de móvil {{"lado": "izq" o "der", "quien": "nombre o vacío", "texto": "…"}}]}}
Reglas: «contexto» presenta la situación con gancho (sin decir aún las opciones). «parte_a» cuenta qué pasa si eliges A y
«parte_b» si eliges B: consecuencias creíbles, con algo bueno y algo malo; la última escena de cada una deja una reflexión
corta (sin sermonear). Titulares en MAYÚSCULAS, máx. 18 letras por línea. Todo en español de España."""


def _valor(x, permitidos, defecto):
    return x if x in permitidos else defecto


def escena_de(e, d, otro, voz_otro, lugar):
    """Convierte una escena de Gemini en una escena del motor (dos muñecos en el sitio elegido)."""
    habla_otro = e.get("habla") == "otro"
    tu = {"pose": _valor(e.get("pose_tu"), POSES, "de_pie"), "cara": _valor(e.get("cara_tu"), CARAS, "serio"), "habla": False}
    ot = {"pose": _valor(e.get("pose_otro"), POSES, "de_pie"), "cara": _valor(e.get("cara_otro"), CARAS, "serio"), "habla": habla_otro}
    if tu["pose"] in ("movil", "telefono"):
        tu["movil"] = True
    if ot["pose"] in ("movil", "telefono"):
        ot["movil"] = True
    if lugar == "cocina":
        objs = Q.mesa_cocina(Q.TU, otro, "sentado_movil" if tu.get("movil") else "sentado",
                             "sentado_movil" if ot.get("movil") else "sentado",
                             a={k: v for k, v in tu.items() if k != "pose"}, b={k: v for k, v in ot.items() if k != "pose"})
        xo = 0.95
    else:
        objs = [Q.p(Q.TU, -0.8, 0.3, 30, **tu), Q.p(otro, 0.8, 0.3, -30, **ot)]
        xo = 0.8
    if e.get("emoji"):
        objs.append(Q.emoji(str(e["emoji"])[:4], xo if habla_otro else -xo, 2.4))
    tl = (e.get("titular") or ["", ""]) + ["", ""]
    extra = {}
    if e.get("chat"):
        extra["chat"] = [{"lado": m.get("lado", "izq"), "quien": m.get("quien", ""), "texto": str(m.get("texto", ""))[:60],
                          "t": round(0.1 + 0.2 * k, 2)} for k, m in enumerate(e["chat"][:3])]
    cam = {"calle": Q.cam(8.0, mira_y=1.05)}.get(lugar, Q.cam(8.2))
    return Q.escena(str(e.get("texto", "")).strip(), objs, [str(tl[0])[:22].upper(), str(tl[1])[:22].upper()], mundo=lugar,
                    voz=voz_otro if habla_otro else Q.NARRA, color="#ff6fa8" if habla_otro else "#ffd84a", camara=cam, **extra)


def partes_de(d):
    tipo = d.get("otro", {}).get("tipo")
    otro, voz = OTROS.get(tipo, OTROS["hombre"])
    lugar = _valor(d.get("lugar"), LUGARES, "salon")
    A, B = str(d["a"])[:48], str(d["b"])[:48]
    teatro = dict(mundo="teatro", camara=Q.cam(7.6))
    dos = lambda pt, po, **kw: [Q.p(Q.TU, -0.7, giro=10, pose=pt), Q.p(otro, 0.7, giro=-10, pose=po)] + kw.get("extra", [])
    esc = lambda xs: [escena_de(e, d, otro, voz, lugar) for xs_ in [xs] for e in xs_ if isinstance(e, dict) and e.get("texto")]
    p1 = esc(d["contexto"]) + [
        Q.escena(d["pregunta"], dos("pensar", "brazos_cruzados", extra=[Q.emoji("🤔", -0.7)]), ["¿QUÉ HARÍAS", "TÚ?"],
                 opciones=Q.opciones(A, B, "@A", "@B"), cuenta=3, **teatro),
        Q.escena("Comenta A o B. En la parte dos verás qué pasa con la A… y en la parte tres, con la B.",
                 dos("pensar", "pensar"), ["COMENTA", "A O B 👇"], opciones=Q.opciones(A, B, visto=True), **teatro)]
    p2 = [Q.escena("Elegiste la A.", dos("confiado", "sorpresa"), ["ELEGISTE", "LA A"], color="#4cff8a",
                   opciones=Q.opciones(A, B, visto=True), elegida="A", elegidaT=0.2, **teatro)] + esc(d["parte_a"]) + [
        Q.escena("¿Tú habrías elegido la A? Comenta, y mira la parte tres: qué pasa con la B.", dos("pensar", "pensar"),
                 ["¿HICISTE BIEN?", "COMENTA 👇"], opciones=Q.opciones(A, B, visto=True), elegida="A", **teatro)]
    p3 = [Q.escena("Elegiste la B.", dos("explicar", "sorpresa"), ["ELEGISTE", "LA B"], color="#ff6fa8",
                   opciones=Q.opciones(A, B, visto=True), elegida="B", elegidaT=0.2, **teatro)] + esc(d["parte_b"]) + [
        Q.escena("¿Y tú? ¿A o B? Comenta y sigue el canal para el próximo dilema.", dos("saludar", "saludar", extra=[Q.emoji("👇", 0, 2.6)]),
                 ["¿A O B?", "COMENTA 👇"], opciones=Q.opciones(A, B, visto=True), **teatro)]
    return [p1, p2, p3]


def hacer_dilema(rama, fr, hechos):
    """Inventa, graba y pone en la franja un dilema nuevo. Devuelve True si salió."""
    previos = [h["titulo"] for h in hechos] + [d["titulo"] for d in Q.DILEMAS]
    d = N.gemini(PROMPT.format(hechos="; ".join(previos[-40:]), lugares=", ".join(LUGARES), tipos=", ".join(OTROS),
                               poses=", ".join(POSES), caras=", ".join(CARAS)))
    base = re.sub(r"[^a-z0-9-]+", "-", str(d.get("slug", "dilema")).lower()).strip("-")[:30] or "dilema"
    base = f"{base}-{datetime.now(timezone.utc):%m%d}"
    N.aviso(f"Dilema nuevo ({fr['id']}): {d.get('titulo')}  (A: {d.get('a')} · B: {d.get('b')})")
    rutas = []
    for n, escenas in enumerate(partes_de(d), 1):
        slug = f"que-harias-{base}-parte-{n}"
        carpeta = AQUI / "palitos" / slug
        carpeta.mkdir(parents=True, exist_ok=True)
        for i, sc in enumerate(escenas):
            sc.setdefault("id", f"e{i}")
        (carpeta / "guion3d.json").write_text(json.dumps({"estilo": "juguete", "formato": "vertical", "parte": f"PARTE {n}/3",
                                                          "escenas": escenas}, ensure_ascii=False, indent=1), encoding="utf-8")
        que = ["el dilema", f"opción A: {d['a']}", f"opción B: {d['b']}"][n - 1]
        (carpeta / "info.json").write_text(json.dumps({
            "carpeta": "historias", "serie": Q.SERIE, "episodio": n, "tema": slug.replace("-", " "),
            "titulo": f"¿Qué harías? {d['titulo']} · Parte {n}/3 🤔",
            "descripcion": f"Parte {n} de 3 ({que}). Comenta qué elegirías: A o B. Historia de ficción animada; personajes inventados.",
            "fuentes": ""}, ensure_ascii=False, indent=2), encoding="utf-8")
        r = subprocess.run([sys.executable, "generar3d.py", "--tema", slug.replace("-", " ")], cwd=AQUI)
        mp4 = AQUI / "output" / "shorts" / f"{slug}.mp4"
        if r.returncode or not mp4.exists():
            N.aviso(f"✗ No se pudo grabar la parte {n}: el dilema se descarta (no se publican partes sueltas).")
            return False
        rutas.append((slug, mp4))
    (rama / "shorts").mkdir(exist_ok=True)
    for slug, mp4 in rutas:
        for f in mp4.parent.glob(f"{slug}.*"):
            shutil.copy(f, rama / "shorts" / f.name)
        fr["videos"].append(f"shorts/{slug}")
    hechos.append({"t": datetime.now(timezone.utc).isoformat(timespec="minutes"), "titulo": d.get("titulo", ""), "base": base, "franja": fr["id"]})
    N.aviso(f"✓ 3 partes en {fr['id']}: {base}")
    return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rama", required=True)
    ap.add_argument("--forzar", action="store_true", help="hacer un dilema aunque las colas estén llenas")
    a = ap.parse_args()
    rama = Path(a.rama)
    cola_f, hechos_f = rama / "cola.json", rama / "trazo_hechos.json"
    cola = json.loads(cola_f.read_text(encoding="utf-8"))
    franjas = [f for f in cola["franjas"] if f["id"].startswith("que_harias")]
    pub = json.loads((rama / "publicados.json").read_text(encoding="utf-8")) if (rama / "publicados.json").exists() else []
    hechas = {p["ruta"] for p in pub}
    hechos = json.loads(hechos_f.read_text(encoding="utf-8")) if hechos_f.exists() else []
    hecho = 0
    for fr in sorted(franjas, key=lambda f: len([v for v in f["videos"] if v not in hechas])):
        pend = len([v for v in fr["videos"] if v not in hechas])
        N.aviso(f"{fr['id']}: {pend} partes por publicar")
        # se prepara la historia siguiente cuando a la actual le queda 1 parte (o ninguna)
        if pend <= 1 or (a.forzar and hecho == 0):
            try:
                hecho += hacer_dilema(rama, fr, hechos)
            except (RuntimeError, SystemExit, KeyError, ValueError) as e:
                N.aviso(f"✗ Dilema no salió en {fr['id']}: {str(e)[:120]}")
            cola_f.write_text(json.dumps(cola, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
            hechos_f.write_text(json.dumps(hechos, ensure_ascii=False, indent=1), encoding="utf-8")
    N.aviso(f"Dilemas nuevos hoy: {hecho}")


if __name__ == "__main__":
    main()
