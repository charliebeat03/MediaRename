# MediaRename: contexto de desarrollo y siguiente iteración

## Estado actual
- Repositorio: `charliebeat03/MediaRename`; rama de producción: `main`.
- Versión publicada más reciente: **1.0.0-rc4.7**. RC4.8 aún no se ha publicado.
- Artefacto RC4.7 verificado: ZIP Windows x64 de aproximadamente 40 MB, 176 entradas, ejecutable `MediaRename/Media Rename.exe`; SHA-256 `227e0db91d56b3ee893c23d599597e8b659cf20ea9aa8b6d2a97614e495adb2b`.
- Datos locales: `%LOCALAPPDATA%\\MediaRename`. Nunca borrar, reinicializar ni reemplazar la base SQLite del usuario al actualizar.
- Plataforma objetivo: Windows 10 primero, Windows 11 compatible. El paquete portable se construye en GitHub Actions para evitar exigir herramientas pesadas en el equipo del usuario.
- Política: mover originales; no calcular hashes; no mover archivos desconocidos/ambiguos; conservar correcciones aprendidas; revisión manual antes de organizar casos dudosos.

## Funcionalidad y decisiones consolidadas
- Identificación de series y novelas; estructura por serie/temporada y carpeta de novela.
- Marcadores admitidos: T, Temp, S, Su, Session, Season, E, Episode, Cap y Chapter, con separadores y órdenes variables.
- Ejemplos protegidos: `SUITS 04T7` = temporada 7, episodio 4; `Banshee T3 006` = temporada 3, episodio 6; `Banshee 3-005` = temporada 3, episodio 5.
- Volumen/Volume/Tomo/Parte/Part/Libro/Book no deben convertirse por sí solos en temporada o capítulo.
- Números distractores, marcadores contradictorios y duplicados se prueban con fixtures sintéticos.
- Se detectan huecos de capítulos y se exportan a TXT; los totales esperados se aplican por colección y temporada.
- Historial de movimientos y reversión; la recuperación de reversiones completadas mantiene estado `restored`.
- Los enlaces simbólicos y objetos no regulares durante recuperación quedan en `needs_review`, sin seguir ni alterar el objetivo externo.

## Iteraciones fusionadas
- PR #8: simulación de 3.000 nombres con distractores; CI Windows/Linux aprobada.
- PR #9: preservación de base SQLite sintética esquema v5 a v6; verifica datos, índices y segunda apertura. No demuestra compatibilidad con toda versión histórica ni sustituye pruebas con datos reales.
- PR #10: seguridad de volúmenes y capítulos de novelas; reconoce `Chapter`; CI Windows/Linux y portable aprobadas.
- PR #11: publicación RC4.7 y documentación; artefacto ZIP comprobado.
- PR #12: pruebas de duplicados y separación serie/novela; fusionada en `8bed6f4aa56ff04e7a51a6794a1c6e3bf59b6250`.
- PR #13: recuperación correcta de reversión interrumpida; fusionada en `2088065f5ac4636598b8f13b3598131553b23423`.
- PR #15: recuperación segura ante symlinks y objetos no regulares. Fusionada el 2026-12-05 en `739c4d1f574ee87f13bc91d1d0c7fb9f108393ff`. CI del SHA `adf6ebfc199418dfab98dd7be2d5d0946a0e7f14`: Ubuntu, Windows y build portable Windows x64, todos correctos. Prueba sintética verifica symlink tanto en origen como destino y que el archivo externo queda intacto.
- PR #16: etiquetas de colecciones homónimas en TXT y resumen emergente; pruebas de alias ambiguos; fusionada en `6538ebb3575f97f01b12ae5943a5fd7d5ba4f794`. CI Windows, Ubuntu y build portable Windows x64 aprobadas sobre el SHA final `95c367c3618080651911a45ddedc7b7af02d0ded`.
- La numeración de PR salta de #13 a #15; no se registró una PR #14.

## Iteración completada: PR #16, etiquetas de colecciones homónimas en informes
- Rama: `fix/homonymous-missing-report-labels`.
- Hallazgo confirmado al revisar el código: el informe de capítulos faltantes conserva IDs distintos para una serie y una novela con el mismo título, y la tabla de MissingEpisodesDialog muestra una columna Tipo; sin embargo, el TXT exportado y el resumen emergente de organización omitían el tipo. Dos colecciones homónimas podían aparecer como etiquetas indistinguibles.
- Corrección propuesta en esta rama: anteponer `[Serie]` o `[Novela]` a cada grupo en TXT y en el resumen emergente. No cambia identificación, movimientos, rutas ni datos existentes.
- Pruebas sintéticas añadidas: serie y novela llamadas `Aurora`, ambas con capítulos faltantes, siguen siendo dos grupos y el TXT distingue `[Serie] Aurora - Temporada 1` de `[Novela] Aurora`; alias homónimos de distinto tipo permanecen asociados a IDs distintos y el alias compartido se excluye del mapa automático ambiguo.
- PR #16 fusionada con CI Windows/Linux y build portable aprobadas sobre el SHA final indicado arriba. No cambia el reconocimiento ni las rutas de archivos.
- PR #17: ventanas de revisión y preferencias adaptables al monitor; contenido desplazable y botones fijos visibles; pruebas Qt offscreen. Fusionada el 2026-12-05 en `a275d4dde66d4b5b0c6f1453d8857709bb42f4a2`. CI Windows, Ubuntu y build portable Windows x64 aprobadas sobre el SHA final `ffe1a3178f2408ffa8b525f1c769805afe36067c`.

## Iteración completada: diálogos adaptables a la pantalla
- Hallazgo informado por el usuario: la ventana de revisión de archivos dudosos quedaba parcialmente fuera de pantalla; al intentar moverla se perdía parte de la ventana. Preferencias era demasiado alta y exigía ajustar manualmente el tamaño con las teclas de Windows.
- Trabajo en PR #17: helper común para limitar tamaño y posición al área disponible del monitor; contenido desplazable con barra vertical en revisión y preferencias; botones principales siempre visibles; diálogos adaptables a pantallas pequeñas sin exigir atajos de Windows.
- Se añaden pruebas Qt en modo offscreen para verificar que ambas ventanas respetan los límites del monitor y contienen un área desplazable.
- PR #17 fusionada tras pasar Windows/Linux y build portable. Los botones Guardar/Cancelar y las acciones de revisión quedan fuera del área desplazable para que permanezcan accesibles.
- PR #18: recuperación de movimientos y reversiones cuando falla la sincronización SQLite después de completar el movimiento físico. Fusionada el 2026-12-05 en `33517a92a1c139c982d4f3ecad866650cfdb2306`. CI Windows, Ubuntu y build portable aprobadas sobre el SHA final `537d797dc49f1a8199d1a45eddc2de63f1f8ac9c`.

## Iteración completada: PR #18, recuperación tras fallo de sincronización
- Auditoría de `Organizer.execute()` y `Organizer.reverse()` detectó que, si el movimiento físico terminaba pero la escritura final en SQLite fallaba, los manejadores marcaban la operación como `failed`. La recuperación automática solo consulta operaciones `running`, por lo que el archivo podía estar en el destino correcto mientras la base conservaba la ruta anterior.
- Corrección propuesta en PR #18: después de un movimiento físico completado, un fallo de sincronización deja la operación en `running`, registra `sync_pending` y permite que `recover_interrupted()` reconcilie el estado al reiniciar. Se aplica tanto a movimientos como a reversiones.
- Pruebas sintéticas inyectan fallos de `complete_file_operation` y `complete_reversal`, verifican que el archivo no se pierde y que la recuperación sincroniza `current_path` y los estados `organized`/`restored`.
- PR #18 fusionada después de pasar Windows, Ubuntu y build portable. Las operaciones físicamente completadas quedan en `running` con evento `sync_pending` si falla el registro final, para que el arranque las reconcilie.

## Siguiente trabajo después de PR #20
1. Auditar conflictos de reversión: destino original ocupado, symlink colgante, archivo/directorio no regular, permisos insuficientes, colisión concurrente y fallo entre movimiento físico y sincronización SQLite.
2. Auditar recuperación de operaciones interrumpidas ante estados ambiguos: ambos archivos presentes, ambos ausentes, rutas no verificables y directorios sustituidos.
3. Probar diálogos en resoluciones bajas y monitores con escala DPI alta; ajustar solo si las pruebas revelan desbordamientos.
4. Revisar migraciones SQLite de esquemas v1-v4; la prueba existente cubre v5→v6 y no demuestra compatibilidad con todas las bases antiguas.
5. Solo después de cerrar fallos críticos valorar RC4.8 y generar un ZIP portable nuevo, comprobar integridad y SHA-256. No cambiar ni borrar la base de datos del usuario.

## Reglas permanentes de seguridad y continuidad
- No mover por aproximación archivos desconocidos o ambiguos.
- No inferir temporada/capítulo a partir de números sueltos ni calificadores de volumen.
- No sobrescribir destinos existentes.
- No borrar, reinicializar ni sustituir la base SQLite del usuario.
- No afirmar pruebas con archivos reales si solo se usaron fixtures sintéticos.
- Documentar en este archivo qué se completó, qué commit/PR lo contiene y qué sigue.
- Nunca fusionar una PR hasta validar el SHA exacto en Windows/Linux y el empaquetado portable cuando el workflow lo incluya.


## Iteración completada: PR #19, integridad de copia entre volúmenes
- Auditoría de `_move_without_overwrite()` encontró que comparar solo tamaños no detectaba una modificación del archivo original con igual longitud durante la copia. También se usaba `Path.exists()`, que no detecta symlinks colgantes, y la limpieza del destino parcial no verificaba la identidad del objeto antes de borrarlo.
- Rama de trabajo: `fix/cross-volume-copy-integrity`.
- Cambio propuesto: abrir el origen una sola vez, comparar identidad y metadatos del descriptor antes/después de copiar, comprobar que la ruta siga apuntando al mismo archivo justo antes de retirar el original y limpiar el destino solo si conserva la identidad del archivo creado por esta operación. Los destinos existentes incluyen symlinks colgantes.
- Pruebas nuevas: modificación de contenido con tamaño idéntico durante la copia; sustitución del origen durante la copia; symlink colgante en el destino. La sustitución del origen conserva el archivo nuevo y deja la copia previa en destino para revisión.
- PR #19 fusionada con squash en `131ac211fb72b2c76aa2b63f74c4987d5fe9516c`.
- SHA final validado antes de fusionar: `31bb61ef7855c71744919e78ce9577078fe185d5`; ejecución CI `47527828745`: Windows, Ubuntu y build portable Windows x64 completados correctamente.
- La validación es automatizada y sintética; no equivale a una prueba con bibliotecas de vídeo reales.
- Siguiente: auditar symlinks en componentes padre, permisos, colisiones y conflictos de restauración.


