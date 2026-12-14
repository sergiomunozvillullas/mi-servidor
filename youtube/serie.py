"""Formato «serie»: episodios verticales con estilo de mini serie narrada.

Lo usa generar.py con --formato serie. Añade a la animación de palitos:
  - una ficha de calendario arriba a la izquierda (serie · episodio, DÍA y hora),
  - tarjetas que sustituyen al dibujo en algunas escenas: problema, regla, lista, dato, edificio y final,
  - subtítulos de 1-3 palabras en mayúsculas (letra Anton) que cortan en cada signo de puntuación,
    con palabras clave en amarillo (*así*) o en rojo (_así_).

Los datos extra van en palitos/<tema>/extras_serie.json:
{
  "insignia": "BROTE Z · EPISODIO 1",
  "escenas": {
    "<id de la escena>": {
      "dia": "DÍA 1", "hora": "7:42 a. m.",
      "tarjeta": {"tipo": "problema", "n": 1, "titulo": "EL AGUA", "icono": "💧"}
    }
  }
}
Tipos de tarjeta (los elementos con "en" aparecen cuando la voz dice esa palabra):
  problema  {"n", "titulo", "icono"}
  regla     {"n", "texto"}
  lista     {"titulo", "color": "rojo"|"azul", "items": [{"texto", "valor"?, "en"?}]}
  dato      {"icono"?, "grande", "pequeno"?, "en"?, "comparar"?: {"izq", "der"}}
  edificio  {"pisos", "titulo"?, "marcas": [{"piso", "texto", "color": "verde"|"rojo"|"azul"|"amarillo", "en"?}]}
  final     {"titulo", "pregunta"}
"""

import re
import unicodedata
from pathlib import Path

AQUI = Path(__file__).resolve().parent
FUENTES = AQUI / "fuentes"

AMARILLO = r"&H1FC8FF&"   # #FFC81F en el orden BGR de ASS
ROJO = r"&H3B3BE8&"       # #E83B3B
BLANCO = r"&HFFFFFF&"


def limpiar(texto):
    """Texto para la voz: sin las marcas de color."""
    return texto.replace("*", "").replace("_", "")


def _norm(t):
    t = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]", "", t)


def fichas(texto_marcado):
    """Palabras del texto con su color: [{texto, color, norm}]. *amarillo* y _rojo_ pueden abarcar varias palabras."""
    salida, estado = [], None
    for tok in texto_marcado.split():
        inicio = tok.lstrip("¿¡(«\"'")
        if inicio.startswith("*"):
            estado = "amarillo"
        elif inicio.startswith("_"):
            estado = "rojo"
        color = estado
        if re.search(r"[*_][^\w]*$", tok):
            estado = None
        limpio = tok.replace("*", "").replace("_", "")
        if limpio:
            salida.append({"texto": limpio, "color": color, "norm": _norm(limpio)})
    return salida


def alinear(fs, palabras):
    """Pone a cada ficha el instante en que la voz la dice (palabras = WordBoundary de edge-tts)."""
    j = 0
    ultimo = palabras[0]["ini"] if palabras else 0.0
    for f in fs:
        f["ini"] = None
        if not f["norm"]:
            f["ini"] = ultimo
            continue
        for k in range(j, min(j + 4, len(palabras))):
            pn = _norm(palabras[k]["texto"])
            if pn and (pn == f["norm"] or f["norm"].startswith(pn) or pn.startswith(f["norm"])):
                f["ini"] = palabras[k]["ini"]
                j = k + 1
                break
        if f["ini"] is None:  # número leído distinto, etc.: justo después de la anterior
            f["ini"] = ultimo + 0.05
        ultimo = f["ini"]
    return fs


def _ass_t(s):
    s = max(0.0, s)
    h, s = divmod(s, 3600)
    m, s = divmod(s, 60)
    return f"{int(h)}:{int(m):02d}:{s:05.2f}"


