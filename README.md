# MediaRename RC4.2

Versión Python + PyQt5. Incluye cancelación cooperativa, progreso ondulado, brillo de estado, optimización de movimientos y notificaciones de bandeja. Consulta `docs/RC4_2_MEJORAS.md` para conocer los cambios y las limitaciones de validación.

# MediaRename — candidato 1.0.0-rc2

Aplicación de escritorio para organizar vídeos de series y novelas en Windows. El motor analiza nombres y metadatos del sistema de archivos; no reproduce ni inspecciona el contenido audiovisual.

## Requisitos

- Windows 10/11 x64.
- Python 3.12.x para ejecutar desde el código fuente.
- PyQt5 y SQLite (`sqlite3`, incluido en Python).

Instalación y ejecución:

```powershell
python -m pip install -r requirements.txt
python main.py
```

## Flujo actual

1. Seleccionar la carpeta de entrada.
2. Seleccionar una carpeta de destino (si se deja vacía, el destino del trabajo se toma de la configuración guardada).
3. Analizar nombres de archivos de vídeo y consultar metadatos básicos.
4. Confirmar manualmente los casos dudosos desde el centro de revisión.
5. Revisar la simulación de destinos antes de iniciar movimientos.
6. Consultar el historial y revertir movimientos cuando la ruta original esté libre.

La interfaz de esta compilación todavía es la interfaz funcional anterior. El rediseño de experiencia de un solo flujo, la guía integrada, la configuración de plantillas simplificada, los avisos modales y la identidad visual/icono se harán en la siguiente fase, después de validar el motor en Windows.

## Estructura que genera el motor

Series:

```text
Destino/
└── Banshee/
    ├── Banshee T1/
    │   ├── 01-Banshee T1.mkv
    │   └── 02-Banshee T1.mkv
    └── Banshee T2/
        └── 01-Banshee T2.mkv
```

Novelas:

```text
Destino/
└── Amor Negro (Corea)/
    ├── 001-Amor Negro (Corea).mp4
    └── 002-Amor Negro (Corea).mp4
```

Los formatos de salida se pueden configurar mediante los ajustes persistidos del motor; los valores predeterminados son `{title}`, `{title} T{season}`, `{episode:02d}-{title} T{season}{ext}` y `{episode:03d}-{title}{ext}`.

Los vídeos no identificados con seguridad como serie o novela permanecen intactos en su ubicación original: no se renombran ni se trasladan a una carpeta de pendientes. Tras confirmar manualmente una identificación, pueden organizarse en una ejecución posterior. Los calificadores como `(Corea)`, `(turca)` y `(Brasil)` se conservan.

## Seguridad de movimientos

- Solo se consideran extensiones de vídeo permitidas.
- No se calculan hashes ni se inspecciona el contenido para identificar episodios.
- Se bloquean colisiones y destinos existentes; nunca se sobrescribe.
- El motor intenta un enlace duro para el movimiento rápido. Si el sistema de archivos no lo permite o las unidades son distintas, utiliza copia exclusiva, verifica el tamaño y solo después retira el nombre original.
- Si la copia o retirada falla y ambas rutas existen, la operación queda marcada `needs_review`; no se oculta la incidencia ni se borra automáticamente ninguno de los dos archivos.
- La recuperación y reversión quedan registradas en SQLite.
- Las rutas ya organizadas por la aplicación se excluyen de análisis posteriores para evitar reprocesarlas; si se detecta un archivo dentro de una biblioteca con un nombre que no cumple la plantilla canónica, se vuelve a planificar para corregirlo.

## Pruebas

