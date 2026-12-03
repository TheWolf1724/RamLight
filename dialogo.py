# R A M L I G H T  -  ventanas propias, centradas sobre la principal y por delante
# Autor: TheWolf1724
import tkinter as tk
from tkinter import ttk

import memoria
import tema

ANCHO = 420


def centrar(ventana, principal):
    """Coloca ventana en el centro de principal, en la pantalla en que esté."""
    if principal.state() == "iconic":
        principal.deiconify()  # minimizada no tiene posición útil
    principal.update_idletasks()
    ventana.update_idletasks()
    x = principal.winfo_rootx() + (principal.winfo_width() - ventana.winfo_reqwidth()) // 2
    y = (principal.winfo_rooty()
         + (principal.winfo_height() - ventana.winfo_reqheight()) // 2)
    # geometry() coloca el marco: se descuentan el borde y la barra de título.
    x -= principal.winfo_rootx() - principal.winfo_x()
    y -= principal.winfo_rooty() - principal.winfo_y()
    ventana.geometry(f"+{x}+{y}")  # negativas: monitores a la izquierda o arriba


class Dialogo:
    """Un título, un texto, una barra de progreso opcional y botones."""

    def __init__(self, app, titulo, al_cerrar):
        self.app = app
        v = self.ventana = tk.Toplevel(app.tk)
        v.withdraw()  # se enseña con su contenido y ya colocada
        self.colocada = False
        v.title(titulo)
        v.resizable(False, False)
        v.transient(app.tk)
        v.protocol("WM_DELETE_WINDOW", al_cerrar)
        v.bind("<Escape>", lambda e: al_cerrar())
        ancho = int(ANCHO * app.escala)
        marco = ttk.Frame(v, padding=(18, 14))
        marco.pack(fill="both", expand=True)
        ttk.Frame(marco, width=ancho, height=0).pack()  # ancho fijo
        self.titulo = ttk.Label(marco, style="Titulo.TLabel", wraplength=ancho)
        self.titulo.pack(anchor="w")
        self.detalle = ttk.Label(marco, wraplength=ancho, justify="left")
        self.detalle.pack(anchor="w", pady=(6, 0))
        self.zona = ttk.Frame(marco)
        self.zona.pack(fill="x")
        self.barra = ttk.Progressbar(self.zona, maximum=100)
        self.cifras = ttk.Label(self.zona, style="Tenue.TLabel")
        self.botones = ttk.Frame(marco)
        self.botones.pack(fill="x", pady=(14, 0))
        self.pintar()

    def pintar(self):
        """Colores del tema actual."""
        self.ventana.configure(background=self.app.colores["ventana"])
        tema.barra_de_titulo(self.ventana, self.app.tema == "oscuro")

    def al_frente(self):
        """La trae delante, centrada sobre la principal esté donde esté."""
        centrar(self.ventana, self.app.tk)
        self.colocada = True
        self.ventana.deiconify()
        self.ventana.lift()
        self.ventana.focus_set()

    def modal(self):
        """No deja usar la principal hasta que se cierre."""
        self.ventana.wait_visibility()
        self.ventana.grab_set()

    def mostrar(self, titulo, detalle="", barra=False, botones=()):
        """Cambia de paso. La barra va en movimiento hasta que llegue progreso()."""
        self.titulo.configure(text=titulo)
        self.detalle.configure(text=detalle)
        self.barra.stop()
        self.barra.pack_forget()
        self.cifras.pack_forget()
        self.zona.configure(height=1)  # sin barra no deja hueco
        if barra:
            self.barra.configure(mode="indeterminate", value=0)
            self.barra.pack(fill="x", pady=(12, 0))
            self.barra.start(15)
        for hijo in self.botones.winfo_children():
            hijo.destroy()
        # El primero es la acción principal: queda a la izquierda y con el foco.
        creados = [ttk.Button(self.botones, text=texto, command=orden)
                   for texto, orden in botones]
        for boton in reversed(creados):
            boton.pack(side="right", padx=(6, 0))
            boton.bind("<Return>", lambda e: e.widget.invoke())
        if not self.colocada:
            self.al_frente()
        if creados:
            creados[0].focus_set()

    def progreso(self, recibido, total):
        if str(self.barra.cget("mode")) != "determinate":
            self.barra.stop()
            self.barra.configure(mode="determinate")
            self.cifras.pack(anchor="w", pady=(4, 0))
        parte = min(recibido / total, 1) if total else 0
        self.barra.configure(value=parte * 100)
        self.cifras.configure(text=f"{parte * 100:.0f} %  ·  {memoria.formato(recibido)} "
                                   f"de {memoria.formato(total)}")

    def destruir(self):
        self.barra.stop()
        self.ventana.destroy()
