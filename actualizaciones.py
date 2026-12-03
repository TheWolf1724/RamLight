# R A M L I G H T  -  actualizaciones desde las releases de GitHub
# Autor: TheWolf1724
"""Mismo comportamiento que WolfReader.

Como mucho una vez al día, al abrir, pide a GitHub la última publicación (no se
envía ningún dato del usuario ni hace falta ninguna credencial). Solo instala si
el usuario lo pide y el tamaño y el SHA-256 que publica GitHub coinciden.
"""
import hashlib
import http.client
import json
import os
import re
import subprocess
import time
import urllib.error
import urllib.request
from dataclasses import dataclass

REPO = "TheWolf1724/RamLight"
API = f"https://api.github.com/repos/{REPO}/releases/latest"
PAGINAS = f"https://github.com/{REPO}/releases/"
PAGINA = PAGINAS + "latest"
INTERVALO = 24 * 3600
REINTENTO = 3600
TAMANO_MAXIMO = 200 * 1024 * 1024
RESPUESTA_MAXIMA = 1024 * 1024


class ErrorActualizacion(Exception):
    """Fallo con un mensaje que se puede enseñar al usuario."""


class Cancelada(ErrorActualizacion):
    """El usuario ha detenido la descarga."""


@dataclass
class Publicacion:
    version: str
    pagina: str
    url: str = None      # instalador; sin él solo se puede abrir la página
    tamano: int = 0
    sha256: str = None


def _numeros(version):
    hallado = re.fullmatch(r"v?(\d{1,6})\.(\d{1,6})\.(\d{1,6})", version or "")
    return tuple(map(int, hallado.groups())) if hallado else None


def es_nueva(candidata, instalada):
    nueva, actual = _numeros(candidata), _numeros(instalada)
    return bool(nueva and actual and nueva > actual)


def nombre_instalador(version):
    return f"RamLight-{version}-instalador.exe"


def interpretar(datos):
    """Publicacion a partir del JSON de GitHub, o None si no sirve."""
    if not isinstance(datos, dict) or datos.get("draft") or datos.get("prerelease"):
        return None
    numeros = _numeros(str(datos.get("tag_name", "")))
    if not numeros:
        return None
    version = ".".join(map(str, numeros))
    publicacion = Publicacion(version, PAGINA)
    for adjunto in datos.get("assets") or ():
        if not isinstance(adjunto, dict) or adjunto.get("name") != nombre_instalador(version):
            continue
        url = str(adjunto.get("browser_download_url", ""))
        huella = re.fullmatch(r"sha256:([0-9a-f]{64})", str(adjunto.get("digest", "")))
        tamano = adjunto.get("size")
        # Sin huella o desde otra dirección no se instala nunca.
        if (url.startswith(PAGINAS + "download/") and huella
                and isinstance(tamano, int) and 0 < tamano <= TAMANO_MAXIMO):
            publicacion.url, publicacion.sha256 = url, huella[1]
            publicacion.tamano = tamano
    return publicacion


