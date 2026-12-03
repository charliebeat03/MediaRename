# RC4.4 — Reconocimiento de bibliotecas ya organizadas

## Comportamiento

MediaRename comprueba cada vídeo identificado antes de crear un movimiento. Si el archivo ya está dentro de la estructura final configurada, se excluye del plan y no se mueve, renombra ni envía a revisión por el mero hecho de volver a analizarlo.

- Series: exige la carpeta raíz de la colección y la carpeta de temporada configuradas, además de un patrón de episodio explícito reconocido.
- Novelas: exige que la carpeta contenedora coincida con el título de la colección y un patrón de capítulo reconocido. El formato canónico `003-Título.ext` se valida comparando el título del archivo con el de la carpeta padre.
- Carpetas mixtas: la comprobación es por archivo. Los archivos que ya están bien permanecen intactos; solo se planifican los archivos que estén fuera de lugar o necesiten atención.
- La simulación y el resumen muestran cuántos archivos ya estaban organizados y serán omitidos.

## Seguridad y límites

- No se abre el contenido del vídeo ni se calculan hashes.
- No se considera organizada una carpeta solo por su nombre: se comprueban también la ruta de colección y temporada y la identificación del episodio.
- Los duplicados marcados para revisión, las identificaciones ambiguas y los archivos dentro de `_PENDIENTE_REVISION` no se omiten como organizados.
- La comprobación usa las plantillas actuales. Si se cambian las plantillas después de organizar una biblioteca, una estructura anterior distinta puede volver a aparecer como candidata a reorganización.

## Validación

`python -m compileall -q mediarename` correcto. Suite automatizada, excluyendo la prueba de estrés de 100 000 archivos: 63 pruebas aprobadas. No se ejecutó la interfaz en Windows en este entorno; la validación visual y de movimiento real en Windows sigue pendiente.
