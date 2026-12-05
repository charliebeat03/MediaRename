# MediaRename: contexto de desarrollo y siguiente iteración

## Estado actual
- Versión publicada: RC4.6.
- Rama principal: `main`.
- RC4.5 incorporó aprendizaje adaptativo de patrones estructurales a partir de confirmaciones manuales.
- RC4.6 incorpora el centro de administración de esos patrones.
- PR de publicación RC4.6: #7, fusionada en `main`.
- Los datos locales existentes se conservan. No borrar ni sustituir la base de datos de `%LOCALAPPDATA%\\MediaRename`.

## Reconocimiento y aprendizaje
- Admite variantes habituales de temporada/capítulo: `SUITS 04T7`, `Banshee T3 006`, `Banshee 3-005`, además de marcadores como S, Su, Session, Temp, Season, E, Episode y Cap.
- Los patrones desconocidos confirmados manualmente se guardan en `learned_rules`.
- La huella estructural debe coincidir exactamente y el título debe corresponder al aprendido.
- En novelas se admite capítulo sin temporada y nombre heredado de la carpeta padre.
- Las reglas ambiguas o contradictorias no deben mover archivos automáticamente.

## Centro de administración RC4.6
- Botón **Aprendizaje** en la ventana principal.
- Tabla con colección, tipo, ejemplo de archivo, índice numérico del capítulo y de temporada.
- Diagnóstico de conflictos de asignación dentro de la misma colección y huella.
- Activación/desactivación individual persistente en `app_settings`, sin borrar reglas, alias, historial ni revisiones.
- Las reglas desactivadas se excluyen de futuros reconocimientos. Esto no revierte movimientos anteriores.
- La interfaz permite reactivar una regla previamente desactivada.

## Validación RC4.6
- CI Linux y Windows superados.
- Compilación portable Windows x64 superada.
- ZIP portable generado y comprobado sin errores de integridad.
- Las pruebas automatizadas usan datos sintéticos. Aún es necesaria la prueba final del usuario con copias de nombres reales de series y novelas.

## Iteración RC4.7: simulación de números distractores
- Rama de trabajo: `test/rc4.7-distractor-simulation`.
- Añadida `tests/test_filename_distractors.py` con 3.000 combinaciones sintéticas de títulos, marcadores explícitos y números distractores (años, volúmenes, partes, discos, tomos, ediciones y calidad).
- Añadidas pruebas para combinaciones contradictorias de temporada/capítulo y para nombres con números sin marcador explícito.
- Objetivo de seguridad: solo aceptar como candidatos automáticos los nombres con identificación inequívoca; los conflictos y los números sueltos deben permanecer en revisión.
- Estado: pruebas añadidas, pendientes de ejecución en CI. No se afirma todavía que la matriz haya pasado.

## Próximos trabajos
1. Ejecutar y analizar las 3.000 simulaciones; corregir cualquier falso positivo sin debilitar los criterios conservadores.
2. Probar compatibilidad con una copia de una base SQLite anterior a RC4.5, verificando alias, historial, revisiones, correcciones y reglas aprendidas.
3. Ampliar pruebas de novelas con capítulos por volumen/parte/tomo/libro y temporadas opcionales.
4. Reforzar recuperación ante duplicados, capítulos repetidos y títulos iguales con tipo de colección diferente.
5. Investigar mejoras de accesibilidad y claridad del centro de aprendizaje sin arriesgar movimientos automáticos.

## Regla de seguridad
Los archivos desconocidos o ambiguos permanecen intactos. No usar inferencia aproximada para decidir movimientos. No borrar ni reinicializar los datos de usuario durante actualizaciones.
