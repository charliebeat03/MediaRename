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
- No existe PR #14 en el historial usado para esta secuencia; la numeración pasa de #13 a #15.

## Iteración actual: PR #16, etiquetas de colecciones homónimas en informes
- Rama: `fix/homonymous-missing-report-labels`.
- Hallazgo confirmado al revisar el código: el informe de capítulos faltantes conserva IDs distintos para una serie y una novela con el mismo título, y la tabla de MissingEpisodesDialog muestra una columna Tipo; sin embargo, el TXT exportado y el resumen emergente de organización omitían el tipo. Dos colecciones homónimas podían aparecer como etiquetas indistinguibles.
- Corrección propuesta en esta rama: anteponer `[Serie]` o `[Novela]` a cada grupo en TXT y en el resumen emergente. No cambia identificación, movimientos, rutas ni datos existentes.
- Pruebas sintéticas añadidas: serie y novela llamadas `Aurora`, ambas con capítulos faltantes, siguen siendo dos grupos y el TXT distingue `[Serie] Aurora - Temporada 1` de `[Novela] Aurora`; alias homónimos de distinto tipo permanecen asociados a IDs distintos y el alias compartido se excluye del mapa automático ambiguo.
- PR #16 abierta: https://github.com/charliebeat03/MediaRename/pull/16.
- CI en curso sobre el SHA `2e0bf609aeb91da30aef9b98279d9cc752746f43`; no fusionar hasta Windows, Ubuntu y build portable pasen sobre el SHA final exacto.

## Siguiente trabajo después de PR #16
1. Completar prueba de alias homónimo entre serie y novela: asociaciones independientes, colisión omitida del mapa automático y alias no ambiguos conservados.
2. Ejecutar CI Windows/Linux y build portable de PR #16; revisar el SHA exacto y fusionar solo si todo pasa.
3. Auditar operaciones de movimiento y reversión: destino creado concurrentemente, symlinks, directorios, permisos, cancelación, copia parcial entre volúmenes, cierre tras copiar y antes de borrar el original, cierre tras borrar el original y antes de actualizar SQLite, y conflictos al restaurar.
4. Revisar migraciones de esquemas v1-v4, ya que la prueba existente cubre v5→v6 y no basta para afirmar compatibilidad con cualquier base antigua.
5. Solo después de cerrar fallos críticos valorar RC4.8, generar ZIP portable nuevo, comprobar su integridad y SHA-256. No cambiar ni borrar la base de datos del usuario.

## Reglas permanentes de seguridad y continuidad
- No mover por aproximación archivos desconocidos o ambiguos.
- No inferir temporada/capítulo a partir de números sueltos ni calificadores de volumen.
- No sobrescribir destinos existentes.
- No borrar, reinicializar ni sustituir la base SQLite del usuario.
- No afirmar pruebas con archivos reales si solo se usaron fixtures sintéticos.
- Documentar en este archivo qué se completó, qué commit/PR lo contiene y qué sigue.
- Nunca fusionar una PR hasta validar el SHA exacto en Windows/Linux y el empaquetado portable cuando el workflow lo incluya.
