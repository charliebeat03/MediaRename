## Corrección de reconocimiento y aprendizaje (2026-12-04)

- Reconocimiento ampliado de patrones de temporada/episodio con ceros iniciales y marcadores en distinto orden.
- Reconocimiento de variantes como `Banshee 3x009`, `banshee 3x6`, `3x009 BANSHEE`, `CAP 009 - Banshee - T03` y formatos con `S03E009`, `T03 CAP 009` o `3ª temporada`.
- Al confirmar una revisión, MediaRename extrae y guarda automáticamente el título detectado como alias de esa colección. Ya no es necesario rellenar manualmente el campo de alias para enseñar al modelo.
- El modelo usa la misma extracción para comparar nombres nuevos y consulta las colecciones previamente identificadas.
- Se normalizan títulos escritos completamente en minúsculas o mayúsculas sin separar una misma serie en colecciones diferentes.
- El modelo puede proponer un título aunque no encuentre el número de episodio, pero mantiene el archivo en revisión y no inventa temporada/capítulo.
- Las revisiones antiguas dejan de bloquear la organización cuando una nueva identificación vuelve a ser segura.

## 1.0.0rc4.post2 — RC4.2 (modelo local, UX y empaquetado)

- Sustituido el cargador opcional de artefactos Colab por un modelo adaptativo ligero integrado en el código.
- El modelo utiliza un catálogo semilla y aprende alias/correcciones confirmadas en SQLite, sin Internet ni dependencias ML.
- Las sugerencias siguen siendo revisables y nunca autorizan movimientos automáticos.
- Preferencias rediseñadas con explicaciones y vista previa de plantillas.
- Centro de revisión renombrado visualmente a **MediaRename Revisar**, con explicación de cada campo y ejemplo práctico.
- Versión visible en el pie de la ventana.
- El empaquetado genera `dist/MediaRename/Media Rename.exe`; el equipo de destino no necesita Python ni instalar dependencias.
- GitHub Actions construye y publica el artefacto portable Windows x64 después de pasar las pruebas.

---

# MediaRename — Registro de cambios

## 1.0.0rc4.post1 — RC4.4.1 (mantenimiento y regresiones)

- La base de trabajo es RC4.4 y se conservan su interfaz, barra ondulada, brillo de estado y flujo de cancelación.
- Los marcadores explícitos de temporada/episodio se renombran mediante las plantillas canónicas.
- Se vuelven a escanear las rutas registradas para reparar nombres o ubicaciones incorrectos.
- Los vídeos no reconocidos con seguridad como serie o novela permanecen en su ubicación, sin movimientos ni renombrados.
- Se preserva SQLite y se eliminó el reinicio destructivo del BAT.
- Se reconocen variantes de carpetas de temporada, se detectan colisiones case-insensitive y se protegen los números de episodio/capítulo no válidos.
- Se añadieron regresiones de cancelación, clasificación, aliases, renombrado, bibliotecas y pruebas Qt offscreen.
- GitHub Actions valida Ubuntu y Windows; Linux ejecuta el estrés completo y Windows una carga reducida representativa.

---

# Historial anterior

- Barra de progreso ondulada horizontal con avance real.
- Efecto de brillo que recorre el texto de estado.
- Cancelación cooperativa en las fases de análisis, SQLite, validación y movimiento.
- Copia entre volúmenes cancelable por bloques y limpieza segura de copias parciales.
- Movimiento optimizado dentro del mismo volumen.
- Notificaciones en bandeja cuando la ventana está minimizada.
- Optimización del contexto de archivos vecinos.
- 57 pruebas automatizadas aprobadas en el entorno de desarrollo.

---

# Registro de cambios

## 1.0.0-rc2 — Motor reforzado y pruebas previas a UI

