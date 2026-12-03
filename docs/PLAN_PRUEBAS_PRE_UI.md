# MediaRename 1.0.0 RC3 — guía de pruebas funcionales y de estrés

## Flujo previsto para el usuario

1. Elegir la carpeta donde están las series y novelas.
2. Elegir un destino opcional. Si se deja vacío, se utiliza la carpeta de origen.
3. Pulsar **Organizar mi biblioteca** una sola vez. El programa analiza nombres, identifica, prepara carpetas y mueve los archivos seguros en el mismo proceso.
4. Al terminar, informa los capítulos faltantes agrupados por serie/temporada o novela. Los elementos ambiguos o con error se notifican y pueden abrirse en la revisión.

No hay que abrir por separado un analizador, una herramienta de capítulos faltantes ni una pantalla de simulación. Los destinos ocupados y las colisiones no se sobrescriben; se informan como incidencias.

## Ejecutar las pruebas automatizadas

```bat
python -m pip install -r requirements.txt
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

La prueba de carga automatizada incluye:

- 1 200 archivos sintéticos en un ciclo completo: SQLite, planificación, organización y comprobación de resultados.
- 50 000 archivos sintéticos en exploración de metadatos (no se leen sus contenidos).
- Pruebas de identificación, temporadas, nombres, novelas, colisiones, reversión, fallos y recuperación.

## Prueba de estrés de 100 000 archivos

```bat
python scripts\prueba_estres_100k.py
```

Genera 100 000 archivos vacíos temporales, mide el escaneo y los elimina automáticamente. Esta prueba estresa el descubrimiento y lectura de metadatos; no representa 100 000 movimientos físicos. Para probar movimientos reales a gran escala se debe usar una colección de prueba y un destino con espacio suficiente.

## Pruebas manuales de aceptación en Windows

Usa archivos pequeños de prueba, nunca la biblioteca original:

1. Crear una carpeta con `Banshee S01E01.mkv`, `Banshee S01E02.mkv`, `Banshee S02E01.mkv` y `Banshee CAP 3 T3.mkv`. Un solo clic debe producir `Banshee/Banshee T1`, `Banshee/Banshee T2` y `Banshee/Banshee T3`.
2. Crear una novela con episodios 1, 3 y 4. Al terminar debe notificar que falta el capítulo 2.
3. Crear episodios 3, 4 y 6 de otra serie. Debe notificar 1, 2 y 5; no debe inventar episodios posteriores al último detectado si no se indicó el total.
4. Configurar un total esperado para una temporada y comprobar que también se notifican capítulos finales ausentes.
5. Dejar el destino vacío y comprobar que las carpetas se crean dentro de la carpeta de origen.
6. Seleccionar otro destino y comprobar que la estructura se crea allí.
7. Ocupar manualmente una ruta de destino. El programa debe dejar el archivo sin sobrescribir y notificarlo.
8. Usar una identificación ambigua. Debe conservar el nombre y enviarla a `_PENDIENTE_REVISION`.
9. Probar un destino en otra unidad y confirmar que se copia, verifica y después se retira el origen.
10. Probar permisos insuficientes, archivo bloqueado y espacio insuficiente. Cada caso debe notificarse y nunca anunciarse como movimiento completado.
11. Cancelar durante el análisis y durante una ejecución de prueba. No deben iniciarse movimientos nuevos después de cancelar.
12. Ejecutar dos veces. Los archivos ya organizados no deben duplicarse ni volver a procesarse.
13. Abrir Preferencias y cambiar las plantillas. Verificar que los nuevos nombres respetan el formato personalizado.
14. Revisar que todos los títulos de columnas se ven completos en una ventana de 1366×768 y 1920×1080.

## Limitaciones de validación

La batería automatizada se ejecuta en el entorno de desarrollo. Antes de declarar RC3 estable todavía se debe ejecutar la aceptación manual en Windows, comprobar la ventana real con PyQt5 y construir el instalador/EXE en Windows. El test de 50 000 mide escaneo, no 50 000 movimientos. La prueba de 100 000 es opcional y también mide solo escaneo.
