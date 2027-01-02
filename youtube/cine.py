"""Acabado «de cine» copiado de los vídeos de referencia del dueño (naturaleza cinematográfica y cinemáticas de GTA):
bandas negras arriba y abajo (2.39:1), color de película (contraste, poco saturado, sombras frías y luces cálidas),
grano fino, viñeta, título pequeño con letras separadas al principio (« N A T U R A L E Z A ») y, en el 3D,
desenfoque de movimiento.

    import cine
    cine.color()                       # solo el color (para cada plano)
    cine.final(W, H, titulo="OCÉANO")  # bandas + grano + título (para el montaje final, antes de los subtítulos)
"""
from pathlib import Path

FUENTE = (Path(__file__).resolve().parent / "fuentes" / "Inter-ExtraBold.otf").as_posix()


def color(intensidad=1.0, tono="pelicula"):
    """Color de película: contraste suave, menos saturación, sombras azuladas y luces cálidas (teal & orange).
    tono="neon": noche de neón como la cinemática de Lucía (más oscuro, negros profundos, magenta y azul)."""
    if tono == "neon":
        return ("eq=contrast=1.15:saturation=1.1:brightness=-0.01:gamma=1.0,"
                "colorbalance=rs=0.04:gs=-0.06:bs=0.10:rm=0.05:gm=-0.05:bm=0.06:rh=0.02:gh=-0.03:bh=0.04,"
                "vignette=PI/3.6")
    k = intensidad
    return (f"eq=contrast={1 + 0.12 * k:.3f}:saturation={1 - 0.16 * k:.3f}:gamma=0.97,"
            f"colorbalance=rs={-0.05 * k:.3f}:gs={-0.01 * k:.3f}:bs={0.07 * k:.3f}:rh={0.07 * k:.3f}:gh={0.02 * k:.3f}:bh={-0.06 * k:.3f},"
            "vignette=PI/4.5")


def bandas(W, H):
    """Alto de cada banda negra: 2.39:1 en horizontal; en vertical, unas bandas finas que dan el mismo aire."""
    return int(round((H - W / 2.39) / 2)) if W > H else int(H * 0.055)


def titulo(texto, W, H, desde=0.4, hasta=3.4):
    """Título pequeño, en mayúsculas y con letras separadas, que aparece y se va con un fundido."""
    if not texto:
        return ""
    t = "  ".join(" ".join(p) for p in texto.upper().split())
    t = t.replace("\\", "").replace(":", "\\:").replace("'", "’")
    tam = int((W if W < H else H) * 0.05)
    a = (f"if(lt(t,{desde}),0,if(lt(t,{desde + 0.8}),(t-{desde})/0.8,if(lt(t,{hasta - 0.8}),1,"
         f"if(lt(t,{hasta}),({hasta}-t)/0.8,0))))")
    return (f",drawtext=fontfile='{FUENTE}':text='{t}':fontsize={tam}:fontcolor=white:x=(w-tw)/2:y=h*0.36:"
            f"alpha='{a}':shadowcolor=black@0.85:shadowx=2:shadowy=2")


def final(W, H, titulo_txt="", grano=7, movimiento=False):
    """Filtros del montaje final (sin coma inicial): [desenfoque de movimiento], grano, bandas y título."""
    b = bandas(W, H)
    partes = (["tmix=frames=3:weights='1 2 1'"] if movimiento else []) + [
        f"noise=alls={grano}:allf=t",
        f"drawbox=x=0:y=0:w=iw:h={b}:color=black:t=fill",
        f"drawbox=x=0:y=ih-{b}:w=iw:h={b}:color=black:t=fill",
    ]
    return ",".join(partes) + titulo(titulo_txt, W, H)
