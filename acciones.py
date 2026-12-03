# R A M L I G H T  -  acciones sobre un proceso
# Autor: TheWolf1724
"""Localizar el ejecutable de un proceso y finalizarlo con protecciones."""
import ctypes
import os
import subprocess
from ctypes import wintypes as w

# Solo desde System32.
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True, winmode=0x800)
kernel32.GetWindowsDirectoryW.argtypes = [w.LPWSTR, w.UINT]
kernel32.OpenProcess.argtypes = [w.DWORD, w.BOOL, w.DWORD]
kernel32.OpenProcess.restype = w.HANDLE
kernel32.CloseHandle.argtypes = [w.HANDLE]
kernel32.TerminateProcess.argtypes = [w.HANDLE, w.UINT]
kernel32.GetProcessTimes.argtypes = [w.HANDLE] + [ctypes.POINTER(ctypes.c_ulonglong)] * 4
kernel32.IsProcessCritical.argtypes = [w.HANDLE, ctypes.POINTER(w.BOOL)]
kernel32.QueryFullProcessImageNameW.argtypes = [
    w.HANDLE, w.DWORD, w.LPWSTR, ctypes.POINTER(w.DWORD)]

kernel32.ProcessIdToSessionId.argtypes = [w.DWORD, ctypes.POINTER(w.DWORD)]


def _sesion_propia():
    sesion = w.DWORD()
    if not kernel32.ProcessIdToSessionId(os.getpid(), ctypes.byref(sesion)):
        raise ctypes.WinError(ctypes.get_last_error())
    return sesion.value


SESION = _sesion_propia()
TERMINAR = 0x0001
CONSULTAR = 0x1000

# Finalizarlos cuelga la sesión o reinicia el equipo.
PROTEGIDOS = {
    "system", "registry", "memory compression", "secure system", "smss.exe",
    "csrss.exe", "wininit.exe", "winlogon.exe", "services.exe", "lsass.exe",
    "lsaiso.exe", "svchost.exe", "fontdrvhost.exe", "dwm.exe", "logonui.exe",
    "sihost.exe", "userinit.exe",
}


def motivo_protegido(p):
    """Texto con la razón por la que no se puede finalizar, o None."""
    if p.pid == os.getpid():
        return "Es el propio RamLight."
    if p.pid <= 4 or p.sesion == 0:
        return "Es un proceso o servicio de Windows."
    if p.sesion != SESION:
        return "Es de otra sesión de usuario."
    if p.nombre.lower() in PROTEGIDOS:
        return "Es un proceso esencial de Windows."
    return None


def _creacion(h):
    tiempos = [ctypes.c_ulonglong() for _ in range(4)]
    if not kernel32.GetProcessTimes(h, *map(ctypes.byref, tiempos)):
        return None
    return tiempos[0].value


def es_critico(pid):
    h = kernel32.OpenProcess(CONSULTAR, False, pid)
    if not h:
        return False  # sin acceso: finalizar() tampoco podrá abrirlo
    try:
        critico = w.BOOL()
        return bool(kernel32.IsProcessCritical(h, ctypes.byref(critico))
                    and critico.value)
    finally:
        kernel32.CloseHandle(h)


def ruta_ejecutable(pid, creado=None):
    h = kernel32.OpenProcess(CONSULTAR, False, pid)
    if not h:
        return None
    try:
        if creado is not None and _creacion(h) != creado:
            return None  # el PID ya es de otro proceso
        buf = ctypes.create_unicode_buffer(32768)
        largo = w.DWORD(len(buf))
        if kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(largo)):
            return buf.value
        return None
    finally:
        kernel32.CloseHandle(h)


def abrir_ubicacion(ruta):
    # Ruta completa: sin ella Windows buscaría antes en la carpeta actual.
    # La carpeta de Windows se pide al sistema, no a una variable de entorno.
    carpeta = ctypes.create_unicode_buffer(260)
    if not kernel32.GetWindowsDirectoryW(carpeta, len(carpeta)):
        raise ctypes.WinError(ctypes.get_last_error())
    explorador = os.path.join(carpeta.value, "explorer.exe")
    # Sin intérprete de órdenes, y una ruta de Windows no admite comillas.
    subprocess.Popen(f'"{explorador}" /select,"{ruta}"')  # nosemgrep


def finalizar(p):
    """Finaliza el proceso. Lanza OSError con un mensaje legible si no puede."""
    motivo = motivo_protegido(p)
    if motivo:
        raise OSError(motivo)
    h = kernel32.OpenProcess(TERMINAR | CONSULTAR, False, p.pid)
    if not h:
        raise OSError("Windows no permite abrir este proceso (ya terminó o "
                      "requiere administrador).")
    try:
        creado = _creacion(h)
        if creado is None:
            raise OSError("No se pudo comprobar la identidad del proceso.")
        # Windows reutiliza los PID: la hora de creación confirma que es el mismo.
        if creado != p.creado:
            raise OSError("El proceso ya había terminado.")
        critico = w.BOOL()
        if not kernel32.IsProcessCritical(h, ctypes.byref(critico)) or critico.value:
            raise OSError("Windows lo marca como crítico.")
        if not kernel32.TerminateProcess(h, 1):
            raise OSError("Windows ha rechazado finalizar el proceso.")
    finally:
        kernel32.CloseHandle(h)
