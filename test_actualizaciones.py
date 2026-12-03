# R A M L I G H T  -  pruebas de las actualizaciones (sin red)
# Autor: TheWolf1724
import hashlib
import http.client
import io
import os
import tempfile
import threading
import tkinter as tk
import unittest
import urllib.error
from unittest import mock

import actualizaciones as act
import memoria
import ramlight
from test_ramlight import muestra, proceso

CUERPO = b"instalador de prueba" * 1000
HUELLA = hashlib.sha256(CUERPO).hexdigest()


def release(version="1.2.0", **cambios):
    adjunto = {"name": act.nombre_instalador(version), "size": len(CUERPO),
               "digest": "sha256:" + HUELLA,
               "browser_download_url": f"{act.PAGINAS}download/v{version}/x.exe"}
    adjunto.update(cambios)
    return {"tag_name": "v" + version, "assets": [adjunto]}


class Respuesta(io.BytesIO):
    def geturl(self):
        return "https://ejemplo/x"


class Interpretar(unittest.TestCase):
    def test_version_nueva(self):
        self.assertTrue(act.es_nueva("1.10.0", "1.9.9"))
        for otra in ("1.0.0", "0.9.0", "2.0", "x", "", None):
            self.assertFalse(act.es_nueva(otra, "1.0.0"), otra)

    def test_publicacion_valida(self):
        p = act.interpretar(release())
        self.assertEqual((p.version, p.sha256, p.tamano), ("1.2.0", HUELLA, len(CUERPO)))

    def test_sin_instalador_verificable(self):
        for cambios in ({"digest": None}, {"digest": "md5:abc"}, {"size": 0},
                        {"size": act.TAMANO_MAXIMO + 1}, {"name": "otro.exe"},
                        {"browser_download_url": "https://ejemplo.com/x.exe"},
                        {"browser_download_url": "https://github.com/otro/repo/releases/download/x"}):
            self.assertIsNone(act.interpretar(release(**cambios)).url, cambios)

    def test_no_sirven(self):
        for datos in (None, [], {}, {"tag_name": "ultima"}, release() | {"draft": True},
                      release() | {"prerelease": True}):
            self.assertIsNone(act.interpretar(datos), datos)

    def test_sin_publicaciones_no_es_error(self):
        error = urllib.error.HTTPError(act.API, 404, "no", {}, None)
        with mock.patch.object(act, "_abrir", side_effect=error):
            self.assertIsNone(act.consultar())

    def test_errores_de_consulta(self):
        for efecto in (urllib.error.HTTPError(act.API, 403, "no", {}, None), OSError()):
            with mock.patch.object(act, "_abrir", side_effect=efecto):
                with self.assertRaises(act.ErrorActualizacion):
                    act.consultar()
        with mock.patch.object(act, "_abrir", return_value=Respuesta(b"<html>")):
            with self.assertRaises(act.ErrorActualizacion):
                act.consultar()

    def test_rechaza_redireccion_sin_cifrar(self):
        falsa = mock.Mock(geturl=lambda: "http://ejemplo/x")
        with mock.patch.object(act._ABRIDOR, "open", return_value=falsa):
            with self.assertRaises(act.ErrorActualizacion):
                act._abrir(act.API, 1)

    def test_rechaza_un_salto_intermedio_sin_cifrar(self):
        peticion = act.urllib.request.Request(act.API)
        with self.assertRaises(act.ErrorActualizacion):
            act._SoloHttps().redirect_request(peticion, None, 302, "", {}, "http://x/y")
        siguiente = act._SoloHttps().redirect_request(
            peticion, None, 302, "", {}, "https://x/y")
        self.assertEqual("https://x/y", siguiente.full_url)


