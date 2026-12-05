# MediaRename: contexto de desarrollo y siguiente iteración

## Estado actual
- Rama principal: `main`.
- Versión actual: **1.0.0-rc4.7** (RC4.8 en preparación; sin cambio de versión publicado).
- PR #11 fusionada: versión, changelog y continuidad actualizados.
- CI de PR #11 aprobado en Windows y Ubuntu; compilación portable Windows x64 aprobada.
- Artefacto RC4.7 generado: `MediaRename-Windows-x64`, ZIP de aproximadamente 40 MB. SHA-256: `227e0db91d56b3ee893c23d599597e8b659cf20ea9aa8b6d2a97614e495adb2b`.
- ZIP descargado y comprobado: integridad correcta, 176 entradas y ejecutable `MediaRename/Media Rename.exe` presente.
- PR #12 fusionada: pruebas sintéticas de duplicados y separación por tipo. CI Windows/Ubuntu y compilación portable aprobados. Commit de merge: `8bed6f4aa56ff04e7a51a6794a1c6e3bf59b6250`.
- La base de datos local está en `%LOCALAPPDATA%\\MediaRename`. Nunca borrar, reinicializar ni reemplazar los datos del usuario durante una actualización.

## Funcionalidad consolidada
- Reconocimiento de formatos de temporada/capítulo con marcadores como T, Temp, S, Su, Session, Season, E, Episode, Cap y Chapter, además de separadores y órdenes variables.
- Ejemplos protegidos: `SUITS 04T7` = temporada 7, episodio 4; `Banshee T3 006` = temporada 3, episodio 6; `Banshee 3-005` = temporada 3, episodio 5.
- Los calificadores Volumen/Vol., Volume, Tomo, Parte/Part, Libro/Book no se convierten por sí solos en capítulos ni temporadas y se excluyen del título extraído.
- Títulos normalizados para no crear colecciones distintas por mayúsculas/minúsculas.
- Reglas aprendidas mediante correcciones confirmadas, con administración para activar/desactivar reglas sin borrarlas.
- Los archivos desconocidos, contradictorios o ambiguos permanecen en su ubicación original y en revisión.
- Se conservan archivos que ya están organizados correctamente; los nombres no canónicos se vuelven a evaluar.
- Detección de capítulos faltantes y exportación TXT.
- Movimiento seguro, historial y reversión. No se realiza comprobación de duplicados mediante hash.

## PR #8: números distractores
- Rama: `test/rc4.7-distractor-simulation`.
- Matriz de 3.000 nombres sintéticos con seis títulos, formatos explícitos de temporada/capítulo y distractores como años, volúmenes, partes, discos, tomos, ediciones, resoluciones y códecs.
- Comprueba marcadores explícitos, marcadores contradictorios y números sin marcador.
- Estado: fusionada; CI Windows y Linux aprobado.

## PR #9: preservación de bases de datos antiguas
- Rama: `test/legacy-database-preservation`.
- Base SQLite sintética equivalente a esquema versión 5, migrada a versión 6.
- Verifica conservación de ajustes, colecciones, aliases, archivos, identificaciones, reglas aprendidas, revisiones, operaciones e historial; segunda apertura sin duplicaciones e índices recreados.
- Estado: fusionada; CI Windows y Linux aprobado.
- Alcance: no sustituye pruebas con la base real del usuario ni demuestra compatibilidad con todas las versiones históricas.

## PR #10: seguridad de volúmenes y capítulos de novelas
- Rama: `test/novel-volume-safety`; fusionada en el commit `5d1fab70a97ffe8092b1b4905853f9834fd722df`.
- Reconoce `Chapter` y elimina calificadores de volumen del título extraído.
- CI Ubuntu, Windows y compilación portable aprobados.
- La simulación usa nombres sintéticos, no archivos reales del usuario.

## PR #11: publicación RC4.7
- Rama: `release/rc4.7-novel-safety-docs`; fusionada.
- Actualiza versión de aplicación y paquete a `1.0.0-rc4.7` / `1.0.0rc4.post7`.
- CI Windows/Ubuntu y compilación portable aprobados.
- Artefacto comprobado con ZIP íntegro y ejecutable esperado.

## PR #12: duplicados y separación de tipos
- Rama: `test/rc4.8-duplicate-collection-safety`; abierta, CI pendiente.
- Pruebas añadidas:
  1. Dos archivos de una serie con misma temporada/episodio deben ir a revisión.
  2. Mismo episodio en temporadas distintas no es duplicado.
  3. Serie y novela con mismo título/número no deben confundirse ni marcarse como duplicadas; deben persistir como colecciones separadas.
  4. Dos archivos con el mismo capítulo de novela deben ir a revisión y mantener temporada nula.
- Esta PR solo caracteriza el comportamiento actual con pruebas. No cambia todavía la lógica de producción.

## Próximos trabajos
1. Completar CI y revisar PR #12. Si falla, corregir el caso real sin debilitar la identificación conservadora.
2. Añadir pruebas de colecciones homónimas en historial, revisiones, alias, destinos y reporte de capítulos faltantes.
3. Auditar operaciones de movimiento, cancelación, recuperación y reversión ante colisiones, destinos existentes, interrupciones y fallos entre copia y eliminación del origen.
4. Ampliar pruebas de migración desde esquemas anteriores a v5 si existe una ruta de migración reproducible.
5. Registrar cada iteración con PR/commit, resultado de CI, limitaciones conocidas y siguiente trabajo.

## Reglas permanentes de seguridad
- No mover por aproximación archivos desconocidos o ambiguos.
- No inferir capítulo/temporada a partir de números sueltos ni calificadores de volumen.
- No borrar ni reinicializar la base SQLite del usuario.
- No afirmar que se probaron archivos reales cuando solo se usaron fixtures sintéticos.
- No fusionar una PR hasta comprobar el SHA exacto y el éxito de CI Windows/Linux y, cuando corresponda, del empaquetado portable.


## PR #14: aislamiento de colecciones homónimas
- Rama: `test/homonymous-collection-isolation`; pruebas adicionales en preparación.
- Amplía la validación de series y novelas con el mismo título: alias compartidos ambiguos, confirmación manual, IDs de colección independientes, destinos físicos separados y reportes de capítulos faltantes independientes.
- Las pruebas usan archivos sintéticos. No se ha cambiado la lógica de movimiento ni la base de datos de producción.
- Próximo paso: CI Windows/Linux; si aparece un fallo real, corregirlo de forma conservadora. Después ampliar la matriz de colisiones y recuperación.
