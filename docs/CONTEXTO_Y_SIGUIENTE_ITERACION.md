# MediaRename: contexto de desarrollo y siguiente iteración

## Estado actual
- Versión en desarrollo: RC4.5.
- Rama: \`feat/adaptive-filename-pattern-learning\`.
- Objetivo completado en esta iteración: aprender patrones estructurales desconocidos a partir de correcciones manuales y reutilizarlos en series y novelas.
- El aprendizaje se guarda en la tabla \`learned_rules\` de SQLite; no requiere borrar ni migrar destructivamente la base de datos existente.
- Los archivos desconocidos o ambiguos deben permanecer intactos y nunca moverse automáticamente.

## Reconocimiento existente
- \`SUITS 04T7\`: capítulo 4, temporada 7.
- \`Banshee T3 006\`: temporada 3, capítulo 6.
- \`Banshee 3-005\`: temporada 3, capítulo 5.
- Variantes con S, Su, Session, Temp, Season, E, Episode, Cap y separadores.
- Los títulos se comparan sin distinguir mayúsculas/minúsculas y se normalizan al guardar.

## Aprendizaje adaptativo RC4.5
1. Al confirmar un archivo en revisión, se analiza su nombre original.
2. Se eliminan los tokens del título y se crea una huella de los marcadores, separadores y posiciones numéricas.
3. Se almacena qué posición representa el capítulo y cuál la temporada. En novelas se permite capítulo sin temporada.
4. En análisis futuros, la huella solo se aplica si coincide exactamente y el título del archivo coincide con el título aprendido.
5. Si existen reglas contradictorias, no se aplica ninguna y el archivo continúa en revisión.
6. El organizador acepta el patrón aprendido para ambos tipos de colección, siempre con temporada/capítulo válidos y sin revisión pendiente.

## Validación RC4.5
- Pruebas nuevas: patrón desconocido de serie, patrón de novela sin temporada, coincidencia exacta, título incorrecto y conflicto de reglas.
- CI Linux: 99 pruebas satisfactorias.
- CI Windows: 98 pruebas satisfactorias y una prueba de estrés grande excluida de Windows por diseño.
- Compilación portable Windows x64 requerida antes de publicar el ZIP.
- No se ha probado con vídeos reales del usuario; las simulaciones usan archivos sintéticos vacíos para verificar nombres, persistencia y movimientos.

## Próximos trabajos
1. Ejecutar una matriz más amplia de patrones desconocidos con números extra (año, volumen, parte, disco) y validar que el patrón aprendido no confunda esos números con temporada/capítulo.
2. Probar el aprendizaje con una copia de una base SQLite anterior a RC4.5 y confirmar que conserva alias, historial, revisiones y correcciones.
3. Ampliar pruebas de novelas con capítulos por volumen, parte, tomo, libro y temporadas/etapas opcionales.
4. Reforzar la recuperación de conflictos: duplicados, capítulos repetidos, mismo título con tipo distinto y carpetas con nombres diferentes.
5. Publicar una nueva versión solo después de CI Windows/Linux y compilación portable correctos.

## Centro de administración del aprendizaje (esta iteración)
- Se añadió una ventana accesible desde el botón **Aprendizaje**.
- Lista patrones con colección, tipo, nombre de ejemplo, posición del capítulo y posición de temporada.
- Señala conflictos cuando una misma huella estructural tiene asignaciones distintas.
- Permite desactivar o reactivar una regla individual. No elimina registros ni modifica aliases, historial o revisiones.
- Las reglas desactivadas se excluyen al cargar el modelo; la persistencia se guarda en `app_settings`, sin migración ni cambio destructivo del esquema.
- La activación/desactivación solo afecta futuros reconocimientos. No revierte archivos que ya hayan sido organizados.
- Próxima iteración: ampliar la batería de números adicionales y validar importación/compatibilidad con bases SQLite antiguas.

## Regla de seguridad
Los patrones aprendidos se aplican únicamente con coincidencia estructural exacta y título coincidente. No se permite aprendizaje aproximado para mover archivos. Si la estructura es ambigua, el archivo permanece en su ubicación original y pasa a revisión.
