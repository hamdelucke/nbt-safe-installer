# Guía de validación reproducible

## Qué representa el resultado

`OFFLINE` significa procesamiento local. La lectura `READ_ONLY` del motor se limita al diccionario de un escenario. No hay conexión de diagnóstico. Los modos físicos `INSTALL` y `ROLLBACK` se rechazan incluso con consentimiento simulado. No hay un parámetro para habilitar hardware.

| Comando con `python3 -I -B lab.py` | Entrada | Resultado esperado |
|---|---|---|
| `demo` | Ejemplo incluido | Escenario sintético coherente |
| `review ejemplo.json` | JSON UTF-8 local de hasta 256 KiB | Origen y consistencia o motivo del bloqueo |
| `verify paquete.zip` | Uno de los dos archivos exactos | Base con 29 objetos o 204 con 46 |
| `simulate` | Manifiesto 204 local | 43 y 35 interrupciones, 42 objetos |
| `uninstall` | Nueva simulación en memoria | Cero objetos del modelo |
| `gui --dry-run` | Escritorio con Tk | Exportación deshabilitada, operaciones físicas bloqueadas |

La CLI devuelve 0 al completar la tarea local, 1 si se rechaza la operación y 2 ante argumentos incorrectos. Ni el estado 0 ni un informe JSON son una autorización. En modo gráfico normal el único archivo de aplicación que se solicita crear es un informe local nuevo. El sistema operativo y Tk pueden conservar sus propias preferencias. Usa almacenamiento local, evita carpetas de red y servicios de sincronización.

## Referencias fijadas

| Referencia | Archivo exacto | SHA-256 del ZIP |
|---|---|---|
| [Base](https://github.com/JayJay3071/nbt-android-auto/releases/tag/v2026.12.14) | `NBT-AndroidAuto-Python-2026.12.14.zip` | `8d73e42c5c69e4403a22ba83c05d0fe87f92498b71c0b85ef2bce10c5dd96aea` |
| [204](https://github.com/valinet/nbt-aacp/releases/tag/v2026.12.29.204-ba7d80a2) | `NBT-AndroidAuto-Installer-2026.12.29.204-ba7d80a2-python.zip` | `39930cc61608b120c5967b394827887e1929fde4cd4f87cc621fdc9e3943ccbf` |

El verificador lee un archivo local, selecciona por huella y vuelve a comprobar los bytes que procesa. Revisa nombres y entradas esperadas del contenedor, manifiesto, tamaños, modos declarados, destinos y huellas internas. Los destinos son cadenas de referencia. No se escriben. Los ZIP de código fuente generados por GitHub no son estos paquetes. Consulta [atribuciones](NOTICE.md).

La simulación utiliza únicamente hashes del manifiesto 204. Reserva 34 objetos del slot y 8 compartidos. Excluye dos objetos SRM y dos de acceso remoto. Una ejecución sin ZIP no verifica ningún binario. La prueba de integridad de los dos ZIP reales se realizó aparte de las pruebas redistribuibles.

## Cómo leer un escenario

- Parte de [synthetic.json](examples/synthetic.json). El perfil es un caso de prueba fijo. Los valores de firmware, iOS y tiempos no son mediciones.
- La política exige espacio declarado equivalente a dos veces el tamaño de los objetos más 16 MiB. Es un margen de laboratorio, sin aval del fabricante.
- Se exigen al menos tres ciclos, una sesión de 60 minutos, cinco maniobras en total y una por ciclo. Los contadores de incidencias deben ser cero.
- Cada evento ordinario tiene seis valores en orden. Milisegundos, evento, propietario de pantalla, fuente de audio, indicador de proximidad y número de sesión USB. Los separadores `["context", …]` identifican música, llamada o navegación.
- El control de PDC verifica que BMW conserve prioridad durante la maniobra. La desactivación del PDC y la devolución de la pantalla deben ser observaciones distintas.
- El valor `bench_declaration` exige también una declaración de continuidad del cable en cada ciclo. Sigue siendo información declarada. No identifica al autor, no acredita un banco real y no eleva permisos. No introduzcas datos privados en el ejemplo.

## Pruebas y límites

| Entrada de prueba | Cobertura |
|---|---|
| `tests/run.py` | Esquema, manifiestos, archivos alterados, simulación, PDC por eje y contexto, USB, timeout, privacidad, rechazo de operaciones físicas y conexiones Python |
| `tests/test_priority.py` dentro de la anterior | Modelo aislado de prioridad para 90 órdenes válidos de inicio y fin de PDC, llamada y Siri. Revisa 540 prefijos y descarta solicitudes antiguas. No controla un mezclador de audio |
| `recovery/run.py` | Directorios temporales en macOS. Inyecta excepciones en 172 puntos del modelo de instalación y 31 de restauración. Comprueba copias, metadatos, permisos, sustituciones, enlaces, residuos, fallos de almacenamiento y recibos |
| `tests/gui_smoke.py` | Ventana real con dos modos, acciones de ejemplo, rechazo de ZIP, bloqueo de controles y cierre. Los diálogos de selección de archivos se sustituyen durante la prueba |

Las cantidades de cortes representan bucles internos y no deben sumarse a la cantidad de métodos de prueba. La maqueta escribe solo archivos inventados bajo el directorio temporal. Usa la primitiva de macOS `renamex_np` para evitar reemplazos. Las interrupciones se inyectan mediante excepciones. Faltan ensayos de pérdida eléctrica, temporización real y recuperación de una unidad que no arranca.

Para la primera edición se probaron localmente Python 3.13, macOS ARM64 y Tk 8.6 con la red denegada por el sistema en los procesos de prueba. GitHub Actions obtiene el repositorio y prepara el intérprete con acceso a internet. Después ejecuta las pruebas sin descargar paquetes de vehículo. En CI no se afirma aislamiento de red a nivel del sistema operativo. Cada ejecutor de pruebas bloquea sockets y procesos externos de Python. Esto no es una barrera contra código nativo malicioso.

La suite no ejecuta QNX, no emula una NBT completa y no contiene firmware ni bibliotecas de BMW. El [backlog](BACKLOG.md) detalla las condiciones que siguen abiertas.
