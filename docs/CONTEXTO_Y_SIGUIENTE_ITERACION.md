# MediaRename: contexto de desarrollo y siguiente iteración

## Estado actual
- Versión en desarrollo: RC4.4.
- Rama: `fix/rc4-4-pattern-learning-stress`.
- Objetivo: reconocimiento flexible de nombres de episodios y aprendizaje manual persistente.
- Los archivos desconocidos o ambiguos deben permanecer intactos y nunca moverse automáticamente.

## Patrones añadidos
- `SUITS 04T7`: capítulo 4, temporada 7.
- `SUITS 04S7`: capítulo 4, temporada 7.
- `Banshee T3 006`: temporada 3, capítulo 6.
- `Banshee S03 006`: temporada 3, capítulo 6.
- `Banshee Temp 3 006`: temporada 3, capítulo 6.
- `Banshee 3-005`: temporada 3, capítulo 5.
- También se contemplan separadores punto/guion bajo y ceros a la izquierda.

## Validación obligatoria
- Casos unitarios para cada patrón.
- Prueba de estrés de 1 200 archivos sintéticos, identificación, base de datos, planificación y movimiento.
- Prueba de aprendizaje: guardar una corrección, volver a escanear sin modificar el archivo, recuperar la identificación confirmada y organizarla sin volver a revisión.
- CI en Windows y Linux, incluida compilación portable para Windows.

## Siguiente trabajo después de RC4.4
1. Revisar resultados de CI y corregir cualquier regresión.
2. Ampliar generador de nombres con marcadores `Season/Temp/T/S`, `Episode/E/Ep/Cap`, separadores y orden variable.
3. Simular nombres ambiguos para comprobar que el reconocedor no confunda números del título con temporada/capítulo.
4. Ejecutar pruebas de persistencia sobre una base SQLite preexistente para asegurar que el aprendizaje anterior se conserva.
5. Verificar que las carpetas y archivos generados mantienen el formato canónico y que no hay sobrescrituras.

## Regla de seguridad
Un patrón no explícito solo se acepta automáticamente cuando el par numérico está al final, la temporada tiene 1-2 dígitos sin cero inicial y existe un título delante. Los casos que no cumplan las condiciones continúan en revisión.