```powershell
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

`verificar_pruebas_pre_ui.bat` automatiza la instalación de dependencias de prueba y la ejecución. La batería actual contiene 48 pruebas, incluida una prueba de carga de 1 200 archivos sintéticos pequeños. Consulta `docs/PLAN_PRUEBAS_PRE_UI.md` para los casos manuales recomendados en Windows.

## Datos locales

En Windows, SQLite se guarda en `%LOCALAPPDATA%\\MediaRename\\mediarename.db`. La base de datos mantiene trabajos, identificaciones, configuración, alias, historial y estado de operaciones.

## Empaquetado Windows

`crear_ejecutable_windows.bat` construye la carpeta `dist/MediaRename/` mediante PyInstaller. Debe ejecutarse en Windows con Python 3.12 x64. Para distribuir la aplicación, se entrega la carpeta completa, no solo el `.exe`.

## Estado de esta versión

Este RC2 incorpora mejoras y pruebas del motor, no un rediseño visual. La interfaz actual no debe considerarse la experiencia final solicitada. Antes de cerrar el producto deben validarse en Windows los casos de unidades distintas, permisos, archivo bloqueado, espacio insuficiente, cancelación y reversión; luego se implementará la pantalla principal simplificada y la identidad visual.

## RC3: uso simplificado

La interfaz principal ahora trabaja en un solo paso: selecciona la carpeta de vídeos, elige un destino opcional y pulsa **Organizar mi biblioteca**. El programa analiza, identifica, crea carpetas y mueve los archivos reconocidos. Al finalizar muestra automáticamente los capítulos faltantes. Los vídeos dudosos o no identificados como serie/novela se dejan intactos en su ubicación original; el usuario puede confirmar su identificación desde la revisión antes de organizarlos.

Las preferencias permiten cambiar el nombre de la carpeta principal, el formato de las carpetas de temporada y los nombres de episodios/capítulos. La guía rápida está integrada en la ventana.

Para pruebas de carga:
- `python -m pytest -q`: batería automatizada, incluye 1 200 movimientos y escaneo de 50 000 archivos.
- `python scripts/prueba_estres_100k.py`: escaneo manual de 100 000 archivos sintéticos.

El icono de Windows está en `assets/mediarename.ico` y se utiliza al construir el ejecutable con `crear_ejecutable_windows.bat`.

## RC4 — informe limitado al escaneo y modelo opcional

Para iniciar la aplicación, ejecuta `ejecutar_mediarename.bat`. En el primer
inicio limpia la base SQLite anterior tras guardar una copia en
`%LOCALAPPDATA%\MediaRename\backups`. La limpieza inicial queda marcada para
no borrar las correcciones, aliases, historial o preferencias que se generen
después.

### Modelo de Google Colab

Solo copia `mediarename_hybrid_training_bundle.zip` (el ZIP que descarga Colab,
sin descomprimirlo) dentro de `MediaRename\modelo\`. El BAT detecta ese ZIP,
instala las dependencias opcionales y la aplicación extrae sus artefactos al
iniciarse. No reemplaces archivos del código fuente.

El paquete conserva catálogos, aliases, episodios, licencias e informes. El
cargador utiliza `mediarename_vectorizer.joblib`, `mediarename_title_index.npz`,
`mediarename_training_index.parquet` y `mediarename_collections.csv`.

El modelo es opcional: si no se copia o no puede cargarse, se utiliza el motor
determinista. Las sugerencias del modelo requieren revisión y nunca autorizan
movimientos por sí solas.

### Capítulos faltantes

El informe del botón principal se calcula exclusivamente con los archivos
identificados en el escaneo actual. No informa temporadas ausentes en esa
selección, aunque existan registros históricos o totales esperados en SQLite.
Para cada temporada o novela presente detecta huecos desde el capítulo 1 hasta
el mayor capítulo identificado. Los finales solo se calculan con total esperado
fiable. El diálogo del flujo principal permite exportar el resultado a TXT.


## Política de seguridad de clasificación (actualizada)
- Solo se mueven archivos identificados como serie o novela con confianza suficiente o confirmación explícita.
- Los vídeos desconocidos, ambiguos o clasificados como otro tipo de contenido se omiten: no se renombran, no se mueven y no se copian a `_PENDIENTE_REVISION`.
- Los archivos reconocidos se renombran usando la plantilla configurada incluso si el nombre de entrada ya contiene `SxxExx`, `TxxEyy` o `3x09`.
- Los directorios de biblioteca y temporada existentes se reutilizan sin duplicarlos por diferencias de mayúsculas/minúsculas.
- La cancelación se comprueba antes y después de crear un hard-link, antes de retirar el origen y en cada bloque de copia entre volúmenes.