## Seguimiento de PR #19: validación inicial fallida y corrección
- PR: https://github.com/charliebeat03/MediaRename/pull/19
- SHA que se validó inicialmente: `f09bd05c3920b051e6c90953c757e93e01623a25`.
- CI inicial: fallaron las pruebas Linux y Windows; el empaquetado portable quedó omitido por dependencia de los tests.
- Diagnóstico confirmado en los logs: el helper de pruebas `_force_cross_volume_stats` altera `Path.stat()` para simular volúmenes. En Python, `Path.lstat()` también termina usando el método parcheado en esta versión, por lo que comparar su `st_dev` con `os.fstat()` generaba una falsa detección de sustitución antes de copiar. Esto también impedía alcanzar la lógica de cancelación y hacía fallar cuatro pruebas Linux y tres Windows.
- Corrección aplicada en la rama: usar `os.lstat(os.fspath(path))` para obtener metadatos reales del sistema de archivos y no la simulación de `Path.stat()`; en cancelación del hard-link, comprobar identidad del destino antes de eliminarlo.
- PR #19 se fusionó únicamente después de que Windows, Linux y build portable pasaran sobre el mismo SHA final.
- La PR #19 ya está integrada en `main`; no se ha generado RC4.8. La siguiente iteración se centrará en symlinks de directorios padre, permisos y carreras/conflictos de reversión.


## Iteración en curso: auditoría de directorios padre y reversión
- Rama: `audit/parent-symlink-reversal-safety`.
- Hallazgo: `Path.exists()` y `is_file()` siguen componentes padre simbólicos. Aunque se protegía el archivo final, un directorio padre enlazado podía redirigir una organización o restauración fuera de la carpeta elegida.
- Cambio en curso: helper conservador que inspecciona los componentes padre existentes con `os.lstat()`, rechaza symlinks, junctions y componentes que no sean directorios, y falla cerrado si no puede verificar permisos/estado. Se aplica a validación, ejecución, reversión y recuperación de operaciones interrumpidas. La ruta se vuelve a comprobar después de crear directorios.
- Pruebas añadidas: la organización no escribe a través de un directorio de destino simbólico; la reversión no restaura a través de un directorio padre simbólico ni altera el archivo externo.
- Estado: cambios de endurecimiento añadidos después de la primera ejecución CI; esperar una nueva ejecución completa en el SHA actualizado. No fusionar hasta validar los tres trabajos.
- Limitación conocida a evaluar: las comprobaciones de ruta reducen la exposición a symlinks/junctions, pero una carrera hostil que sustituya directorios exactamente entre comprobación y operación requeriría primitivas de filesystem por descriptor específicas de plataforma; no se afirmará protección absoluta frente a esa carrera.


## Iteración completada: PR #20, protección de directorios padre
- PR: https://github.com/charliebeat03/MediaRename/pull/20
- Rama: `audit/parent-symlink-reversal-safety`.
- Hallazgo: proteger solo el archivo final no evita que un componente padre simbólico redirija la operación fuera de la carpeta prevista.
- Cambio: `Organizer._has_unsafe_parent()` inspecciona componentes padre existentes con `os.lstat()`, rechaza symlinks, junctions y componentes que no sean directorios; ante errores de verificación falla de forma conservadora. Se aplica a validación del plan, ejecución, reversión, movimiento físico y recuperación de operaciones interrumpidas. Se vuelve a comprobar el destino tras crear directorios.
- Pruebas: organización bloqueada cuando el directorio padre del destino es un symlink; reversión bloqueada cuando el directorio padre de la ruta original es un symlink. Ambas verifican que el contenido externo permanece intacto.
- PR #20 fusionada con squash en `e5dd1da5e2fc89ceab6d72b96f3c744eaf654020`.
- SHA validado antes de fusionar: `e7ad60e95acb17cc0b8f01c95f3f8aff859f79cc`; ejecución CI `47528559516`: Windows, Ubuntu/Linux y build portable Windows x64 completados correctamente.
- Limitación: las comprobaciones no eliminan por completo una carrera hostil de sustitución de directorios entre comprobación y operación; no se afirma protección absoluta frente a ella.
- No se ha generado RC4.8. La última descarga sigue siendo RC4.7.


## Iteración en curso: auditoría de colisiones durante reversión
- Rama: `audit/reversal-collision-recovery`.
- Hallazgo: los bloques de error de organización y reversión usaban `Path.exists()` para decidir si ambas rutas seguían ocupadas. Un symlink colgante o un directorio creado concurrentemente puede hacer que `exists()` no refleje correctamente el objeto que bloquea el destino, dejando la operación como `failed` en vez de señalar el estado ambiguo.
- Cambio: clasificador conservador basado en `os.path.lexists()` y comprobación de archivo regular. Solo se marca `failed` cuando el origen sigue siendo un archivo regular y el destino está completamente libre; cualquier objeto inesperado, ambas rutas ocupadas o ambas ausentes pasa a `needs_review`.
- Pruebas añadidas: colisión concurrente de reversión con symlink colgante y con directorio. Verifican que el vídeo organizado permanece intacto, que no se sigue el enlace y que la operación queda marcada para revisión.
- Estado: pendiente CI Windows/Linux y build portable sobre el SHA final. No fusionar hasta validar los tres trabajos.


## Iteración completada: PR #21, clasificación segura de colisiones durante reversión
- PR: https://github.com/charliebeat03/MediaRename/pull/21
- Rama: `audit/reversal-collision-recovery`.
- Hallazgo: `Path.exists()` no detecta symlinks colgantes y puede clasificar incorrectamente rutas ocupadas por objetos no regulares. Esto podía dejar una operación ambigua como `failed` en lugar de solicitar revisión manual.
- Cambio: `Organizer._paths_require_review()` usa la detección de presencia que incluye symlinks colgantes y comprueba que el origen sea un archivo regular. Solo se marca `failed` cuando el origen sigue siendo un archivo regular y el destino está completamente ausente. Cualquier objeto inesperado, ambas rutas ocupadas o ambas ausentes queda en `needs_review`. Aplicado a organización y reversión.
- Pruebas sintéticas: symlink colgante creado concurrentemente durante una reversión y directorio creado en la ruta original. Se verifica que el vídeo organizado permanece intacto y que no se sigue ni sobrescribe el objeto de colisión.
- SHA exacto validado: `abbaf95018b5db9d0701c9f85e81437133fdc032`.
- CI: ejecución `47529333579`, conclusión global `success`; pruebas Windows y Ubuntu aprobadas y build portable Windows x64 aprobado sobre el mismo SHA.
- Artefacto CI generado: `MediaRename-Windows-x64`, 40,955,317 bytes; digest ZIP SHA-256 `a32a7d13e6926a52d095fbd0307dba2f5494cea1957de3ea36bde6e4907999ac`. Es un artefacto temporal de CI, no una publicación RC.
- PR #21 fusionada con squash en `8bac7ab4242157827e9ba52b366ee0cfee4a4c45`.
- No se ha publicado RC4.8 ni se ha modificado la base de datos local del usuario. La última descarga oficial continúa siendo RC4.7.

## Siguiente iteración
1. Auditar exhaustivamente `recover_interrupted()` ante estados ambiguos: origen y destino presentes, ambos ausentes, symlink colgante, objeto no regular, directorio padre sustituido y rutas que no se pueden verificar. Añadir pruebas que aseguren que no se pierde ni sobrescribe contenido.
2. Revisar migraciones SQLite de esquemas v1-v4. Localizar la cadena real de migraciones y construir fixtures fieles a cada esquema histórico; verificar filas, claves, índices, restricciones, alias, historial y apertura repetida. No probar contra ni tocar la base de datos personal.
3. Revisar permisos y errores de filesystem en Windows, incluyendo acceso denegado y archivos bloqueados, manteniendo los originales y el estado de revisión coherente.
4. Verificar diálogos con geometrías pequeñas y escalas DPI altas mediante pruebas automatizadas; distinguir claramente lo que se puede validar en CI de lo que requeriría un monitor físico.
5. Mantener RC4.8 bloqueada hasta cerrar hallazgos críticos y verificar un build portable del SHA final integrado. No reemplazar RC4.7 ni entregar una nueva versión antes de comprobar el ZIP, estructura, ejecutable y SHA-256.


## Iteración en curso: verificación de tamaño al recuperar movimientos interrumpidos
- Rama: `audit/recovery-file-size-integrity`.
- Hallazgo: `recover_interrupted()` consideraba completado cualquier movimiento con origen ausente y un archivo regular en destino. Si otro archivo ocupaba esa ruta después de la interrupción, el sistema podía atribuirlo erróneamente a la operación y actualizar `media_files.current_path`.
- Cambio: `running_file_operations()` incluye el tamaño registrado de `media_files`; la recuperación solo marca como completado el caso destino-presente/origen-ausente si el tamaño coincide. Si no coincide o no se puede verificar, pasa a `needs_review` y no actualiza la ruta actual del medio. La comprobación final usa `os.lstat()` y exige archivo regular; también rechaza puntos de reanálisis de Windows para no seguir un symlink/junction sustituido en la última comprobación.
- Prueba añadida: se simula la desaparición del origen y la aparición de un archivo distinto, de tamaño diferente, en destino. Se comprueba que el archivo sustituto no se toca, que la operación queda en revisión y que SQLite conserva la ruta previa. Otra prueba simula la sustitución de destino por un symlink del mismo tamaño justo antes de la comprobación final y verifica que el objetivo externo permanece intacto.
- Limitación deliberada: el tamaño no demuestra identidad del contenido. No se calculan hashes porque el requisito del proyecto es no hacer hashing; un archivo sustituto del mismo tamaño no se puede distinguir de forma fiable tras una interrupción y seguirá siendo una limitación que debe explicarse.
- Estado: pendiente CI Windows/Linux y build portable sobre el SHA final. No fusionar hasta validar los tres trabajos.


### Seguimiento de CI y corrección de la prueba de symlink
- La ejecución 47530458896 sobre el SHA c8ec8e85249cad7a59d62030aa1341b54a20abba falló en Windows y Linux por una aserción incorrecta de la nueva prueba, no por la lógica de recuperación: el propio test parcheaba Path.is_symlink() para simular una observación obsoleta y luego usaba ese mismo método parcheado para comprobar que el symlink seguía existiendo.
- Corrección: la aserción final usa la referencia original no parcheada (original_is_symlink(destination)), manteniendo la simulación de la carrera durante la ejecución.
- Commit de corrección: 52a1f6ab44da98deedfbf9ace286f287a2b69a07.
- Nueva CI sobre el SHA actualizado pendiente; la PR permanece abierta y no debe fusionarse hasta que Windows, Linux y build portable pasen.


## Iteración completada: PR #22, recuperación conservadora de movimientos interrumpidos
- PR: https://github.com/charliebeat03/MediaRename/pull/22
- Rama: `audit/recovery-file-size-integrity`.
- Hallazgo: la recuperación podía atribuir a un movimiento un archivo ajeno que hubiera ocupado el destino después de la interrupción, con origen ausente.
- Cambio: `running_file_operations()` aporta el tamaño registrado del medio; la recuperación exige destino regular y tamaño coincidente antes de reconciliar. Si falta, no coincide o no se puede verificar, conserva la ruta previa de SQLite y marca `needs_review`. La verificación final usa `os.lstat()` y rechaza symlinks/junctions o puntos de reanálisis.
- Pruebas sintéticas: archivo sustituto de tamaño distinto y sustitución de último momento por symlink. Se verifica que no se toca el objeto ajeno ni se actualiza la ruta actual del medio.
- Limitación: el tamaño no prueba identidad; un archivo sustituto del mismo tamaño no puede distinguirse sin verificar contenido. No se introducen hashes.
- SHA exacto validado: `cc2d168053c66d77dfc8bd97fca8741b98c99e45`.
- CI: ejecución `47530893230`, Windows, Ubuntu/Linux y build portable Windows x64 completados correctamente sobre ese SHA.
- PR #22 fusionada con squash en `4e301395da182691daaa5ef00ee47e0aa6c8ccd7`.
- No se publica RC4.8. RC4.7 sigue siendo la última descarga oficial.

