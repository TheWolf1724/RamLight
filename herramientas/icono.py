# R A M L I G H T  -  dibuja el icono del programa (diseño propio)
# Autor: TheWolf1724
"""Genera recursos/ramlight.ico: los anillos delante de un módulo de RAM.

Solo hace falta Pillow para regenerarlo.
"""
import os

from PIL import Image, ImageDraw

DESTINO = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                       "recursos", "ramlight.ico")
L, E = 256, 4  # lado del dibujo y sobremuestreo
GRIS, OSCURO, BLANCO = "#6f838b", "#31363b", "#ffffff"
PLACA, VERDE, AZUL, NARANJA = "#1f8a5b", "#1cbc9c", "#3daee9", "#f0a030"
TAMANOS = (16, 20, 24, 32, 40, 48, 64, 128, 256)


def dibujar(simple=False):
    """simple: menos detalle y más grueso, para que se lea en tamaños pequeños."""
    imagen = Image.new("RGBA", (L * E, L * E))
    d = ImageDraw.Draw(imagen)

    def rect(x0, y0, x1, y1, radio, color):
        d.rounded_rectangle([x0 * E, y0 * E, x1 * E, y1 * E], radio * E, fill=color)

    def circulo(r):
        return [(128 - r) * E, (128 - r) * E, (128 + r) * E, (128 + r) * E]

    if simple:
        rect(0, 48, 256, 196, 16, PLACA)
        for x in (6, 40, 190, 224):
            rect(x, 184, x + 26, 232, 3, NARANJA)
        exterior, interior, hueco = 90, 80, 32
    else:
        rect(6, 70, 250, 186, 14, PLACA)
        for x in range(18, 236, 22):
            rect(x, 176, x + 13, 204, 3, NARANJA)
        for x in (22, 190):
            rect(x, 92, x + 44, 150, 6, OSCURO)
        exterior, interior, hueco = 84, 74, 32
    d.ellipse(circulo(exterior), fill=BLANCO)
    for inicio, fin, color in ((270, 110, AZUL), (110, 210, VERDE), (210, 270, GRIS)):
        d.pieslice(circulo(interior), inicio, fin, fill=color)
    d.ellipse(circulo(hueco), fill=BLANCO)
    return imagen


def main():
    completo, simple = dibujar(), dibujar(simple=True)
    imagenes = [(simple if t <= 32 else completo).resize((t, t), Image.LANCZOS)
                for t in TAMANOS]
    # BMP y no PNG dentro del .ico: es lo que Tk sabe leer en todos los tamaños.
    imagenes[-1].save(DESTINO, sizes=[(t, t) for t in TAMANOS],
                      append_images=imagenes[:-1], bitmap_format="bmp")


if __name__ == "__main__":
    main()
