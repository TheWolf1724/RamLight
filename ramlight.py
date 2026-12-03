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
from tkinter import messagebox, ttk

import acciones
import actualizaciones
import anillos
import memoria

VERSION = "1.0.0"
INTERVALO_MS = 3000
AQUI = os.path.dirname(os.path.abspath(__file__))
# Instalado como exe, el registro va a una carpeta del usuario siempre escribible.
CARPETA_REGISTRO = (os.path.join(os.environ.get("LOCALAPPDATA", AQUI), "RamLight")
                    if getattr(sys, "frozen", False) else AQUI)
REGISTRO = os.path.join(CARPETA_REGISTRO, "ramlight.log")
# PyInstaller deja los recursos junto a los módulos, igual que en el código fuente.
ICONO = os.path.join(AQUI, "recursos", "ramlight.ico")
REGISTRO_MAXIMO = 256 * 1024

BANNER = "\n".join((
    "╔" + "═" * 54 + "╗",
    "║" + " " * 54 + "║",
    "║" + "R A M L I G H T".center(54) + "║",
    "║" + "by TheWolf1724".center(54) + "║",
    "║" + " " * 54 + "║",
    "╚" + "═" * 54 + "╝",
))


class Aplicacion:
    def __init__(self, raiz_tk):
        self.tk = raiz_tk
        self.arbol = None
        self.claves = ()          # nodo mostrado en el centro
        self.atras, self.adelante = [], []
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
        self.consultando = self.descargando = False
        self.resultados = queue.Queue()  # los hilos no tocan Tk
        self.geometria = (0, 0, 1, 1)
        self.automatico = tk.BooleanVar(value=True)
        # Con pythonw no hay consola: los fallos van al registro y a la barra.
        self.tk.report_callback_exception = self._fallo
        self._montar()
        self.actualizar()
        self.tk.after(INTERVALO_MS, self._ciclo)

    # ------------------------------------------------------------ interfaz
    def _montar(self):
        self.tk.title("RamLight")
        escala = self.tk.winfo_fpixels("1i") / 96
        self.tk.geometry(f"{int(1100 * escala)}x{int(720 * escala)}")
        self.tk.minsize(int(640 * escala), int(420 * escala))
        ttk.Style().configure("Treeview", rowheight=int(22 * escala))

        barra = ttk.Frame(self.tk, padding=(6, 4))
        barra.pack(fill="x")
        self.btn_atras = ttk.Button(barra, text="Atrás", command=self.ir_atras)
        self.btn_adelante = ttk.Button(barra, text="Adelante", command=self.ir_adelante)
        self.btn_subir = ttk.Button(barra, text="Subir", command=self.subir)
        for b in (self.btn_atras, self.btn_adelante, self.btn_subir):
            b.pack(side="left", padx=(0, 4))
        ttk.Button(barra, text="Actualizar", command=self.actualizar).pack(
            side="left", padx=(8, 4))
        ttk.Checkbutton(barra, text="Automático", variable=self.automatico).pack(
            side="left")
        ttk.Button(barra, text="Acerca de", command=self.acerca_de).pack(side="right")
        self.resumen = ttk.Label(barra)
        self.resumen.pack(side="right", padx=12)

        # Aviso de versión nueva; solo se coloca cuando la hay.
        self.aviso = ttk.Frame(self.tk, padding=(6, 2), relief="groove")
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

        self.migas = ttk.Frame(self.tk, padding=(6, 0))
        self.migas.pack(fill="x")
        self.estado = ttk.Label(self.tk, anchor="w", padding=(6, 3))
        self.estado.pack(side="bottom", fill="x")

        panel = ttk.PanedWindow(self.tk, orient="horizontal")
        panel.pack(fill="both", expand=True, padx=6, pady=4)
        self.lienzo = tk.Canvas(panel, background="#ffffff", highlightthickness=0)
        panel.add(self.lienzo, weight=3)
        marco = ttk.Frame(panel)
        panel.add(marco, weight=2)
        self.lista = ttk.Treeview(marco, columns=("tam", "pct"), selectmode="browse")
        self.lista.heading("#0", text="Nombre")
        self.lista.heading("tam", text="Tamaño")
        self.lista.heading("pct", text="%")
        self.lista.column("#0", width=int(220 * escala))
        self.lista.column("tam", width=int(90 * escala), anchor="e", stretch=False)
        self.lista.column("pct", width=int(60 * escala), anchor="e", stretch=False)
        desplazador = ttk.Scrollbar(marco, command=self.lista.yview)
        self.lista.configure(yscrollcommand=desplazador.set)
        desplazador.pack(side="right", fill="y")
        self.lista.pack(side="left", fill="both", expand=True)

        self.lienzo.bind("<Configure>", lambda e: self.dibujar())
        self.tk.bind("<Map>", self._restaurada)
        self.lienzo.bind("<Motion>", self._mover)
        self.lienzo.bind("<Leave>", self._salir)
        self.lienzo.bind("<Button-1>", self._clic)
        self.lienzo.bind("<Button-3>", self._menu_lienzo)
        self.lista.bind("<Double-1>", self._doble_clic)
        self.lista.bind("<Return>", self._abrir_fila)
        self.lista.bind("<Button-3>", self._menu_lista)
        self.lista.bind("<App>", self._menu_teclado)
        self.lista.bind("<Shift-F10>", self._menu_teclado)
        self.lista.bind("<<TreeviewSelect>>", self._fila_elegida)
        self.tk.bind("<Alt-Left>", lambda e: self.ir_atras())
        self.tk.bind("<Alt-Right>", lambda e: self.ir_adelante())
        self.tk.bind("<BackSpace>", lambda e: self.subir())
        self.tk.bind("<F5>", lambda e: self.actualizar())

    # ------------------------------------------------------------ datos
    def _restaurada(self, e):
        # Al restaurar no se espera al siguiente ciclo.
        if e.widget is self.tk and self.automatico.get() and self.arbol is not None:
            self.actualizar()

    def _ciclo(self):
        try:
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
        self.btn_adelante.state(["!disabled" if self.adelante else "disabled"])
        self.btn_subir.state(["!disabled" if self.claves else "disabled"])

    def _pintar_migas(self, camino):
        textos = (self.claves, [n.nombre for n in camino])
        if textos == getattr(self, "_migas_actuales", None):
            return
        self._migas_actuales = textos
        for hijo in self.migas.winfo_children():
            hijo.destroy()
        for i, nodo in enumerate(camino):
            if i:
                ttk.Label(self.migas, text=">").pack(side="left")
            ttk.Button(self.migas, text=nodo.nombre, style="Toolbutton",
                       command=lambda r=self.claves[:i]: self.ir(r)).pack(side="left")

    def _llenar_lista(self, nodo):
        # Se actualizan las filas en su sitio para no perder selección ni posición.
        hijos = sorted(nodo.hijos, key=lambda n: -n.bytes)
        vigentes = {h.clave for h in hijos}
        sobran = [i for i in self.lista.get_children() if i not in vigentes]
        if sobran:
            self.lista.delete(*sobran)
        for posicion, h in enumerate(hijos):
            texto = h.nombre + (f"  [{len(h.hijos)}]" if h.hijos else "")
            valores = (memoria.formato(h.bytes), memoria.porcentaje(h.bytes / nodo.bytes))
            if self.lista.exists(h.clave):
                self.lista.item(h.clave, text=texto, values=valores)
                self.lista.move(h.clave, "", posicion)
            else:
                self.lista.insert("", posicion, iid=h.clave, text=texto, values=valores)
        if self.vista != self.claves:  # al cambiar de nivel, lista desde arriba
            self.vista = self.claves
            self.lista.yview_moveto(0)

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
        for s in sorted(self.sectores, key=lambda s: -s.nivel):
            r = radio_centro + grosor * s.nivel
            caja = (cx - r, cy - r, cx + r, cy + r)
            if s.extension >= 359.9:
                arco = self.lienzo.create_oval(
                    *caja, fill=anillos.color(s), outline="#ffffff")
            else:
                arco = self.lienzo.create_arc(
                    *caja, start=s.inicio, extent=s.extension, style="pieslice",
                    fill=anillos.color(s), outline="#ffffff")
            self.arcos[id(s)] = arco
        self.lienzo.create_oval(cx - radio_centro, cy - radio_centro,
                                cx + radio_centro, cy + radio_centro,
                                fill="#ffffff", outline="#cccccc")
        self.texto_centro = self.lienzo.create_text(
            cx, cy, justify="center", width=radio_centro * 1.7, fill="#202020")
        self.bajo_raton = None
        self._resaltar(self._localizar(*self.puntero) if self.puntero else None)

    def _localizar(self, x, y):
        cx, cy, radio_centro, grosor = self.geometria
        return anillos.sector_en(self.sectores, x - cx, y - cy, radio_centro, grosor)

    def _resaltar(self, objetivo):
        if self.arbol is None:
            return
        if isinstance(self.bajo_raton, anillos.Sector):
            self.lienzo.itemconfigure(self.arcos[id(self.bajo_raton)],
                                      fill=anillos.color(self.bajo_raton))
        self.bajo_raton = objetivo
        nodo = self.centro()[-1]
        nombre, tam, detalle = nodo.nombre, nodo.bytes, nodo.detalle
        if isinstance(objetivo, anillos.Sector):
            self.lienzo.itemconfigure(self.arcos[id(objetivo)],
                                      fill=anillos.color(objetivo, True))
            tam = objetivo.bytes
            if objetivo.nodo:
                nombre, detalle = objetivo.nodo.nombre, objetivo.nodo.detalle
            else:
                nombre = f"{objetivo.cuantos} elementos pequeños"
                detalle = "Se ven uno a uno en la lista al entrar en su grupo."
        corto = nombre if len(nombre) <= 42 else nombre[:39] + "..."
        total = self.arbol.bytes
        if nodo is self.arbol and not isinstance(objetivo, anillos.Sector):
            # En la vista general el total siempre es el 100 %: interesa el uso.
            usada = memoria.ocupada(self.arbol)
            centro = (f"RAM en uso\n{memoria.formato(usada)} / {memoria.formato(total)}\n"
                      f"{memoria.porcentaje(usada / total)} / 100 %")
        else:
            centro = (f"{corto}\n{memoria.formato(tam)}\n"
                      f"{memoria.porcentaje(tam / total)} del total")
        self.lienzo.itemconfigure(self.texto_centro, text=centro)
        texto = f"{nombre}: {memoria.formato(tam)}. {detalle}"
        # Sin nada bajo el ratón manda la fila elegida en la lista.
        fila = self._fila_actual() if objetivo is None else None
        if fila:
            texto = f"{fila.nombre}: {memoria.formato(fila.bytes)}. {fila.detalle}"
        self.estado.configure(text=self.error or texto)
        self.lienzo.configure(cursor="hand2" if self._destino(objetivo) is not None
                              else "")

    def _mover(self, e):
        self.puntero = (e.x, e.y)
        objetivo = self._localizar(e.x, e.y)
        if objetivo is not self.bajo_raton:
            self._resaltar(objetivo)

    def _salir(self, _):
        self.puntero = None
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
        self.adelante.clear()
        self.claves = claves
        self.refrescar()

    def ir_atras(self):
        self._recorrer(self.atras, self.adelante)

    def ir_adelante(self):
        self._recorrer(self.adelante, self.atras)

    def _recorrer(self, origen, destino):
        # Se saltan las entradas de grupos desaparecidos que darían la misma vista.
        while origen:
            camino = memoria.buscar_camino(self.arbol, origen.pop())
            claves = tuple(n.clave for n in camino[1:])
            if claves != self.claves:
                destino.append(self.claves)
                self.claves = claves
                break
        self.refrescar()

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
        menu = tk.Menu(self.tk, tearoff=False)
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
        # Mientras el menú está abierto no se redibuja.
        self.menu_abierto = True
        try:
            menu.tk_popup(e.x_root, e.y_root)
        finally:
            menu.grab_release()
            self.menu_abierto = False
            # En diferido: la orden elegida puede ejecutarse después.
            self.tk.after(500, menu.destroy)

    def _copiar(self, nodo):
        self.tk.clipboard_clear()
        self.tk.clipboard_append(f"{nodo.nombre}: {memoria.formato(nodo.bytes)}")

    def _finalizar(self, p):
        # La ruta ayuda a no confundir un programa con otro del mismo nombre.
        ruta = acciones.ruta_ejecutable(p.pid, p.creado) or "ruta no disponible"
        if not messagebox.askyesno(
                "Finalizar proceso",
                f"¿Finalizar {memoria.limpiar(p.nombre)} (PID {p.pid})?\n"
                f"{memoria.limpiar(ruta)}\n\n"
                "Se perderá lo que no esté guardado.",
                icon="warning", default="no"):
            return
        try:
            acciones.finalizar(p)
        except OSError as error:
            messagebox.showerror("No se ha finalizado", str(error))
        self.tk.after(300, self.actualizar)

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
            if self.consultando or self.descargando:
                self.tk.after(100, self._recoger)
            return
        al_terminar(*resultado)

    def buscar_actualizaciones(self, manual=False):
        if self.consultando or self.descargando or self.novedades is None:
            return
        self.consultando = True
        self._en_segundo_plano(actualizaciones.consultar,
                               lambda p, error: self._consultado(p, error, manual))

    def _consultado(self, publicacion, error, manual):
        self.consultando = False
        self.novedades.anotar(error is None)
        if error:
            if manual:
                messagebox.showerror("Actualizaciones", str(error))
            return
        if publicacion and actualizaciones.es_nueva(publicacion.version, VERSION):
            self.publicacion = publicacion
            if manual or not self.novedades.omitida():
                self._avisar(f"Hay una versión nueva de RamLight: {publicacion.version}")
        elif manual:
            messagebox.showinfo("Actualizaciones", f"Tienes la última versión ({VERSION}).")

    def _avisar(self, texto):
        self.aviso_texto.configure(text=texto)
        self.aviso.pack(fill="x", before=self.migas)

    def omitir_version(self):
        self.novedades.omitir()
        self.aviso.pack_forget()

    def ver_novedades(self):
        webbrowser.open(actualizaciones.PAGINA)

    def actualizar_programa(self):
        if self.descargando or self.consultando or self.publicacion is None:
            return
        # Desde el código fuente no hay nada que instalar encima.
        if not getattr(sys, "frozen", False) or not self.publicacion.url:
            self.ver_novedades()
            return
        self.descargando = True
        self._ocupado(True)
        self._avisar(f"Descargando RamLight {self.publicacion.version}...")
        publicacion = self.publicacion
        carpeta = os.path.join(CARPETA_REGISTRO, "actualizaciones")
        self._en_segundo_plano(
            lambda: actualizaciones.descargar(publicacion, carpeta), self._descargado)

    def _ocupado(self, si):
        for boton in (self.btn_instalar, self.btn_omitir):
            boton.state(["disabled" if si else "!disabled"])

    def _descargado(self, ruta, error):
        self.descargando = False
        self._ocupado(False)
        if error is None:
            try:
                actualizaciones.instalar(ruta)
            except OSError as fallo:
                error = f"No se ha podido abrir el instalador: {fallo}"
        if error is None:
            self.tk.destroy()  # el instalador sustituye los ficheros y vuelve a abrir
            return
        self.registrar(f"Actualización: {error}\n")
        self._avisar(str(error))

    def acerca_de(self):
        if self.acerca is not None and self.acerca.winfo_exists():
            self.acerca.lift()
            return
        ventana = self.acerca = tk.Toplevel(self.tk)
        ventana.title("Acerca de RamLight")
        if self.novedades is not None:
            activado = tk.BooleanVar(ventana, value=self.novedades.activado)
            ttk.Checkbutton(
                ventana, text="Buscar actualizaciones al abrir", variable=activado,
                command=lambda: self.novedades.guardar(activado=activado.get())
            ).pack(side="bottom", pady=(0, 10))
            ventana.activado = activado  # Tk no guarda la referencia
            ttk.Button(ventana, text="Buscar actualizaciones ahora",
                       command=lambda: self.buscar_actualizaciones(manual=True)
                       ).pack(side="bottom", pady=6)
        ventana.resizable(False, False)
        ventana.bind("<Escape>", lambda e: ventana.destroy())
        ventana.focus_set()
        tk.Label(ventana, text=f"Versión {VERSION}. Icono: Filelight, de KDE (LGPL).",
                 padx=12).pack(side="bottom", pady=(0, 10))
        tk.Label(ventana, text=BANNER, font=("Consolas", 10), justify="left",
                 padx=12, pady=12).pack()


def main():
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
    aplicacion = Aplicacion(raiz)
    aplicacion.activar_actualizaciones(actualizaciones.Estado(
        os.path.join(CARPETA_REGISTRO, "actualizaciones.json")))
    raiz.mainloop()


if __name__ == "__main__":
    main()
