# R A M L I G H T  -  mapa de anillos de la memoria RAM, al estilo de Filelight
# Autor: TheWolf1724
import ctypes
import os
import queue
import sys
import threading
import time
import tkinter as tk
import traceback
import webbrowser
from tkinter import ttk

import acciones
import actualizaciones
import anillos
import dialogo
import memoria
import tema

# MAYOR.MEDIO.PEQUEÑO: 1.0.0 cambios grandes, 0.1.0 medios, 0.0.1 pequeños.
VERSION = "1.2.1"
INTERVALO_MS = 3000
AQUI = os.path.dirname(os.path.abspath(__file__))
# Instalado como exe, el registro va a una carpeta del usuario siempre escribible.
CARPETA_REGISTRO = (os.path.join(os.environ.get("LOCALAPPDATA", AQUI), "RamLight")
                    if getattr(sys, "frozen", False) else AQUI)
REGISTRO = os.path.join(CARPETA_REGISTRO, "ramlight.log")
# PyInstaller deja los recursos junto a los módulos, igual que en el código fuente.
ICONO = os.path.join(AQUI, "recursos", "ramlight.ico")
ICONOS = os.path.join(AQUI, "recursos", "iconos")
REGISTRO_MAXIMO = 256 * 1024

BANNER = "\n".join((
    "╔" + "═" * 54 + "╗",
    "║" + " " * 54 + "║",
    "║" + "R A M L I G H T".center(54) + "║",
    "║" + "by TheWolf1724".center(54) + "║",
    "║" + " " * 54 + "║",
    "╚" + "═" * 54 + "╝",
))


def icono_de(nodo):
    """Nombre del icono de un nodo: carpeta si tiene contenido, ficha si no."""
    clave = nodo.clave
    p = nodo.proceso
    if p:
        simbolo = "servicio" if p.sesion == 0 or p.servicios else "programa"
    elif clave in ("uso", "modificada", "libre", "reservada", "apps", "sistema",
                   "comprimida", "grafica", "npu", "nucleo", "compartida"):
        simbolo = clave
    elif clave.startswith("espera"):
        simbolo = "espera"
    elif clave.startswith(("apps:", "sistema:")):
        simbolo = "grupo"
    elif clave.endswith(":resto"):
        simbolo = "compartida"
    else:
        simbolo = "nucleo"
    return f"{'carpeta' if nodo.hijos else 'ficha'}_{simbolo}"


