# Diagnóstico RC4.1

## Error recibido

El informe adjunto muestra 3 fallos en `tests/test_organizer.py` y 51 pruebas aprobadas.

Los tres fallos comparaban `destination.endswith('carpeta/subcarpeta/archivo')`. En Windows, `pathlib` produce rutas con `\\`, por lo que la organización propuesta era correcta pero la aserción esperaba separadores POSIX. Se corrigieron las pruebas para comparar `Path(...).parts`.

## Cierre al pulsar «Organizar mi biblioteca»

El archivo de errores adjunto no contiene el traceback del cierre de la aplicación. Por tanto, no permite afirmar cuál es la causa exacta del cierre.

RC4.1 añade registro rotativo y captura defensiva de errores del trabajador y de la presentación del resultado. En Windows, si vuelve a ocurrir, revisar:

`%LOCALAPPDATA%\\MediaRename\\logs\\mediarename.log`

Si la variable LOCALAPPDATA no existe, revisar:

`%APPDATA%\\MediaRename\\logs\\mediarename.log`

Compartir ese archivo completo para localizar la línea exacta.

## Validación realizada

- `python -m pytest -q`: 54 aprobadas.
- `python -m compileall -q mediarename`: correcto.
- No se pudo ejecutar PyQt5 ni interactuar con la ventana en Windows desde este entorno.