## Siguiente iteración: auditoría de migraciones SQLite v1-v4
1. Localizar la cadena real de migraciones, los esquemas históricos y la versión actual; no asumir que los esquemas v1-v4 se pueden reconstruir a partir de la versión actual.
2. Crear fixtures históricos fieles a cada versión, preferiblemente a partir de scripts/migraciones del repositorio o snapshots versionados. No usar ni tocar la base personal.
3. Ejecutar migración v1→actual, v2→actual, v3→actual y v4→actual, verificando datos y relaciones: colecciones, alias, archivos, resultados de identificación, reglas aprendidas, elementos de revisión, operaciones e historial, según existieran en cada versión.
4. Verificar índices, claves foráneas, restricciones, valores por defecto, integridad SQLite, apertura repetida y que la migración no duplique filas.
5. Añadir pruebas de regresión que detecten pérdida de datos y documentar cualquier versión histórica que no pueda soportarse con evidencia.
6. Abrir PR pequeña; no fusionar hasta CI Windows/Linux y build portable pasen sobre el SHA exacto.
7. Después continuar con permisos/errores de filesystem y validación DPI. RC4.8 sigue bloqueada hasta cerrar hallazgos críticos y verificar el artefacto final integrado.


## Seguimiento de auditoría de migraciones SQLite: PR #23 abierta
- PR: https://github.com/charliebeat03/MediaRename/pull/23
- Rama: `test/sqlite-migrations-v1-v4-preservation`.
- Añadida prueba parametrizada para snapshots sintéticos v1, v2, v3 y v4. Los fixtures se construyen con las DDL de migración documentadas y la forma antigua C# conocida; no son copias binarias de instalaciones reales.
- Verificaciones: conservación de preferencias, colecciones, temporadas, rutas y metadatos de medios, revisiones, operaciones, historial, avisos, alias, reglas aprendidas, identificaciones y episodios esperados/faltantes según la versión; integridad SQLite, claves foráneas, índices v5/v6, columna `context_signature` y segunda apertura sin duplicados.
- No hay cambios de producción ni acceso a la base de datos personal.
- SHA actual de la PR: `a819402ff1c948b4374afbf53f75106cabf29e0d`.
- CI ejecución `47531462466`: en curso; Windows iniciando y Ubuntu en cola. No fusionar hasta que Windows, Linux y build portable pasen sobre el mismo SHA.
- Tras CI, revisar cualquier fallo y ampliar el fixture si revela una diferencia real del esquema. Mantener explícito que fixtures sintéticos no prueban una base binaria histórica no disponible.

- Primera CI de la PR #23: ejecución `47531462466`. Linux detectó dos fallos en la prueba parametrizada v1/v2: el fixture no contenía alias/reglas/identificaciones/episodios porque esas tablas y registros aún no existían en esas versiones, pero la aserción los exigía como si fueran datos históricos. La lógica de migración no falló.
- Corrección en el SHA `92863cf3b305feaa4c0b216e8b3c87e61e2b213c`: las pruebas ahora verifican que los datos de las tablas añadidas en v3 se conservan para v3/v4 y que esas tablas quedan vacías, sin inventar filas, para v1/v2.
- Nueva ejecución CI `47531562771` sobre el SHA actualizado: en cola/en curso. Mantener la PR abierta hasta validar Windows, Linux y build portable.

- Segunda CI de PR #23, ejecución `47531562771`: Windows y Linux fallaron por la misma aserción de segunda apertura. La primera validación ya era correcta; el error estaba en el bloque final, que exigía una fila en `aliases` y `learned_rules` para v1/v2 aunque esas tablas se introducen en v3 y correctamente permanecían vacías. Resultado: 149 pruebas pasaron y 2 fallaron por esa expectativa incorrecta.
- Corrección adicional en el SHA `c55a60249e15a9888c30e8d3e418f53f853427cd`: la comprobación de segunda apertura ahora espera una fila para v3/v4 y cero para v1/v2. La PR sigue abierta; exigir CI completa sobre el SHA actualizado antes de fusionar.


## Corrección de alcance y fidelidad de fixtures en PR #23
- Revisión de la DDL histórica en `mediarename/data/database.py` (commit histórico `14b9522f7db0`) confirmó que el esquema Python v1 ya contiene `aliases`, `learned_rules`, `identification_results`, `expected_episodes`, `missing_episodes` y `context_signature`. La migración v3 usa `CREATE TABLE IF NOT EXISTS` para completar esquemas C# antiguos, no porque esas tablas faltaran en todo snapshot Python v1/v2.
- Se corrigió el fixture parametrizado v1-v4 para reflejar esa DDL real: v1 sin `scan_job_warnings`, v2+ con avisos; los registros de alias/reglas/identificación/episodios se preservan en todas las versiones Python. La DDL también refleja restricciones, índices, valores por defecto y relaciones de la versión.
- Se añadió un caso separado de esquema C# v0.1/v0.2 con `user_version=2`, basado en la forma ya documentada en `tests/test_scanner_database.py`: sin tablas v3 y sin `context_signature`. Incluye filas históricas en ajustes, escaneo, colección, temporada, medio, revisión, operación, historial y avisos; verifica migraciones v3/v4, índices posteriores, integridad y segunda apertura.
- La descripción de PR #23 se actualizó para distinguir snapshots Python versionados del esquema C# antiguo, y para no atribuir a las versiones Python una estructura que no tenían.
- Último SHA de la rama al actualizar este registro: `dea480695246bc13a6975a16378c45604c2c0fb4`; ejecución CI `47532305033` iniciada sobre ese SHA. Comprobar también la ejecución posterior correspondiente al SHA final más reciente antes de fusionar.
- PR #23 sigue abierta. No fusionar hasta CI Windows/Linux y build portable aprobados sobre el mismo SHA final.

- CI de la revisión de fixtures, ejecución `47532305033` sobre el SHA `dea480695246bc13a6975a16378c45604c2c0fb4`: el snapshot Python v1-v4 pasó en Linux; el nuevo caso C# v2 falló antes de ejecutar la migración por un error de sintaxis en el SQL sintético: al quitar restricciones `UNIQUE` quedaba una coma final en la DDL. Se corrige normalizando comas antes de cerrar las tablas. La suite reportó 151 pruebas correctas y una falla en ese fixture; no fue un fallo de producción.
- Commit de corrección del fixture: `80ca2f37381334c86b78c84a4bcebde63e6b7373`. CI nueva pendiente; no fusionar hasta Windows, Linux y portable en este SHA.

- Estado actualizado de CI para SHA `80ca2f37381334c86b78c84a4bcebde63e6b7373`, ejecución `47532407820`: pruebas Windows y Linux aprobadas; build portable Windows x64 todavía ejecutándose (compilación PyInstaller en curso). La PR #23 continúa abierta y no se fusiona hasta el resultado portable.


## Iteración completada: PR #23, migraciones SQLite históricas v1-v4
- PR: https://github.com/charliebeat03/MediaRename/pull/23
- Rama: `test/sqlite-migrations-v1-v4-preservation`.
- Revisión de la historia de `mediarename/data/database.py` confirmó que la DDL Python v1 ya contiene alias, reglas aprendidas, identificaciones, episodios esperados/faltantes y `context_signature`; v2 añade avisos. Se ajustaron los snapshots para representar esa estructura real, en vez de inventar una aparición tardía de esas tablas.
- Añadido un caso separado del esquema C# v0.1/v0.2 con `user_version=2`, sin tablas v3 ni `context_signature`, que verifica conservación de datos al ejecutar las migraciones v3 y v4, creación de índices v3/v5/v6, integridad referencial y segunda apertura.
- Pruebas cubren preferencias, colecciones, temporadas, archivos/rutas, revisiones, operaciones, historial, avisos, alias, reglas, identificaciones, episodios esperados/faltantes y valores de `context_signature`.
- No cambia código de producción y nunca accede a la base de datos personal.
- SHA validado: `80ca2f37381334c86b78c84a4bcebde63e6b7373`.
- CI ejecución `47532407820`: Windows, Ubuntu/Linux y build portable Windows x64 completados correctamente sobre el mismo SHA.
- Artefacto CI temporal `MediaRename-Windows-x64`: 40,956,088 bytes; SHA-256 `e52c65ed7ebad35019098c6ab3eff0c3523fefeba1bc165fc54a859ed70acae8`. No es una publicación RC.
- PR #23 fusionada con squash en `6d8567aa600c83ccae5d046fa005e8db50ce6cc4`.
- RC4.8 no se publica todavía; RC4.7 continúa siendo la última versión oficial.

## Siguiente iteración: auditoría de permisos y archivos bloqueados en Windows
1. Revisar los caminos de error en `Organizer.execute()`, `reverse()` y `_move_without_overwrite()` cuando se deniega la creación de carpetas, lectura del origen, creación del destino o retirada del original.
2. Añadir pruebas que inyecten `PermissionError` en cada punto relevante y comprueben bytes, presencia de rutas, estado SQLite y registro de historial. Un fallo no puede dejar un archivo parcialmente borrado ni limpiar un destino que haya sido sustituido.
3. Diferenciar los fallos recuperables (origen intacto y destino ausente) de estados ambiguos (ambas rutas presentes o ruta no verificable), que deben quedar en `needs_review`.
4. Revisar las pruebas existentes de bloqueo de archivo y añadir casos de reversión, si falta cobertura.
5. Si la auditoría descubre un fallo real, corregirlo con pruebas de regresión; si el comportamiento actual ya es seguro, registrar la evidencia y no introducir cambios innecesarios.
6. PR pequeña, CI Windows/Linux y build portable sobre SHA exacto. Después revisar diálogos en resoluciones bajas y escalas DPI altas. Mantener RC4.8 bloqueada.


## Seguimiento de PR #24: auditoría de permisos y archivos bloqueados
- PR: https://github.com/charliebeat03/MediaRename/pull/24
- Rama: `audit/windows-permission-failure-safety`.
- Añadidas cinco pruebas de regresión sin cambios de producción: denegación al crear carpeta de destino, leer el original, crear el destino, retirar el original tras copia entre volúmenes y retirar el archivo organizado durante reversión.
- Las pruebas verifican que los bytes originales se conservan, que solo se elimina una copia creada por la operación cuando el original sigue intacto, y que los estados finales sean `failed` o `needs_review` según la ambigüedad de las rutas.
- SHA de la rama: `81ae57983486ca1934763054866ed6e4e4d77ddd`.
- CI ejecución `47532839406`: en cola al registrar esta actualización. No fusionar hasta validar Windows, Linux y build portable Windows x64 sobre el SHA exacto.
- Si todas las pruebas pasan, la conclusión será que estos fallos ya se manejan de forma conservadora; no se añadirá lógica de producción sin un fallo demostrado.