class Aplicacion:
    def __init__(self, raiz_tk, preferencias=None):
        self.tk = raiz_tk
        self.preferencias = preferencias or tema.Preferencias()
        self.tema = None          # "claro" u "oscuro" ya aplicado
        self.opcion_tema = tk.StringVar(raiz_tk, self.preferencias.tema)
        self.imagenes = {}        # nombre -> PhotoImage (Tk no las retiene)
        self.menus = []
        self.fila_raton = None    # fila de la lista bajo el puntero
        self.resaltados = []
        self.arbol = None
        self.claves = ()          # nodo mostrado en el centro
        self.atras = []
        self.sectores = []
        self.arcos = {}           # id(sector) -> elemento del lienzo
        self.bajo_raton = None
        self.puntero = None
        self.menu_abierto = False
        self.error = ""
        self.acerca = None
        self.registrados = set()
        self.vista = None         # claves que muestra la lista
        self.novedades = None     # Estado de actualizaciones; None = sin ellas
        self.publicacion = None
        self.consultando = self.descargando = self.instalando = False
        self.consulta_manual = False
        self.dialogo = None       # ventana de actualización abierta
        self.emergente = None     # confirmación o aviso abierto
        self.cancelar = None      # detiene la descarga en curso
        self.bajado = 0           # bytes recibidos; lo escribe el hilo
        self.resultados = queue.Queue()  # los hilos no tocan Tk
        self.geometria = (0, 0, 1, 1)
        self.automatico = tk.BooleanVar(value=True)
        # Con pythonw no hay consola: los fallos van al registro y a la barra.
        self.tk.report_callback_exception = self._fallo
        self._montar()
        self.aplicar_tema()
        self.actualizar()
        self.tk.after(INTERVALO_MS, self._ciclo)

    # ------------------------------------------------------------ interfaz
    def imagen(self, nombre, tamanos):
        """PhotoImage del icono, en el tamaño que corresponde a la pantalla."""
        lado = min(tamanos, key=lambda t: abs(t - tamanos[0] * self.escala * self._base))
        ruta = os.path.join(ICONOS, f"{nombre}_{lado}.png")
        if ruta not in self.imagenes:
            try:
                self.imagenes[ruta] = tk.PhotoImage(master=self.tk, file=ruta)
            except tk.TclError:
                self.imagenes[ruta] = ""  # sin el fichero, sin icono
        return self.imagenes[ruta]

    def icono_lista(self, nombre):
        self._base = 32 / 32
        return self.imagen(nombre, (32, 40, 48, 64))

    def icono_barra(self, nombre):
        self._base = 1.0
        return self.imagen(f"barra_{nombre}_{self.tema}", (16, 20, 24, 32))

    def _montar(self):
        self.tk.title("RamLight")
        self.escala = escala = self.tk.winfo_fpixels("1i") / 96
        # Nunca mayor que la pantalla (portátil 1920x1080 al 150 %).
        ancho = min(int(1100 * escala), int(self.tk.winfo_screenwidth() * 0.9))
        alto = min(int(720 * escala), int(self.tk.winfo_screenheight() * 0.85))
        self.tk.geometry(f"{ancho}x{alto}")
        self.tk.minsize(min(int(700 * escala), ancho), min(int(420 * escala), alto))

        barra = ttk.Frame(self.tk, padding=(6, 4), style="Barra.TFrame")
        barra.pack(fill="x")

        def boton(texto, orden, lado, **margen):
            b = ttk.Button(barra, text=texto, command=orden, compound="left",
                           style="Barra.TButton")
            b.pack(side=lado, **margen)
            return b

        self.btn_atras = boton("Atrás", self.ir_atras, "left")
        self.resumen = ttk.Label(barra, style="Barra.TLabel")
        self.resumen.pack(side="left", padx=12)
        # De derecha a izquierda, en el orden de Filelight.
        self.btn_menu = boton("", self.mostrar_menu, "right")
        self.btn_refrescar = boton("Refrescar", self.actualizar, "right")
        self.btn_inicio = boton("Vista general", self.ir_inicio, "right")
        self.btn_subir = boton("Subir", self.subir, "right")

        # Aviso de versión nueva; solo se coloca cuando la hay.
        self.aviso = ttk.Frame(self.tk, padding=(6, 3))
        self.aviso_texto = ttk.Label(self.aviso)
        self.aviso_texto.pack(side="left")
        self.btn_omitir = ttk.Button(self.aviso, text="Omitir por ahora",
                                     command=self.omitir_version)
        self.btn_omitir.pack(side="right")
        ttk.Button(self.aviso, text="Ver novedades", command=self.ver_novedades).pack(
            side="right", padx=4)
        self.btn_instalar = ttk.Button(self.aviso, text="Actualizar",
                                       command=self.actualizar_programa)
        self.btn_instalar.pack(side="right")

        self.migas = ttk.Frame(self.tk, padding=(6, 2))
        self.migas.pack(fill="x")
        self.estado = ttk.Label(self.tk, anchor="w", padding=(8, 4), style="Tenue.TLabel")
        self.estado.pack(side="bottom", fill="x")

        panel = ttk.PanedWindow(self.tk, orient="horizontal")
        panel.pack(fill="both", expand=True)
        marco = ttk.Frame(panel)
        panel.add(marco, weight=2)
        self.lienzo = tk.Canvas(panel, highlightthickness=0,
                                width=int(640 * escala))
        panel.add(self.lienzo, weight=3)
        self.lista = ttk.Treeview(marco, show="tree", selectmode="browse")
        self.lista.column("#0", width=int(330 * escala))
        desplazador = ttk.Scrollbar(marco, command=self.lista.yview)
        self.lista.configure(yscrollcommand=desplazador.set)
        desplazador.pack(side="right", fill="y")
        self.lista.pack(side="left", fill="both", expand=True)

        # Hasta la primera lectura no hay a dónde ir.
        for sin_datos in (self.btn_atras, self.btn_subir, self.btn_inicio):
            sin_datos.state(["disabled"])
        self.lista.focus_set()

        self.lienzo.bind("<Configure>", lambda e: self.dibujar())
        self.tk.bind("<Map>", self._restaurada)
        self.lienzo.bind("<Motion>", self._mover)
        self.lienzo.bind("<Leave>", self._salir)
        self.lienzo.bind("<Button-1>", self._clic)
        self.lienzo.bind("<Button-3>", self._menu_lienzo)
        self.lista.bind("<Motion>", self._mover_lista)
        self.lista.bind("<Leave>", self._salir_lista)
        self.lista.bind("<Double-1>", self._doble_clic)
        self.lista.bind("<Return>", self._abrir_fila)
        self.lista.bind("<Button-3>", self._menu_lista)
        self.lista.bind("<App>", self._menu_teclado)
        self.lista.bind("<Shift-F10>", self._menu_teclado)
        self.lista.bind("<<TreeviewSelect>>", self._fila_elegida)
        self.tk.bind("<Alt-Left>", lambda e: self.ir_atras())
        self.tk.bind("<Alt-Home>", lambda e: self.ir_inicio())
        self.tk.bind("<BackSpace>", lambda e: self.subir())
        self.tk.bind("<F5>", lambda e: self.actualizar())

    # ------------------------------------------------------------ tema
    def aplicar_tema(self):
        nuevo = tema.efectivo(self.preferencias.tema)
        if nuevo == self.tema:
            return
        self.tema = nuevo
        c = self.colores = tema.PALETAS[nuevo]
        tema.estilos(c, self.escala)
        self.tk.configure(background=c["ventana"])
        self.lienzo.configure(background=c["vista"])
        self.lista.tag_configure("encima", background=c["encima"])
        for boton, nombre in ((self.btn_atras, "atras"), (self.btn_subir, "subir"),
                              (self.btn_inicio, "inicio"),
                              (self.btn_refrescar, "refrescar"),
                              (self.btn_menu, "menu")):
            boton.configure(image=self.icono_barra(nombre))
        tema.barra_de_titulo(self.tk, nuevo == "oscuro")
        if self.acerca is not None and self.acerca.winfo_exists():
            self.acerca.configure(background=c["ventana"])
            tema.barra_de_titulo(self.acerca, nuevo == "oscuro")
        if self.dialogo is not None:
            self.dialogo.pintar()
        if self.emergente is not None:
            self.emergente.pintar()
        self.dibujar()

    def elegir_tema(self, opcion):
        self.preferencias.guardar_tema(opcion)
        self.opcion_tema.set(opcion)
        self.aplicar_tema()

    def nuevo_menu(self, padre=None):
        c = self.colores
        return tk.Menu(padre or self.tk, tearoff=False, background=c["barra"],
                       foreground=c["texto"], activebackground=c["acento"],
                       activeforeground=c["sobre_acento"], selectcolor=c["texto"],
                       disabledforeground=c["tenue"])

    def menu_principal(self):
        """Menú de los tres puntos."""
        menu = self.nuevo_menu()
        temas = self.nuevo_menu(menu)
        for texto, opcion in (("Como el sistema", "sistema"), ("Claro", "claro"),
                              ("Oscuro", "oscuro")):
            temas.add_radiobutton(label=texto, value=opcion, variable=self.opcion_tema,
                                  command=lambda o=opcion: self.elegir_tema(o))
        menu.add_cascade(label="Tema", menu=temas)
        menu.add_checkbutton(label="Refresco automático (3 s)", variable=self.automatico)
        if self.novedades is not None:
            menu.add_separator()
            menu.add_command(label="Buscar actualizaciones ahora",
                             command=lambda: self.buscar_actualizaciones(manual=True))
            self.al_abrir = tk.BooleanVar(self.tk, self.novedades.activado)
            menu.add_checkbutton(
                label="Buscar actualizaciones al abrir", variable=self.al_abrir,
                command=lambda: self.novedades.guardar(activado=self.al_abrir.get()))
        menu.add_separator()
        menu.add_command(label="Acerca de RamLight", command=self.acerca_de)
        return menu

    def mostrar_menu(self):
        b = self.btn_menu
        self._desplegar(self.menu_principal(), b.winfo_rootx(),
                        b.winfo_rooty() + b.winfo_height())

    def _desplegar(self, menu, x, y):
        # Mientras el menú está abierto no se redibuja.
        self.menu_abierto = True
        try:
            menu.tk_popup(x, y)
        finally:
            menu.grab_release()
            self.menu_abierto = False
            # En diferido: la orden elegida puede ejecutarse después.
            self.tk.after(500, menu.destroy)

    # ------------------------------------------------------------ datos
    def _restaurada(self, e):
        # Al restaurar no se espera al siguiente ciclo.
        if e.widget is self.tk and self.automatico.get() and self.arbol is not None:
            self.actualizar()

    def _ciclo(self):
        try:
            if not self.menu_abierto:
                self.aplicar_tema()  # por si Windows ha cambiado de color
            # Minimizada no se ve nada: no se gasta CPU.
            if (self.automatico.get() and not self.menu_abierto
                    and self.tk.state() != "iconic"):
                self.actualizar()
        finally:
            # Pase lo que pase, el siguiente ciclo queda programado.
            self.tk.after(INTERVALO_MS, self._ciclo)

    def actualizar(self):
        try:
            self.arbol = memoria.construir_arbol(memoria.leer_muestra())
        except Exception as error:
            self.error = f"Error al leer la memoria: {error}"
            if "ontador" in str(error):
                self.error += (". Los contadores de rendimiento de Windows se reparan "
                               "con 'lodctr /R' como administrador.")
            self.estado.configure(text=self.error)
            self.registrar(traceback.format_exc())
            return
        self.error = ""
        self.refrescar()

    def _fallo(self, tipo, error, rastro):
        self.registrar("".join(traceback.format_exception(tipo, error, rastro)))
        self.estado.configure(text=f"Error: {error}")

    def registrar(self, texto):
        """Apunta cada fallo distinto una vez, sin dejar crecer el fichero."""
        if texto in self.registrados:
            return
        self.registrados.add(texto)
        try:
            os.makedirs(CARPETA_REGISTRO, exist_ok=True)
            nuevo = (not os.path.exists(REGISTRO)
                     or os.path.getsize(REGISTRO) > REGISTRO_MAXIMO)
            with open(REGISTRO, "w" if nuevo else "a", encoding="utf-8") as f:
                if nuevo:
                    f.write(BANNER + "\n")
                f.write(f"\n{time.strftime('%d/%m/%Y %H:%M:%S')}\n{texto}")
        except OSError:
            pass  # carpeta de solo lectura: queda el aviso en la ventana

    def centro(self):
        camino = memoria.buscar_camino(self.arbol, self.claves)
        # Si el nodo ha desaparecido (proceso cerrado) se queda en su padre.
        self.claves = tuple(n.clave for n in camino[1:])
        return camino

    def refrescar(self):
        if self.arbol is None:
            return
        camino = self.centro()
        total = self.arbol.bytes
        ocupada = memoria.ocupada(self.arbol)
        self.resumen.configure(text=f"Ocupada: {memoria.formato(ocupada)} de "
                                    f"{memoria.formato(total)} ({ocupada / total * 100:.0f} %)")
        self._pintar_migas(camino)
        self._llenar_lista(camino[-1])
        self.dibujar()
        self.btn_atras.state(["!disabled" if self.atras else "disabled"])
        for boton in (self.btn_subir, self.btn_inicio):
            boton.state(["!disabled" if self.claves else "disabled"])

    def _pintar_migas(self, camino):
        textos = (self.claves, [n.nombre for n in camino])
        if textos == getattr(self, "_migas_actuales", None):
            return
        self._migas_actuales = textos
        for hijo in self.migas.winfo_children():
            hijo.destroy()
        for i, nodo in enumerate(camino):
            if i:
                ttk.Label(self.migas, text=">", style="Tenue.TLabel").pack(side="left")
            ttk.Button(self.migas, text=nodo.nombre, style="Miga.TButton",
                       command=lambda r=self.claves[:i]: self.ir(r)).pack(side="left")

    def _llenar_lista(self, nodo):
        # Se actualizan las filas en su sitio para no perder selección ni posición.
        hijos = sorted(nodo.hijos, key=lambda n: -n.bytes)
        vigentes = {h.clave for h in hijos}
        sobran = [i for i in self.lista.get_children() if i not in vigentes]
        if sobran:
            self.lista.delete(*sobran)
        for posicion, h in enumerate(hijos):
            segunda = f"{memoria.formato(h.bytes)}  ·  {memoria.porcentaje(h.bytes / nodo.bytes)}"
            if h.hijos:
                segunda += f"  ·  {len(h.hijos)} elementos"
            fila = {"text": f"  {h.nombre}\n  {segunda}",
                    "image": self.icono_lista(icono_de(h))}
            if self.lista.exists(h.clave):
                self.lista.item(h.clave, **fila)
                self.lista.move(h.clave, "", posicion)
            else:
                self.lista.insert("", posicion, iid=h.clave, **fila)
        anterior = self.vista or ()
        if self.vista != self.claves:  # al cambiar de nivel, lista desde arriba
            self.vista = self.claves
            self.lista.yview_moveto(0)
            # Al subir, el foco vuelve a la fila de la que se venía.
            if len(anterior) > len(self.claves) and anterior[len(self.claves)] in vigentes:
                self.lista.focus(anterior[len(self.claves)])
                self.lista.see(anterior[len(self.claves)])
        # Sin fila con foco, Tk ignora las flechas, Intro y la tecla de menú.
        if hijos and self.lista.focus() not in vigentes:
            self.lista.focus(hijos[0].clave)

    # ------------------------------------------------------------ gráfico
    def dibujar(self):
        if self.arbol is None:
            return
        self.lienzo.delete("all")
        self.arcos = {}
        nodo = self.centro()[-1]
        ancho, alto = self.lienzo.winfo_width(), self.lienzo.winfo_height()
        cx, cy = ancho / 2, alto / 2
        radio = max(40, min(ancho, alto) / 2 - 10)
        radio_centro = radio * 0.3
        grosor = (radio - radio_centro) / anillos.NIVELES
        self.geometria = (cx, cy, radio_centro, grosor)
        self.sectores = anillos.calcular_sectores(nodo)
        # De fuera hacia dentro: cada anillo tapa el interior del anterior.
        c = self.colores
        oscuro = self.tema == "oscuro"
        for s in sorted(self.sectores, key=lambda s: -s.nivel):
            r = radio_centro + grosor * s.nivel
            caja = (cx - r, cy - r, cx + r, cy + r)
            forma = {"fill": anillos.color(s, oscuro=oscuro), "outline": c["vista"]}
            if s.extension >= 359.9:
                arco = self.lienzo.create_oval(*caja, **forma)
            else:
                arco = self.lienzo.create_arc(
                    *caja, start=s.inicio, extent=s.extension, style="pieslice", **forma)
            self.arcos[id(s)] = arco
        self.lienzo.create_oval(cx - radio_centro, cy - radio_centro,
                                cx + radio_centro, cy + radio_centro,
                                fill=c["vista"], outline=c["borde"])
        self.texto_centro = self.lienzo.create_text(
            cx, cy, justify="center", width=radio_centro * 1.7, fill=c["texto"])
        self.bajo_raton = None
        self.resaltados = []
        if self.puntero:
            self._resaltar(self._localizar(*self.puntero))
        elif self.fila_raton:
            self.fila_raton = self._fila_bajo_puntero()
            self._resaltar_fila(self.fila_raton)
        else:
            self._resaltar(None)

    def _fila_bajo_puntero(self):
        x, y = self.tk.winfo_pointerxy()
        try:
            debajo = self.tk.winfo_containing(x, y)
        except (KeyError, tk.TclError):  # ventanas internas de Tk sin objeto
            return self.fila_raton
        if debajo is not self.lista:
            return self.fila_raton
        return self.lista.identify_row(y - self.lista.winfo_rooty()) or None

    def _localizar(self, x, y):
        cx, cy, radio_centro, grosor = self.geometria
        return anillos.sector_en(self.sectores, x - cx, y - cy, radio_centro, grosor)

    def _resaltar(self, objetivo, fila=None):
        """Señala a la vez el sector del anillo y su fila de la lista."""
        if self.arbol is None:
            return
        oscuro = self.tema == "oscuro"
        for s in self.resaltados:
            self.lienzo.itemconfigure(self.arcos[id(s)], width=1,
                                      outline=self.colores["vista"],
                                      fill=anillos.color(s, oscuro=oscuro))
        self.resaltados = []
        self.bajo_raton = objetivo
        sector = objetivo if isinstance(objetivo, anillos.Sector) else None
        if sector:
            # El sector y todo lo que cuelga de él.
            largo = len(sector.ruta)
            self.resaltados = [
                s for s in self.sectores
                if s is sector or (sector.nodo and s.nivel > sector.nivel
                                   and s.ruta[:largo] == sector.ruta)]
            for s in self.resaltados:
                self.lienzo.itemconfigure(self.arcos[id(s)],
                                          fill=anillos.color(s, True, oscuro))
            self.lienzo.itemconfigure(self.arcos[id(sector)], width=2,
                                      outline=self.colores["texto"])
        clave = fila.clave if fila else (sector.ruta[0] if sector and sector.ruta else None)
        self._marcar_fila(clave)

        nodo = self.centro()[-1]
        nombre, tam, detalle = nodo.nombre, nodo.bytes, nodo.detalle
        senalado = fila or (sector.nodo if sector else None)
        if senalado:
            nombre, tam, detalle = senalado.nombre, senalado.bytes, senalado.detalle
        elif sector:
            nombre, tam = f"{sector.cuantos} elementos pequeños", sector.bytes
            detalle = ("Se ven uno a uno en la lista al entrar en su grupo."
                       if sector.ruta else "Se ven uno a uno en la lista.")
        corto = nombre if len(nombre) <= 42 else nombre[:39] + "..."
        total = self.arbol.bytes
        if nodo is self.arbol and not (sector or fila):
            # En la vista general el total siempre es el 100 %: interesa el uso.
            usada = memoria.ocupada(self.arbol)
            centro = (f"RAM ocupada\n{memoria.formato(usada)} / {memoria.formato(total)}\n"
                      f"{memoria.porcentaje(usada / total)} / 100 %")
        else:
            centro = (f"{corto}\n{memoria.formato(tam)}\n"
                      f"{memoria.porcentaje(tam / total)} del total")
        self.lienzo.itemconfigure(self.texto_centro, text=centro)
        texto = f"{nombre}: {memoria.formato(tam)}. {detalle}"
        # Sin nada bajo el ratón manda la fila elegida en la lista.
        elegida = self._fila_actual() if objetivo is None and not fila else None
        if elegida:
            texto = f"{elegida.nombre}: {memoria.formato(elegida.bytes)}. {elegida.detalle}"
        self.estado.configure(text=self.error or texto)
        self.lienzo.configure(cursor="hand2" if self._destino(objetivo) is not None
                              else "")

    def _marcar_fila(self, clave):
        for otra in self.lista.tag_has("encima"):
            if otra != clave:
                self.lista.item(otra, tags=())
        if clave and self.lista.exists(clave):
            self.lista.item(clave, tags=("encima",))

    def _resaltar_fila(self, clave):
        """Del nombre al anillo: marca el sector de la fila señalada."""
        nodo = self._nodo_fila(clave)
        if nodo is None:
            self._resaltar(None)
            return
        primeros = [s for s in self.sectores if s.nivel == 1]
        # Si es muy pequeño no tiene sector propio: se marca el que lo agrupa.
        sector = (next((s for s in primeros if s.ruta == (clave,) and s.nodo), None)
                  or next((s for s in primeros if s.nodo is None), None))
        self._resaltar(sector, fila=nodo)

    def _mover(self, e):
        self.puntero = (e.x, e.y)
        self.fila_raton = None
        objetivo = self._localizar(e.x, e.y)
        if objetivo is not self.bajo_raton:
            self._resaltar(objetivo)
            if isinstance(objetivo, anillos.Sector) and objetivo.ruta \
                    and self.lista.exists(objetivo.ruta[0]):
                self.lista.see(objetivo.ruta[0])

    def _salir(self, _):
        self.puntero = None
        self._resaltar(None)

    def _mover_lista(self, e):
        clave = self.lista.identify_row(e.y) or None
        if clave != self.fila_raton:
            self.fila_raton = clave
            self._resaltar_fila(clave)

    def _salir_lista(self, _):
        self.fila_raton = None
        self._resaltar(None)

    # ------------------------------------------------------------ navegación
    def _destino(self, objetivo):
        """Claves a las que lleva un clic, o None si no lleva a ningún sitio."""
        if objetivo == "centro":
            return self.claves[:-1] if self.claves else None
        if objetivo is None:
            return None
        ruta = objetivo.ruta
        if objetivo.nodo is not None and not objetivo.nodo.hijos:
            ruta = ruta[:-1]
        return self.claves + ruta if ruta else None

    def ir(self, claves):
        if claves == self.claves:
            return
        self.atras.append(self.claves)
        self.claves = claves
        self.refrescar()

    def ir_atras(self):
        # Se saltan las entradas de grupos desaparecidos que darían la misma vista.
        while self.atras:
            camino = memoria.buscar_camino(self.arbol, self.atras.pop())
            claves = tuple(n.clave for n in camino[1:])
            if claves != self.claves:
                self.claves = claves
                break
        self.refrescar()

    def ir_inicio(self):
        self.ir(())

    def subir(self):
        if self.claves:
            self.ir(self.claves[:-1])

    def _clic(self, e):
        destino = self._destino(self._localizar(e.x, e.y))
        if destino is not None:
            self.ir(destino)

    def _fila_actual(self):
        seleccion = self.lista.selection()
        return self._nodo_fila(seleccion[0]) if seleccion else None

    def _nodo_fila(self, clave):
        if self.arbol is None:
            return None
        return next((h for h in self.centro()[-1].hijos if h.clave == clave), None)

    def _doble_clic(self, e):
        # En la cabecera o en el hueco no hay fila: no se abre la que tenía el foco.
        if self.lista.identify_region(e.x, e.y) in ("tree", "cell"):
            self._abrir_fila(e)

    def _abrir_fila(self, _):
        nodo = self._nodo_fila(self.lista.focus())
        if nodo and nodo.hijos:
            self.ir(self.claves + (nodo.clave,))

    def _fila_elegida(self, _):
        nodo = self._fila_actual()
        if nodo and not self.error:
            self.estado.configure(
                text=f"{nodo.nombre}: {memoria.formato(nodo.bytes)}. {nodo.detalle}")

    # ------------------------------------------------------------ menú
    def _menu_lienzo(self, e):
        if self.arbol is None:
            return
        objetivo = self._localizar(e.x, e.y)
        if isinstance(objetivo, anillos.Sector) and objetivo.nodo:
            self._menu(e, objetivo.nodo, self.claves + objetivo.ruta)

    def _menu_lista(self, e):
        clave = self.lista.identify_row(e.y)
        nodo = self._nodo_fila(clave)
        if nodo:
            self.lista.selection_set(clave)
            self._menu(e, nodo, self.claves + (clave,))

    def _menu_teclado(self, _):
        clave = self.lista.focus()
        nodo = self._nodo_fila(clave)
        caja = self.lista.bbox(clave) if nodo else None
        if caja:
            self.lista.selection_set(clave)
            punto = type("Punto", (), {
                "x_root": self.lista.winfo_rootx() + caja[0] + 20,
                "y_root": self.lista.winfo_rooty() + caja[1] + caja[3]})
            self._menu(punto, nodo, self.claves + (clave,))
        return "break"  # que F10 no abra además el menú de la ventana

    def _menu(self, e, nodo, claves):
        menu = self.nuevo_menu()
        if nodo.hijos:
            menu.add_command(label="Centrar aquí", command=lambda: self.ir(claves))
        menu.add_command(label="Copiar nombre y tamaño", command=lambda: self._copiar(nodo))
        p = nodo.proceso
        if p:
            ruta = acciones.ruta_ejecutable(p.pid, p.creado)
            menu.add_command(label="Abrir ubicación del ejecutable",
                             state="normal" if ruta else "disabled",
                             command=lambda: acciones.abrir_ubicacion(ruta))
            menu.add_separator()
            menu.add_command(
                label="Finalizar proceso...",
                state="disabled" if (acciones.motivo_protegido(p)
                                     or acciones.es_critico(p.pid)) else "normal",
                command=lambda: self._finalizar(p))
        self._desplegar(menu, e.x_root, e.y_root)

    def _copiar(self, nodo):
        self.tk.clipboard_clear()
        self.tk.clipboard_append(f"{nodo.nombre}: {memoria.formato(nodo.bytes)}")

    def _finalizar(self, p):
        # La ruta ayuda a no confundir un programa con otro del mismo nombre.
        ruta = acciones.ruta_ejecutable(p.pid, p.creado) or "ruta no disponible"
        def si():
            self.cerrar_emergente()
            try:
                acciones.finalizar(p)
            except OSError as error:
                self._emergente("No se ha finalizado", str(error),
                                (("Cerrar", self.cerrar_emergente),))
            self.tk.after(300, self.actualizar)

        # Cancelar va primero: es el que tiene el foco.
        self._emergente(f"¿Finalizar {memoria.limpiar(p.nombre)} (PID {p.pid})?",
                        f"{memoria.limpiar(ruta)}\n\nSe perderá lo que no esté guardado.",
                        (("Cancelar", self.cerrar_emergente), ("Finalizar", si)))

    def _emergente(self, titulo, detalle, botones):
        self.cerrar_emergente()
        self.emergente = dialogo.Dialogo(self, "RamLight", self.cerrar_emergente)
        self.emergente.mostrar(titulo, detalle, botones=botones)
        self.emergente.modal()

    def cerrar_emergente(self):
        if self.emergente is not None:
            self.emergente.destruir()
            self.emergente = None

    # ------------------------------------------------------------ actualizaciones
    def activar_actualizaciones(self, estado, comprobar=True):
        self.novedades = estado
        if comprobar and estado.toca():
            self.buscar_actualizaciones()

    def _en_segundo_plano(self, trabajo, al_terminar):
        def hilo():
            try:
                resultado = trabajo(), None
            except Exception as error:  # se entrega al hilo de la ventana
                resultado = None, error
            self.resultados.put((al_terminar, resultado))
        threading.Thread(target=hilo, daemon=True).start()
        self.tk.after(100, self._recoger)

    def _recoger(self):
        try:
            al_terminar, resultado = self.resultados.get_nowait()
        except queue.Empty:
            if (self.descargando and self.dialogo is not None
                    and not self.cancelar.is_set()):
                self.dialogo.progreso(self.bajado, self.publicacion.tamano)
            if self.consultando or self.descargando or self.instalando:
                self.tk.after(100, self._recoger)
            return
        al_terminar(*resultado)

    def _dialogo(self):
        """La ventana de actualización: la que haya, o una nueva."""
        if self.dialogo is None:
            self.dialogo = dialogo.Dialogo(self, "Actualizaciones", self.cerrar_dialogo)
        return self.dialogo

    def cerrar_dialogo(self):
        if self.dialogo is None or self.instalando:
            return  # con el instalador en marcha no hay vuelta atrás
        if self.descargando:
            self.cancelar.set()
        self.consulta_manual = False
        self.dialogo.destruir()
        self.dialogo = None
        if (self.publicacion is not None and self.novedades is not None
                and not self.novedades.omitida()):
            self._avisar(f"Hay una versión nueva de RamLight: {self.publicacion.version}")

    def buscar_actualizaciones(self, manual=False):
        if self.novedades is None:
            return
        if self.descargando or self.instalando:
            if manual and self.descargando and self.cancelar.is_set():
                # El hilo cancelado aún no ha soltado la red: se busca al acabar.
                self.consulta_manual = True
                self._dialogo().mostrar(
                    "Cancelando la descarga anterior...", barra=True,
                    botones=(("Cerrar", self.cerrar_dialogo),))
            elif self.dialogo is not None:
                self.dialogo.al_frente()
            return
        if manual:
            # Si ya había una búsqueda en marcha, ahora se enseña su resultado.
            self.consulta_manual = True
            self.aviso.pack_forget()
            if self.dialogo is not None:
                self.dialogo.al_frente()
            self._dialogo().mostrar("Buscando actualizaciones...",
                                    "Consultando las publicaciones en GitHub.",
                                    barra=True, botones=(("Cerrar", self.cerrar_dialogo),))
        if self.consultando:
            return
        self.consultando = True
        self._en_segundo_plano(actualizaciones.consultar, self._consultado)

    def _consultado(self, publicacion, error):
        self.consultando = False
        manual, self.consulta_manual = self.consulta_manual, False
        self.novedades.anotar(error is None)
        cerrar = ("Cerrar", self.cerrar_dialogo)
        if error:
            if manual:
                self._dialogo().mostrar(
                    "No se ha podido buscar", str(error), botones=(
                        ("Reintentar", lambda: self.buscar_actualizaciones(True)), cerrar))
            return
        if publicacion and actualizaciones.es_nueva(publicacion.version, VERSION):
            self.publicacion = publicacion
            if manual:
                tamano = (f" La descarga ocupa {memoria.formato(publicacion.tamano)}."
                          if publicacion.url else "")
                self._dialogo().mostrar(
                    f"Hay una versión nueva: {publicacion.version}",
                    f"Tienes la {VERSION}.{tamano}", botones=(
                        ("Actualizar" if self._instalable() else "Abrir la descarga",
                         self.actualizar_programa),
                        ("Ver novedades", self.ver_novedades),
                        ("Omitir por ahora", self.omitir_version)))
            elif not self.novedades.omitida():
                self._avisar(f"Hay una versión nueva de RamLight: {publicacion.version}")
            return
        self.publicacion = None  # la que hubiera visto antes ya no está
        self.aviso.pack_forget()
        if manual:
            self._dialogo().mostrar("RamLight está al día",
                                    f"Tienes la última versión ({VERSION}).",
                                    botones=(cerrar,))

    def _avisar(self, texto):
        self.aviso_texto.configure(text=texto)
        self.aviso.pack(fill="x", before=self.migas)

    def omitir_version(self):
        self.novedades.omitir()
        self.aviso.pack_forget()
        self.cerrar_dialogo()

    def ver_novedades(self):
        webbrowser.open(actualizaciones.PAGINA)

    def _instalable(self):
        # Desde el código fuente no hay nada que instalar encima.
        return bool(getattr(sys, "frozen", False) and self.publicacion.url)

    def actualizar_programa(self):
        if (self.descargando or self.instalando or self.consultando
                or self.publicacion is None):
            return
        if not self._instalable():
            self.ver_novedades()
            return
        self.descargando, self.bajado = True, 0
        cancelar = self.cancelar = threading.Event()
        publicacion = self.publicacion
        self.aviso.pack_forget()
        ventana = self._dialogo()
        ventana.mostrar(f"Descargando RamLight {publicacion.version}",
                        "Puedes seguir usando RamLight mientras tanto.", barra=True,
                        botones=(("Cancelar", self.cerrar_dialogo),))
        ventana.progreso(0, publicacion.tamano)
        carpeta = os.path.join(CARPETA_REGISTRO, "actualizaciones")

        def anotar(recibido):
            self.bajado = recibido

        self._en_segundo_plano(
            lambda: actualizaciones.descargar(publicacion, carpeta, anotar, cancelar),
            self._descargado)

    def _descargado(self, ruta, error):
        self.descargando = False
        if self.cancelar.is_set():
            # Cancelada, aunque hubiera llegado a completarse.
            if self.consulta_manual:
                self.buscar_actualizaciones(manual=True)
            return
        if error is not None:
            self._fallo_al_actualizar(error)
            return
        self.instalando = True
        self._dialogo().mostrar(
            "Instalando la actualización",
            "Descarga comprobada. RamLight se cerrará y volverá a abrirse solo.",
            barra=True)
        # El instalador se coloca donde está RamLight.
        centro = None
        if self.tk.state() != "iconic":  # minimizada no tiene posición útil
            centro = (self.tk.winfo_rootx() + self.tk.winfo_width() // 2,
                      self.tk.winfo_rooty() + self.tk.winfo_height() // 2)
        # Abrirlo puede tardar (antivirus): tampoco en este hilo.
        self._en_segundo_plano(lambda: actualizaciones.instalar(ruta, centro),
                               self._lanzado)

    def _lanzado(self, _, error):
        if error is not None:
            self.instalando = False
            self._fallo_al_actualizar(f"No se ha podido abrir el instalador: {error}")
            return
        # Un momento para que se lea el aviso; el instalador sustituye los
        # ficheros y vuelve a abrir.
        self.tk.after(1500, self.tk.destroy)

    def _fallo_al_actualizar(self, error):
        self.registrar(f"Actualización: {error}\n")
        self._dialogo().mostrar("No se ha podido actualizar", str(error), botones=(
            ("Reintentar", self.actualizar_programa), ("Cerrar", self.cerrar_dialogo)))

    def acerca_de(self):
        if self.acerca is not None and self.acerca.winfo_exists():
            dialogo.centrar(self.acerca, self.tk)
            self.acerca.lift()
            return
        ventana = self.acerca = tk.Toplevel(self.tk)
        ventana.withdraw()  # se enseña ya colocada
        ventana.title("Acerca de RamLight")
        ventana.transient(self.tk)
        ventana.configure(background=self.colores["ventana"])
        ventana.resizable(False, False)
        ventana.bind("<Escape>", lambda e: ventana.destroy())
        ttk.Label(ventana, text=BANNER, font=("Consolas", 10), justify="left",
                  padding=12).pack()
        ttk.Label(ventana, text=f"Versión {VERSION}. Icono: Filelight, de KDE (LGPL).",
                  padding=(12, 0, 12, 12), style="Tenue.TLabel").pack()
        tema.barra_de_titulo(ventana, self.tema == "oscuro")
        dialogo.centrar(ventana, self.tk)
        ventana.deiconify()
        ventana.focus_set()


def marcar_en_marcha(nombre="TheWolf1724.RamLight"):
    """Mutex que consulta el desinstalador para no borrar con la aplicación abierta."""
    try:
        kernel32 = ctypes.WinDLL("kernel32", winmode=memoria.SOLO_SYSTEM32)
        kernel32.CreateMutexW.restype = ctypes.c_void_p
        kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_wchar_p]
        return kernel32.CreateMutexW(None, False, nombre)  # vive lo que el proceso
    except (AttributeError, OSError):
        return None


def main():
    marcar_en_marcha()
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        print(BANNER)
    except (AttributeError, OSError):
        pass  # con pythonw no hay consola
    try:
        ctypes.WinDLL("shcore", winmode=memoria.SOLO_SYSTEM32).SetProcessDpiAwareness(1)
    except (AttributeError, OSError):
        pass
    try:
        # Identidad propia en la barra de tareas, no la de Python.
        shell32 = ctypes.WinDLL("shell32", winmode=memoria.SOLO_SYSTEM32)
        shell32.SetCurrentProcessExplicitAppUserModelID("TheWolf1724.RamLight")
    except (AttributeError, OSError):
        pass
    raiz = tk.Tk()
    try:
        raiz.iconbitmap(default=ICONO)
    except tk.TclError:
        pass  # sin el fichero del icono se queda el de Tk
    aplicacion = Aplicacion(raiz, tema.Preferencias(
        os.path.join(CARPETA_REGISTRO, "preferencias.json")))
    aplicacion.activar_actualizaciones(actualizaciones.Estado(
        os.path.join(CARPETA_REGISTRO, "actualizaciones.json")))
    raiz.mainloop()


if __name__ == "__main__":
    main()
