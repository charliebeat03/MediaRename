# MediaRename 1.0.0 RC5.0

## Novedades de RC5.0

- Amplía el catálogo local de anime, series, realities y novelas a partir de los nombres aportados para esta revisión.
- Reconoce colas de proveedores como «Sub Español Online gratis — JkAnime», temporadas ordinales como «2nd Season» y formatos de realities con «Gala» o «Tentaciones Prive».
- Las novelas conocidas pueden identificarse por un número final de capítulo, incluso con ceros iniciales. Un número aislado de una producción desconocida sigue sin interpretarse automáticamente.
- Normaliza nombres con letras repetidas artificialmente y propone su título canónico, por ejemplo Beyblade X y Black Torch.
- Después de guardar una corrección, reevalúa los demás pendientes del mismo escaneo sin cerrar ni reiniciar la aplicación.
- Corrige el alias accidental «Ao Ashi Season» para que vuelva a reconocerse como «Ao Ashi».
- Migra las bases SQLite de AppData al esquema 7, crea una copia .pre-v7.bak antes de modificar datos y conserva historial, alias, preferencias y aprendizajes.
- Añade un motor opcional de normalización en Rust. El código Python y PyQt5 sigue funcionando como fallback cuando el módulo nativo no está disponible.

## Comportamiento conservador

Los animes y realities se clasifican como series. Si el archivo no incluye temporada, MediaRename identifica el título y episodio, pero lo mantiene en revisión para que no invente una temporada. Los patrones aprendidos exactos pueden resolver los demás archivos del mismo lote; las sugerencias por similitud nunca autorizan movimientos por sí solas.


## Novedades anteriores de RC4.5

Organizador de vídeos de **series y novelas** para Windows 10/11. Analiza los nombres de archivo, identifica episodios/capítulos, reutiliza bibliotecas existentes y aplica nombres consistentes. No reproduce ni inspecciona el contenido audiovisual.

## Novedades de RC4.5

- Aprendizaje estructural: al confirmar manualmente un nombre desconocido, guarda la posición de los números y sus funciones (temporada/capítulo).
- Reutiliza ese patrón en otros episodios y en otras colecciones cuando la estructura coincide exactamente, también para novelas.
- Los patrones ambiguos o contradictorios no se aplican. Los casos dudosos siguen en revisión.
- El aprendizaje se conserva en la base SQLite existente, sin borrar el historial ni requerir conexión o servicios externos.

## Novedades de RC4.4

- Reconoce formatos mixtos como `SUITS 04T7`, `Banshee T3 006` y `Banshee 3-005`.
- Interpreta números de temporada/capítulo aunque falte la etiqueta de uno de ellos, siempre que el patrón sea suficientemente claro.
- La extracción del título utiliza los mismos formatos que el identificador, para que el aprendizaje no guarde alias contaminados con números de temporada o capítulo.
- Añade una prueba de estrés que identifica y mueve 1 200 archivos sintéticos con combinaciones de nombres reales.

## Novedades anteriores (RC4.2)

- Modelo adaptativo local integrado: trae un pequeño catálogo inicial y aprende de las correcciones y alias que confirmes en la aplicación.
- El aprendizaje se guarda en la base SQLite local. No necesita Internet, servicios externos, modelos descargados ni dependencias de machine learning.
- La pantalla de Preferencias explica cada formato y muestra ejemplos en tiempo real.
- La bandeja de revisión se llama **MediaRename Revisar** y explica qué significa cada campo.
- La versión aparece en la parte inferior de la ventana.
- El ejecutable de Windows se llama **Media Rename.exe** y se entrega dentro de la carpeta **MediaRename**.

## Uso de la aplicación

1. En **Mis vídeos**, selecciona la carpeta donde están tus series y novelas.
2. En **Guardar en**, selecciona dónde quieres organizar la biblioteca. Si lo dejas vacío, se utiliza la carpeta de origen.
3. Pulsa **Organizar mi biblioteca**.
4. Revisa el resumen y abre **MediaRename Revisar** si hay nombres que necesitan confirmación.
5. Confirma el título, tipo, temporada y episodio/capítulo. Al guardar, MediaRename reevalúa los demás pendientes del mismo escaneo y conserva el patrón para futuras sesiones, tanto en series como en novelas.