class Descargar(unittest.TestCase):
    def setUp(self):
        self.temporal = tempfile.TemporaryDirectory()
        self.carpeta = self.temporal.name

    def tearDown(self):
        self.temporal.cleanup()

    def bajar(self, cuerpo):
        with mock.patch.object(act, "_abrir", return_value=Respuesta(cuerpo)):
            return act.descargar(act.interpretar(release()), self.carpeta)

    def test_correcta_y_limpia_solo_lo_propio(self):
        for nombre in ("RamLight-1.0.0-instalador.exe", "ajeno.txt"):
            open(os.path.join(self.carpeta, nombre), "w").close()
        ruta = self.bajar(CUERPO)
        self.assertEqual(sorted(os.listdir(self.carpeta)),
                         ["RamLight-1.2.0-instalador.exe", "ajeno.txt"])
        with open(ruta, "rb") as f:
            self.assertEqual(f.read(), CUERPO)

    def test_alterada_corta_o_larga_no_deja_nada(self):
        for cuerpo in (b"X" + CUERPO[1:], CUERPO[:-1], CUERPO + b"x", b""):
            with self.assertRaises(act.ErrorActualizacion):
                self.bajar(cuerpo)
            self.assertEqual(os.listdir(self.carpeta), [])


    def test_corte_a_medias_no_deja_nada(self):
        for fallo in (http.client.IncompleteRead(b""), TimeoutError()):
            respuesta = Respuesta(CUERPO)
            respuesta.read = mock.Mock(side_effect=[CUERPO[:100], fallo])
            with mock.patch.object(act, "_abrir", return_value=respuesta):
                with self.assertRaises(act.ErrorActualizacion):
                    act.descargar(act.interpretar(release()), self.carpeta)
            self.assertEqual(os.listdir(self.carpeta), [])


class Progreso(unittest.TestCase):
    setUp, tearDown = Descargar.setUp, Descargar.tearDown

    def test_progreso_y_cancelar_a_medias(self):
        vistos, cancelar = [], threading.Event()

        def anotar(recibido):
            vistos.append(recibido)
            cancelar.set()

        respuesta = Respuesta(CUERPO)
        respuesta.read = mock.Mock(side_effect=[CUERPO[:100], CUERPO[100:], b""])
        with mock.patch.object(act, "_abrir", return_value=respuesta):
            with self.assertRaises(act.Cancelada):
                act.descargar(act.interpretar(release()), self.carpeta, anotar, cancelar)
        self.assertEqual([100], vistos)
        self.assertEqual([], os.listdir(self.carpeta))


class DosInstancias(unittest.TestCase):
    setUp, tearDown = Descargar.setUp, Descargar.tearDown

    def test_un_instalador_en_uso_no_impide_descargar(self):
        open(os.path.join(self.carpeta, "RamLight-1.0.0-instalador.exe"), "w").close()
        with mock.patch.object(act.os, "remove", side_effect=PermissionError), \
                mock.patch.object(act, "_abrir", return_value=Respuesta(CUERPO)):
            ruta = act.descargar(act.interpretar(release()), self.carpeta)
        self.assertTrue(os.path.exists(ruta))

    def test_no_se_pisan_las_preferencias(self):
        ruta = os.path.join(self.carpeta, "a.json")
        primera, segunda = act.Estado(ruta), act.Estado(ruta)
        primera.guardar(activado=False)
        segunda.omitir()
        self.assertFalse(act.Estado(ruta).activado)
        self.assertTrue(act.Estado(ruta).omitida())


class Instalar(unittest.TestCase):
    def test_orden_y_entorno(self):
        with mock.patch.object(act.subprocess, "Popen") as popen:
            act.instalar("x.exe")
        self.assertIn("/RELANZAR", popen.call_args.args[0])
        self.assertEqual(popen.call_args.kwargs["env"]["PYINSTALLER_RESET_ENVIRONMENT"], "1")

    def test_posicion_de_la_ventana_del_instalador(self):
        with mock.patch.object(act.subprocess, "Popen") as popen:
            act.instalar("x.exe", (-700, 300))
        self.assertIn("/CENTRO=-700,300", popen.call_args.args[0])