- Ajuste de prueba antes de validar: la prueba de lectura denegada restaura el método original `Path.open` después de ejecutar la operación, para que la comprobación posterior de los bytes no quede afectada por el monkeypatch de la denegación.
- SHA actualizado de PR #24: `5cb0a1ac1ee6b11665bc0ee4659c09ddd5d7a477`; nueva CI `47532896162` en cola. La ejecución previa `47532839406` corresponde al SHA anterior y no autoriza la fusión.

- CI inicial de PR #24, ejecución `47532839406`, SHA anterior `81ae57983486ca1934763054866ed6e4e4d77ddd`: Linux falló en la aserción de bytes porque el propio test mantenía parcheado `Path.open` para denegar la lectura y luego intentaba leer el original con ese método. Se corrigió restaurando `Path.open` original después de ejecutar la operación; no fue un fallo de producción.
- Nueva CI sobre SHA `5cb0a1ac1ee6b11665bc0ee4659c09ddd5d7a477`, ejecución `47532896162`: Windows y Ubuntu/Linux aprobados; build portable Windows x64 en cola. La PR sigue abierta hasta validar el empaquetado.


## Seguimiento de PR #25: geometría mínima de diálogos y escalado DPI
- PR: https://github.com/charliebeat03/MediaRename/pull/25
- Rama: `fix/tiny-screen-dialog-sizing`.
- Hallazgo: `fit_dialog_to_screen()` imponía mínimos absolutos de 320x280 píxeles aunque el área lógica disponible fuese menor. En pantallas pequeñas o con escalado DPI elevado, el diálogo podía exceder el monitor pese al ajuste responsive.
- Cambio: calcular el espacio en píxeles lógicos a partir de `QScreen.availableGeometry()`, reducir márgenes cuando sea necesario y limitar tanto tamaño como mínimos al área real.
- Pruebas sintéticas nuevas para geometrías 240x180 y 24x16; verifican dimensiones, mínimos y posición dentro del área. Las pruebas existentes de ReviewDialog y PreferencesDialog siguen comprobando las áreas desplazables.
- No se afirma validación física en monitores reales ni de todos los controladores DPI.
- SHA actual: `4f1a8ebb0c8132cb8ce87f7e9bda53e6c2c4dd30`. CI de esa rama iniciada; revisar la ejecución más reciente antes de fusionar.


## Iteración completada: PR #24, permisos y archivos bloqueados
- PR: https://github.com/charliebeat03/MediaRename/pull/24
- Rama: `audit/windows-permission-failure-safety`.
- Cinco pruebas nuevas verifican denegación al crear la carpeta de destino, leer el original, crear el archivo de destino, retirar el original tras una copia entre volúmenes y retirar el archivo organizado durante reversión.
- Resultado: no se detectó fallo de producción en estos escenarios. Los originales permanecen intactos; cuando la copia entre volúmenes no puede finalizar porque no se puede retirar el original, se limpia solo la copia creada por la operación y se conserva el original; si la reversión deja ambas rutas presentes, pasa a `needs_review`.
- Se corrigió una aserción de test que mantenía parcheado `Path.open` durante la lectura posterior. La suite final pasó.
- SHA validado: `5cb0a1ac1ee6b11665bc0ee4659c09ddd5d7a477`.
- CI ejecución `47532896162`: Windows, Ubuntu/Linux y build portable Windows x64 completados correctamente sobre el mismo SHA.
- Artefacto CI temporal `MediaRename-Windows-x64`: 40,956,857 bytes; SHA-256 `549c8b1c6645441c0407fa35f1bddb1cc1539f1013e821be074ce617acd9cb94`. No es una publicación RC.
- PR #24 fusionada con squash en `3a13e91ceb46fdc3d012f6d328c9c716b80ca6c6`.
- No se necesitó modificar código de producción.

## Seguimiento actualizado de PR #25: geometría de diálogos y DPI
- PR: https://github.com/charliebeat03/MediaRename/pull/25
- SHA actual: `4f1a8ebb0c8132cb8ce87f7e9bda53e6c2c4dd30`.
- CI ejecución `47533139932`: Linux aprobó; Windows sigue ejecutando la suite. Hay que validar también build portable sobre el mismo SHA antes de fusionar.
- La rama se creó antes de fusionar PR #24 y toca archivos distintos; comprobar estado de mergeabilidad y SHA base actualizado antes de integrar.


## Hallazgo posterior a integrar PR #23: prueba de copia concurrente no portable entre sistemas
- La ejecución push `47532683918` sobre main SHA `6d8567aa600c83ccae5d046fa005e8db50ce6cc4` falló en Windows: `test_cross_volume_copy_preserves_source_changed_during_copy` esperaba modificar el archivo mientras el descriptor de copia seguía abierto.
- Log exacto: Windows devolvió `WinError 32` (archivo en uso), por lo que el mensaje no coincidía con el texto específico de cambio detectado por la copia. El resultado fue 1 fallo, 149 pruebas correctas, 1 omitida y 1 excluida. Linux pasó.
- Esto es una diferencia real del sharing mode de Windows, no un fallo de producción: en Windows la escritura concurrente queda bloqueada y el original mantiene los bytes A; en POSIX la escritura puede ocurrir y el código detecta el cambio, conservando los bytes B en origen. En ambos casos se exige limpiar el destino parcial.
- PR #26: https://github.com/charliebeat03/MediaRename/pull/26
- Rama: `test/windows-cross-volume-locking-behavior`; SHA `958cddaeaef3cce895e819c1cb853731d7ae2297`.
- Cambio solo de prueba, sin cambios de producción. CI ejecución `47533380534` en cola; no fusionar hasta Windows/Linux y build portable aprobados sobre el SHA exacto.


## Iteración completada: PR #25, ajuste de geometría en pantallas pequeñas
- PR: https://github.com/charliebeat03/MediaRename/pull/25
- Rama: `fix/tiny-screen-dialog-sizing`.
- Hallazgo: el helper imponía límites absolutos de 320x280 px incluso cuando el área lógica disponible era menor. Con escalado DPI elevado o una pantalla pequeña, el diálogo podía volver a exceder el monitor.
- Cambio: el cálculo usa `QScreen.availableGeometry()` en píxeles lógicos, adapta los márgenes y limita dimensiones y mínimos al área real.
- Pruebas nuevas: geometrías 240x180 y 24x16; verifican tamaño, mínimos y posición dentro del área. Se mantienen pruebas de ReviewDialog y PreferencesDialog con scroll.
- SHA validado: `4f1a8ebb0c8132cb8ce87f7e9bda53e6c2c4dd30`.
- CI ejecución `47533139932`: Windows, Ubuntu/Linux y build portable Windows x64 completados correctamente sobre ese SHA.
- PR #25 fusionada con squash en `488d6642bcaca402f4ee6665d301375f93ae4cf4`.
- Alcance: pruebas de geometría sintética y Qt offscreen. No se afirma prueba física con monitores de distintas densidades DPI; eso sigue requiriendo validación manual en hardware.

- Primera CI de PR #26, ejecución `47533380534`, SHA `958cddaeaef3cce895e819c1cb853731d7ae2297`: Linux pasó, pero Windows mostró que el sistema de archivos/descriptor puede permitir la escritura concurrente además de bloquearla. El primer ajuste asumía siempre bloqueo y la aserción falló porque el origen sí cambió a bytes B. No fue un fallo de producción.
- Corrección: la prueba ahora registra explícitamente si la mutación se completó o fue bloqueada. Si se completó, exige bytes B y detección del cambio; si fue bloqueada, exige bytes A. En ambos casos exige error de operación y limpieza del destino parcial. SHA actualizado `5615c5e9787c6a7c0d692012a1a93968076a42e0`; CI nueva `47533570760` en cola.

- CI actualizada de PR #26 sobre SHA `5615c5e9787c6a7c0d692012a1a93968076a42e0`, ejecución `47533570760`: Linux aprobó; Windows está ejecutando la suite. La PR sigue abierta y falta también build portable.
- CI push de main tras integrar PR #25, ejecución `47533484764`: pruebas Windows/Linux aprobadas; build portable Windows x64 en curso. La ejecución push anterior tras PR #23 que falló en Windows fue seguida por otra ejecución push sobre main que sí pasó, lo que confirma que el escenario tenía un componente dependiente del comportamiento de sharing/FS. PR #26 estabiliza esa prueba sin alterar producción.


## Iteración completada: PR #27, estabilización de prueba de copia concurrente
- PR: https://github.com/charliebeat03/MediaRename/pull/27
- Rama: `test/windows-cross-volume-locking-main-sync`, creada directamente desde el `main` actualizado para evitar integrar una rama divergida.
- Cambio exclusivo de pruebas en `tests/test_organizer.py`: el test registra si el sistema de archivos permite la modificación concurrente del origen o la bloquea. En ambos casos exige que la operación falle de forma segura, conserve el original y limpie la copia parcial; si la mutación se permite, verifica los bytes modificados; si se bloquea, verifica los bytes originales.
- SHA exacto validado: `57296cbe508e9c59faad91be3fa7311454493897`.
- CI ejecución `47561514819`: Windows, Ubuntu/Linux y build portable Windows x64 completados correctamente sobre el mismo SHA.
- PR #27 fusionada con squash en `fa292a65b839fe67547a9a64676fdf049d585a58`.
- No hubo cambios en código de producción ni en datos locales. La PR #26 queda como antecedente validado, pero la corrección integrada y validada sobre la base actual es la PR #27.
- No se publica RC4.8; RC4.7 continúa siendo la última versión oficial.

## Siguiente iteración: auditoría profunda de recuperación interrumpida
1. Ampliar pruebas de `recover_interrupted()` para estados origen/destino: ambos presentes, ambos ausentes, symlink colgante, directorio y archivo no regular, error de permisos al consultar rutas, y sustitución de padre entre estados observados.
2. Verificar para cada escenario bytes y existencia de ambos objetos, estado de operación, `media_files.current_path`, historial y que nunca se borre ni sobrescriba un objeto ajeno.
3. Revisar específicamente si la clasificación de ruta puede seguir enlaces simbólicos en las comprobaciones `is_file()` y `is_symlink()`; endurecer solo si una prueba demuestra un camino inseguro.
4. Mantener pruebas sintéticas aisladas de la base personal; no calcular hashes ni cambiar el formato de almacenamiento.
5. Abrir PR pequeña y exigir Windows, Linux y build portable sobre el SHA exacto antes de integrar.
6. Tras cerrar esta auditoría, revisar manualmente la experiencia de diálogos en hardware si se dispone de un monitor de baja resolución/DPI; las pruebas offscreen no sustituyen esa comprobación.
7. RC4.8 sigue bloqueada hasta cerrar hallazgos críticos y validar el ZIP portable generado desde el SHA final integrado.


