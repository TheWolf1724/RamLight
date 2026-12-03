# R A M L I G H T  -  pruebas
# Autor: TheWolf1724
import os
import subprocess
import sys
import tkinter as tk
import unittest

import acciones
import anillos
import memoria
import ramlight

GB = 1 << 30


def proceso(pid, nombre="a.exe", sesion=acciones.SESION, privada=GB, creado=1, servicios=()):
    return memoria.Proceso(pid, nombre, sesion, creado, privada, privada, privada,
                           servicios)


def muestra(procesos=(), gpu_total=0, gpu_pid=None, **cambios):
    c = dict.fromkeys(memoria.CONTADORES, 0)
    c.update(libre=4 * GB, espera_normal=2 * GB, modificada=GB)
    c.update(cambios)
    return memoria.Muestra(17 * GB, 16 * GB, c, list(procesos), gpu_total, gpu_pid or {})


def recorrer(nodo):
    yield nodo
    for h in nodo.hijos:
        yield from recorrer(h)


def buscar(arbol, clave):
    return next((n for n in recorrer(arbol) if n.clave == clave), None)


class Arbol(unittest.TestCase):
    def test_suma_la_ram_instalada(self):
        a = memoria.construir_arbol(muestra([proceso(10), proceso(11)]))
        self.assertEqual(a.bytes, 17 * GB)
        self.assertEqual(buscar(a, "uso").bytes, 9 * GB)
        self.assertEqual(buscar(a, "reservada").bytes, GB)
        self.assertEqual(buscar(a, "compartida").bytes, 7 * GB)

    def test_cada_grupo_suma_sus_hijos(self):
        a = memoria.construir_arbol(muestra(
            [proceso(10), proceso(11), proceso(12, "s.exe", 0)], 2 * GB, {10: GB}))
        for n in recorrer(a):
            if n.hijos:
                self.assertEqual(n.bytes, sum(h.bytes for h in n.hijos), n.nombre)

    def test_claves_unicas(self):
        a = memoria.construir_arbol(muestra(
            [proceso(10), proceso(11), proceso(12, sesion=0)], 2 * GB, {10: GB}))
        claves = [n.clave for n in recorrer(a)]
        self.assertEqual(len(claves), len(set(claves)))

    def test_procesos_exceden_lo_medido(self):
        a = memoria.construir_arbol(muestra([proceso(10, privada=20 * GB)]))
        self.assertIsNone(buscar(a, "compartida"))

    def test_grafica_limitada_y_escalada(self):
        a = memoria.construir_arbol(muestra(
            [proceso(10), proceso(11)], 2 * GB, {10: 2 * GB, 11: 2 * GB, 99: GB}))
        g = buscar(a, "grafica")
        self.assertLessEqual(g.bytes, 2 * GB)
        self.assertGreater(g.bytes, 2 * GB - 10)
        self.assertEqual(buscar(a, "grafica:10:1").bytes, int(2 * GB * 0.4))

    def test_separa_npu_de_grafica(self):
        gpu, npu = "luid_0x00000000_0x0000C54E_phys_0", "luid_0x00000000_0x0000F3EE_phys_0"
        r = memoria.repartir_adaptadores(
            [(gpu, 100), (npu, 200)],
            [(f"pid_5_{gpu}", 10), (f"pid_5_{npu}", 20)],
            [(f"pid_5_{gpu}_eng_0_engtype_3D", 0),
             (f"pid_5_{npu}_eng_0_engtype_Compute", 0)])
        self.assertEqual(r, (100, {5: 10}, 200, {5: 20}))
        self.assertEqual(memoria.repartir_adaptadores([(gpu, 7)], [], []), (7, {}, 0, {}))

    def test_nodo_npu(self):
        m = muestra([proceso(10)], 2 * GB, {10: GB})
        m.npu_total, m.npu_pid = GB, {10: GB}
        a = memoria.construir_arbol(m)
        self.assertEqual(buscar(a, "npu").bytes, GB)
        claves = [n.clave for n in recorrer(a)]
        self.assertEqual(len(claves), len(set(claves)))

    def test_sin_grafica(self):
        self.assertIsNone(buscar(memoria.construir_arbol(muestra()), "grafica"))

    def test_nombre_de_servicios(self):
        a = memoria.construir_arbol(muestra(
            [proceso(5, "svchost.exe", 0, servicios=("Audio",))]))
        self.assertEqual(buscar(a, "pid:5:1").nombre, "Audio (5)")

    def test_camino_con_nodo_desaparecido(self):
        a = memoria.construir_arbol(muestra([proceso(10)]))
        camino = memoria.buscar_camino(a, ("uso", "apps", "pid:999:1", "x"))
        self.assertEqual([n.clave for n in camino], ["raiz", "uso", "apps"])

    def test_ocupada_sin_libre_ni_cache(self):
        a = memoria.construir_arbol(muestra([proceso(10)]))
        # 17 GB instalados menos 4 libres y 2 en espera.
        self.assertEqual(memoria.ocupada(a), 11 * GB)

    def test_formato(self):
        self.assertEqual(memoria.formato(0), "0 B")
        self.assertEqual(memoria.formato(1536 * 1024), "1,50 MB")
        self.assertEqual(memoria.porcentaje(0.4205), "42,0 %")


