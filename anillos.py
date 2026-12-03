# R A M L I G H T  -  geometría y colores del gráfico de anillos
# Autor: TheWolf1724
import colorsys
import math
from dataclasses import dataclass

ANGULO_MINIMO = 0.8   # grados; lo más fino se agrupa
NIVELES = 4


@dataclass
class Sector:
    nodo: object       # None si agrupa elementos pequeños
    ruta: tuple        # claves desde el centro hasta este sector
    nivel: int         # 1 = anillo interior
    inicio: float      # grados, sentido antihorario desde las 3 en punto
    extension: float
    bytes: int
    cuantos: int = 1


def calcular_sectores(centro, niveles=NIVELES):
    sectores = []

    def repartir(nodo, ruta, nivel, inicio, extension):
        if nivel > niveles or nodo.bytes <= 0:
            return
        angulo, resto, cuantos = inicio, 0, 0
        for hijo in nodo.hijos:
            ancho = extension * hijo.bytes / nodo.bytes
            if ancho < ANGULO_MINIMO:
                resto += hijo.bytes
                cuantos += 1
                continue
            propia = ruta + (hijo.clave,)
            sectores.append(Sector(hijo, propia, nivel, angulo, ancho, hijo.bytes))
            repartir(hijo, propia, nivel + 1, angulo, ancho)
            angulo += ancho
        ancho = extension * resto / nodo.bytes
        if ancho >= ANGULO_MINIMO:
            sectores.append(Sector(None, ruta, nivel, angulo, ancho, resto, cuantos))

    repartir(centro, (), 1, 0.0, 360.0)
    return sectores


def sector_en(sectores, x, y, radio_centro, grosor):
    """Sector bajo el punto (x, y) relativo al centro, con la y hacia abajo.

    Devuelve "centro", un Sector o None.
    """
    distancia = math.hypot(x, y)
    if distancia <= radio_centro:
        return "centro"
    nivel = int((distancia - radio_centro) // grosor) + 1
    angulo = math.degrees(math.atan2(-y, x)) % 360
    for s in sectores:
        if s.nivel == nivel and s.inicio <= angulo < s.inicio + s.extension:
            return s
    return None


def color(sector, resaltado=False, oscuro=False):
    """Color según el ángulo, como Filelight; los tipos sin uso van apagados."""
    tipo = sector.nodo.tipo if sector.nodo else "resto"
    if tipo in ("libre", "reservada", "resto"):
        base = ({"libre": 0.25, "reservada": 0.48, "resto": 0.36} if oscuro else
                {"libre": 0.88, "reservada": 0.55, "resto": 0.72})[tipo]
        tono, saturacion = 0.58, 0.08 if oscuro else 0.04
        valor = base + ((0.16 if oscuro else -0.12) if resaltado else 0)
    else:
        tono = ((sector.inicio + sector.extension / 2) / 360) % 1
        saturacion = 0.62 - 0.08 * (sector.nivel - 1)
        if tipo == "cache":
            saturacion *= 0.35
        valor = (0.74 if oscuro else 0.88) + 0.03 * (sector.nivel - 1)
        if resaltado:  # más vivo en los dos temas
            saturacion += 0.2
            valor += 0.2 if oscuro else -0.08
    r, g, b = colorsys.hsv_to_rgb(tono, min(1, saturacion), min(1, max(0, valor)))
    return f"#{int(r * 255):02x}{int(g * 255):02x}{int(b * 255):02x}"
