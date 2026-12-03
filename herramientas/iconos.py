# R A M L I G H T  -  dibuja los iconos de la interfaz (diseño propio)
# Autor: TheWolf1724
"""Genera recursos/iconos/*.png. Solo hace falta Pillow para regenerarlos.

Cada símbolo sale como carpeta (grupos) y como ficha (elementos sueltos), más
los iconos de la barra en versión para tema claro y oscuro.
"""
import math
import os

from PIL import Image, ImageDraw

DESTINO = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                       "recursos", "iconos")
REJILLA = 64
ESCALA = 8
BLANCO = (255, 255, 255, 255)
LISTA = (32, 40, 48, 64)
BARRA = (16, 20, 24, 32)

# símbolo: (color principal, color de la pestaña)
COLORES = {
    "uso": ("#3daee9", "#2283b5"),
    "apps": ("#3daee9", "#2283b5"),
    "grupo": ("#5ab8ec", "#2f8cc0"),
    "programa": ("#4a90d9", "#2f6aa8"),
    "sistema": ("#7d8fa6", "#56677d"),
    "servicio": ("#7d8fa6", "#56677d"),
    "comprimida": ("#9b6fd0", "#744aa8"),
    "grafica": ("#2eb398", "#1f8670"),
    "npu": ("#d9648c", "#ac4367"),
    "nucleo": ("#e0703f", "#b04f24"),
    "compartida": ("#8a9a5b", "#66753d"),
    "modificada": ("#f0a030", "#c07a12"),
    "espera": ("#6aa6a6", "#487f7f"),
    "libre": ("#b9c2cb", "#929ca7"),
    "reservada": ("#6b737c", "#4a5158"),
}


class Lienzo:
    """Dibujo en coordenadas de 64x64 con suavizado por sobremuestreo."""

    def __init__(self):
        self.imagen = Image.new("RGBA", (REJILLA * ESCALA,) * 2)
        self.d = ImageDraw.Draw(self.imagen)

    @staticmethod
    def _e(valores):
        return [v * ESCALA for v in valores]

    def caja(self, x0, y0, x1, y1, radio=0, color=None, borde=None, grosor=0):
        self.d.rounded_rectangle(self._e((x0, y0, x1, y1)), radio * ESCALA, color,
                                 borde, int(grosor * ESCALA) or 1)

    def circulo(self, cx, cy, r, color=None, borde=None, grosor=0):
        self.d.ellipse(self._e((cx - r, cy - r, cx + r, cy + r)), color, borde,
                       int(grosor * ESCALA) or 1)

    def linea(self, puntos, color, grosor):
        planos = self._e([v for p in puntos for v in p])
        self.d.line(planos, color, int(grosor * ESCALA), joint="curve")
        for x, y in puntos:  # extremos redondeados
            self.circulo(x, y, grosor / 2, color)

    def poligono(self, puntos, color):
        self.d.polygon(self._e([v for p in puntos for v in p]), color)

    def guardar(self, nombre, tamanos):
        for t in tamanos:
            self.imagen.resize((t, t), Image.LANCZOS).save(
                os.path.join(DESTINO, f"{nombre}_{t}.png"))