## Iteración en curso: PR #28, rutas inaccesibles durante recuperación
- PR: https://github.com/charliebeat03/MediaRename/pull/28
- Hallazgo: `os.path.lexists()` puede devolver False cuando no logra inspeccionar una ruta por un error de acceso. La recuperación podía confundir una ruta no verificable con una ruta ausente y marcar `failed`, aunque el estado real fuese desconocido.
- Cambio propuesto: helper triestado `_path_presence()` distingue presente, ausente y no verificable. `recover_interrupted()` y el clasificador de errores envían los estados no verificables a `needs_review`; no actualizan `media_files.current_path` ni mueven/borran archivos.
- Prueba: inyecta `PermissionError` al inspeccionar el destino y comprueba estado `needs_review`, bytes originales, ausencia de destino, ruta/estado de SQLite e historial.
- SHA inicial `bd1c3fb310732a376c3a3b24f86004366a50efec`, CI `47562319312`: Linux detectó únicamente una diferencia de mayúsculas en la aserción del texto de error; 159 pruebas pasaron y una falló. No fue un fallo de producción.
- Aserción corregida para comparar el texto normalizado. SHA actualizado `af658f40c2d45086a6bce1560443e27250b099fb`, CI `47562415053`: Linux aprobado; Windows continúa ejecutando la suite; build portable pendiente. No fusionar hasta que los tres trabajos pasen sobre este SHA exacto.
- PR #28 sigue abierta. No se han tocado datos personales ni se ha publicado RC4.8.


## Iteración completada: PR #29, recuperación conservadora de rutas inaccesibles
- PR: https://github.com/charliebeat03/MediaRename/pull/29
- Rama: `audit/recovery-inaccessible-paths-main-sync`, creada desde el `main` actualizado para evitar arrastrar commits/documentación desfasados de la PR #28.
- Hallazgo: durante `recover_interrupted()`, una inspección de ruta que falla por permisos u otro `OSError` no equivale a una ruta ausente. Tratarla como ausente podía clasificar incorrectamente una operación ambigua como `failed`.
- Cambio: `Organizer._path_presence()` devuelve presente, ausente o no verificable usando `os.lstat()`. Si origen o destino no se pueden verificar, la recuperación marca `needs_review`, registra el detalle y no modifica `media_files.current_path`. El clasificador de errores también considera ambigua una presencia desconocida.
- Prueba nueva: `test_recovery_marks_inaccessible_final_path_for_manual_review`, inyecta `PermissionError` al consultar el destino y verifica estado de operación, bytes del origen, ausencia del destino, ruta/estado del medio e historial.
- SHA exacto validado antes de fusionar: `105f464a1b4c10053f17fea8da246295c65467b8`.
- CI ejecución `47565850027`: Windows, Ubuntu/Linux y build portable Windows x64 completados correctamente sobre ese mismo SHA.
- PR #29 fusionada con squash en `da5ae97ba5c105f05e92b617cac8143449f77d49`.
- PR #28 cerrada como supersedida; su corrección quedó reproducida sobre main y no se descartó ningún cambio.
- No se tocó la base de datos personal ni archivos de usuario. No se calculan hashes ni se cambió el esquema SQLite.
- RC4.8 sigue bloqueada; RC4.7 permanece como última versión oficial.

## Siguiente iteración: ampliar matriz de estados ambiguos en recuperación
1. Revisar y probar explícitamente los cuatro estados de presencia de origen/destino: ambos presentes, ambos ausentes, solo origen y solo destino; comprobar que solo los estados inequívocos se reconcilian automáticamente.
2. Añadir escenarios de symlink colgante, directorio u objeto no regular en cada ruta, y verificar que no se siguen ni sobrescriben objetos ajenos.
3. Revisar carreras de sustitución de ruta entre la inspección y la reconciliación. Documentar las limitaciones de las APIs de rutas de Python/Windows; no afirmar protección absoluta si no se usan primitivas atómicas por descriptor.
4. En cada prueba verificar bytes, existencia/tipo de ambos objetos, estado de operación, `media_files.current_path` e historial; nunca borrar contenido ajeno.
5. PR pequeña, CI Windows/Linux y build portable sobre el SHA exacto. Mantener RC4.8 bloqueada hasta cerrar la auditoría crítica.


## Seguimiento adicional: recuperación y copia entre volúmenes (diciembre 2026)

### Integración de pruebas directas en main
- Tras cerrar PR #29, se añadieron directamente a `main` dos commits de pruebas por un error al seleccionar la rama: `79ba53080a4c021cb6aef336f4071521136a195c` y `bbcd5631ef2ed3c84cacc6670bb3de94b4721c76`.
- Añaden cobertura de symlinks colgantes y directorios en origen/destino durante recuperación. El segundo commit corrige el comportamiento de los casos donde Windows no permite crear symlinks, de modo que no se omitan las pruebas de directorios.
- CI del SHA final `bbcd5631ef2ed3c84cacc6670bb3de94b4721c76`, ejecución `47568175137`: Ubuntu/Linux, Windows y build portable Windows x64 completados correctamente.
- Estos commits cambiaron solo pruebas, no código de producción ni datos. Se registra expresamente que fueron directos a main por error; el flujo normal vuelve a ser rama + PR.

### Iteración completada: PR #30, matriz de recuperación y carreras de sustitución
- PR: https://github.com/charliebeat03/MediaRename/pull/30
- Rama: `audit/recovery-state-matrix-and-races`.
- SHA exacto validado: `2783b7cc238f88664bc18c86da27b97c6d650e96`.
- CI ejecución `47569951575`: Windows, Ubuntu/Linux y build portable Windows x64 completados correctamente sobre el mismo SHA. La suite Linux reportó 165 pruebas aprobadas.
- Artefacto CI temporal `MediaRename-Windows-x64`: 40,957,361 bytes; SHA-256 `4af3caed8c70fce7d6c2adbf559b8c2fb5e41f181200cf10dc01ae5a1b53c8dc`; artefacto ID `15954036350`, caduca el 2027-01-04. Es un artefacto de CI, no una RC publicada.
- Amplía la matriz de recuperación de movimientos y reversiones a los cuatro estados: solo origen, solo destino, ambos presentes y ambos ausentes. Comprueba bytes, rutas, estado de operación, `media_files.current_path/status` e historial.
- Añade sustitución de rutas por symlink colgante o directorio después de la primera inspección, en origen y destino. La recuperación vuelve a comprobar presencia y deriva cambios/no verificables a `needs_review`.
- En copia entre volúmenes, revalida identidad, tipo y tamaño del destino después de copiar metadatos y antes de retirar el original. La prueba sustituye el destino durante `copystat` y exige conservar el original, preservar el archivo externo y dejar la operación en revisión.
- Durante CI se corrigieron expectativas incorrectas de fixtures y se hizo determinista la prueba de sustitución manteniendo vivo el archivo desplazado; las validaciones finales corresponden al SHA indicado arriba.
- PR #30 fusionada con squash en `82a0c2fdb58b34c65d7248d2d52620badd3809e4`.
- No se calcularon hashes de medios, no se cambió el esquema SQLite y no se accedió a datos personales. Las comprobaciones reducen carreras, pero no hacen atómica una secuencia de filesystem frente a un proceso hostil que sustituya rutas después de la última inspección.
- RC4.8 sigue sin publicarse; RC4.7 continúa siendo la última versión oficial.

## Siguiente iteración: auditoría agrupada de ejecución y reversión ante sustituciones concurrentes
1. Revisar conjuntamente `Organizer.execute()`, `reverse()` y `_move_without_overwrite()` después de PR #30, buscando ventanas entre validación, movimiento físico, limpieza y sincronización SQLite.
2. Cubrir por pruebas sustitución del origen y del destino durante reversión, incluidos symlink colgante, directorio, archivo ajeno y fallo de permisos al volver a inspeccionar; comprobar que nunca se borra un objeto no creado por la operación.
3. Cubrir cancelación y excepciones después de completar el movimiento físico y antes de sincronizar SQLite, tanto al organizar como al restaurar. Verificar recuperación, estado, ruta actual e historial.
4. Revisar la consistencia entre el identificador del objeto creado, el estado de la operación y la limpieza tras fallos. Si la lógica existente es segura, añadir pruebas sin cambios innecesarios de producción.
5. Ejecutar un grupo amplio de regresiones en una sola PR, con fixtures aislados, sin hashes de contenido ni acceso a datos locales.
6. CI Windows/Linux y build portable Windows x64 deben pasar sobre el SHA exacto antes de fusionar.
7. Después de esta tanda, realizar una revisión global de versiones, migraciones, configuración portable, conservación de datos, identificación de nombres y empaquetado. Mantener RC4.8 bloqueada hasta cerrar hallazgos críticos y verificar el ZIP final.


## Iteración completada: PR #31, sustituciones concurrentes durante reversión
- PR: https://github.com/charliebeat03/MediaRename/pull/31
- Rama: `audit/reversal-concurrent-replacement-matrix`.
- SHA exacto validado: `e5a5602c449ee2d7e4e7bf0f93f74c396a6dbc30`.
- CI ejecución `47571426829`: pruebas Windows, Ubuntu/Linux y build portable Windows x64 completados correctamente sobre el mismo SHA. El artefacto portable terminó de construirse y subirse.
- Pruebas añadidas: sustitución del archivo organizado por symlink colgante/directorio tras la prevalidación; aparición de archivo ajeno, symlink colgante o directorio en la ruta original; sustitución del destino durante una reversión simulada entre volúmenes.
- Verificaciones: bytes del original y de objetos externos, estado de operación, `media_files.current_path/status` e historial `reversal_needs_review`. Los casos de symlink se omiten individualmente si Windows no permite crearlos; los casos de directorio/archivo continúan.
- PR #31 fusionada con squash en `d575a52fcfff9ae670f7f8be2bf84a7444d4bf43`.
- Alcance: pruebas sintéticas; no cambió código de producción ni esquema SQLite. No se accedió a la base personal ni se calcularon hashes de medios.
- RC4.8 sigue bloqueada; RC4.7 continúa siendo la última versión oficial.

## Siguiente iteración: cancelación y fallos entre movimiento físico y sincronización
1. Revisar las pruebas ya existentes de PR #18 para no duplicar los casos básicos de fallo en `complete_file_operation` y `complete_reversal`.
2. Ampliar la matriz de cancelación durante copia entre volúmenes: cancelación antes de copiar, durante la copia, después de escribir todos los bytes y antes de retirar el origen. Comprobar limpieza solo de la copia creada, conservación del original y estado `cancelled` o `needs_review` según el estado real de las rutas.
3. Inyectar excepciones en los límites inmediatamente posteriores al movimiento físico y antes/durante la sincronización SQLite, para organización y reversión. Verificar `running/sync_pending`, historial, `current_path/status` y reconciliación tras reinicio.
4. Probar fallos secundarios al registrar `sync_pending` y fallos de reconciliación, sin que la prueba dependa de la misma conexión SQLite fallida para sus aserciones.
5. Probar que una excepción de callback/progreso no deja una operación físicamente completada marcada incorrectamente como cancelada ni borra una ruta ajena.
6. Agrupar escenarios relacionados en una PR sobre rama creada desde el `main` actualizado. Solo modificar producción si una prueba demuestra un defecto reproducible.
7. Exigir CI Windows/Linux y build portable Windows x64 sobre el SHA exacto; actualizar este documento después de integrar.
8. Después de esta tanda, realizar auditoría global de versiones, migraciones, configuración portable, conservación de datos, identificación de nombres y empaquetado. No publicar RC4.8 hasta cerrar los hallazgos críticos y verificar el ZIP final.