class Preferencias(unittest.TestCase):
    def setUp(self):
        self.temporal = tempfile.TemporaryDirectory()
        self.ruta = os.path.join(self.temporal.name, "sub", "a.json")
        self.ahora = 1_000_000.0

    def tearDown(self):
        self.temporal.cleanup()

    def estado(self):
        return act.Estado(self.ruta, lambda: self.ahora)

    def test_una_vez_al_dia_y_reintento_tras_fallo(self):
        e = self.estado()
        self.assertTrue(e.toca())
        e.anotar(True)
        self.ahora += act.INTERVALO - 1
        self.assertFalse(self.estado().toca())
        self.ahora += 2
        self.assertTrue(self.estado().toca())
        e.anotar(False)
        self.ahora += act.REINTENTO + 1
        self.assertTrue(e.toca())
        e.anotar(True)
        self.ahora -= 50
        self.assertTrue(e.toca())

    def test_omitir_y_desactivar(self):
        e = self.estado()
        e.omitir()
        self.assertTrue(self.estado().omitida())
        self.ahora += act.INTERVALO + 1
        self.assertFalse(e.omitida())
        e.guardar(activado=False)
        self.assertFalse(self.estado().toca())

    def test_fichero_estropeado(self):
        os.makedirs(os.path.dirname(self.ruta))
        for texto in ("{", "[1]", '{"ultima": "ayer", "omitida_hasta": "x"}'):
            with open(self.ruta, "w") as f:
                f.write(texto)
            self.assertTrue(self.estado().toca())
            self.assertFalse(self.estado().omitida())