class Anillos(unittest.TestCase):
    def setUp(self):
        self.arbol = memoria.construir_arbol(muestra(
            [proceso(100 + i, f"p{i}.exe", privada=1 << 20) for i in range(300)]))

    def test_primer_anillo_completa_el_circulo(self):
        s = anillos.calcular_sectores(self.arbol)
        self.assertAlmostEqual(sum(x.extension for x in s if x.nivel == 1), 360)
        self.assertLessEqual(max(x.nivel for x in s), anillos.NIVELES)

    def test_agrupa_los_pequenos(self):
        apps = buscar(self.arbol, "apps")
        s = [x for x in anillos.calcular_sectores(apps) if x.nivel == 1]
        self.assertEqual(len(s), 300)
        apps.hijos[0].bytes += 100 * GB
        apps.bytes += 100 * GB
        s = [x for x in anillos.calcular_sectores(apps) if x.nivel == 1]
        self.assertIsNone(s[-1].nodo)
        self.assertEqual(s[-1].cuantos, 299)

    def test_centro_vacio(self):
        self.assertEqual(anillos.calcular_sectores(memoria.Nodo("x", "x", 0)), [])

    def test_localizar(self):
        s = [anillos.Sector(None, (), 1, 0, 90, 1), anillos.Sector(None, (), 2, 90, 90, 1)]
        self.assertEqual(anillos.sector_en(s, 0, 0, 10, 10), "centro")
        self.assertIs(anillos.sector_en(s, 10, -10, 10, 10), s[0])
        self.assertIs(anillos.sector_en(s, -18, -18, 10, 10), s[1])
        self.assertIsNone(anillos.sector_en(s, 10, 10, 10, 10))
        self.assertIsNone(anillos.sector_en(s, 500, 0, 10, 10))

    def test_colores_validos(self):
        for x in anillos.calcular_sectores(self.arbol):
            self.assertRegex(anillos.color(x, True), r"^#[0-9a-f]{6}$")


class Acciones(unittest.TestCase):
    def test_protegidos(self):
        for p in (proceso(os.getpid()), proceso(4), proceso(900, sesion=0),
                  proceso(900, "LSASS.exe"), proceso(900, "csrss.exe")):
            self.assertIsNotNone(acciones.motivo_protegido(p), p)
            with self.assertRaises(OSError):
                acciones.finalizar(p)
        self.assertIsNone(acciones.motivo_protegido(proceso(900)))

    def test_finaliza_solo_el_mismo_proceso(self):
        hijo = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
        try:
            real = next(p for p in memoria.leer_procesos() if p.pid == hijo.pid)
            with self.assertRaises(OSError):
                acciones.finalizar(proceso(hijo.pid, real.nombre, real.sesion,
                                           creado=real.creado + 1))
            self.assertIsNone(hijo.poll())
            acciones.finalizar(real)
            self.assertEqual(hijo.wait(10), 1)
        finally:
            if hijo.poll() is None:
                hijo.kill()

    def test_ruta_del_propio_proceso(self):
        self.assertTrue(os.path.isfile(acciones.ruta_ejecutable(os.getpid())))
        self.assertIsNone(acciones.ruta_ejecutable(os.getpid(), creado=1))
        self.assertFalse(acciones.es_critico(os.getpid()))


class Sistema(unittest.TestCase):
    def test_lectura_real(self):
        m = memoria.leer_muestra()
        a = memoria.construir_arbol(m)
        self.assertLess(abs(a.bytes - m.instalada) / m.instalada, 0.05)
        self.assertTrue(any(p.pid == os.getpid() and p.privada > 0 for p in m.procesos))


class Robustez(unittest.TestCase):
    def test_compresion_falsa_no_se_confunde(self):
        a = memoria.construir_arbol(muestra([proceso(10, "Memory Compression")]))
        self.assertIsNone(buscar(a, "comprimida"))
        self.assertIsNotNone(buscar(a, "pid:10:1"))

    def test_nombres_sin_caracteres_de_control(self):
        raro = "foto\u202egnp.exe\n"
        a = memoria.construir_arbol(muestra([proceso(10, raro)]))
        self.assertEqual(buscar(a, "pid:10:1").nombre, "fotognp.exe")
        self.assertEqual(memoria.limpiar("\u200b"), "?")

    def test_no_finaliza_en_otra_sesion(self):
        self.assertIsNotNone(acciones.motivo_protegido(
            proceso(900, sesion=acciones.SESION + 1)))


class Ventana(unittest.TestCase):
    def setUp(self):
        self.leer = memoria.leer_muestra
        memoria.leer_muestra = lambda: muestra([proceso(10), proceso(11, "b.exe")])
        self.raiz = tk.Tk()
        self.app = ramlight.Aplicacion(self.raiz)
        self.app.registrar = lambda texto: None
        self.raiz.update()

    def tearDown(self):
        memoria.leer_muestra = self.leer
        self.raiz.destroy()

    def test_un_error_inesperado_no_para_la_actualizacion(self):
        def falla():
            raise ValueError("dato raro")
        memoria.leer_muestra = falla
        antes = set(self.raiz.tk.call("after", "info"))
        self.app._ciclo()
        self.assertIn("dato raro", self.app.estado.cget("text"))
        self.assertGreater(len(set(self.raiz.tk.call("after", "info")) - antes), 0)

    def test_doble_clic_fuera_de_las_filas_no_navega(self):
        self.app.lista.focus("uso")
        self.app._doble_clic(type("E", (), {"x": 5, "y": 5})())  # cabecera
        self.assertEqual(self.app.claves, ())

    def test_minimizada_no_lee(self):
        llamadas = []
        self.app.actualizar = lambda: llamadas.append(1)
        self.raiz.iconify()
        self.raiz.update()
        self.app._ciclo()
        self.assertEqual(llamadas, [])


if __name__ == "__main__":
    unittest.main()