def crear_ass(escenas, W, H, centro_y, ruta, estilo="serie"):
    """escenas = [{inicio, fin, fichas(alineadas)}]. Trozos de 1-3 palabras que cortan en la puntuación.
    estilo «explicativo»: frases de hasta 7 palabras abajo, en Inter ExtraBold (vídeos horizontales)."""
    expl = estilo == "explicativo"
    if estilo == "juguete":
        return _ass_juguete(escenas, W, H, centro_y, ruta)
    maxp = 7 if expl else 3
    lineas = [
        "[Script Info]", "ScriptType: v4.00+", f"PlayResX: {W}", f"PlayResY: {H}",
        "WrapStyle: 2", "ScaledBorderAndShadow: yes", "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
        "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, "
        "Alignment, MarginL, MarginR, MarginV, Encoding",
        ("Style: Sub,Inter ExtraBold,62,&H00FFFFFF,&H00FFFFFF,&H00141414,&H64000000,0,0,0,0,100,100,0,0,1,5,2,5,40,40,0,1" if expl else
         "Style: Sub,Anton,140,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,0,0,0,0,100,100,3,0,1,7,0,5,40,40,0,1"),
        "", "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]
    for esc in escenas:
        trozos, actual = [], []
        for f in esc["fichas"]:
            actual.append(f)
            if len(actual) == maxp or re.search(r"[.;:?!…]$" if expl else r"[,.;:?!…]$", f["texto"]) or (expl and len(actual) >= 4 and f["texto"].endswith(",")):
                trozos.append(actual)
                actual = []
        if actual:
            trozos.append(actual)
        for i, tr in enumerate(trozos):
            ini = tr[0]["ini"]
            fin = trozos[i + 1][0]["ini"] if i + 1 < len(trozos) else esc["fin"] - 0.02
            if fin - ini < 0.12:
                fin = ini + 0.12
            partes = []
            for f in tr:
                t = f["texto"].replace("{", "").replace("}", "").replace("\\", "")
                t = t if expl else t.upper()
                if f["color"] == "amarillo":
                    partes.append("{\\c" + AMARILLO + "}" + t + "{\\c" + BLANCO + "}")
                elif f["color"] == "rojo":
                    partes.append("{\\c" + ROJO + "}" + t + "{\\c" + BLANCO + "}")
                else:
                    partes.append(t)
            largo = sum(len(f["texto"]) for f in tr) + len(tr) - 1
            size = int(min(62, W * 0.86 / max(1, largo) / 0.56)) if expl else int(min(140, W * 0.9 / max(1, largo) / 0.43))
            pop = r"\fad(60,0)" if expl else r"\fscx82\fscy82\t(0,90,\fscx100\fscy100)"
            texto = "{\\an5\\pos(%d,%d)\\fs%d%s}" % (W // 2, centro_y, size, pop) + " ".join(partes)
            lineas.append(f"Dialogue: 0,{_ass_t(ini)},{_ass_t(fin)},Sub,,0,0,0,,{texto}")
    ruta.write_text("\n".join(lineas) + "\n", encoding="utf-8")


def _ass_juguete(escenas, W, H, centro_y, ruta):
    """Subtítulos tipo karaoke (serie «¿Qué harías?»): frases de hasta 4 palabras y la que suena en amarillo, un poco más grande."""
    lineas = ["[Script Info]", "ScriptType: v4.00+", f"PlayResX: {W}", f"PlayResY: {H}", "WrapStyle: 2", "ScaledBorderAndShadow: yes", "",
              "[V4+ Styles]",
              "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, "
              "ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
              "Style: Sub,Lilita One,74,&H00FFFFFF,&H00FFFFFF,&H00301D1D,&H00301D1D,0,0,0,0,100,100,1,0,1,6,4,5,60,60,0,1",
              "", "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"]
    for esc in escenas:
        trozos, actual = [], []
        for f in esc["fichas"]:
            actual.append(f)
            if len(actual) == 4 or re.search(r"[,.;:?!…]$", f["texto"]):
                trozos.append(actual)
                actual = []
        if actual:
            trozos.append(actual)
        for i, tr in enumerate(trozos):
            fin_tr = trozos[i + 1][0]["ini"] if i + 1 < len(trozos) else esc["fin"] - 0.02
            largo = sum(len(f["texto"]) for f in tr) + len(tr) - 1
            size = int(min(74, W * 0.84 / max(1, largo) / 0.5))
            for k, f in enumerate(tr):
                ini = f["ini"] if k else tr[0]["ini"]
                fin = tr[k + 1]["ini"] if k + 1 < len(tr) else fin_tr
                if fin - ini < 0.05:
                    continue
                partes = []
                for m, g in enumerate(tr):
                    t = g["texto"].replace("{", "").replace("}", "").replace("\\", "")
                    partes.append("{\\c" + AMARILLO + "\\fscx110\\fscy110}" + t + "{\\c" + BLANCO + "\\fscx100\\fscy100}" if m == k else t)
                pop = r"\fscx85\fscy85\t(0,80,\fscx100\fscy100)" if k == 0 else ""
                texto = "{\\an5\\pos(%d,%d)\\fs%d%s}" % (W // 2, centro_y, size, pop) + " ".join(partes)
                lineas.append(f"Dialogue: 0,{_ass_t(ini)},{_ass_t(fin)},Sub,,0,0,0,,{texto}")
    ruta.write_text("\n".join(lineas) + "\n", encoding="utf-8")


def momento(palabra, palabras_escena, defecto):
    """Instante en que se dice 'palabra' dentro de la escena (o 'defecto' si no aparece)."""
    objetivo = _norm(palabra)
    for p in palabras_escena:
        n = _norm(p["texto"])
        if objetivo and n and (n == objetivo or n.startswith(objetivo)):
            return p["ini"]
    return defecto


def linea_tiempo(sb, extras, palabras, inicios):
    """Para cada escena: ficha de día/hora y tarjeta con los instantes de aparición ya calculados."""
    salida, dia, hora = [], "", ""
    escenas_extra = extras.get("escenas", {})
    for i, sc in enumerate(sb["scenes"]):
        e = escenas_extra.get(sc.get("id", ""), {})
        dia = e.get("dia", dia)
        hora = e.get("hora", hora)
        t0, dur = inicios[i], sc["duration"]
        pe = [p for p in palabras if p["escena"] == i]
        tarjeta = None
        if e.get("tarjeta"):
            tarjeta = dict(e["tarjeta"])
            tipo = tarjeta.get("tipo")
            if tipo == "lista":
                items = tarjeta.get("items", [])
                for k, it in enumerate(items):
                    reparto = t0 + 0.25 + (dur - 0.8) * k / max(1, len(items))
                    it["t"] = momento(it["en"], pe, reparto) if it.get("en") else reparto
            elif tipo == "edificio":
                for k, mk in enumerate(tarjeta.get("marcas", [])):
                    mk["t"] = momento(mk["en"], pe, t0 + 0.2) if mk.get("en") else t0 + 0.2 + 0.25 * k
            elif tipo == "dato":
                tarjeta["t"] = momento(tarjeta["en"], pe, t0 + 0.4) if tarjeta.get("en") else t0 + 0.4
        salida.append({"inicio": t0, "fin": t0 + dur, "dia": dia, "hora": hora, "tarjeta": tarjeta})
    return salida
