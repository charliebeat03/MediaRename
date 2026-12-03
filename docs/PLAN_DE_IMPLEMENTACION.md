# Plan de implementación MediaRename — Python/PyQt5

## Fase 1. Fundación técnica
- [x] Migración tecnológica desde C#/.NET/WPF a Python 3.12/PyQt5.
- [x] Arquitectura modular `core`, `data`, `ui`.
- [x] SQLite con WAL, claves foráneas y migraciones versionadas.
- [x] Configuración persistente y registro de errores/avisos de escaneo.

## Fase 2. Explorador
- [x] Selección de entrada y destino.
- [x] Escaneo recursivo y filtro de vídeo.
- [x] Cancelación desde hilo de trabajo.
- [x] Persistencia de trabajos y metadatos.
- [x] Exclusión de destino anidado dentro de la entrada.
- [x] Caché incremental por ruta, tamaño, fecha y firma del contexto (carpeta, vecinos, alias).
- [ ] Procesamiento por lotes para bibliotecas grandes y prueba de carga.

## Fase 3. Identificador
- [x] Primeros patrones de temporada/episodio.
- [x] Limpieza conservadora de ruido técnico.
- [x] Confianza inicial y envío de patrones ambiguos a revisión.
- [x] Resolución contextual provisional de títulos por carpeta padre y consenso de vecinos; inferencias a revisión.
- [x] Alias confirmados asociados a colección y tipo; colisiones de alias omitidas.
- [x] Contradicciones de título explícito vs. carpeta padre fuerzan revisión.
- [x] Detección de duplicados potenciales sin hashes.
- [ ] Afinar clasificación serie/novela con confirmación manual y casos reales de proveedores.

## Fase 4. Organizador
- [ ] Estructura de carpetas y plantillas configurables.
- [ ] Simulación previa.
- [ ] Movimiento seguro, colisiones y cancelación.

## Fase 5. Centro de revisión y aprendizaje
- [ ] Revisión manual funcional.
- [ ] Aprendizaje de alias y reglas por colección/proveedor.

## Fase 6. Capítulos faltantes
- [ ] Huecos internos, totales esperados y exportación TXT.

## Fase 7. Historial y recuperación
- [ ] Registro detallado y reversión segura cuando sea posible.

## Fase 8. Interfaz definitiva e identidad visual
- [ ] Diseño editable en Figma/Canva.
- [ ] Logotipo, icono, paleta, tipografía, bandeja y notificaciones.

## Fase 9. Pruebas y distribución
- [ ] Pruebas en Windows 10/11 x64.
- [ ] Pruebas de carga con miles de archivos.
- [ ] Empaquetado e instalador.


## Estado actualizado — versión 0.7

- Fase 1 (fundación Python/SQLite): base migrada y persistencia local implementada; se mantiene pendiente una validación gráfica real en Windows.
- Fase 2 (explorador): escaneo recursivo, filtro de vídeo, cancelación y caché incremental implementados.
- Fase 3 (identificador): patrones, contexto, alias, confianza y contradicciones implementados en nivel inicial; requiere ampliar corpus de pruebas con nombres reales.
- Fase 5 (centro de revisión): pantalla de corrección manual y aprendizaje por colección implementados.
- Fase 6 (capítulos faltantes): detección de huecos, totales esperados y exportación TXT implementados en 0.7.
- Pendientes principales: Fase 4 (simulación y movimientos seguros), Fase 7 (historial/reversión), Fase 8 (diseño definitivo en Figma, bandeja y notificaciones), Fase 9 (pruebas Windows y empaquetado).

No se ha habilitado ninguna operación física de movimiento, copia, renombrado o eliminación.
