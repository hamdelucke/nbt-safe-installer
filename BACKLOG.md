# Backlog público

**Publicar el laboratorio y autorizar una instalación son decisiones independientes.** Este backlog recoge lo que falta demostrar. No existe una fecha de instalación comprometida ni una opción para habilitarla mediante un archivo.

## P0 · Evidencia imprescindible antes de considerar pruebas físicas

| ID | Riesgo | Evidencia mínima para cerrar |
|---|---|---|
| P0-01 | Fallo antes del primer arranque | Recuperación independiente del complemento y de SSH en una unidad de banco equivalente. Repetir tras interrupciones y verificar identidad, arranque, audio, licencias y PDC originales. Dos copias verificables y registro de restauración. |
| P0-02 | Pérdida de sensores o de prioridad BMW | Medir ambos ejes, imagen, tono y distancia en la unidad original y en banco. Cubrir botón delantero sin reversa, reversa a avance, música, llamada y navegación. Cualquier pérdida impide cerrar. |
| P0-03 | Unidad, software o respaldo incorrectos | Acreditar perfil, versión, componentes y espacio con inventario independiente. Obtener FA/VO, SVT Actual y NCD en una sesión de solo lectura validada en banco. Verificar integridad, cobertura y restauración por separado. Conservar datos reales fuera de GitHub. |
| P0-04 | Origen y reversibilidad | Documentar procedencia, correspondencia fuente-binario y condiciones de distribución de cada componente. Demostrar ausencia de cambios persistentes de acceso o su reversión completa mediante procedimientos autorizados. |
| P0-05 | Bloqueo de USB, audio o iDrive | Repetir ciclos fríos y reposo con cable conectado, llamadas con sonido en ambos sentidos, Siri y navegación. Verificar retorno a BMW, ausencia de reinicios y continuidad de audio sin reconectar ni detener procesos originales. |

Cada cierre P0 requiere revisión humana independiente y un resumen sin identificadores. Un test de Python, un comentario de un foro o una casilla marcada no cierran estos puntos. La primera versión pública permanece offline aunque el backlog cambie.

En macOS se verificaron el arranque offline de una herramienta de diagnóstico F020, la reapertura de FA/VO y SVT sintéticos y el formato de un NCD sintético. Quedan pendientes las tres exportaciones reales bajo un transporte de solo lectura, la recuperación del firmware original y las pruebas físicas de PDC y CarPlay.

## P1 · Trabajo abierto a contribuciones de software

- [ ] **P1-01** Añadir ejemplos negativos mínimos para cada diagnóstico de PDC y USB. Aceptación por código de salida y motivo, sin registrar la entrada.
- [ ] **P1-02** Extender las pruebas de recuperación al cierre abrupto del proceso. Distinguir el reinicio del proceso de una pérdida de energía del equipo.
- [ ] **P1-03** Verificar accesibilidad de teclado, mensajes largos y escalado en macOS con más de un entorno Tk.
- [ ] **P1-04** Documentar la actualización de referencias con revisión por dos personas y pruebas de separación entre versiones. Conservar la denegación por defecto.

## P2 · Documentación y cobertura

- [ ] Traducir la guía de validación al inglés y probar sus comandos en un entorno limpio.
- [ ] Ampliar pruebas de formato con muestras sintéticas generadas de manera reproducible.
- [ ] Explorar un perfil separado con cámara solo después de definir evidencias y pruebas propias. El perfil actual exige ambos ejes y ausencia de cámara.

## Hecho en la primera versión

- [x] Separar la edición pública de cualquier transporte físico.
- [x] Verificar dos paquetes locales sin ejecutar ni extraer su contenido a disco.
- [x] Modelar la primera instalación, la actualización fallida y el retiro en RAM.
- [x] Validar prioridad de estacionamiento, continuidad declarada del cable y eventos USB.
- [x] Probar recuperación de datos artificiales en directorios temporales de macOS.
- [x] Bloquear la exportación en simulación estricta y excluir datos del archivo de entrada del informe.