### Ejemplo

Entrada:

```text
Descargas/
├── banshee 3x09.mkv
├── 009 banshee 3x09.mkv
└── Mi novela capitulo 023.mp4
```

Una identificación confirmada de la serie puede producir una estructura como:

```text
Destino/
└── Banshee/
    └── Banshee T3/
        └── 09-Banshee T3.mkv
```

La plantilla de salida es configurable. Los nombres concretos dependen de los datos identificados y de las preferencias guardadas.

## Modelo local y aprendizaje continuo

El componente `mediarename/core/title_model.py` utiliza similitud de texto sobre un catálogo compacto y ejemplos aprendidos. El módulo `mediarename/core/learned_patterns.py` guarda huellas estructurales de nombres confirmados, asociando las posiciones numéricas a temporada y capítulo. Cuando confirmas una identificación, la base de datos conserva la corrección y los alias. En futuros análisis, el modelo los utiliza como nuevos ejemplos.

**Límites importantes:**
- No es un modelo generativo ni consulta catálogos de Internet.
- No conoce automáticamente todos los formatos del mundo. Aprende una estructura cuando confirmas un ejemplo y la reutiliza si otro nombre coincide exactamente con esa estructura.
- Sus sugerencias siempre pasan por revisión cuando no existe una identificación determinista suficientemente segura.
- Una sugerencia por similitud nunca autoriza un movimiento. Solo las identificaciones deterministas y los patrones estructurales exactos pueden producir candidatos automáticos.
- La base de datos y el aprendizaje permanecen en el PC, en `%LOCALAPPDATA%\\MediaRename\\mediarename.db`.

## Seguridad de archivos

- Solo se consideran extensiones de vídeo permitidas.
- Los archivos que no se reconocen con seguridad como serie o novela permanecen en su ubicación original.
- Los casos dudosos aparecen en la bandeja **MediaRename Revisar**. Confirmarlos guarda metadatos y aprendizaje; no mueve el archivo desde la pantalla de revisión.
- Los movimientos no sobrescriben destinos existentes.
- Se detectan colisiones ignorando mayúsculas/minúsculas para mantener compatibilidad con Windows.
- La cancelación se comprueba durante el análisis y las operaciones de movimiento/copia.
- La base SQLite existente se conserva. El lanzador no debe reiniciarla ni eliminarla.

## Ejecutar desde el código fuente

Requisitos para desarrollo: Windows 10/11 x64 y Python 3.12.

```powershell
py -3.12 -m pip install -r requirements.txt -r requirements-dev.txt
py -3.12 main.py
```

Pruebas:

```powershell
py -3.12 -m pytest -q
```

## Crear el ejecutable portable

En Windows con Python 3.12 x64, ejecuta:

```text
crear_ejecutable_windows.bat
```

El BAT crea un entorno aislado de compilación, instala PyInstaller, ejecuta las pruebas y genera:

```text
dist/
└── MediaRename/
    ├── Media Rename.exe
    └── archivos internos de PyInstaller/
```

Copia **la carpeta MediaRename completa**, no solo el EXE. El PC donde se ejecute no necesita instalar Python, PyQt5, PyInstaller ni dependencias del modelo.

## Construcción automática en GitHub Actions

El workflow `.github/workflows/bootstrap-rc44.yml` ejecuta las pruebas en Ubuntu y Windows. Cuando todas pasan, construye la carpeta portable para Windows x64 y la publica como artefacto `MediaRename-Windows-x64` en la ejecución de Actions (retención de 30 días).

## Datos locales

- Base de datos: `%LOCALAPPDATA%\\MediaRename\\mediarename.db`
- Registros: `%LOCALAPPDATA%\\MediaRename\\logs\\mediarename.log`

La aplicación no necesita conexión a Internet para identificar, organizar ni aprender de las correcciones.
