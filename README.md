# NBT Safe Installer · Laboratorio offline

**Solo simulación y análisis local. NO-GO para instalar en un vehículo.** Este proyecto no instala Apple CarPlay, no abre SSH y no se comunica con una unidad BMW. No conectes el vehículo para usarlo.

**English** · Offline test lab for classic BMW NBT. It checks two pinned ZIP releases, models interrupted updates and validates synthetic parking sensor and CarPlay scenarios. **No vehicle connection, firmware backup, flashing or CarPlay installation.** [Safety notice](DISCLAIMER.md) · [Backlog](BACKLOG.md)

El laboratorio permite estudiar qué pasaría si una actualización se interrumpe, si CarPlay toma la pantalla antes de que termine el estacionamiento o si se pierde el audio al finalizar una llamada. Incluye un escenario reproducible, una interfaz de escritorio en español y pruebas que funcionan sin descargar software del vehículo.

[Guía técnica](VALIDACION.md) · [Cambios](CHANGELOG.md) · [Riesgos](DISCLAIMER.md) · [Cómo contribuir](CONTRIBUTING.md) · [Autores y licencias](NOTICE.md)

## Pruébalo en dos minutos

Usa Python 3.12 o superior. La aplicación usa la biblioteca estándar. Para la ventana necesitas Tk. El entorno de referencia es macOS con Apple Silicon y Python 3.13. Descomprime el código en una carpeta local antes de abrirlo.

1. Abre Terminal en la carpeta que contiene `lab.py`.
2. Ejecuta el ejemplo y la simulación. Ambos funcionan sin los ZIP externos.

   ```sh
   python3 -I -B lab.py --dry-run demo
   python3 -I -B lab.py --dry-run simulate
   python3 -I -B lab.py --dry-run uninstall
   ```

3. Busca **Sintético · coherente**, **43 + 35 cortes** y **0 objetos** en la salida. El último comando crea y retira un escenario independiente en RAM. Ninguno de estos resultados acredita funcionamiento físico.
4. Para abrir la ventana en macOS, ejecuta `sh Abrir.command --dry-run`. Con Python y Tk disponibles también puedes usar `python3 -I -B lab.py gui --dry-run`. Para guardar un informe en un archivo JSON nuevo, abre `sh Abrir.command` sin ese indicador. La instalación y la reversión físicas permanecen deshabilitadas en ambos casos.

Si falta Tk, usa la terminal o una distribución de [Python para macOS](https://www.python.org/downloads/macos/) con Tk. El lanzador busca primero en el entorno actual y luego en las instalaciones del framework de Python. No cambia ajustes de seguridad del equipo.

## Qué comprueba

| Control | Evidencia que produce | Límite |
|---|---|---|
| Paquete local | SHA-256 del ZIP, contenido, inventario, tamaños, permisos declarados, destinos y formato de ejecutables seleccionados | No ejecuta código del ZIP ni verifica cómo se compiló |
| Compatibilidad | Coherencia de un perfil declarado de NBT clásico, iDrive 4, QNX 6.5.0 x86 y la referencia NBT_L15184A | No detecta la unidad instalada |
| PDC delantero y trasero sin cámara | Imagen, aviso acústico y distancia en ambos ejes con BMW, música, llamadas y navegación | No mide el sonido ni acciona sensores |
| USB e iDrive | Orden de arranque, reposo, retorno, llamadas y prioridad de pantalla | Las observaciones son declaradas |
| Modelo A/B | 43 interrupciones antes de publicar A y 35 al actualizar B. Si B falla, A se conserva | **El primer arranque carece de slot previo. A/B no respalda el firmware original** |
| Recuperación en macOS | Detección de copias dañadas, archivos sustituidos e interrupciones en directorios temporales | No replica la memoria flash ni el arranque de QNX |

## Reproduce un fallo

Copia [el escenario de ejemplo](examples/synthetic.json) a otro nombre. En `apple_carplay → pdc → observations → carplay_call → front` cambia `audible` a `false`. Desde la carpeta del proyecto, ajusta el nombre de archivo si corresponde.

```sh
python3 -I -B lab.py review mi-escenario.json
```

El control debe rechazar la falta del tono delantero y devolver código 1. El ejemplo sin modificar debe devolver 0. En la ventana, **Revisar escenario JSON** permite repetir el ejercicio. Un archivo de ejemplo nunca cambia el estado del paquete a verificado.

## Verificación de un ZIP local

Las referencias son dos paquetes públicos de software de terceros. El laboratorio solo compara archivos locales y nunca los aplica a un dispositivo. No solicita firmware original ni archivos de codificación de una radio.

Si ya dispones legítimamente de uno de los [dos ZIP de referencia](VALIDACION.md#referencias-fijadas), usa **Verificar ZIP local** o ejecuta `python3 -I -B lab.py verify archivo.zip`. No descomprimas ni ejecutes el contenido. Se rechazan versiones distintas y rutas con enlaces. El repositorio no incluye esos ZIP.

## Pruebas

```sh
python3 -I -B tests/run.py
python3 -I -B recovery/run.py
python3 -I -B tests/gui_smoke.py
```

La segunda orden necesita macOS y almacenamiento local. La tercera abre y cierra ventanas reales y requiere escritorio y Tk. Los tests bloquean sockets y procesos externos de Python. Los controles del intérprete no sustituyen el aislamiento del sistema operativo. [Cobertura y límites de la prueba](VALIDACION.md).

## Participar

Consulta el [backlog priorizado](BACKLOG.md) y las [reglas de contribución](CONTRIBUTING.md). Utiliza únicamente ejemplos inventados. **No publiques VIN, capturas, respaldos, registros reales, credenciales ni binarios.**

El código propio se distribuye bajo [GPL-3.0-only](LICENSE). Los manifiestos externos y avisos conservan sus propias condiciones. Lee [NOTICE.md](NOTICE.md) y el [aviso de riesgos](DISCLAIMER.md) antes de usar o redistribuir el material.
