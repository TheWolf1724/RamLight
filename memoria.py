# R A M L I G H T  -  lectura de la memoria física de Windows
# Autor: TheWolf1724
"""Mide en qué se usa la RAM y lo organiza como un árbol.

No necesita permisos de administrador: usa NtQuerySystemInformation para los
procesos, contadores PDH para las listas de memoria y el administrador de
servicios para saber qué hay dentro de cada svchost.
"""
import ctypes
import re
import unicodedata
from ctypes import wintypes as w
from dataclasses import dataclass, field

# Las DLL se cargan solo desde System32.
SOLO_SYSTEM32 = 0x800
ntdll = ctypes.WinDLL("ntdll", winmode=SOLO_SYSTEM32)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True, winmode=SOLO_SYSTEM32)
advapi32 = ctypes.WinDLL("advapi32", use_last_error=True, winmode=SOLO_SYSTEM32)
pdh = ctypes.WinDLL("pdh", winmode=SOLO_SYSTEM32)


@dataclass
class Proceso:
    pid: int
    nombre: str
    sesion: int
    creado: int
    privada: int      # conjunto de trabajo privado: RAM exclusiva del proceso
    trabajo: int      # conjunto de trabajo total, incluye lo compartido
    reservada: int    # memoria privada confirmada (en RAM o en el pagefile)
    servicios: tuple = ()


@dataclass
class Muestra:
    instalada: int
    visible: int
    contadores: dict
    procesos: list
    gpu_total: int = 0                           # RAM usada por la gráfica
    gpu_pid: dict = field(default_factory=dict)  # {pid: bytes}
    npu_total: int = 0                           # RAM usada por la NPU
    npu_pid: dict = field(default_factory=dict)


@dataclass
class Nodo:
    clave: str
    nombre: str
    bytes: int
    hijos: list = field(default_factory=list)
    detalle: str = ""
    tipo: str = "grupo"    # grupo, proceso, cache, libre, reservada, kernel
    proceso: Proceso = None


# ---------------------------------------------------------------- procesos

class UNICODE_STRING(ctypes.Structure):
    _fields_ = [("Length", w.USHORT), ("MaximumLength", w.USHORT),
                ("Buffer", ctypes.c_void_p)]


class SYSTEM_PROCESS_INFORMATION(ctypes.Structure):
    _fields_ = [
        ("NextEntryOffset", w.ULONG), ("NumberOfThreads", w.ULONG),
        ("WorkingSetPrivateSize", ctypes.c_longlong),
        ("HardFaultCount", w.ULONG), ("NumberOfThreadsHighWatermark", w.ULONG),
        ("CycleTime", ctypes.c_ulonglong), ("CreateTime", ctypes.c_longlong),
        ("UserTime", ctypes.c_longlong), ("KernelTime", ctypes.c_longlong),
        ("ImageName", UNICODE_STRING), ("BasePriority", w.LONG),
        ("UniqueProcessId", ctypes.c_void_p),
        ("InheritedFromUniqueProcessId", ctypes.c_void_p),
        ("HandleCount", w.ULONG), ("SessionId", w.ULONG),
        ("UniqueProcessKey", ctypes.c_void_p),
        ("PeakVirtualSize", ctypes.c_size_t), ("VirtualSize", ctypes.c_size_t),
        ("PageFaultCount", w.ULONG),
        ("PeakWorkingSetSize", ctypes.c_size_t),
        ("WorkingSetSize", ctypes.c_size_t),
        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
        ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
        ("PagefileUsage", ctypes.c_size_t),
        ("PeakPagefileUsage", ctypes.c_size_t),
        ("PrivatePageCount", ctypes.c_size_t),
    ]


ntdll.NtQuerySystemInformation.argtypes = [
    ctypes.c_int, ctypes.c_void_p, w.ULONG, ctypes.POINTER(w.ULONG)]
ntdll.NtQuerySystemInformation.restype = w.LONG


