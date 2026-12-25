## 1.0.0rc5.post0 — RC5.0 (reconocimiento, aprendizaje y motor Rust)

- Amplía el catálogo semilla con los animes, series, realities y novelas indicados en la solicitud de correcciones.
- Limpia etiquetas publicitarias de proveedores y reconoce formatos JkAnime, temporadas ordinales y episodios de realities.
- Reconoce capítulos finales de novelas conocidas y mantiene los números ambiguos de títulos desconocidos en revisión.
- Reduce repeticiones artificiales de letras y recupera los nombres canónicos de Beyblade X, Black Torch y Bleach Sennen Kessen-hen Kashin-tan.
- Al confirmar una revisión, actualiza inmediatamente los demás archivos pendientes del mismo escaneo cuando una huella exacta aprendida los identifica.
- Corrige la asociación accidental «Ao Ashi Season» → «Ao Ashi» sin eliminar el historial local.
- Migra SQLite de AppData al esquema 7 con copia .pre-v7.bak previa, reparación de Ao Ashi e índices idempotentes.
- Incorpora un normalizador nativo Rust opcional (PyO3) y conserva un fallback Python para desarrollo y equipos sin toolchain Rust.
- La CI compila y prueba el motor Rust en Windows/Linux y lo integra en el paquete portable Windows.

## 1.0.0rc4.post8 — RC4.8 (cierre de auditorías y regresión final)

- Amplía la regresión de identificación para formatos mixtos de temporada/capítulo, incluidos `SUITS 04T7`, `Banshee T3 006` y `Banshee 3-005`.
- Reconoce correctamente `Chapter` cuando aparece junto a una temporada expresada por separado, por ejemplo `Show Season 2 Chapter 09`.
- Añade cobertura para Session/Su/Season/Temporada con Episode/Chapter/Capítulo.
- Protege contra la interpretación de Volume/Vol/Tomo/Parte/Part/Libro/Book como temporada o capítulo por sí solos.
- Mantiene el comportamiento conservador: números ambiguos y nombres no identificados con seguridad siguen en revisión.
- Integra las auditorías de persistencia de datos locales, rechazo de esquemas SQLite futuros, recuperación de migraciones parciales y fidelidad de snapshots históricos.
- Refuerza las pruebas de recuperación, colisiones, symlinks, permisos y consistencia de movimientos/reversiones integradas en las iteraciones anteriores.
- Validación automatizada Windows, Ubuntu/Linux y build portable Windows x64 requerida para este candidato.

## 1.0.0rc4.post7 — RC4.7 (seguridad de identificación de novelas)

- Los marcadores explícitos en inglés `Chapter` se reconocen como capítulos.
- Los calificadores de volumen, tomo, parte y libro en español e inglés se excluyen del título y no se interpretan por sí solos como capítulos o temporadas.
- Se amplía la cobertura de regresión para novelas con alias confirmados y números de volumen.
- PR #8: 3.000 casos sintéticos de números distractores, fusionada con CI Windows/Linux aprobado.
- PR #9: prueba sintética de preservación y migración de base SQLite versión 5 a 6, fusionada con CI Windows/Linux aprobado.
- PR #10: protección de volúmenes/capítulos de novelas, fusionada con CI Ubuntu, Windows y empaquetado portable aprobados.
- Los archivos ambiguos continúan en revisión y no se mueven automáticamente.

## Corrección de reconocimiento y aprendizaje (2026-12-04)

- Reconocimiento ampliado de patrones de temporada/episodio con ceros iniciales y marcadores en distinto orden.
- Reconocimiento de variantes como `Banshee 3x009`, `banshee 3x6`, `3x009 BANSHEE`, `CAP 009 - Banshee - T03` y formatos con `S03E009`, `T03 CAP 009` o `3ª temporada`.
- Al confirmar una revisión, MediaRename extrae y guarda automáticamente el título detectado como alias de esa colección. Ya no es necesario rellenar manualmente el campo de alias para enseñar al modelo.
- El modelo usa la misma extracción para comparar nombres nuevos y consulta las colecciones previamente identificadas.
- Se normalizan títulos escritos completamente en minúsculas o mayúsculas sin separar una misma serie en colecciones diferentes.
- El modelo puede proponer un título aunque no encuentre el número de episodio, pero mantiene el archivo en revisión y no inventa temporada/capítulo.
- Las revisiones antiguas dejan de bloquear la organización cuando una nueva identificación vuelve a ser segura.

## 1.0.0rc4.post6 — RC4.6 (administración de aprendizaje)

- Añadido centro de administración de patrones aprendidos con diagnóstico de conflictos.
- Las reglas pueden desactivarse y reactivarse sin borrarlas ni perder historial.
- La configuración de reglas desactivadas persiste en SQLite.
- CI Linux/Windows y compilación portable aprobados.

## 1.0.0rc4.post2 — RC4.2 (modelo local, UX y empaquetado)

- Sustituido el cargador opcional de artefactos Colab por un modelo adaptativo ligero integrado en el código.
- El modelo utiliza un catálogo semilla y aprende alias/correcciones confirmadas en SQLite, sin Internet ni dependencias ML.
- Las sugerencias siguen siendo revisables y nunca autorizan movimientos automáticos.
- Preferencias rediseñadas con explicaciones y vista previa de plantillas.
- Centro de revisión renombrado visualmente a **MediaRename Revisar**.
- El empaquetado genera `dist/MediaRename/Media Rename.exe`; el equipo de destino no necesita Python ni instalar dependencias.
- GitHub Actions construye y publica el artefacto portable Windows x64 después de pasar las pruebas.

---

# Historial anterior

- Barra de progreso ondulada horizontal con avance real y efecto de brillo en el estado.
- Cancelación cooperativa en análisis, SQLite, validación y movimiento.
- Copia entre volúmenes cancelable por bloques y limpieza segura de copias parciales.
- Movimiento optimizado dentro del mismo volumen.
- Notificaciones en bandeja cuando la ventana está minimizada.
- Plantillas configurables, informe de capítulos faltantes y exportación TXT.
- Protección de datos locales, alias, historial y preferencias.
- Las versiones RC1 a RC4 incorporaron el motor inicial, flujo de un clic, reconocimiento de bibliotecas organizadas y correcciones de regresión.
