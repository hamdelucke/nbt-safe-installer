# Contribuir sin exponer datos

1. Elige una tarea del [backlog](BACKLOG.md) o describe un fallo reproducible. Indica versión del laboratorio, versión de Python, sistema operativo, resultado esperado y resultado observado.
2. Reproduce el fallo modificando una copia de `examples/synthetic.json`. Incluye solo el cambio mínimo sobre el ejemplo inventado.
3. Añade primero una prueba de regresión. Ejecuta `python3 -I -B tests/run.py`. En macOS ejecuta también `python3 -I -B recovery/run.py` y, con escritorio y Tk, `python3 -I -B tests/gui_smoke.py`.
4. En la propuesta indica qué cambió, qué pruebas ejecutaste, qué no pudiste validar y qué riesgo queda. Mantén el código propio bajo GPL-3.0-only y conserva los avisos de terceros.

No adjuntes capturas ENET, VIN, archivos de codificación, copias de firmware, registros reales, rutas de usuario, claves, paquetes comerciales ni código sin permiso de distribución. La aplicación debe seguir funcionando sin red. Quedan fuera de alcance los mecanismos de desbloqueo, la ejecución de paquetes externos y el acceso físico a unidades reales.

Si detectas exposición de datos o una vulnerabilidad, evita abrir un issue público con detalles sensibles. Usa el canal privado de seguridad del repositorio si está disponible. No aportes pruebas sobre vehículos reales.
