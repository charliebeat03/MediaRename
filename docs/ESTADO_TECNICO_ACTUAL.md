# Estado técnico de MediaRename

## Versión candidata
- Metadatos del paquete: `1.0.0rc4.post1` (RC4.4.1).

## Base de trabajo
- Base funcional: MediaRename RC4.4, extraída desde `MediaRename_RC4_4_bibliotecas_organizadas.zip`.
- Rama de integración: `work/rc44-bootstrap`.
- La rama `main` se conserva intacta hasta cerrar la validación.
- El ZIP se valida y se extrae en la rama de trabajo; la copia comprimida se elimina únicamente después de verificar el CRC y las rutas internas.

## Funcionalidades RC4.4 que deben preservarse
- Interfaz PyQt5 de escritorio.
- Barra de progreso horizontal ondulada con avance y estado animado.
- Indicador luminoso de actividad.
- Cancelación cooperativa del análisis, identificación, escritura en SQLite, validación y movimientos.
- Notificaciones de bandeja cuando la ventana está minimizada.
- Flujo principal de organizar biblioteca.
- Centro de revisión, historial, reversión e informe de episodios faltantes.
- Modelo de títulos opcional; el motor determinista debe funcionar sin él.
- Plantillas configurables de carpetas y nombres.
- Reconocimiento por archivo de bibliotecas ya organizadas.

## Cambios aplicados en RC4.4.1
- Normalización de todos los nombres de episodios identificados, incluso si el nombre de entrada contiene SxxExx o NxN.
- Comprobación de que el nombre del archivo ya organizado cumple la plantilla antes de omitirlo.
- Reutilización de carpetas existentes sin duplicados por mayúsculas/minúsculas.
- Los vídeos ambiguos/desconocidos no se mueven ni se renombran.
- Se elimina el reinicio destructivo de SQLite en el BAT de inicio.
- Cancelación comprobada después de crear hard-link y antes de retirar el origen.
- Prefijos de episodio con cero inicial (por ejemplo, 009) se separan del título; títulos numéricos como 1899 se conservan.
- CI multiplataforma en GitHub Actions (Ubuntu y Windows, Python 3.12).

## Limitaciones pendientes
- Las pruebas automatizadas no sustituyen la prueba visual e interactiva de la interfaz en Windows.
- Debe probarse cancelación con discos externos y archivos bloqueados.
- Debe verificarse la reversión en volúmenes distintos.
- No se integra a `main` hasta que todos los trabajos CI estén verdes.
