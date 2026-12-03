# Validación técnica — MediaRename RC4

Fecha de preparación: 2026-11-23

## Comprobaciones ejecutadas

- `python -m pytest -q`: **54 pruebas aprobadas**.
- `python -m compileall -q mediarename`: completado sin errores.
- Comprobación directa del cargador opcional sin archivos de modelo: queda desactivado sin impedir el uso del núcleo.
- Prueba de extracción automática del ZIP de Colab en la carpeta `modelo`, con rechazo de rutas que intentan salir de ella.
- Comprobación de identificación para `Banshee T3 CAP 01`, `Banshee HD T3 CAP 02` y `Banshee Full.HD T3 CAP 03`: los tres se identifican con título `Banshee` y temporada 3.
- Prueba de regresión: el informe de un escaneo con temporadas 3 y 4 no incluye temporada 2 aunque exista en SQLite una ejecución anterior y un total esperado de 100 episodios para T2.

## No ejecutado en este entorno

- Prueba visual interactiva de la interfaz: PyQt5 no está instalado en el entorno de construcción.
- Ejecución del archivo BAT en Windows: el entorno de construcción es Linux.
- Inferencia con un modelo real exportado desde Colab: todavía no se ha proporcionado un paquete entrenado con esos cuatro artefactos.
- Pruebas reales de organización de bibliotecas del usuario: no se han ejecutado sobre sus vídeos.

Las comprobaciones no ejecutadas no se presentan como aprobadas.