## Iteración en curso: PR #32, límites de cancelación y sincronización SQLite
- PR: https://github.com/charliebeat03/MediaRename/pull/32
- Rama: `audit/cancellation-sync-boundary-matrix`.
- SHA actual: `018815875912fe7051285a6d93892678dd65f578`.
- Hallazgo reproducible: `Organizer.execute()` capturaba `MoveCancelled` como cancelación del usuario incluso si la excepción surgía después de completar el movimiento físico, por ejemplo desde `complete_file_operation()`. Eso podía dejar un archivo en destino con operación `cancelled`, estado que la recuperación automática no procesa.
- Corrección: si el movimiento físico ya terminó, la excepción se maneja como sincronización pendiente (`running/sync_pending`); solo se marca `cancelled` si el movimiento físico todavía no se completó.
- Cinco pruebas nuevas: excepción `MoveCancelled` al sincronizar tras organización; fallo secundario al escribir `sync_pending`; excepción `MoveCancelled` al sincronizar una reversión; cancelación después del último bloque copiado y antes de retirar el origen; excepción del callback de progreso durante copia con limpieza conservadora.
- Se mantienen las pruebas de PR #18 para fallos ordinarios de sincronización y las pruebas existentes de cancelación antes/durante copia.
- CI ejecución `47571836847`: Windows y Ubuntu/Linux iniciadas; Linux ejecutando suite y Windows instalando dependencias al registrar esta actualización. Build portable aún no visible. No fusionar hasta que los tres trabajos pasen sobre el SHA exacto.
- No se cambia el esquema SQLite, no se calculan hashes de medios y no se accede a la base personal.
- Próximo paso inmediato: revisar logs y corregir cualquier fallo de test; luego validar empaquetado portable, fusionar solo con CI completa y registrar el SHA de merge.
- Tras PR #32: auditoría global por grupos de versiones y metadatos, migraciones SQLite históricas, configuración y persistencia portable, identificación de nombres/distractores, y paquete Windows x64. Cada hallazgo debe tener una prueba reproducible; no publicar RC4.8 hasta cerrar fallos críticos.


### Hallazgos preliminares de auditoría global (pendientes de corregir tras PR #32)
- `pyproject.toml` identifica el paquete como `1.0.0rc4.post7`, coherente con RC4.7.
- `CHANGELOG.md` también identifica la cabecera vigente como RC4.7.
- Hay metadatos/documentación desfasados: `README.md` todavía titula el producto como RC4.5 y describe novedades RC4.5; el nombre del workflow sigue diciendo RC4.5; `crear_ejecutable_windows.bat` imprime RC4.2.
- El workflow empaqueta desde la rama de PR y sube artefacto, pero el endpoint de Releases consultado no mostró publicaciones GitHub. No confundir artefactos temporales de Actions con una release oficial.
- Tras completar PR #32, alinear los textos visibles y el nombre del workflow con la versión real sin cambiar arbitrariamente el número de paquete; añadir una comprobación automática de coherencia de versiones si puede hacerse sin introducir dependencias.

- Actualización de CI: en la ejecución `47571836847`, Ubuntu/Linux completó correctamente; Windows continúa ejecutando `pytest`. La compilación de módulos y validación de metadatos ya pasaron en ambos jobs. El empaquetado portable depende de que terminen ambas suites. PR #32 sigue abierta y no se ha fusionado.

## Iteración completada: PR #32, cancelación y sincronización SQLite
- PR: https://github.com/charliebeat03/MediaRename/pull/32
- SHA validado: `018815875912fe7051285a6d93892678dd65f578`.
- CI run `47571836847`: Windows, Ubuntu/Linux y build portable Windows x64 completados correctamente sobre el mismo SHA.
- PR #32 fusionada con squash en `0961187cb3d0c5cde113e8c86d32e6bdd9d6a7d4`.
- Corrección de producción: `MoveCancelled` después del movimiento físico deja operación `running/sync_pending` para recuperación; antes del movimiento sigue siendo cancelación real.
- Cinco pruebas nuevas cubren organización y reversión con excepción tardía, fallo al registrar sync_pending, cancelación tras último bloque copiado y callback de progreso fallido.
- Sin cambios de esquema SQLite, sin hashes de medios y sin acceso a la base de datos personal.

## Siguiente iteración: coherencia de versión y calidad de metadatos
- Corregir README, workflow y BAT de compilación que todavía muestran RC4.5/RC4.2, sin cambiar la versión técnica real RC4.7 ni declarar RC4.8 prematuramente.
- Añadir una prueba automática de coherencia entre `pyproject.toml`, encabezado de CHANGELOG, README y nombres visibles del workflow/BAT.
- Mantener nombres de archivos/workflow estables para no romper enlaces ni automatizaciones; solo corregir sus títulos visibles.
- Verificar que el README no prometa más de lo que la versión RC4.7 contiene.
- Ejecutar CI Windows/Linux y empaquetado portable en el SHA exacto.
- Después seguir con auditoría de migraciones, configuración portable y persistencia de datos.

## Iteración en curso: PR #33, coherencia de metadatos RC4.7
- PR: https://github.com/charliebeat03/MediaRename/pull/33
- Rama: `audit/version-metadata-consistency`.
- SHA actual de la PR: `de5111d22d116a78caad244c1788ad0740890e14`.
- Cambios: README actualizado a RC4.7, novedades RC4.7 incorporadas y notas RC4.5 conservadas como históricas; nombre visible del workflow y rótulo del BAT alineados a RC4.7; prueba automática nueva que compara metadatos con la versión técnica de `pyproject.toml`.
- Primera ejecución CI `47572731477` detectó un defecto en la expresión de la prueba, no en el producto: el CHANGELOG rotula la release como `RC4.7`, no como `1.0.0 RC4.7`. Se corrigió la aserción para coincidir con el formato real.
- Reejecución CI `47572815410` sobre SHA intermedio `50e3c6709c9827eafca9ff4c7ea7daeb3b507c3b`; la última corrección generó SHA `de5111d22d116a78caad244c1788ad0740890e14` y debe validarse sobre este SHA final. No fusionar hasta verificar Windows/Linux y portable sobre el mismo SHA.
- No cambia la versión de paquete, no publica RC4.8 ni altera código funcional.


## Iteración completada: PR #33, coherencia de metadatos RC4.7
- PR: https://github.com/charliebeat03/MediaRename/pull/33
- SHA validado en CI: `8c6d2b6c5d5ec34ba1970f16e86eef49d9125ce6`.
- CI ejecución `47572905488`: Windows, Ubuntu/Linux y build portable Windows x64 completados correctamente sobre el mismo SHA.
- La prueba `tests/test_release_metadata.py` valida la coherencia entre `pyproject.toml`, README, CHANGELOG, nombre visible del workflow y etiqueta del BAT.
- README y etiquetas visibles alineados con RC4.7; las notas RC4.5 permanecen identificadas como históricas. No cambia la versión técnica del paquete ni se declara RC4.8.
- PR #33 fusionada con squash en `a79c59f4e624da82b376b5e2cb23c6185c9accdd`.
- No se publicó una nueva RC. RC4.7 continúa siendo la última versión oficial.

## Iteración en curso: auditoría de persistencia del directorio de usuario y arranque portable
- Rama: `audit/portable-user-data-persistence`.
- Objetivo: demostrar mediante pruebas que una instalación portable o empaquetada no crea la base de datos junto al ejecutable ni dentro de `_MEIPASS`, y que el arranque conserva la base existente del usuario.
- Inspección de código en `mediarename/app.py`: `data_directory()` prioriza `LOCALAPPDATA/MediaRename`, usa `APPDATA/MediaRename` si LOCALAPPDATA está ausente/vacío y, si ambas faltan, usa `~/.local/share/MediaRename`. La base se abre como `mediarename.db` dentro de ese directorio.
- `Database.__init__()` crea el directorio padre y llama a `initialize()`; las migraciones actuales llegan a esquema 6 y se ejecutan sobre la ruta recibida. No se encontró una ruta de datos relativa al ejecutable en el arranque inspeccionado.
- El empaquetado actual usa PyInstaller `--onedir`; no existe un archivo `.spec` versionado ni un directorio de configuración portable separado. El icono se integra como recurso del ejecutable. No se ha encontrado un recurso externo que requiera resolver rutas dentro de `_MEIPASS`.
- Pruebas añadidas en `tests/test_app_data_persistence.py`: precedencia LOCALAPPDATA, fallback APPDATA, fallback de HOME, independencia frente a `sys.executable`/`sys._MEIPASS`, y arranque simulado sobre una base preexistente con preferencias, colección y alias conservados.
- Primer commit de pruebas: `00eae38de4a6de2a45916e62c63443fc14fa65d9`.
- SHA final validado en CI: `c419bcea5add2c61b24fa642296932b26c27f295`.
- CI ejecución `47573366328`: jobs Windows, Ubuntu/Linux y build portable Windows x64 completados correctamente sobre el mismo SHA. La suite Windows y la suite Linux pasaron; el empaquetado y la subida del artefacto portable también pasaron.
- PR #34 fusionada con squash en `2a90a1eae1266347e207cce0f7df6fd79008cb41`.
- No se ha leído ni modificado ninguna base de datos personal.
- Alcance: pruebas automatizadas con SQLite y rutas temporales; no equivale a ejecutar el ZIP en un Windows físico ni a validar permisos reales de carpetas protegidas.
- No se ha publicado RC4.8. RC4.7 sigue siendo la última versión oficial.

## Próximas auditorías para cierre RC4.8
1. **Migraciones SQLite y compatibilidad:** revisar la cadena v1-v6, verificar fidelidad de fixtures históricos y cobertura de filas, índices, restricciones, claves foráneas, alias, reglas aprendidas, identificaciones, operaciones e historial. No duplicar pruebas ya existentes; añadir solo casos que revelen huecos reales.
2. **Identificación final:** ampliar la regresión de formatos de series y novelas, temporadas/capítulos, títulos con números, distractores de calidad/resolución/edición, marcadores contradictorios, alias ambiguos y duplicados. Todo caso ambiguo debe quedarse en revisión, nunca autoorganizarse.
3. **Filesystem y flujo funcional global:** revisar que las protecciones ya integradas no se contradigan entre planificación, ejecución, reversión y recuperación; cubrir las rutas no cubiertas por PR #18-32 y comprobar que no se borran/sobrescriben objetos ajenos.
4. **Empaquetado portable:** descargar un artefacto de CI generado desde el SHA final integrado, inspeccionar ZIP, estructura, ejecutable y recursos; comprobar tamaño, integridad y SHA-256. La CI actual solo demuestra que PyInstaller construye y sube el directorio portable.
5. **Interfaz:** conservar las pruebas de geometría y desplazamiento existentes; realizar revisión manual en Windows 10 si se dispone de equipo/monitor. No afirmar prueba física basándose en Qt offscreen.
6. **Cierre:** corregir hallazgos críticos, ejecutar CI Windows/Linux y portable sobre el SHA final, actualizar versión/changelog/notas de RC4.8, generar ZIP desde el commit integrado, verificarlo y solo entonces publicar la RC.
- Límite conocido: no se ha realizado aún una prueba manual con bibliotecas reales de vídeos ni una prueba física de todos los monitores/DPI. Documentar estas limitaciones en las notas de RC si no pueden realizarse antes de la entrega.


