# R A M L I G H T  -  tema claro y oscuro, y preferencias de la ventana
# Autor: TheWolf1724
"""Colores tomados de la paleta Breeze, la que usa Filelight."""
import ctypes
import json
import os
import winreg
from ctypes import wintypes as w
from tkinter import ttk

OPCIONES = ("sistema", "claro", "oscuro")

PALETAS = {
    "claro": {"ventana": "#eff0f1", "vista": "#ffffff", "barra": "#dee0e2",
              "texto": "#232629", "tenue": "#5f6b77", "borde": "#c4c8cc",
              "acento": "#3daee9", "sobre_acento": "#ffffff", "encima": "#d4ecf9"},
    "oscuro": {"ventana": "#1b1e20", "vista": "#141618", "barra": "#202326",
               "texto": "#fcfcfc", "tenue": "#a1a9b1", "borde": "#3a3f44",
               "acento": "#3daee9", "sobre_acento": "#ffffff", "encima": "#1e4356"},
}


def del_sistema():
    """"oscuro" o "claro" según el color de las aplicaciones en Windows."""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows"
                            r"\CurrentVersion\Themes\Personalize") as clave:
            claro, _ = winreg.QueryValueEx(clave, "AppsUseLightTheme")
    except OSError:
        return "claro"
    return "claro" if claro else "oscuro"


def efectivo(opcion):
    return opcion if opcion in PALETAS else del_sistema()


class Preferencias:
    """Tema elegido. Sin ruta solo vive en memoria."""

    def __init__(self, ruta=None):
        self.ruta = ruta
        self.tema = "sistema"
        if ruta:
            try:
                with open(ruta, encoding="utf-8") as fichero:
                    leido = json.load(fichero)
                if isinstance(leido, dict) and leido.get("tema") in OPCIONES:
                    self.tema = leido["tema"]
            except (OSError, ValueError):
                pass

    def guardar_tema(self, opcion):
        self.tema = opcion
        if not self.ruta:
            return
        try:
            os.makedirs(os.path.dirname(self.ruta), exist_ok=True)
            with open(self.ruta, "w", encoding="utf-8") as fichero:
                json.dump({"tema": opcion}, fichero)
        except OSError:
            pass


def barra_de_titulo(ventana, oscuro):
    """Pide a Windows la barra de título oscura (DWMWA_USE_IMMERSIVE_DARK_MODE)."""
    try:
        ventana.update_idletasks()
        user32 = ctypes.WinDLL("user32", winmode=0x800)
        user32.GetParent.argtypes, user32.GetParent.restype = [w.HWND], w.HWND
        dwm = ctypes.WinDLL("dwmapi", winmode=0x800)
        dwm.DwmSetWindowAttribute.argtypes = [w.HWND, w.DWORD, ctypes.c_void_p, w.DWORD]
        valor = w.BOOL(oscuro)
        dwm.DwmSetWindowAttribute(user32.GetParent(ventana.winfo_id()), 20,
                                  ctypes.byref(valor), ctypes.sizeof(valor))
    except (AttributeError, OSError):
        pass


def estilos(c, escala):
    """Configura ttk con la paleta c."""
    e = ttk.Style()
    e.theme_use("clam")  # el tema nativo de Windows no admite colores
    e.configure(".", background=c["ventana"], foreground=c["texto"],
                fieldbackground=c["vista"], bordercolor=c["borde"],
                lightcolor=c["ventana"], darkcolor=c["ventana"],
                troughcolor=c["vista"], focuscolor=c["acento"])
    e.configure("TButton", background=c["barra"], padding=(8, 3))
    e.map("TButton", background=[("active", c["encima"])],
          foreground=[("disabled", c["tenue"])])
    for estilo, fondo in (("Barra", c["barra"]), ("Miga", c["ventana"])):
        e.configure(f"{estilo}.TButton", background=fondo, borderwidth=0,
                    relief="flat", padding=(8, 4), lightcolor=fondo,
                    darkcolor=fondo, bordercolor=fondo)
        e.map(f"{estilo}.TButton", background=[("active", c["encima"])],
              foreground=[("disabled", c["tenue"])],
              lightcolor=[("active", c["encima"])], darkcolor=[("active", c["encima"])])
    e.configure("Barra.TFrame", background=c["barra"])
    e.configure("Barra.TLabel", background=c["barra"], foreground=c["tenue"])
    e.configure("Tenue.TLabel", foreground=c["tenue"])
    e.configure("Treeview", background=c["vista"], fieldbackground=c["vista"],
                foreground=c["texto"], borderwidth=0, rowheight=int(44 * escala))
    e.map("Treeview", background=[("selected", c["acento"])],
          foreground=[("selected", c["sobre_acento"])])
    e.layout("Treeview", [("Treeview.treearea", {"sticky": "nswe"})])  # sin marco
    e.configure("Vertical.TScrollbar", background=c["barra"], arrowcolor=c["texto"],
                troughcolor=c["vista"], bordercolor=c["vista"],
                lightcolor=c["barra"], darkcolor=c["barra"])
    e.map("Vertical.TScrollbar", background=[("active", c["borde"])])
    e.configure("Horizontal.TProgressbar", background=c["acento"],
                troughcolor=c["barra"], bordercolor=c["borde"],
                lightcolor=c["acento"], darkcolor=c["acento"])
    e.configure("Titulo.TLabel", font=("Segoe UI", 11, "bold"))
    e.configure("TPanedwindow", background=c["borde"])
    e.configure("Sash", sashthickness=int(5 * escala), background=c["borde"],
                lightcolor=c["borde"], bordercolor=c["borde"])
