# Estado técnico 0.4

## Implementado

1. Migración de WPF/C# a Python 3.12 + PyQt5.
2. Aplicación de escritorio con selección de entrada/destino.
3. Escaneo recursivo asíncrono, cancelación y avisos.
4. Persistencia SQLite WAL y migraciones versionadas hasta v3.
5. Registro de trabajos y metadatos.
6. Identificador preliminar para SxxExx, TxxExx, NxN, Temporada/Season + capítulo/episodio, Capítulo/Cap, Episodio/Episode/Ep y E##.
7. Puntuación conservadora; `E##` y marcadores sin temporada quedan en revisión.
8. Pruebas unitarias del escáner, patrones y persistencia.

## No implementado todavía

- Clasificación fiable de serie frente a novela cuando el nombre no lo indica.
- Alias y reglas aprendidas desde correcciones de usuario (tablas creadas, flujo pendiente).
- Centro de revisión completo.
- Simulación y movimiento seguro.
- Detección/exportación de capítulos faltantes.
- Historial y recuperación de movimientos.
- Bandeja, notificaciones y preferencias de plantillas.
- Diseño definitivo de marca e interfaz.

## Validación ejecutada en el entorno de desarrollo

- Se ejecutan pruebas unitarias del núcleo y SQLite.
- La importación/ejecución de PyQt5 no puede probarse en este entorno si el módulo no está instalado; debe validarse en el Windows del usuario con Python 3.12.10 y PyQt5.

## Auditoría de regresión tras migración

Se compararon los modelos, el escáner, la persistencia y la ventana WPF originales con su equivalente Python/PyQt5. Se mantienen la selección de carpetas, destino por defecto, exploración recursiva, extensiones de vídeo, lectura exclusiva de metadatos, avisos, cancelación y almacenamiento de rutas. La columna de ruta completa se había degradado a tooltip; fue restaurada como columna visible.

Se detectó una incompatibilidad real: la base C# 0.1 no asignaba `PRAGMA user_version` ni garantizaba `UNIQUE(current_path)`. La migración Python podía intentar recrear tablas existentes y el guardado usaba `ON CONFLICT(current_path)`. Se corrigieron ambas situaciones y se añadió una prueba de regresión con una base que reproduce esa estructura antigua.

## Fase 2 — caché incremental

El escaneo todavía enumera recursivamente los directorios y obtiene metadatos de cada vídeo. La caché evita repetir la identificación de nombres cuando coinciden ruta, tamaño y fecha de modificación y ya existe una identificación persistida. Archivos nuevos, modificados o sin resultado previo se identifican de nuevo. No se leen los contenidos multimedia ni se calculan hashes.

La prueba de interfaz real sigue pendiente en Windows porque el entorno de desarrollo no tiene instalado PyQt5; las pruebas automatizadas del núcleo y SQLite sí se ejecutan.

## Identificación segura — incremento adicional

- Los marcadores explícitos contradictorios dentro de un mismo nombre fuerzan revisión manual aunque alguno tenga puntuación alta.
- Los subpatrones contenidos dentro de un marcador más específico se descartan para evitar falsos conflictos.
- Los posibles duplicados se detectan por nombre normalizado + temporada + episodio + tipo de colección. Se conservan ambos archivos y se crean incidencias de revisión para todos los implicados.
- La normalización no elimina calificadores de título; `La Casa de Papel` y `La Casa de Papel Corea` permanecen separados.

## Estado de la versión 0.4

La versión 0.4 añade detección de marcadores contradictorios y posibles episodios duplicados. Los duplicados quedan marcados para revisión sin borrar ni elegir entre archivos. La caché incremental evita recalcular identificaciones cuando los metadatos no cambian. La batería actual contiene 18 pruebas automatizadas superadas. La interfaz gráfica aún requiere una comprobación de ejecución en el Windows del usuario con PyQt5 instalado.