def leer_procesos():
    tam = 1 << 20
    for _ in range(8):
        buf = ctypes.create_string_buffer(tam)
        necesario = w.ULONG()
        estado = ntdll.NtQuerySystemInformation(5, buf, tam, ctypes.byref(necesario))
        if estado == 0:
            break
        if estado & 0xFFFFFFFF != 0xC0000004:  # STATUS_INFO_LENGTH_MISMATCH
            raise OSError(f"NtQuerySystemInformation: 0x{estado & 0xFFFFFFFF:08X}")
        tam = max(tam * 2, necesario.value + 65536)
    else:
        raise OSError("No se pudo obtener la lista de procesos")

    procesos, desplazamiento = [], 0
    while True:
        p = SYSTEM_PROCESS_INFORMATION.from_buffer(buf, desplazamiento)
        pid = p.UniqueProcessId or 0
        if pid:  # el PID 0 es el proceso inactivo
            nombre = (ctypes.wstring_at(p.ImageName.Buffer, p.ImageName.Length // 2)
                      if p.ImageName.Buffer else f"PID {pid}")
            procesos.append(Proceso(
                pid, nombre, p.SessionId, p.CreateTime, p.WorkingSetPrivateSize,
                p.WorkingSetSize, p.PrivatePageCount))
        if not p.NextEntryOffset:
            return procesos
        desplazamiento += p.NextEntryOffset


# ---------------------------------------------------------------- servicios

class SERVICE_STATUS_PROCESS(ctypes.Structure):
    _fields_ = [(n, w.DWORD) for n in (
        "type", "state", "controls", "win32exit", "specificexit",
        "checkpoint", "waithint", "pid", "flags")]


class ENUM_SERVICE_STATUS_PROCESS(ctypes.Structure):
    _fields_ = [("nombre", w.LPWSTR), ("visible", w.LPWSTR),
                ("estado", SERVICE_STATUS_PROCESS)]


advapi32.OpenSCManagerW.argtypes = [w.LPCWSTR, w.LPCWSTR, w.DWORD]
advapi32.OpenSCManagerW.restype = w.HANDLE
advapi32.EnumServicesStatusExW.argtypes = [
    w.HANDLE, ctypes.c_int, w.DWORD, w.DWORD, ctypes.c_void_p, w.DWORD,
    ctypes.POINTER(w.DWORD), ctypes.POINTER(w.DWORD), ctypes.POINTER(w.DWORD),
    w.LPCWSTR]
advapi32.CloseServiceHandle.argtypes = [w.HANDLE]


def leer_servicios():
    """Devuelve {pid: (nombres de servicio,)} de los servicios en marcha."""
    gestor = advapi32.OpenSCManagerW(None, None, 0x0004)  # enumerar
    if not gestor:
        return {}
    try:
        necesario, cuantos, reanudar = w.DWORD(), w.DWORD(), w.DWORD()
        por_pid = {}
        buf = ctypes.create_string_buffer(256 * 1024)
        while True:
            ok = advapi32.EnumServicesStatusExW(
                gestor, 0, 0x30, 0x1, buf, len(buf), ctypes.byref(necesario),
                ctypes.byref(cuantos), ctypes.byref(reanudar), None)
            if not ok and ctypes.get_last_error() != 234:  # ERROR_MORE_DATA
                break
            lista = (ENUM_SERVICE_STATUS_PROCESS * cuantos.value).from_buffer(buf)
            for s in lista:
                por_pid.setdefault(s.estado.pid, []).append(s.visible or s.nombre)
            # Sin avance no se insiste: evita un bucle sin fin.
            if ok or not cuantos.value:
                break
        return {pid: tuple(sorted(n)) for pid, n in por_pid.items()}
    finally:
        advapi32.CloseServiceHandle(gestor)


# ---------------------------------------------------------------- contadores

CONTADORES = {
    "libre": r"\Memory\Free & Zero Page List Bytes",
    "modificada": r"\Memory\Modified Page List Bytes",
    "espera_reserva": r"\Memory\Standby Cache Reserve Bytes",
    "espera_normal": r"\Memory\Standby Cache Normal Priority Bytes",
    "espera_nucleo": r"\Memory\Standby Cache Core Bytes",
    "pool_paginado": r"\Memory\Pool Paged Resident Bytes",
    "pool_no_paginado": r"\Memory\Pool Nonpaged Bytes",
    "codigo_sistema": r"\Memory\System Code Resident Bytes",
    "controladores": r"\Memory\System Driver Resident Bytes",
    "cache_sistema": r"\Memory\System Cache Resident Bytes",
}


class PDH_VALOR(ctypes.Structure):
    _fields_ = [("estado", w.DWORD), ("valor", ctypes.c_longlong)]


pdh.PdhOpenQueryW.argtypes = [w.LPCWSTR, ctypes.c_void_p, ctypes.POINTER(w.HANDLE)]
pdh.PdhAddEnglishCounterW.argtypes = [
    w.HANDLE, w.LPCWSTR, ctypes.c_void_p, ctypes.POINTER(w.HANDLE)]
pdh.PdhCollectQueryData.argtypes = [w.HANDLE]
pdh.PdhCloseQuery.argtypes = [w.HANDLE]
pdh.PdhGetFormattedCounterValue.argtypes = [
    w.HANDLE, w.DWORD, ctypes.c_void_p, ctypes.POINTER(PDH_VALOR)]


class PDH_ELEMENTO(ctypes.Structure):
    _fields_ = [("nombre", w.LPWSTR), ("dato", PDH_VALOR)]


pdh.PdhGetFormattedCounterArrayW.argtypes = [
    w.HANDLE, w.DWORD, ctypes.POINTER(w.DWORD), ctypes.POINTER(w.DWORD),
    ctypes.c_void_p]

# Opcionales: sin gráfica compatible simplemente no aparecen.
CONTADORES_GPU = {
    "adaptador": r"\GPU Adapter Memory(*)\Shared Usage",
    "proceso": r"\GPU Process Memory(*)\Shared Usage",
    "motores": r"\GPU Engine(*)\Running Time",
}


def repartir_adaptadores(adaptadores, procesos, motores):
    """Separa la memoria compartida de la gráfica de la de la NPU.

    Un adaptador con motores pero sin ninguno 3D solo calcula: es la NPU.
    """
    def luid(instancia):
        hallado = re.search(r"luid_0x[0-9a-f]+_0x[0-9a-f]+", instancia.lower())
        return hallado.group() if hallado else None

    tipos = {}
    for instancia, _ in motores:
        tipos.setdefault(luid(instancia), set()).add(
            instancia.lower().partition("engtype_")[2])
    npu = {clave for clave, t in tipos.items() if clave and "3d" not in t}

    totales, por_pid = [0, 0], [{}, {}]
    for instancia, valor in adaptadores:
        totales[luid(instancia) in npu] += valor
    for instancia, valor in procesos:
        pid = re.match(r"pid_(\d+)_", instancia.lower())
        if pid:
            destino = por_pid[luid(instancia) in npu]
            destino[int(pid[1])] = destino.get(int(pid[1]), 0) + valor
    return totales[0], por_pid[0], totales[1], por_pid[1]


class Contadores:
    def __init__(self):
        self.consulta = w.HANDLE()
        if pdh.PdhOpenQueryW(None, None, ctypes.byref(self.consulta)):
            raise OSError("No se pudieron abrir los contadores de rendimiento")
        self.manejadores = {}
        for clave, ruta in CONTADORES.items():
            h = w.HANDLE()
            if pdh.PdhAddEnglishCounterW(self.consulta, ruta, None, ctypes.byref(h)):
                pdh.PdhCloseQuery(self.consulta)
                raise OSError(f"Contador no disponible: {ruta}")
            self.manejadores[clave] = h
        self.gpu = {}
        for clave, ruta in CONTADORES_GPU.items():
            h = w.HANDLE()
            if not pdh.PdhAddEnglishCounterW(self.consulta, ruta, None, ctypes.byref(h)):
                self.gpu[clave] = h

    def _instancias(self, clave):
        """[(instancia, bytes)] de un contador con comodín; vacío si no hay."""
        h = self.gpu.get(clave)
        if h is None:
            return []
        tam, cuantos = w.DWORD(), w.DWORD()
        for _ in range(3):  # las instancias pueden cambiar entre llamadas
            buf = ctypes.create_string_buffer(tam.value) if tam.value else None
            estado = pdh.PdhGetFormattedCounterArrayW(
                h, 0x400, ctypes.byref(tam), ctypes.byref(cuantos), buf)
            if estado == 0 and buf is not None:
                lista = (PDH_ELEMENTO * cuantos.value).from_buffer(buf)
                return [(e.nombre, e.dato.valor) for e in lista
                        if e.dato.estado in (0, 1)]
            if estado & 0xFFFFFFFF != 0x800007D2:  # PDH_MORE_DATA
                break
        return []

    def leer_gpu(self):
        """(total GPU, {pid: bytes}, total NPU, {pid: bytes}). Después de leer()."""
        return repartir_adaptadores(*map(self._instancias,
                                         ("adaptador", "proceso", "motores")))

    def leer(self):
        if pdh.PdhCollectQueryData(self.consulta):
            raise OSError("No se pudieron leer los contadores de rendimiento")
        valores = {}
        for clave, h in self.manejadores.items():
            v = PDH_VALOR()
            # PDH_FMT_LARGE
            if pdh.PdhGetFormattedCounterValue(h, 0x400, None, ctypes.byref(v)):
                raise OSError(f"Contador sin datos: {CONTADORES[clave]}")
            valores[clave] = v.valor
        return valores


class MEMORYSTATUSEX(ctypes.Structure):
    _fields_ = [("dwLength", w.DWORD), ("dwMemoryLoad", w.DWORD)] + [
        (n, ctypes.c_ulonglong) for n in (
            "total", "disponible", "total_pagina", "disp_pagina",
            "total_virtual", "disp_virtual", "disp_extendida")]


def leer_totales():
    """(RAM instalada, RAM que ve Windows) en bytes."""
    estado = MEMORYSTATUSEX(dwLength=ctypes.sizeof(MEMORYSTATUSEX))
    if not kernel32.GlobalMemoryStatusEx(ctypes.byref(estado)):
        raise ctypes.WinError(ctypes.get_last_error())
    kib = ctypes.c_ulonglong()
    if not kernel32.GetPhysicallyInstalledSystemMemory(ctypes.byref(kib)):
        return estado.total, estado.total
    return kib.value * 1024, estado.total


_contadores = None


def leer_muestra():
    global _contadores
    if _contadores is None:
        _contadores = Contadores()
    instalada, visible = leer_totales()
    procesos = leer_procesos()
    servicios = leer_servicios()
    for p in procesos:
        p.servicios = servicios.get(p.pid, ())
    valores = _contadores.leer()
    return Muestra(instalada, visible, valores, procesos, *_contadores.leer_gpu())


# ---------------------------------------------------------------- árbol

def formato(b):
    for unidad, divisor in (("GB", 1 << 30), ("MB", 1 << 20), ("KB", 1 << 10)):
        if b >= divisor:
            return f"{b / divisor:.2f} {unidad}".replace(".", ",")
    return f"{b} B"


def limpiar(texto):
    """Quita caracteres de control e invisibles que pueden disfrazar un nombre."""
    return "".join(c for c in texto if unicodedata.category(c)[0] != "C") or "?"


def porcentaje(fraccion):
    return f"{fraccion * 100:.1f} %".replace(".", ",")


def _grupo(clave, nombre, hijos, detalle="", tipo="grupo", ordenar=True):
    hijos = [h for h in hijos if h.bytes > 0]
    if ordenar:
        hijos.sort(key=lambda n: -n.bytes)
    return Nodo(clave, nombre, sum(h.bytes for h in hijos), hijos, detalle, tipo)


def _hoja_proceso(p):
    detalle = (f"PID {p.pid}. Privada en RAM: {formato(p.privada)}. "
               f"Con compartida: {formato(p.trabajo)}. "
               f"Confirmada: {formato(p.reservada)}.")
    nombre = f"{limpiar(p.nombre)} ({p.pid})"
    if p.servicios:
        servicios = limpiar(", ".join(p.servicios))
        nombre = f"{servicios} ({p.pid})"
        detalle += f" Servicios: {servicios}."
    return Nodo(f"pid:{p.pid}:{p.creado}", nombre, p.privada,
                detalle=detalle, tipo="proceso", proceso=p)


def _por_nombre(prefijo, procesos):
    grupos = {}
    for p in procesos:
        grupos.setdefault(limpiar(p.nombre).lower(), []).append(p)
    nodos = []
    for clave, lista in grupos.items():
        hojas = [_hoja_proceso(p) for p in lista]
        if len(hojas) == 1:
            hoja = hojas[0]
            if not lista[0].servicios:
                hoja.nombre = limpiar(lista[0].nombre)
            nodos.append(hoja)
        else:
            nodos.append(_grupo(f"{prefijo}:{clave}", limpiar(lista[0].nombre), hojas,
                                f"{len(hojas)} procesos con el mismo nombre."))
    return nodos


def _acelerador(m, clave, nombre, medido, usos, disponible):
    """Memoria de la gráfica o la NPU, limitada a lo que queda sin atribuir."""
    total = min(medido, disponible)
    if total <= 0:
        return Nodo(clave, nombre, 0)
    # La suma por proceso cuenta dos veces lo compartido: se escala al total real.
    factor = total / max(sum(usos.values()), medido)
    por_pid = {p.pid: p for p in m.procesos}
    hojas = []
    for pid, valor in usos.items():
        p = por_pid.get(pid)
        parte = int(valor * factor)
        if p and parte >= 1 << 20:
            hojas.append(Nodo(
                f"{clave}:{pid}:{p.creado}", f"{limpiar(p.nombre)} ({pid})", parte,
                detalle=f"PID {pid}. Parte estimada: {formato(parte)}. "
                        f"Contador del proceso: {formato(valor)}.",
                tipo="proceso", proceso=p))
    resto = total - sum(h.bytes for h in hojas)
    if resto > 0:
        hojas.append(Nodo(f"{clave}:resto", "Sin proceso concreto", resto,
                          tipo="kernel", detalle="No asignada a un proceso concreto."))
    return _grupo(clave, nombre, hojas,
                  "RAM compartida que usa este procesador. Cifra aproximada.")


def construir_arbol(m):
    c = m.contadores
    espera = c["espera_reserva"] + c["espera_normal"] + c["espera_nucleo"]
    en_uso = max(0, m.visible - espera - c["libre"] - c["modificada"])

    # El de Windows es de la sesión 0; un programa puede imitar el nombre.
    compresion = [p for p in m.procesos
                  if p.nombre == "Memory Compression" and p.sesion == 0]
    resto = [p for p in m.procesos if p not in compresion]
    apps = _grupo("apps", "Aplicaciones", _por_nombre(
        "apps", [p for p in resto if p.sesion != 0]),
        "Procesos de tu sesión. Memoria privada de cada uno.")
    sistema = _grupo("sistema", "Servicios y sistema", _por_nombre(
        "sistema", [p for p in resto if p.sesion == 0]),
        "Servicios y procesos de Windows (sesión 0).")
    comprimida = Nodo(
        "comprimida", "Memoria comprimida",
        sum(p.trabajo for p in compresion),
        detalle="Páginas que Windows comprime en RAM en lugar de llevarlas a disco.",
        tipo="kernel")
    nucleo = _grupo("nucleo", "Núcleo y controladores", [
        Nodo(clave, nombre, c[clave], detalle=detalle, tipo="kernel")
        for clave, nombre, detalle in (
            ("pool_no_paginado", "Pool no paginado",
             "Memoria del núcleo y de controladores que nunca sale de la RAM."),
            ("pool_paginado", "Pool paginado",
             "Memoria del núcleo que podría pasar al disco."),
            ("cache_sistema", "Caché del sistema activa",
             "Parte de la caché de archivos que está en uso ahora."),
            ("codigo_sistema", "Código del sistema", "Código del núcleo en RAM."),
            ("controladores", "Controladores", "Código de controladores en RAM."))],
        tipo="kernel")

    conocido = apps.bytes + sistema.bytes + comprimida.bytes + nucleo.bytes
    grafica = _acelerador(m, "grafica", "Gráfica (compartida)", m.gpu_total,
                          m.gpu_pid, max(0, en_uso - conocido))
    npu = _acelerador(m, "npu", "NPU (compartida)", m.npu_total, m.npu_pid,
                      max(0, en_uso - conocido - grafica.bytes))
    otros = Nodo(
        "compartida", "Compartida y sin atribuir",
        max(0, en_uso - conocido - grafica.bytes - npu.bytes),
        detalle="Bibliotecas y memoria compartida entre procesos, tablas de "
                "páginas y memoria bloqueada por controladores. Se calcula "
                "por diferencia.", tipo="kernel")

    ramas = [
        _grupo("uso", "En uso",
               [apps, sistema, comprimida, grafica, npu, nucleo, otros],
               "Memoria ocupada ahora mismo.", ordenar=False),
        Nodo("modificada", "Modificada", c["modificada"],
             detalle="Pendiente de escribirse en disco antes de poder reutilizarse.",
             tipo="cache"),
        _grupo("espera", "En espera (caché)", [
            Nodo("espera_normal", "Prioridad normal", c["espera_normal"], tipo="cache",
                 detalle="Datos recientes guardados por si se vuelven a pedir."),
            Nodo("espera_reserva", "Reserva", c["espera_reserva"], tipo="cache",
                 detalle="Caché de baja prioridad, la primera en liberarse."),
            Nodo("espera_nucleo", "Núcleo", c["espera_nucleo"], tipo="cache",
                 detalle="Caché de alta prioridad.")],
            "Caché que se libera al instante si un programa la necesita.", "cache"),
        Nodo("libre", "Libre", c["libre"], detalle="Sin usar.", tipo="libre"),
        Nodo("reservada", "Reservada por hardware",
             max(0, m.instalada - m.visible),
             detalle="Apartada por la BIOS o la gráfica integrada; Windows no la ve.",
             tipo="reservada"),
    ]
    ramas = [r for r in ramas if r.bytes > 0]
    # El orden de las categorías es fijo para que el dibujo no salte al actualizar.
    return Nodo("raiz", "RAM instalada", sum(r.bytes for r in ramas), ramas,
                "Toda la memoria física del equipo.")


def ocupada(raiz):
    """Bytes de la RAM instalada que no están libres ni disponibles como caché."""
    return sum(n.bytes for n in raiz.hijos
               if n.clave in ("uso", "modificada", "reservada"))


def buscar_camino(raiz, claves):
    """Recorre las claves desde la raíz y devuelve los nodos que siguen existiendo."""
    camino = [raiz]
    for clave in claves:
        for hijo in camino[-1].hijos:
            if hijo.clave == clave:
                camino.append(hijo)
                break
        else:
            break
    return camino