## Iteración en curso: protección ante bases SQLite de versiones futuras
- Rama: `audit/reject-newer-database-schema`.
- Hallazgo: `Database.initialize()` solo aplicaba migraciones cuando `user_version < SCHEMA_VERSION`; si una versión anterior abría una base con esquema superior al que conoce, no rechazaba explícitamente la base y continuaba el arranque. Eso podía provocar fallos confusos o que código antiguo trabajara sobre un esquema que desconoce.
- Corrección: se introduce `UnsupportedDatabaseVersionError`; antes de activar WAL o ejecutar migraciones se compara `PRAGMA user_version` con `SCHEMA_VERSION`. Si la base es más nueva, se aborta con un mensaje que pide actualizar MediaRename y declara que no se modificaron los datos.
- Pruebas: base sintética con `user_version=SCHEMA_VERSION+1`, tabla y fila centinela. Comprueba excepción explícita, conservación de versión, fila, journal_mode e integridad SQLite. También comprueba que una base nueva vacía sigue inicializándose a esquema actual.
- No se toca la base de datos personal; las pruebas usan `tmp_path`.
- Commits de rama: producción `c8c229e70c09c8873dce6ca4b46b55cf72da9319`; pruebas `b0c538155de78cc94fea4d7870b56e28ff046a18`.
- Pendiente: ejecutar CI Windows/Linux y build portable sobre el SHA final; revisar logs y no fusionar hasta que los tres trabajos pasen.
- Esta protección no sustituye las pruebas históricas v1-v4 y v5-v6 ya integradas; complementa su cobertura al proteger el sentido inverso (aplicación antigua frente a base futura).

## Auditoría de migraciones: siguiente revisión
1. Revisar las migraciones v1-v6 frente a snapshots reales históricos disponibles en el repositorio, especialmente el origen C# 0.1/0.2 y la transición Python v5→v6.
2. Comprobar transacciones/atomicidad cuando una migración falla a mitad, dado que `sqlite3.executescript()` tiene semántica de commit propia. Diseñar una prueba aislada antes de modificar el mecanismo.
3. Comprobar que un esquema con versión futura se rechaza antes de cualquier cambio, ya cubierto por esta iteración.
4. Verificar tablas, índices, restricciones, foreign keys, secuencias e idempotencia tras segunda apertura; no duplicar pruebas que ya lo demuestren.


## Iteración completada: PR #35, rechazo de esquemas SQLite futuros
- PR: https://github.com/charliebeat03/MediaRename/pull/35
- Rama: `audit/reject-newer-database-schema`.
- SHA validado: `d2c59e6261016809488e3a235796abec37219903`.
- CI ejecución `47573829959`: Windows, Ubuntu/Linux y build portable Windows x64 completados correctamente sobre el mismo SHA.
- PR #35 fusionada con squash en `7882e768c95acd0ade2d1a2f3032c979047528f2`.
- `Database.initialize()` rechaza antes de activar WAL o migrar cualquier base con `PRAGMA user_version` superior a `SCHEMA_VERSION`, mediante `UnsupportedDatabaseVersionError`.
- Pruebas sintéticas verifican que versión, fila centinela, journal mode e integridad permanecen intactos, y que una base nueva sigue inicializando correctamente.
- No se accedió a bases personales ni a archivos multimedia. RC4.7 continúa siendo la última versión oficial.

## Iteración en curso: recuperación de migración SQLite v5→v6 parcialmente aplicada
- Rama: `audit/partial-sqlite-migration-recovery`.
- Revisión de la cadena v1-v6: los scripts de migración v5→v6 crean tres índices con `CREATE INDEX IF NOT EXISTS` y actualizan `user_version` a 6 al final. La prueba de migración existente cubría v5→v6 con los tres índices ausentes, pero no el estado mixto donde uno ya existe y otros faltan.
- Se añadió `tests/test_partial_sqlite_migration_recovery.py`: prepara una base sintética con datos de configuración, colección/alias, medio, operación e historial; simula el estado parcial dejando el índice de estado y quitando los otros dos, con `user_version=5`; reabre con la aplicación y verifica que completa los índices faltantes, conserva filas y rutas, pasa `integrity_check` y `foreign_key_check`, y no duplica registros tras una segunda apertura.
- No se modificó código de producción: la lógica actual parece diseñada para reanudar esta migración mediante `IF NOT EXISTS`; la nueva prueba debe confirmar ese comportamiento en CI.
- Commit inicial de prueba: `3e17204e847d3832a3d24477e257b446c9d8fc5f`.
- Pendiente: validar test y CI Windows/Linux + build portable en el SHA final. No fusionar antes de que los tres trabajos pasen sobre el mismo SHA.
- Próximo trabajo tras esta prueba: revisar la fidelidad de los snapshots v1-v4, especialmente que los fixtures de cada versión no incluyan anticipadamente tablas de migraciones posteriores; después ampliar solo los casos históricos que falten. Mantener RC4.8 bloqueada.


## Iteración completada: PR #36, recuperación de migración SQLite v5→v6 parcialmente aplicada
- PR: https://github.com/charliebeat03/MediaRename/pull/36
- Rama: audit/partial-sqlite-migration-recovery.
- SHA validado: 18b5b0c841e326c227bf274a1ea605e9795ad2bd.
- CI ejecución 47574275820: suite Windows, suite Ubuntu/Linux y build portable Windows x64 completados correctamente sobre el mismo SHA.
- PR #36 fusionada con squash en 25ed4090c5356376fd0f50791ffd40edb015c090.
- Nueva prueba tests/test_partial_sqlite_migration_recovery.py: simula que ya existe un índice de v6, faltan dos y user_version=5; la siguiente apertura completa los índices ausentes, conserva configuración, colección, alias, medio, operación e historial, pasa integrity_check y foreign_key_check, y una segunda apertura no duplica filas.
- No se modificó producción porque la migración existente usa CREATE INDEX IF NOT EXISTS y reanuda correctamente este estado.
- Solo se usaron bases sintéticas tmp_path; no se accedió a la base personal ni a vídeos reales.
- RC4.7 continúa siendo la última versión oficial; RC4.8 permanece bloqueada.

## Revisión de fidelidad de snapshots históricos (resultado)
- tests/test_sqlite_migrations_v1_v4.py crea snapshots sintéticos basados en la DDL de v1 y añade scan_job_warnings desde v2; los datos de v1-v4 conservan configuración, scan job, colección, temporada, medio, revisión, operación e historial.
- La DDL Python v1 ya contiene aliases, learned_rules, identification_results, expected_episodes y missing_episodes; por ello su presencia en snapshots Python v1-v4 no es contaminación de versiones posteriores. La migración v3 las crea con IF NOT EXISTS para completar el esquema C# que carecía de ellas.
- v4 añade context_signature solo si falta; los snapshots Python v1-v3 parten de la DDL que ya la incluye, mientras el fixture C# v0.1/v0.2 la omite y verifica el valor por defecto vacío después de migrar.
- Hay dos coberturas C# diferenciadas: fixture v0.1 sin user_version/índice único de current_path en tests/test_scanner_database.py, y fixture v0.2 con tablas v3 ausentes y context_signature ausente en tests/test_sqlite_migrations_v1_v4.py.
- La auditoría confirma conservación de datos e integridad referencial en esos fixtures, pero no reproduce cada archivo binario histórico de producción ni valida todos los posibles datos corruptos/duplicados que pudieran existir en instalaciones antiguas. No se afirmará compatibilidad con toda base histórica imaginable.
- Próxima ampliación: auditar restricciones e índices efectivos tras migrar C# v0.1/v0.2, especialmente la ausencia histórica de restricciones UNIQUE. Determinar si la aplicación depende de ellas y cómo tratar duplicados preexistentes sin borrar ni fusionar registros automáticamente. No introducir índices únicos ni cambios destructivos sin una prueba que defina la política segura.

## Siguiente iteración: regresión final de identificación de nombres
1. Leer los tests actuales de identificación y la implementación de parser/clasificador antes de añadir casos.
2. Comparar cobertura contra los formatos comprometidos: T/Temp/S/Su/Session/Season, E/Episode, Cap/Chapter; órdenes variables; SUITS 04T7, Banshee T3 006, Banshee 3-005.
3. Verificar que Volume/Vol/Tomo/Parte/Part/Libro/Book no se convierten por sí solos en temporada/episodio, y que números de resolución, codecs, años, versiones, tamaños y ediciones no contaminan la identificación.
4. Revisar marcadores contradictorios, alias ambiguos, títulos numéricos, nombres de colecciones homónimas, capítulos duplicados y casos sin contexto.
5. Añadir solo regresiones no cubiertas, con expectativas conservadoras: cualquier ambigüedad queda en revisión y nunca se autoorganiza por aproximación.
6. Ejecutar CI Windows/Linux y portable sobre el SHA exacto antes de integrar; actualizar este documento tras el merge. Mantener RC4.8 bloqueada.


## Iteración completada: PR #36, recuperación de migración SQLite v5→v6 parcialmente aplicada
- PR: https://github.com/charliebeat03/MediaRename/pull/36
- Rama: `audit/partial-sqlite-migration-recovery`.
- SHA validado: `18b5b0c841e326c227bf274a1ea605e9795ad2bd`.
- CI ejecución `47574275820`: Windows, Ubuntu/Linux y build portable Windows x64 completados correctamente sobre el mismo SHA.
- Artefacto CI Windows x64: 40,957,960 bytes; digest reportado por GitHub Actions `sha256:3a22706a1558b63359f44f81300ceb788b1272a97c9dfb6a2ef7b7edef37a848`. Artefacto temporal, no release.
- PR #36 fusionada con squash en `25ed4090c5356376fd0f50791ffd40edb015c090`.
- Prueba nueva simula una migración v5→v6 interrumpida después de crear solo uno de los tres índices; la reapertura completa los faltantes, preserva configuración/colección/alias/medio/operación/historial, pasa integridad y claves foráneas y no duplica filas.
- No se modificó código de producción ni se accedió a bases personales o archivos multimedia.

## Iteración en curso: fidelidad de snapshots SQLite históricos v1-v4
- Rama: `audit/historical-v3-v4-snapshot-fidelity`.
- Hallazgo: `tests/test_sqlite_migrations_v1_v4.py` construía todos los snapshots desde `_BASE_SCHEMA`, que incluía `media_files.context_signature`. Esa columna se añadió realmente en migración v4. Por tanto, los fixtures v1, v2 y v3 estaban adelantados respecto a sus versiones y no ejercitaban el `ALTER TABLE` de v3→v4.
- Corrección de prueba: para versiones 1, 2 y 3 se elimina la columna del DDL histórico antes de crear el snapshot; v4 la conserva. Se añade una aserción durante la construcción del fixture para impedir que vuelva a etiquetarse con una versión un esquema que ya contiene una columna futura.
- Commit inicial: `0e858992fb52f0ee2723a9533fc824fa148bcde9`.
- Pendiente: ejecutar CI Windows/Linux y build portable en el SHA final; revisar resultados y fusionar solo con las tres validaciones aprobadas sobre el mismo SHA.
- Próxima comprobación: verificar también que el test C# v0.1/v0.2 cubre las tablas v3 ausentes y que la prueba de v4 confirma el valor por defecto y preserva valores existentes, no solo la presencia de la columna. Después continuar con identificación y filesystem global. RC4.8 permanece bloqueada.