class Aviso(unittest.TestCase):
    def setUp(self):
        self.temporal = tempfile.TemporaryDirectory()
        self.leer = memoria.leer_muestra
        memoria.leer_muestra = lambda: muestra([proceso(10)])
        self.raiz = tk.Tk()
        self.app = ramlight.Aplicacion(self.raiz)
        self.app.registrar = lambda texto: None
        self.estado = act.Estado(os.path.join(self.temporal.name, "a.json"))

    def tearDown(self):
        memoria.leer_muestra = self.leer
        self.raiz.destroy()
        self.temporal.cleanup()

    def esperar(self, condicion):
        for _ in range(100):
            self.raiz.update()
            if condicion():
                return
            self.raiz.after(30)
        self.fail("no ha llegado el resultado")

    def visible(self):
        self.raiz.update()
        return bool(self.app.aviso.winfo_manager())

    def test_avisa_omite_y_la_busqueda_manual_vuelve_a_avisar(self):
        with mock.patch.object(act, "consultar", return_value=act.interpretar(release("9.0.0"))):
            self.app.activar_actualizaciones(self.estado)
            self.esperar(self.visible)
            self.assertIn("9.0.0", self.app.aviso_texto.cget("text"))
            self.app.omitir_version()
            self.assertFalse(self.visible())
            self.app.buscar_actualizaciones(manual=True)
            self.esperar(lambda: not self.app.consultando)
        self.assertIn("9.0.0", self.titulo())
        self.assertFalse(self.visible())  # solo la ventana, no ventana y franja

    def test_una_version_retirada_deja_de_anunciarse(self):
        self.app.publicacion = act.interpretar(release("9.0.0"))
        self.app.activar_actualizaciones(self.estado, comprobar=False)
        with mock.patch.object(act, "consultar", return_value=None):
            self.app.buscar_actualizaciones(manual=True)
            self.esperar(lambda: not self.app.consultando)
        self.app.cerrar_dialogo()
        self.assertFalse(self.visible())

    def test_al_dia_no_avisa(self):
        with mock.patch.object(act, "consultar", return_value=None):
            self.app.activar_actualizaciones(self.estado)
            self.esperar(lambda: not self.app.consultando)
        self.assertFalse(self.visible())
        self.assertFalse(self.estado.toca())

    def titulo(self):
        return self.app.dialogo.titulo.cget("text")

    def botones(self):
        return [b.cget("text") for b in self.app.dialogo.botones.winfo_children()]

    def preparar(self):
        self.app.publicacion = act.interpretar(release("9.0.0"))
        self.app.activar_actualizaciones(self.estado, comprobar=False)
        congelada = mock.patch.object(ramlight.sys, "frozen", True, create=True)
        congelada.start()
        self.addCleanup(congelada.stop)

    def test_la_busqueda_manual_se_ve_mientras_dura(self):
        seguir = threading.Event()
        self.app.activar_actualizaciones(self.estado, comprobar=False)
        with mock.patch.object(act, "consultar", side_effect=lambda: seguir.wait(5) and None):
            self.app.buscar_actualizaciones(manual=True)
            self.raiz.update()
            self.assertIn("Buscando", self.titulo())
            self.assertTrue(self.app.dialogo.barra.winfo_manager())
            seguir.set()
            self.esperar(lambda: not self.app.consultando)
        self.assertIn("al día", self.titulo())
        self.assertFalse(self.app.dialogo.barra.winfo_manager())

    def test_fallo_al_buscar_ofrece_reintentar(self):
        self.app.activar_actualizaciones(self.estado, comprobar=False)
        error = act.ErrorActualizacion("sin red")
        with mock.patch.object(act, "consultar", side_effect=error):
            self.app.buscar_actualizaciones(manual=True)
            self.esperar(lambda: not self.app.consultando)
        self.assertEqual("sin red", self.app.dialogo.detalle.cget("text"))
        self.assertIn("Reintentar", self.botones())

    def test_progreso_e_instalador_fuera_del_hilo_de_la_ventana(self):
        self.preparar()
        seguir, hilos = threading.Event(), []

        def descarga(publicacion, carpeta, progreso, cancelar):
            progreso(publicacion.tamano // 2)
            seguir.wait(5)
            return "instalador.exe"

        def instalar(ruta, centro):
            hilos.append(threading.current_thread())

        with mock.patch.object(act, "descargar", side_effect=descarga), \
                mock.patch.object(act, "instalar", side_effect=instalar), \
                mock.patch.object(self.app.tk, "destroy") as cerrar:
            self.app.actualizar_programa()
            self.esperar(lambda: float(self.app.dialogo.barra.cget("value")) > 40
                         and self.app.dialogo.cifras.winfo_manager())
            self.assertIn("50 %", self.app.dialogo.cifras.cget("text"))
            seguir.set()
            self.esperar(lambda: cerrar.called)
        self.assertIsNot(threading.main_thread(), hilos[0])
        self.assertIn("Instalando", self.titulo())
        self.app.cerrar_dialogo()  # ya no se puede cerrar
        self.assertIsNotNone(self.app.dialogo)

    def test_minimizada_no_manda_posicion_al_instalador(self):
        self.preparar()
        with mock.patch.object(act, "descargar", return_value="x.exe"),                 mock.patch.object(act, "instalar") as instalar,                 mock.patch.object(self.app.tk, "state", return_value="iconic"),                 mock.patch.object(self.app.tk, "destroy") as cerrar:
            self.app.actualizar_programa()
            self.esperar(lambda: cerrar.called)
        instalar.assert_called_once_with("x.exe", None)

    def test_cancelar_no_instala(self):
        self.preparar()

        def descarga(publicacion, carpeta, progreso, cancelar):
            cancelar.wait(5)
            raise act.Cancelada("Descarga cancelada.")

        with mock.patch.object(act, "descargar", side_effect=descarga), \
                mock.patch.object(act, "instalar") as instalar:
            self.app.actualizar_programa()
            self.app.cerrar_dialogo()
            self.esperar(lambda: not self.app.descargando)
        instalar.assert_not_called()
        self.assertIsNone(self.app.dialogo)
        self.assertTrue(self.visible())  # el aviso vuelve para reintentarlo

    def test_buscar_justo_despues_de_cancelar(self):
        self.preparar()
        soltar = threading.Event()

        def descarga(publicacion, carpeta, progreso, cancelar):
            soltar.wait(5)  # red parada: tarda en enterarse
            raise act.Cancelada("Descarga cancelada.")

        with mock.patch.object(act, "descargar", side_effect=descarga),                 mock.patch.object(act, "consultar", return_value=None) as consultar:
            self.app.actualizar_programa()
            self.app.cerrar_dialogo()
            self.app.buscar_actualizaciones(manual=True)
            self.assertIn("Cancelando", self.titulo())
            consultar.assert_not_called()
            soltar.set()
            self.esperar(lambda: not self.app.descargando and not self.app.consultando)
        self.assertIn("al día", self.titulo())

    def test_fallo_al_descargar_no_cierra_la_aplicacion(self):
        self.preparar()
        error = act.ErrorActualizacion("no coincide")
        with mock.patch.object(act, "descargar", side_effect=error), \
                mock.patch.object(act, "instalar") as instalar:
            self.app.actualizar_programa()
            self.esperar(lambda: not self.app.descargando)
        instalar.assert_not_called()
        self.assertEqual("no coincide", self.app.dialogo.detalle.cget("text"))
        self.assertIn("Reintentar", self.botones())


if __name__ == "__main__":
    unittest.main()
