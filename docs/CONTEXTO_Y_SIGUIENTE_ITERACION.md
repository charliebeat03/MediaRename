# MediaRename: contexto de desarrollo y siguiente iteración

## Estado actual
- Rama principal: `main`.
- Última versión empaquetada previamente: RC4.6.
- PR #8 y PR #9 son pruebas de regresión, ya fusionadas.
- PR #10 añade correcciones reales de identificación de novelas y ya está fusionada en `main`.
- La versión RC4.7 está en preparación en la rama `release/rc4.7-novel-safety-docs`; no considerarla publicada hasta que termine el CI de esta actualización y se genere el ZIP.
- La base de datos local está en `%LOCALAPPDATA%\\MediaRename`. Nunca borrar, reinicializar ni reemplazar los datos del usuario durante una actualización.

## Funcionalidad consolidada
- Reconocimiento de formatos de temporada/capítulo con marcadores como T, Temp, S, Su, Session, Season, E, Episode y Cap, además de separadores y órdenes variables.
- Ejemplos protegidos: `SUITS 04T7` = temporada 7, episodio 4; `Banshee T3 006` = temporada 3, episodio 6; `Banshee 3-005` = temporada 3, episodio 5.
- Títulos normalizados para no crear colecciones distintas por mayúsculas/minúsculas.
- Reglas aprendidas mediante correcciones confirmadas, con administración para activar/desactivar reglas sin borrarlas.
- Los archivos desconocidos, contradictorios o ambiguos permanecen en su ubicación original y en revisión.
- Se conservan archivos que ya están organizados correctamente; los nombres no canónicos se vuelven a evaluar.
- Detección de capítulos faltantes y exportación TXT.
- Movimiento seguro, historial y reversión. No se realiza comprobación de duplicados mediante hash.

## PR #8: números distractores
- Rama: `test/rc4.7-distractor-simulation`.
- Añadida una matriz de 3.000 nombres sintéticos con seis títulos, formatos explícitos de temporada/capítulo y distractores como años, volúmenes, partes, discos, tomos, ediciones, resoluciones y códecs.
- Se prueba que los marcadores explícitos prevalezcan sobre números distractores, que los marcadores contradictorios vayan a revisión y que un número sin marcador no se convierta en episodio.
- Estado: fusionada en `main`; CI Windows y Linux aprobado.

## PR #9: preservación de bases de datos antiguas
- Rama: `test/legacy-database-preservation`.
- Prueba una base SQLite sintética con esquema equivalente a versión 5, simulando una instalación anterior.
- Verifica migración a versión 6 y conservación de ajustes, colecciones, aliases, archivos, identificaciones, reglas aprendidas, revisiones, operaciones e historial.
- Comprueba que una segunda apertura no duplique datos y que se reconstruyan índices.
- Estado: fusionada en `main`; CI Windows y Linux aprobado.
- Alcance: no sustituye pruebas con la base real del usuario ni demuestra compatibilidad con todas las versiones históricas.

## PR #10: seguridad de volúmenes y capítulos de novelas
- Rama: `test/novel-volume-safety`; fusionada mediante squash en el commit `5d1fab70a97ffe8092b1b4905853f9834fd722df`.
- Incluye calificadores en español e inglés: Volumen/Vol., Volume, Tomo, Parte/Part, Libro/Book.
- Reconoce `Chapter` como marcador explícito de capítulo.
- Los números de volumen no se interpretan como capítulos ni temporadas por sí solos.
- Los calificadores de volumen se eliminan del título extraído para permitir la coincidencia con aliases confirmados.
- Incluye prueba de alias de novela con calificador de volumen y capítulo explícito.
- CI del commit `6e60d3ff3c0668901504056e7bc0b17485ccfd3d`: Ubuntu, Windows y compilación portable Windows x64 aprobados.
- En la matriz explícita se mantiene la política conservadora: un capítulo sin tipo de colección confirmado permanece en revisión.
- La simulación usa nombres sintéticos. No se ha probado contra los archivos multimedia reales del usuario.

## Próxima iteración
1. Detectar y proteger episodios/capítulos repetidos sin confundirlos con duplicados físicos; distinguir mismo número en temporadas o volúmenes diferentes.
2. Garantizar que colecciones con el mismo título pero distinto tipo (serie frente a novela) permanezcan separadas en identificación, historial, revisión y destino.
3. Auditar operaciones de movimiento, cancelación, recuperación y reversión ante colisiones, destinos existentes, interrupciones y fallos entre copia y eliminación del origen.
4. Ampliar pruebas de migración desde esquemas anteriores a v5 si el historial de migraciones confirma que hay una ruta compatible y reproducible.
5. Después de cada iteración, registrar aquí el resultado de CI, PR/commit, limitaciones conocidas y el siguiente trabajo.

## Reglas permanentes de seguridad
- No mover por aproximación archivos desconocidos o ambiguos.
- No inferir capítulo/temporada a partir de números sueltos ni de calificadores de volumen.
- No borrar ni reinicializar la base SQLite del usuario.
- No afirmar que se probaron archivos reales cuando solo se usaron fixtures sintéticos.
- No fusionar una PR hasta comprobar el SHA exacto y el éxito de CI Windows/Linux y, cuando corresponda, del empaquetado portable.