def simbolo(c, nombre, cx, cy, u, tinta, fondo):
    """Símbolo centrado en (cx, cy); u es la mitad de su tamaño."""
    g = u * 0.2

    def p(x, y):
        return cx + x * u, cy + y * u

    def caja(x0, y0, x1, y1, radio=0.0, **k):
        c.caja(*p(x0, y0), *p(x1, y1), radio * u, **k)

    if nombre == "uso":
        c.linea([p(-1, 0), p(-.45, 0), p(-.2, -.7), p(.2, .7), p(.45, 0), p(1, 0)],
                tinta, g)
    elif nombre in ("apps", "programa"):
        caja(-1, -.8, 1, .8, .2, borde=tinta, grosor=g)
        caja(-1, -.8, 1, -.3, .1, color=tinta)
    elif nombre in ("sistema", "servicio"):
        for i in range(8):
            a = math.tau * i / 8
            c.linea([p(.45 * math.cos(a), .45 * math.sin(a)),
                     p(.85 * math.cos(a), .85 * math.sin(a))], tinta, g * 1.3)
        c.circulo(cx, cy, .62 * u, tinta)
        c.circulo(cx, cy, .27 * u, fondo)
    elif nombre == "comprimida":
        c.linea([p(-.9, 0), p(.9, 0)], tinta, g)
        for s in (-1, 1):
            c.linea([p(0, s * 1), p(0, s * .38)], tinta, g)
            c.linea([p(-.35, s * .72), p(0, s * .36), p(.35, s * .72)], tinta, g)
    elif nombre == "grafica":
        caja(-1, -.65, 1, .45, .18, borde=tinta, grosor=g)
        c.circulo(*p(-.4, -.1), .27 * u, tinta)
        c.circulo(*p(.4, -.1), .27 * u, tinta)
        for x in (-.6, -.2, .2, .6):
            c.linea([p(x, .55), p(x, .85)], tinta, g * .8)
    elif nombre in ("npu", "nucleo"):
        if nombre == "npu":
            caja(-.6, -.6, .6, .6, .15, borde=tinta, grosor=g)
            caja(-.22, -.22, .22, .22, .05, color=tinta)
            for v in (-.3, .3):
                for s in (-1, 1):
                    c.linea([p(v, s * .68), p(v, s * 1)], tinta, g * .8)
                    c.linea([p(s * .68, v), p(s * 1, v)], tinta, g * .8)
        else:
            vertices = [p(math.cos(math.tau * i / 6 - math.pi / 2),
                          math.sin(math.tau * i / 6 - math.pi / 2)) for i in range(6)]
            c.linea(vertices + vertices[:2], tinta, g)
            c.circulo(cx, cy, .3 * u, tinta)
    elif nombre == "compartida":
        c.circulo(*p(-.35, 0), .62 * u, borde=tinta, grosor=g)
        c.circulo(*p(.35, 0), .62 * u, borde=tinta, grosor=g)
    elif nombre == "modificada":
        c.linea([p(-.55, .55), p(.55, -.55)], tinta, g * 1.8)
        c.poligono([p(-.95, .95), p(-.75, .35), p(-.35, .75)], tinta)
    elif nombre == "espera":
        c.circulo(cx, cy, .9 * u, borde=tinta, grosor=g)
        c.linea([p(0, -.48), p(0, 0), p(.36, .22)], tinta, g)
    elif nombre == "libre":
        for x in (-.85, -.28, .29):
            for s in (-.4, .4):
                c.linea([p(x, s), p(x + .35, s)], tinta, g * .8)
        for x in (-.95, .95):
            c.linea([p(x, -.15), p(x, .15)], tinta, g * .8)
    elif nombre == "reservada":
        c.circulo(*p(0, -.32), .48 * u, borde=tinta, grosor=g)
        caja(-.72, -.18, .72, .9, .18, color=tinta)
        c.circulo(*p(0, .3), .17 * u, fondo)
    elif nombre == "grupo":
        for y in (-.5, 0, .5):
            c.circulo(*p(-.75, y), .13 * u, tinta)
            c.linea([p(-.35, y), p(.85, y)], tinta, g * .8)


def carpeta(nombre):
    claro, oscuro = COLORES[nombre]
    c = Lienzo()
    c.caja(4, 8, 30, 22, 4, oscuro)
    c.caja(4, 13, 60, 54, 4, oscuro)
    c.caja(4, 19, 60, 57, 4, claro)
    simbolo(c, nombre, 32, 38, 12, BLANCO, claro)
    c.guardar(f"carpeta_{nombre}", LISTA)


def ficha(nombre):
    claro, oscuro = COLORES[nombre]
    c = Lienzo()
    c.caja(8, 8, 56, 58, 9, oscuro)
    c.caja(8, 6, 56, 54, 9, claro)
    simbolo(c, nombre, 32, 30, 15, BLANCO, claro)
    c.guardar(f"ficha_{nombre}", LISTA)


def barra(nombre, tinta, tema):
    c = Lienzo()
    g = 5.5
    if nombre == "atras":
        c.linea([(52, 32), (14, 32)], tinta, g)
        c.linea([(30, 15), (13, 32), (30, 49)], tinta, g)
    elif nombre == "subir":
        c.linea([(32, 52), (32, 14)], tinta, g)
        c.linea([(15, 30), (32, 13), (49, 30)], tinta, g)
    elif nombre == "inicio":
        c.linea([(8, 31), (32, 10), (56, 31)], tinta, g)
        c.linea([(16, 30), (16, 53), (48, 53), (48, 30)], tinta, g)
        c.linea([(32, 52), (32, 40)], tinta, g)
    elif nombre == "refrescar":
        c.d.arc(c._e((11, 11, 53, 53)), 35, 335, tinta, int(g * ESCALA))
        c.poligono([(58, 8), (57, 29), (38, 23)], tinta)
    elif nombre == "menu":
        for y in (14, 32, 50):
            c.circulo(32, y, 5, tinta)
    c.guardar(f"barra_{nombre}_{tema}", BARRA)


def main():
    os.makedirs(DESTINO, exist_ok=True)
    for nombre in COLORES:
        carpeta(nombre)
        ficha(nombre)
    for nombre in ("atras", "subir", "inicio", "refrescar", "menu"):
        barra(nombre, "#232629", "claro")
        barra(nombre, "#fcfcfc", "oscuro")


if __name__ == "__main__":
    main()