## Iteración completada: PR #37, fidelidad de snapshots SQLite v1-v3
- PR: https://github.com/charliebeat03/MediaRename/pull/37
- SHA validado en CI: `d39d620ea360a295a846757bc011bbe4baeac6a7`; ejecución `47575059914`.
- Windows, Ubuntu/Linux y build portable Windows x64 completados correctamente sobre el mismo SHA.
- La prueba histórica ahora elimina `context_signature` de los snapshots v1-v3 y la conserva en v4, verificando que la migración v3→v4 realmente añade la columna y conserva el valor histórico de v4.
- PR #37 fusionada con squash en `58da8a74db9aae60ceb1a5fe818306e44df9e110`.
- Artefacto CI portable Windows x64: 40,957,502 bytes; digest publicado por GitHub Actions `sha256:6922ca505deb23c03fb65fb3f8ad5162e29f18b2f2fd347641f7b21707c17b8b`. Artefacto temporal de CI, no release oficial.
- Solo se usaron fixtures SQLite sintéticos; no se tocó la base personal. RC4.7 sigue siendo la última release oficial.

## Iteración en curso: regresión final de formatos de identificación
- Rama: `audit/final-identification-regression`, creada desde el merge `58da8a74db9aae60ceb1a5fe818306e44df9e110`.
- Revisión de `tests/test_identification.py` y `mediarename/core/identification.py`: ya existían pruebas para múltiples formatos, marcadores contradictorios, alias, títulos numéricos, capítulos canónicos y valores cero.
- Hueco concreto añadido a cubrir: los tres formatos de proveedor documentados explícitamente (`SUITS 04T7`, `Banshee T3 006`, `Banshee 3-005)); variantes Session/Su/Season/Temporada con Episode/Chapter/Capítulo; y protección para que Volume/Vol/Tomo/Parte/Part/Libro/Book no se interpreten como temporada o capítulo.
- Cambio inicial: nuevas pruebas parametrizadas por bucles en `tests/test_identification.py`; sin cambios de producción previstos salvo que una prueba revele una clasificación incorrecta.
- Pendiente: ejecutar suite local/CI, corregir cualquier discrepancia real y validar Windows/Linux + portable sobre el SHA exacto. Después continuar con auditoría de migración v2→v3 parcialmente aplicada y revisión integrada de filesystem.
- RC4.8 sigue sin publicarse; objetivo es cerrar únicamente bloqueos reales y generar el artefacto final cuanto antes, sin saltarse la validación del paquete.


## Hallazgo corregido durante PR #39: marcador Chapter con temporada separada
- Primera ejecución CI `47575867917` sobre SHA `0a57081e057cddb94f55e297e2f95433ac42cfa1`: Linux detectó 1 fallo y 184 pruebas pasaron. El caso fallido era `Show Season 2 Chapter 09`; el parser reconocía el capítulo, pero el detector de pares separados omitía la palabra inglesa `Chapter` en su segunda expresión y dejaba `Season 2` dentro del título.
- Corrección en la rama: incluir `chapter` en el conjunto de marcadores de episodio usado para asociar temporada y capítulo cuando aparecen separados por el título.
- Commit correctivo: `3c2940340ab83e950be3bf8ee82371b4f68f0470`.
- La ejecución inicial no se considera aprobada. La corrección debe pasar una nueva ejecución completa Windows/Linux + portable en el SHA actualizado antes de fusionar.


## Iteración completada: PR #39, regresión final de identificación
- PR: https://github.com/charliebeat03/MediaRename/pull/39
- Rama: `audit/final-identification-regression`.
- SHA exacto validado en CI: `3c2940340ab83e950be3bf8ee82371b4f68f0470`; ejecución `47575959771`.
- Windows y Ubuntu/Linux completaron sus suites automatizadas correctamente; el build portable Windows x64 también terminó correctamente sobre ese mismo SHA.
- El artefacto temporal de CI `MediaRename-Windows-x64` se generó con 40,958,074 bytes; digest SHA-256 `82216a01b9f71f5877e00829573271cb85f31fac3dcd65bf71ecec653a36bd37`. Es un artefacto de CI, no una publicación oficial.
- La primera ejecución había detectado el caso `Show Season 2 Chapter 09`; se corrigió añadiendo `chapter` al detector de pares temporada/capítulo. La nueva ejecución completa pasó en el SHA corregido.
- PR #39 fusionada con squash en `a49f04aa072088f0e8835e264815bffde737e9e6`.
- Se añadieron regresiones para `SUITS 04T7`, `Banshee T3 006`, `Banshee 3-005`, variantes Session/Su/Season/Temporada y protección frente a calificadores Volume/Vol/Tomo/Parte/Part/Libro/Book.
- Solo se usaron nombres sintéticos; no se probaron bibliotecas reales de vídeos. No se accedió a la base de datos personal.
- RC4.7 sigue siendo la última versión oficial. RC4.8 aún requiere revisión integrada final, actualización de metadatos/notas, CI sobre el commit de release y verificación del ZIP final.

## Siguiente paso para cierre RC4.8
1. Revisar el estado de `main` después de PR #39 y ejecutar la validación completa sobre el SHA integrado, no asumir que el CI de la rama sustituye esa comprobación.
2. Hacer una revisión final enfocada de parser, migraciones y flujo de filesystem; no abrir nuevas iteraciones de bajo valor salvo que aparezca un fallo reproducible de riesgo real.
3. Actualizar versión, README, CHANGELOG y etiquetas del workflow a RC4.8 en una rama de release y PR.
4. Validar Windows, Ubuntu/Linux y build portable Windows x64 sobre el SHA exacto de release; corregir cualquier fallo antes de integrar.
5. Descargar/inspeccionar el ZIP de la ejecución final o generar el paquete desde el SHA integrado; verificar estructura, ejecutable, tamaño, integridad y SHA-256. Publicar RC4.8 solo después de esa verificación.
- Limitaciones que deben quedar explícitas en las notas: no se han ejecutado pruebas manuales con bibliotecas reales de vídeo ni pruebas físicas de monitores/DPI; la validación de interfaz disponible es automatizada/offscreen.


## Iteración completada: PR #40, metadatos RC4.8 y paquete portable validado
- PR: https://github.com/charliebeat03/MediaRename/pull/40
- Rama: `release/rc4.8`; SHA exacto validado antes del merge: `6385fe13b8d7cc611db7cf9c5eb75d7359ca6975`.
- CI ejecución `47576452692`: suite Windows, suite Ubuntu/Linux y build portable Windows x64 completados correctamente sobre ese mismo SHA.
- Validación de metadatos y compilación de módulos también aprobadas en ambos sistemas.
- Artefacto descargado de esa ejecución: `MediaRename-Windows-x64`, 40,958,397 bytes; digest GitHub Actions `sha256:8a3f06ec907ad503c36992dfe31d9ee37b6c4d1e26aaf3592de4526db42a8b9f`.
- ZIP descargado e inspeccionado localmente: integridad ZIP correcta (`testzip=None)); 176 entradas; contiene `MediaRename/Media Rename.exe` (1,943,070 bytes) y carpeta `MediaRename/_internal/`. Cabecera PE válida y arquitectura AMD64/x86-64.
- PR #40 fusionada con squash en `fdfda9a5497c970580d982f9e66d26c4a9ba4893`.
- Cambios: versión `1.0.0rc4.post8`, README y CHANGELOG RC4.8, nombre de workflow y compilador BAT alineados.
- El artefacto inspeccionado procede del SHA de la PR, no todavía de una ejecución sobre el commit integrado en `main`. Antes de publicar RC4.8 hay que comprobar CI del commit integrado y generar/verificar el ZIP final desde ese SHA.
- No se ejecutaron pruebas manuales con bibliotecas reales de vídeos ni pruebas físicas en monitores; las pruebas de interfaz disponibles son automatizadas/offscreen. No se tocó la base SQLite personal.
- Estado: RC4.8 todavía no publicada; RC4.7 sigue siendo la última release oficial hasta completar verificación post-merge y publicación.

## Siguiente trabajo: verificación post-merge y publicación RC4.8
1. Consultar CI disparada por el commit integrado `fdfda9a5497c970580d982f9e66d26c4a9ba4893`; confirmar Windows, Ubuntu/Linux y portable sobre ese commit si el workflow se ejecuta.
2. Descargar el artefacto del commit integrado y repetir integridad, estructura, arquitectura y SHA-256. Si no hay workflow post-merge, ejecutar el workflow manualmente sobre `main` antes de publicar.
3. Revisar que README, CHANGELOG, `pyproject.toml`, workflow y BAT reflejen RC4.8 y que el tag/release no exista previamente.
4. Solo tras la verificación final, crear GitHub Release RC4.8 con el ZIP validado y notas que declaren las limitaciones de pruebas manuales.
5. Actualizar este documento con el SHA integrado, CI post-merge, hash del ZIP final y URL de la release. Mantener intactos los datos locales de los usuarios.


## Verificación post-merge RC4.8 completada
- Commit integrado de `main`: `fdfda9a5497c970580d982f9e66d26c4a9ba4893`.
- CI post-merge: ejecución `47577022200`. Windows suite: success; Ubuntu/Linux suite: success; build portable Windows x64: success. Los tres jobs terminaron sobre el commit integrado.
- Artefacto oficial candidato descargado desde esa ejecución: `MediaRename-Windows-x64`, ID `15956741712`, tamaño 40,956,921 bytes; digest de GitHub Actions `sha256:725da3ee8d674d5da2b5b1995a2b8e026c5ae573163ff5bff55a74d82d344330`.
- Inspección local del ZIP: SHA-256 calculado coincide con el digest anterior; 176 entradas; `zipfile.testzip()` devuelve `None`; incluye `MediaRename/Media Rename.exe` de 1,943,070 bytes y `MediaRename/_internal/`; cabecera PE válida, máquina `0x8664` (AMD64/x86-64).
- Este artefacto procede de `main` en el commit integrado, por lo que es el paquete candidato correcto para RC4.8. No sustituye una prueba manual de ejecución en un Windows físico.
- Consulta de GitHub Releases: colección vacía en el momento de la comprobación. El conector GitHub disponible en esta sesión permite consultar releases, pero no expone una acción de escritura para crear una release ni subir assets. Por tanto, **RC4.8 aún no está publicada** y no se ha creado un tag artificial ni se ha afirmado una publicación inexistente.
- Próximo paso de publicación: crear en GitHub la release/tag `v1.0.0rc4.post8` (o mantener la convención de tags existente si se define otra) y adjuntar el ZIP validado `MediaRename-RC4.8-Windows-x64.zip`. Notas: suites automatizadas Windows y Ubuntu/Linux aprobadas; portable Windows x64 construido; no se probaron bibliotecas reales de vídeos ni monitores físicos/DPI; las pruebas UI son automatizadas/offscreen; fixtures SQLite sintéticos, sin tocar bases personales; las protecciones de filesystem reducen riesgos pero no eliminan por completo carreras TOCTOU hostiles.
- Hash final del ZIP: `725da3ee8d674d5da2b5b1995a2b8e026c5ae573163ff5bff55a74d82d344330`.
- RC4.7 continúa siendo la última release oficial hasta que la publicación RC4.8 se complete y se verifique su URL y asset.
