# MediaRename RC4.2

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
