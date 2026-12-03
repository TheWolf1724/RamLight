# RamLight

Mapa de anillos de la memoria RAM de Windows, con el manejo de Filelight: de un
vistazo, en qué se está usando cada parte de la memoria.

by TheWolf1724

![RamLight, vista general](docs/captura.png)

Las imágenes usan datos de ejemplo.

## Cómo funciona

Cada anillo es un nivel: el centro es lo que estás mirando y, hacia fuera, su
contenido repartido según lo que ocupa. Se entra en un sector con un clic y se
vuelve por el centro.

![Recorrido: de la vista general a las aplicaciones y vuelta](docs/recorrido.gif)

La lista y los anillos van enlazados: al señalar una fila se marca su sector.

![El navegador señalado en la lista y en los anillos](docs/resaltado.png)

El tema claro u oscuro sigue al de Windows.

![Tema claro](docs/claro.png)

Las actualizaciones se descargan desde la propia aplicación, con su progreso.

<img src="docs/actualizacion.png" alt="Ventana de descarga de una actualización" width="460">

## Instalación

Descarga `RamLight-x.y.z-instalador.exe` de la
[última publicación](https://github.com/TheWolf1724/RamLight/releases/latest) y
ejecútalo. Se instala para tu usuario, sin permisos de administrador, con acceso
en el menú Inicio y desinstalador. No necesita Python.

El instalador no está firmado: Windows puede mostrar un aviso de SmartScreen.
Requiere Windows 10 u 11 de 64 bits; probado en Windows 11. Para desinstalarlo,
ciérralo antes.

## Uso

A la izquierda, la lista de lo que hay en el nivel actual; a la derecha, los
anillos. Al pasar el ratón por una fila se señala su sector, y al pasarlo por un
sector se señala su fila.

| Acción | Cómo |
|---|---|
| Entrar en un grupo | Clic en su sector, o doble clic en la lista |
| Subir un nivel | Clic en el centro, botón Subir o Retroceso |
| Volver a la vista anterior | Botón Atrás o Alt + flecha izquierda |
| Ir al principio | Botón Vista general o Alt + Inicio |
| Refrescar los datos | Botón Refrescar o F5; automático cada 3 s |
| Menú (copiar, abrir ubicación, finalizar) | Botón derecho, tecla de menú o Mayús + F10 |
| Tema, refresco automático, actualizaciones | Menú de los tres puntos |

El tema sigue al color de Windows y cambia con él; en el menú se puede fijar
claro u oscuro. Las ventanas de RamLight (actualizaciones, confirmaciones y Acerca
de) se abren en el centro de la aplicación, en la pantalla donde esté.

## Qué muestra

- **En uso**: aplicaciones, servicios y procesos de Windows (cada svchost con el
  nombre de sus servicios), memoria comprimida, gráfica, NPU, núcleo y
  controladores, y lo compartido o sin atribuir.
- **Modificada**: pendiente de escribirse en disco.
- **En espera (caché)**: se libera en cuanto un programa la necesita.
- **Libre** y **Reservada por hardware**.

## Precisión

- Cada proceso cuenta su memoria privada en RAM, la misma base que la columna
  Memoria del Administrador de tareas. La compartida no se reparte entre procesos.
- Las cifras de gráfica y NPU son aproximadas: salen de los contadores de
  Windows, se limitan a lo que queda sin atribuir y se reparten en proporción.
- "Compartida y sin atribuir" se calcula por diferencia.
- "Ocupada" suma En uso, Modificada y Reservada por hardware.

## Finalizar procesos

Pide confirmación, con **Cancelar** seleccionado, y muestra la ruta del
ejecutable. Está desactivado para los procesos de otras sesiones de usuario, los
servicios y procesos de la sesión 0, los procesos esenciales de Windows y los
marcados como críticos.

## Actualizaciones

Al abrir, como mucho una vez al día (si falla, reintenta pasada una hora),
RamLight pregunta a GitHub por la última publicación. No envía datos tuyos ni usa
credenciales.

- Si encuentra una versión nueva, muestra un aviso en la ventana con
  **Actualizar**, **Ver novedades** y **Omitir por ahora** (24 horas).
- En el menú de los tres puntos puedes buscar en el momento (el resultado sale en
  una ventana propia) o desactivar la búsqueda al abrir.
- **Actualizar** enseña el progreso de la descarga, que se puede cancelar, y el
  paso de instalación. Al terminar, RamLight se cierra y vuelve a abrirse.

Solo instala si lo pides y si el tamaño y el SHA-256 de la descarga coinciden con
los publicados.

La huella protege la descarga frente a daños o cambios en el camino; como el
instalador no está firmado, la confianza última está en la cuenta que publica.

## Datos y errores

Instalado, RamLight guarda en `%LOCALAPPDATA%\RamLight` sus preferencias
(`preferencias.json`, `actualizaciones.json`), las descargas de actualizaciones y
el registro de fallos `ramlight.log`; al desinstalar se borran. Ejecutado desde el
código, esos ficheros quedan junto a él.

Los errores se muestran en la ventana y se apuntan en el registro, que puede
incluir rutas de tu equipo.

## Desarrollo

Python 3.12 (la versión con la que se prueba), sin dependencias para ejecutar.

    python ramlight.py
    python -m unittest test_ramlight test_actualizaciones

Generar el `.exe` y el instalador (necesita Inno Setup 6 y PyInstaller, con
`pip install -r requisitos-construccion.txt`):

    powershell -ExecutionPolicy Bypass -File construir.ps1

Publicar: sube `VERSION` en `ramlight.py`, haz commit y ejecuta
`publicar.ps1 -FicheroToken <ruta>`.

Versiones `MAYOR.MEDIO.PEQUEÑO`: 1.0.0 para cambios grandes, 0.1.0 para medios y
0.0.1 para pequeños.

Los iconos de la interfaz se regeneran con `python herramientas/iconos.py`
(necesita Pillow). Las imágenes de este README, con `python docs/capturas.py`.

## Licencia

Código bajo licencia [MIT](LICENSE). El icono es el de Filelight, de la comunidad
KDE (Breeze Icons, LGPL): ver [recursos/ICONO-LICENCIA.txt](recursos/ICONO-LICENCIA.txt).
RamLight no está afiliado con KDE.
