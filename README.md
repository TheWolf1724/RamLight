# RamLight

Mapa de anillos de la memoria RAM de Windows, con el manejo de Filelight: de un
vistazo, en qué se está usando cada parte de la memoria.

by TheWolf1724

![RamLight con datos de ejemplo](docs/captura.png)

## Instalación

Descarga `RamLight-x.y.z-instalador.exe` de la
[última publicación](https://github.com/TheWolf1724/RamLight/releases/latest) y
ejecútalo. Se instala para tu usuario, sin permisos de administrador, con acceso
en el menú Inicio y desinstalador. No necesita Python.

El instalador no está firmado: Windows puede mostrar un aviso de SmartScreen.
Requiere Windows de 64 bits; probado en Windows 11.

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
claro u oscuro. Los cuadros de confirmación son los de Windows.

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

Pide confirmación y muestra la ruta del ejecutable. Está desactivado para los
procesos de otras sesiones de usuario, los servicios y procesos de la sesión 0,
los procesos esenciales de Windows y los marcados como críticos.

## Actualizaciones

Al abrir, como mucho una vez al día, RamLight pregunta a GitHub por la última
publicación. No envía datos tuyos ni usa credenciales. Si hay una versión nueva
muestra un aviso en la ventana. **Actualizar** abre una ventana con el progreso de
la descarga, que se puede cancelar, y el paso de instalación; al terminar,
RamLight se cierra y vuelve a abrirse. Solo instala si lo pides y si el tamaño y el SHA-256 de la descarga
coinciden con los publicados. En el menú de los tres puntos puedes buscar en el
momento (el resultado sale en esa ventana, con **Actualizar**, **Ver novedades** y
**Omitir por ahora**) o desactivar la búsqueda al abrir.

La huella protege la descarga frente a daños o cambios en el camino; como el
instalador no está firmado, la confianza última está en la cuenta que publica.

## Errores

Se muestran en la ventana y se apuntan en `%LOCALAPPDATA%\RamLight\ramlight.log`
(junto al código si se ejecuta desde él). El registro puede incluir rutas de tu
equipo.

## Desarrollo

Python 3.10 o posterior, sin dependencias para ejecutar.

    python ramlight.py
    python -m unittest test_ramlight test_actualizaciones

Generar el `.exe` y el instalador (necesita PyInstaller e Inno Setup 6):

    powershell -ExecutionPolicy Bypass -File construir.ps1

Publicar: sube `VERSION` en `ramlight.py`, haz commit y ejecuta
`publicar.ps1 -FicheroToken <ruta>`.

Versiones `MAYOR.MEDIO.PEQUEÑO`: 1.0.0 para cambios grandes, 0.1.0 para medios y
0.0.1 para pequeños.

Los iconos de la interfaz se regeneran con `python herramientas/iconos.py`
(necesita Pillow).

## Licencia

Código bajo licencia [MIT](LICENSE). El icono es el de Filelight, de la comunidad
KDE (Breeze Icons, LGPL): ver [recursos/ICONO-LICENCIA.txt](recursos/ICONO-LICENCIA.txt).
RamLight no está afiliado con KDE.
