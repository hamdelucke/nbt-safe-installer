# Cambios de la edición pública

## v0.1.0 · 2026-12-30

Primera publicación independiente del laboratorio. La comparación describe sus controles respecto del flujo de instalación que se estudió. No es un parche aplicable a los proyectos de origen.

- **Aislamiento.** Inicio offline, sin adaptadores de vehículo, acciones físicas denegadas en el motor e interfaz, simulación estricta sin exportación.
- **Verificación.** Dos referencias independientes, inventario cerrado de archivos, comprobación de huellas y rechazo de archivos enlazados, modificados o añadidos.
- **Compatibilidad.** Identificación declarada, arquitectura y QNX, componentes, capacidad libre y coexistencia. La selección de una versión distinta no habilita rutas alternativas.
- **Arranque.** Un timeout queda en estado desconocido. Un acuse solo acredita solicitud. El modelo exige cambio de identidad de arranque y estado saludable para confirmar.
- **A/B.** Interrupciones antes de publicar cada slot, aislamiento de la copia anterior y retiro en una sesión sintética nueva. Primer arranque sin reserva.
- **CarPlay y PDC.** Control separado de imagen, tono y distancia en ambos ejes. Revisión de prioridad BMW, llamadas, reposo y continuidad USB. Prueba independiente de solapamiento de PDC, llamada y Siri.
- **Recuperación.** Ensayo macOS con dos copias artificiales, recibos de identidad, protección ante sustituciones y limpieza conservadora.
- **Privacidad.** Perfil de teléfono ficticio, datos sintéticos, informe sin campos de entrada ni rutas, exportación sin sobrescritura. Sin capturas reales ni historial de trabajo privado.

No se modifican ni distribuyen algoritmos nativos de CarPlay, vídeo, audio o comunicaciones. La publicación no autoriza una prueba en vehículo.
