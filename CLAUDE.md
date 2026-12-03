# RamLight

Autor: TheWolf1724. Visor de la RAM de Windows en anillos, al estilo de Filelight.
Python 3.12 y Tkinter, sin dependencias ni administrador.
Repositorio público: https://github.com/TheWolf1724/RamLight

Continuidad: antes de trabajar, leer `docs/memoria/MEMORY.md` (estado, peticiones,
publicación, pruebas y pendientes). No está en Git.

- Ejecutar: `python ramlight.py` o doble clic en `RamLight.pyw`.
- Probar: `python -m unittest test_ramlight test_actualizaciones` (sin red; lanza
  y finaliza un Python hijo propio).
- Versiones (decisión del usuario): `MAYOR.MEDIO.PEQUEÑO`; grande 1.0.0, medio 0.1.0,
  pequeño 0.0.1. Subir `VERSION` antes de cada publicación.
- Diseño: parecido a Filelight (lista a la izquierda con iconos, resaltado enlazado
  con el anillo, paleta Breeze). `tema.py` claro/oscuro; iconos propios generados por
  `herramientas/iconos.py` en `recursos/iconos/`.
- Icono del programa propio (anillos delante de un módulo de RAM, elegido por el
  usuario): `herramientas/icono.py` genera `recursos/ramlight.ico`.
- `memoria.py` lectura (NtQuerySystemInformation, PDH, SCM) y árbol; `anillos.py`
  geometría y color; `acciones.py` ubicación y finalizar; `actualizaciones.py`
  releases de GitHub; `dialogo.py` ventanas propias y centrado; `ramlight.py` ventana.
- Ventanas emergentes: usar `dialogo.Dialogo` o `dialogo.centrar`, nunca `messagebox`
  (salen en otra pantalla y no siguen el tema). En una confirmación, Cancelar va
  primero para que tenga el foco. Toda operación lenta muestra que está en marcha.
- `/CENTRO=x,y` coloca la ventana del instalador al actualizar, con las coordenadas
  tal como las da Tk (sin convertir a píxeles físicos).
- La descarga y el lanzamiento del instalador van en hilos; los hilos no tocan Tk
  (cola `resultados` y atributos que lee `_recoger`).
- Los contadores PDH se piden con su nombre en inglés (Windows está en es-ES).
- No relajar las protecciones de `acciones.py` (sesión 0, críticos, hora de creación)
  ni las de `actualizaciones.py` (HTTPS, dirección del repo, tamaño y SHA-256).
- Exe e instalador: `construir.ps1` (PyInstaller e Inno Setup, `instalador.iss`).
  La versión está en `VERSION` de `ramlight.py`. No cambiar el `AppId` del instalador.
- La app crea el mutex `TheWolf1724.RamLight` (`marcar_en_marcha`) para que el
  desinstalador no borre con ella abierta; el `.iss` usa `#define Mutex`. No usar
  `AppMutex`: rompería la actualización silenciosa.
- Publicar: `publicar.ps1 -FicheroToken <fichero temporal>`, solo si el usuario lo
  pide. La etiqueta es `vX.Y.Z` y el adjunto `RamLight-X.Y.Z-instalador.exe`: las
  aplicaciones instaladas dependen de esos nombres.
- Red: solo la consulta y descarga de actualizaciones. Datos en
  `%LOCALAPPDATA%\RamLight` (registro, `preferencias.json`, `actualizaciones.json` y
  descargas); desde el código fuente, junto a él.
- `_copias/` y `docs/memoria/` quedan fuera de Git. La rama local `historial-local`
  no se sube.
- Imágenes del README: `python docs/capturas.py` (Pillow). Usan datos de ejemplo
  inventados, nunca los del equipo; regenerarlas si cambia la interfaz.
- Probar el instalador: NUNCA instalar ni desinstalar con el `AppId` real si el usuario
  ya tiene RamLight instalado (comparten registro, accesos y datos); usar una copia
  del `.iss` con otro `AppId` y nombre. No cerrar procesos por nombre de imagen.