- Añadida identificación de formatos `CAP 3 T3` y `T3 CAP 03`.
- Añadidas plantillas configurables para carpeta raíz, carpeta de temporada y nombres de archivos, manteniendo los formatos predeterminados solicitados.
- El movimiento ya no depende exclusivamente de que el sistema de archivos admita hard links: incorpora copia exclusiva como alternativa para unidades distintas y sistemas incompatibles.
- Se verifica el tamaño de la copia antes de retirar el origen.
- Si el destino se crea pero el original no puede retirarse, la operación queda en `needs_review` y se conservan ambas rutas.
- La reversión utiliza el mismo mecanismo seguro.
- Se excluyen de nuevos análisis las rutas que MediaRename ya organizó.
- Añadida prueba de carga de 1 200 archivos sintéticos.
- Batería ampliada a 48 pruebas automatizadas.
- Añadido `verificar_pruebas_pre_ui.bat` y `docs/PLAN_PRUEBAS_PRE_UI.md`.
- La interfaz y la identidad visual siguen pendientes de rediseño, a propósito de validar primero el motor.

## 1.0.0-rc1

- Primera candidata de validación y distribución para Windows.
- Scripts de comprobación y empaquetado PyInstaller.
- Pruebas automatizadas del núcleo, SQLite, identificación, organización e historial.

## 1.0.0 RC3 — flujo de un clic y rediseño de interfaz

- Sustituida la pantalla con múltiples herramientas por un flujo principal: seleccionar origen, destino opcional y pulsar una sola vez **Organizar mi biblioteca**.
- El análisis, la identificación, la creación de carpetas, el movimiento seguro y el informe de capítulos faltantes se ejecutan dentro del mismo proceso.
- Los capítulos faltantes se muestran al terminar, agrupados por colección y temporada. Se detectan huecos desde el capítulo 1 hasta el último capítulo encontrado; los capítulos finales requieren un total esperado.
- Los elementos dudosos se apartan automáticamente y se ofrece abrir la revisión solo cuando hay incidencias.
- Preferencias simplificadas para personalizar los nombres de carpetas y archivos; valores predeterminados conservados.
- Nueva guía rápida integrada, tabla de actividad con encabezados ajustados y barra de progreso.
- Identidad visual azul índigo e icono de aplicación MediaRename para Windows.
- Pruebas ampliadas: ciclo completo con 1 200 archivos, escaneo de 50 000 y prueba opcional de escaneo de 100 000.

## 1.0.0-rc4 — informe por escaneo y modelo opcional

- El informe de capítulos faltantes queda limitado al escaneo actual. Una temporada no seleccionada no genera faltantes aunque exista en el historial o tenga un total esperado guardado.
- Se mantiene el cálculo desde el capítulo 1 hasta el máximo identificado para cada temporada/novela presente; no se inventan temporadas ni capítulos finales.
- HD y Full HD se eliminan como etiquetas de calidad del título de identificación, para agruparlos en la misma colección/temporada sin crear carpetas HD.
- Añadida exportación TXT en el diálogo de faltantes utilizado por el flujo principal.
- La barra de progreso pasa a modo indeterminado animado y el estado de actividad incorpora un pulso luminoso.
- Ajustado el tamaño mínimo y la distribución de las rutas para evitar recortes en ventanas más pequeñas.
- Añadido cargador opcional del modelo TF-IDF exportado por Colab. El motor de reglas sigue funcionando si el modelo no existe, está incompleto o faltan dependencias; las sugerencias del modelo requieren revisión y no autorizan movimientos.
- El BAT principal instala dependencias faltantes, realiza una limpieza inicial de SQLite con copia de seguridad (una sola vez) y abre la aplicación.
- Pruebas nuevas para HD/Full HD, aislamiento de temporadas por escaneo y ausencia del modelo.


## RC4.1 — corrección de pruebas y diagnóstico de fallos

- Se corrigieron tres aserciones de `tests/test_organizer.py` que asumían separadores `/` incluso al ejecutarse en Windows. Ahora comparan componentes de rutas mediante `pathlib`.
- Se añadió un registro rotativo en `%LOCALAPPDATA%\\MediaRename\\logs\\mediarename.log` (o `%APPDATA%` como alternativa).
- Los errores del hilo de organización y de la presentación del resultado se registran para poder identificar fallos que antes podían cerrar o interrumpir el flujo sin suficiente detalle.
- La interfaz muestra una referencia al registro técnico cuando falla la organización o la presentación del resultado.
- No se afirma que el cierre de la interfaz esté resuelto hasta ejecutar la prueba interactiva en Windows con el caso real.

