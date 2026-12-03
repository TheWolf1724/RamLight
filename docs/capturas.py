# R A M L I G H T  -  genera las imágenes del README con datos de ejemplo
# Autor: TheWolf1724
"""Uso: python docs/capturas.py   (necesita Pillow; abre la ventana unos segundos).

Todos los procesos y cifras son inventados: en el README no sale nada del equipo.
"""
import ctypes
import os
import sys
import time

DOCS = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(DOCS))
sys.dont_write_bytecode = True

import tkinter as tk

from PIL import Image, ImageDraw, ImageGrab

import memoria
import ramlight

M = 1 << 20
ANCHO = 1100  # píxeles de las imágenes del README


def p(pid, nombre, mb, sesion=1, servicios=()):
    return memoria.Proceso(pid, nombre, sesion, pid, mb * M, mb * M, mb * M, servicios)


def ejemplo():
    procesos = [p(100 + i, "navegador.exe", mb) for i, mb in
                enumerate((900, 640, 520, 380, 300, 220, 180, 120))]
    procesos += [p(200 + i, "editor.exe", mb) for i, mb in enumerate((780, 410, 230))]
    procesos += [p(300, "juego.exe", 2100), p(301, "musica.exe", 340), p(302, "chat.exe", 460),
                 p(303, "chat.exe", 210), p(304, "explorer.exe", 150),
                 p(400, "svchost.exe", 190, 0, ("Windows Update",)),
                 p(401, "svchost.exe", 90, 0, ("Audio de Windows",)),
                 p(402, "antivirus.exe", 330, 0), p(403, "indexador.exe", 120, 0),
                 p(500, "Memory Compression", 600, 0)]
    contadores = {"libre": 6000 * M, "modificada": 300 * M, "espera_reserva": 200 * M,
                  "espera_normal": 8000 * M, "espera_nucleo": 500 * M,
                  "pool_paginado": 520 * M, "pool_no_paginado": 700 * M,
                  "codigo_sistema": 20 * M, "controladores": 90 * M,
                  "cache_sistema": 300 * M}
    return memoria.Muestra(32768 * M, 31600 * M, contadores, procesos, 1200 * M,
                           {100: 500 * M, 300: 600 * M}, 0, {})


def main():
    ctypes.windll.shcore.SetProcessDpiAwareness(1)
    muestra = ejemplo()
    memoria.leer_muestra = lambda: muestra
    raiz = tk.Tk()
    app = ramlight.Aplicacion(raiz)
    app.registrar = print
    app.automatico.set(False)
    escala = app.escala
    raiz.geometry(f"{int(1000 * escala)}x{int(640 * escala)}+40+40")

    def reducir(imagen):
        alto = round(imagen.height * ANCHO / imagen.width)
        return imagen.resize((ANCHO, alto), Image.LANCZOS)

    def ventana(v=None):
        raiz.update()
        time.sleep(0.25)
        raiz.update()
        hwnd = ctypes.windll.user32.GetParent((v or raiz).winfo_id())
        return ImageGrab.grab(window=hwnd).convert("RGB")

    def puntero(imagen, widget, x, y):
        """Dibuja una flecha de ratón en el punto (x, y) del widget."""
        marco = ctypes.windll.user32.GetParent(raiz.winfo_id())
        r = (ctypes.c_long * 4)()
        ctypes.windll.dwmapi.DwmGetWindowAttribute(
            ctypes.c_void_p(marco), 9, ctypes.byref(r), ctypes.sizeof(r))
        px = widget.winfo_rootx() + x - r[0]
        py = widget.winfo_rooty() + y - r[1]
        forma = [(0, 0), (0, 17), (4, 13), (7, 20), (10, 19), (7, 12), (12, 12)]
        ImageDraw.Draw(imagen).polygon(
            [(px + a * escala, py + b * escala) for a, b in forma],
            fill="white", outline="black")
        return imagen

    def sobre_fila(clave):
        raiz.update()
        x, y, ancho, alto = app.lista.bbox(clave)
        px, py = int(180 * escala), y + alto // 2
        app._resaltar_fila(clave)
        return puntero(ventana(), app.lista, px, py)

    def sobre_sector(sector):
        app._resaltar(sector)
        caja = app.lienzo.bbox(app.arcos[id(sector)])
        # Un punto de la caja del arco que caiga de verdad sobre él.
        arco = app.arcos[id(sector)]
        puntos = [(x, y) for x in range(caja[0], caja[2], 4)
                  for y in range(caja[1], caja[3], 4)
                  if arco in app.lienzo.find_overlapping(x, y, x, y)]
        medio = (sum(a for a, _ in puntos) / len(puntos),
                 sum(b for _, b in puntos) / len(puntos))
        x, y = min(puntos, key=lambda q: (q[0] - medio[0]) ** 2 + (q[1] - medio[1]) ** 2)
        return puntero(ventana(), app.lienzo, x, y)

    def limpiar():
        app._resaltar(None)
        app._marcar_fila(None)

    def generar():
        cuadros = []  # (imagen, milisegundos)

        def cuadro(imagen, ms=1300):
            cuadros.append((reducir(imagen), ms))

        app.elegir_tema("oscuro")
        raiz.update()
        reducir(ventana()).save(os.path.join(DOCS, "captura.png"))
        cuadro(ventana(), 1500)
        cuadro(sobre_fila("uso"))
        limpiar()
        app.ir(("uso",))
        cuadro(ventana(), 900)
        cuadro(sobre_fila("apps"))
        limpiar()
        app.ir(("uso", "apps"))
        cuadro(ventana(), 900)
        filas = app.lista.get_children()
        imagen = sobre_fila(filas[0])
        reducir(imagen).save(os.path.join(DOCS, "resaltado.png"))
        cuadro(imagen, 1600)
        cuadro(sobre_fila(filas[2]))
        limpiar()
        exterior = [s for s in app.sectores if s.nivel == 1]
        cuadro(sobre_sector(exterior[1]), 1600)
        limpiar()
        app.ir_inicio()
        cuadro(ventana(), 1200)
        # Una sola paleta para toda la animación evita parpadeos de color.
        imagenes = [c for c, _ in cuadros]
        todas = Image.new("RGB", (imagenes[0].width, sum(i.height for i in imagenes)))
        for n, imagen in enumerate(imagenes):
            todas.paste(imagen, (0, n * imagen.height))
        paleta = todas.quantize(colors=256, method=Image.FASTOCTREE)
        listas = [i.quantize(palette=paleta, dither=Image.Dither.NONE) for i in imagenes]
        listas[0].save(os.path.join(DOCS, "recorrido.gif"), save_all=True,
                       append_images=listas[1:], duration=[ms for _, ms in cuadros],
                       loop=0, optimize=True)

        limpiar()
        app.elegir_tema("claro")
        app.ir(("uso",))
        app._resaltar_fila("apps")
        reducir(ventana()).save(os.path.join(DOCS, "claro.png"))

        limpiar()
        app.ir_inicio()
        app.elegir_tema("oscuro")
        ventana_actualizar = app._dialogo()
        ventana_actualizar.mostrar("Descargando RamLight 2.0.0",
                                   "Puedes seguir usando RamLight mientras tanto.",
                                   barra=True, botones=(("Cancelar", app.cerrar_dialogo),))
        ventana_actualizar.progreso(5 * M, 11 * M)
        ventana(ventana_actualizar.ventana).save(os.path.join(DOCS, "actualizacion.png"))
        app.cerrar_dialogo()
        raiz.destroy()

    raiz.after(1200, generar)
    raiz.mainloop()


if __name__ == "__main__":
    main()
