# Estado técnico de MediaRename

## Versión candidata
- Metadatos del paquete: 1.0.0rc5.post0 (RC5.0).

## Base de trabajo
- Rama activa: fix/rc5-recognition-and-learning.
- La rama main permanece intacta; la entrega se prepara mediante Pull Request después de validar CI.
- La interfaz continúa en PyQt5. El motor de normalización Rust es opcional y dispone de fallback Python.

## Cambios aplicados en RC5.0
- Catálogo semilla ampliado con anime, series, realities y novelas aportados en la solicitud.
- Limpieza de sufijos JkAnime, idiomas y etiquetas finales antes de analizar episodios.
- Reconocimiento de temporadas ordinales y números finales únicamente cuando existe alias tipado exacto.
- Nombres con repeticiones artificiales de letras normalizados para comparación.
- Revisión inmediata de los pendientes del mismo escaneo tras confirmar una corrección.
- Corrección y fusión de la colección accidental Ao Ashi Season durante la migración.
- SQLite pasa al esquema 7, crea copia .pre-v7.bak y añade índices de consulta.
- Motor nativo Rust/PyO3 probado en CI y preparado para el paquete portable.

## Validación
- La compilación del motor Rust ya pasó en Ubuntu y Windows en ejecuciones preliminares.
- La suite Python y el empaquetado portable están pendientes de la última ejecución CI.
- No se integra a main hasta que los trabajos CI estén verdes.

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
