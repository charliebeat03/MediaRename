# MediaRename RC4.2 - cancelación, progreso y rendimiento

## Cambios

- Se mantiene Python + PyQt5 para evitar instalar el SDK de .NET.
- Se recuperó el efecto de iluminación que recorre las letras del estado de trabajo.
- Se añadió una barra horizontal ondulada con avance real y animación. No utiliza un anillo circular.
- La cancelación se comprueba durante el escaneo, preparación de contexto, guardado en SQLite, identificación, validación y movimientos.
- La copia entre volúmenes se realiza en bloques de 4 MiB y comprueba la cancelación entre bloques. Si se cancela, elimina la copia parcial y conserva el original.
- En el mismo volumen se priorizan operaciones rápidas de enlace o renombrado, evitando copiar bytes cuando el sistema de archivos lo permite.
- Se optimizó la preparación de títulos vecinos para evitar un recorrido cuadrático en carpetas con muchos vídeos.
- Se muestra avance durante la copia de archivos grandes.
- Se añadió icono de bandeja, menú para restaurar/salir y notificaciones al terminar, fallar o cancelar mientras la ventana está minimizada.
- Se añadieron pruebas para comprobar que una copia cancelada conserva el original y elimina el destino parcial.

## Validación realizada en este entorno

- `python -m compileall -q mediarename`: correcto.
- `PYTHONPATH=. pytest -q`: 57 pruebas aprobadas.
- No fue posible ejecutar la interfaz gráfica ni verificar la bandeja de Windows en este entorno porque PyQt5 y Windows no están disponibles aquí. La validación visual y de notificaciones debe completarse en el equipo Windows.

## Seguridad

- Nunca se sobrescribe un destino existente.
- En una copia entre volúmenes, el original solo se elimina después de completar y verificar la copia.
- Si se cancela durante la copia, se elimina únicamente el destino parcial creado por esa operación.
- Los archivos que ya se movieron antes de cancelar permanecen organizados; no se revierten automáticamente.