Validación en entorno Linux: 54 pruebas aprobadas y `compileall` correcto. La interfaz PyQt5 y los BAT no pudieron ejecutarse en Windows desde este entorno.

## RC4.3
- Conserva los nombres de episodios de series que ya incluyen título, temporada y número correctamente identificables; solo mueve el archivo a su carpeta.
- Reconoce el formato ya organizado `NN-Título Tn` para evitar enviarlo a revisión.
- Interpreta la última extensión como la real y elimina extensiones de vídeo intermedias añadidas por convertidores, por ejemplo `.TS.avi` -> `.avi`.
- Añade cobertura de pruebas para nombres conservados y extensiones dobles.

## RC4.4 — reconocimiento de bibliotecas ya organizadas
- Detecta por archivo las series que ya están dentro de su carpeta de colección y temporada configuradas, con patrón de episodio explícito.
- Detecta novelas ya ubicadas en su carpeta de colección; reconoce el nombre canónico `NNN-Título` solo cuando coincide con el nombre de la carpeta padre.
- Omite los archivos correctos sin moverlos, renombrarlos ni enviarlos a revisión; en carpetas mixtas solo planifica los elementos que requieren trabajo.
- La simulación, el resultado y la notificación informan cuántos archivos se omitieron por estar organizados.
- Añadidas pruebas para series ya organizadas, novelas canónicas y colecciones mixtas.
- Validación: 63 pruebas aprobadas y `compileall` correcto. La prueba de estrés de 100 000 archivos y la validación interactiva en Windows no se ejecutaron.


## RC4.4.1 — correcciones de regresión sobre la base RC4.4
- La base de trabajo parte de los archivos extraídos del ZIP RC4.4; se conserva el diseño y la implementación de la barra ondulada con pulso luminoso de estado.
- Los nombres de series con marcadores explícitos se normalizan mediante la plantilla de salida. Ejemplo: `banshee 3x09.mkv` -> `Banshee/Banshee T3/09-Banshee T3.mkv` (respetando el nombre de colección confirmado y la configuración de plantillas).
- Se eliminó la excepción que dejaba sin renombrar archivos solo porque ya contenían `SxxExx` o `NxN`.
- La detección de biblioteca organizada ahora verifica también que el nombre del archivo sea canónico; un archivo dentro de la carpeta correcta pero con nombre incorrecto se vuelve a planificar.
- Los directorios existentes se reutilizan sin duplicarlos por diferencias de mayúsculas/minúsculas.
- Los vídeos desconocidos o ambiguos ya no se mueven a `_PENDIENTE_REVISION`: permanecen intactos hasta una confirmación del usuario.
- Se eliminó del BAT de inicio el reinicio destructivo de SQLite. La base persistente, alias, historial y preferencias se conservan.
- La cancelación en movimiento por hard-link se vuelve a comprobar después de crear el enlace y antes de eliminar el origen; si se cancela, se retira solo el enlace nuevo y se conserva el original.
- Se añadieron pruebas de regresión para `banshee 3x09`, `009 banshee 3x09`, título numérico `1899`, carpetas existentes, nombres no canónicos y cancelación tras hard-link.
- GitHub Actions pasa a ejecutar compilación y pruebas en Ubuntu y Windows con Python 3.12.

- Se eliminó la exclusión ciega de rutas recordadas como organizadas: ahora se vuelven a escanear para reparar nombres modificados o no canónicos.
- Se añadieron colisiones de destino case-insensitive para reproducir correctamente el comportamiento de Windows incluso en CI Linux.

- Se reconocen como equivalentes las carpetas de temporada habituales (`Banshee T3`, `Banshee Temporada 3`, `Banshee Season 3`, `Temporada 3`, `Season 3`, `T3`) para reutilizarlas y no crear duplicados.
- Los episodios con número cero quedan en revisión y nunca se organizan automáticamente.

- Los nombres canónicos de serie/novela también validan que el episodio/capítulo sea mayor que cero y aplican aliases confirmados sin ignorar conflictos de tipo.

- Los aliases confirmados ya no pueden contradecir silenciosamente un marcador explícito de serie/novela: el caso se envía a revisión.