class _SoloHttps(urllib.request.HTTPRedirectHandler):
    """Ningún salto intermedio de una redirección puede ir sin cifrar."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not newurl.startswith("https://"):
            raise ErrorActualizacion("La descarga ha dejado de ser segura (sin HTTPS).")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


_ABRIDOR = urllib.request.build_opener(_SoloHttps)


def _abrir(url, espera):
    peticion = urllib.request.Request(url, headers={
        "User-Agent": "RamLight", "Accept": "application/vnd.github+json, */*"})
    respuesta = _ABRIDOR.open(peticion, timeout=espera)  # nosemgrep
    # GitHub redirige a su almacén: la dirección final debe seguir cifrada.
    if not respuesta.geturl().startswith("https://"):
        respuesta.close()
        raise ErrorActualizacion("La descarga ha dejado de ser segura (sin HTTPS).")
    return respuesta


def consultar():
    """Última publicación, None si no hay ninguna. Lanza ErrorActualizacion."""
    try:
        with _abrir(API, 15) as respuesta:
            datos = json.loads(respuesta.read(RESPUESTA_MAXIMA))
    except urllib.error.HTTPError as error:
        if error.code == 404:  # todavía no hay publicaciones
            return None
        raise ErrorActualizacion(f"GitHub ha respondido {error.code}.") from error
    except (OSError, ValueError, http.client.HTTPException) as error:
        raise ErrorActualizacion("No se ha podido consultar GitHub.") from error
    return interpretar(datos)


def descargar(publicacion, carpeta, progreso=None, cancelar=None):
    """Descarga el instalador, lo verifica y devuelve su ruta.

    progreso(bytes_recibidos) se llama tras cada bloque; cancelar es un
    threading.Event que detiene la descarga.
    """
    if not publicacion.url:
        raise ErrorActualizacion("Esta versión no trae un instalador verificable.")
    destino = os.path.join(carpeta, nombre_instalador(publicacion.version))
    parcial = f"{destino}.{os.getpid()}.parte"  # uno por instancia
    try:
        os.makedirs(carpeta, exist_ok=True)
        for viejo in os.listdir(carpeta):  # solo instaladores propios anteriores
            if re.fullmatch(r"RamLight-[\d.]+-instalador\.exe(\.\d+)?(\.parte)?", viejo):
                try:
                    os.remove(os.path.join(carpeta, viejo))
                except OSError:
                    pass  # lo está usando otra instancia
        huella, recibido = hashlib.sha256(), 0
        with _abrir(publicacion.url, 30) as respuesta, open(parcial, "wb") as fichero:
            while bloque := respuesta.read(1 << 16):
                if cancelar is not None and cancelar.is_set():
                    break
                recibido += len(bloque)
                if recibido > publicacion.tamano:
                    break
                huella.update(bloque)
                fichero.write(bloque)
                if progreso is not None:
                    progreso(recibido)
        if cancelar is not None and cancelar.is_set():
            os.remove(parcial)
            raise Cancelada("Descarga cancelada.")
        if recibido != publicacion.tamano or huella.hexdigest() != publicacion.sha256:
            os.remove(parcial)
            raise ErrorActualizacion("La descarga no coincide con la publicada; "
                                     "no se instala.")
        os.replace(parcial, destino)
    except (OSError, http.client.HTTPException) as error:
        # Un corte a medias no deja el fichero incompleto.
        try:
            os.remove(parcial)
        except OSError:
            pass
        raise ErrorActualizacion("No se ha podido descargar la actualización.") from error
    return destino


def instalar(ruta, centro=None):
    """Lanza el instalador en modo silencioso; la aplicación debe cerrarse ya."""
    orden = [ruta, "/SILENT", "/SUPPRESSMSGBOXES", "/NORESTART",
             "/CLOSEAPPLICATIONS", "/NORESTARTAPPLICATIONS", "/RELANZAR"]
    if centro:  # dónde poner la ventana de progreso
        orden.append(f"/CENTRO={int(centro[0])},{int(centro[1])}")
    subprocess.Popen(orden,
                     # La aplicación que reabre el instalador es otra instancia:
                     # no debe heredar el entorno de PyInstaller de esta.
                     env={**os.environ, "PYINSTALLER_RESET_ENVIRONMENT": "1"})


class Estado:
    """Preferencias y última consulta, en un JSON del usuario."""

    def __init__(self, ruta, reloj=time.time):
        self.ruta, self.reloj = ruta, reloj
        self.datos = {}
        self._releer()

    def _releer(self):
        try:
            with open(self.ruta, encoding="utf-8") as fichero:
                leido = json.load(fichero)
            if isinstance(leido, dict):
                self.datos.update(leido)
        except (OSError, ValueError):
            pass

    def guardar(self, **cambios):
        self._releer()  # otra instancia puede haber guardado otra cosa
        self.datos.update(cambios)
        try:
            os.makedirs(os.path.dirname(self.ruta), exist_ok=True)
            with open(self.ruta, "w", encoding="utf-8") as fichero:
                json.dump(self.datos, fichero)
        except OSError:
            pass  # sin permiso de escritura solo se pierde la preferencia

    def _numero(self, clave):
        valor = self.datos.get(clave)
        return valor if isinstance(valor, (int, float)) else 0

    @property
    def activado(self):
        return self.datos.get("activado", True) is not False

    def toca(self):
        if not self.activado:
            return False
        intervalo = INTERVALO if self.datos.get("bien", True) else REINTENTO
        # Si el reloj ha ido hacia atrás (diferencia negativa) también toca.
        return not 0 <= self.reloj() - self._numero("ultima") < intervalo

    def anotar(self, bien):
        self.guardar(ultima=self.reloj(), bien=bien)

    def omitir(self):
        self.guardar(omitida_hasta=self.reloj() + INTERVALO)

    def omitida(self):
        return 0 < self._numero("omitida_hasta") - self.reloj() <= INTERVALO
