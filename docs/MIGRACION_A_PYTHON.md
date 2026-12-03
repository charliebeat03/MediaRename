# Migración tecnológica a Python

Fecha: 23-11-2026

## Motivo

Se sustituye la base C#/.NET 10 + WPF por Python 3.12 + PyQt5 porque el entorno disponible del usuario ya dispone de Python 3.12.10 y PyQt5, y no puede instalar el SDK de .NET por limitaciones de espacio.

## Conservación de decisiones y datos

Se mantienen los requisitos funcionales: Windows x64, funcionamiento local, SQLite, exploración recursiva exclusiva de vídeo, destino configurable, revisión manual, protección contra sobrescritura, no calcular hashes y no leer el contenido multimedia.

La base SQLite usa las mismas entidades funcionales y amplía el esquema hasta la versión 3. Las migraciones crean las tablas faltantes en bases previas 0.1/0.2 cuando se abre la base con la aplicación Python. La aplicación Python usa el mismo nombre de archivo `mediarename.db` bajo `%LOCALAPPDATA%\MediaRename`; por seguridad, se recomienda hacer copia de seguridad de ese archivo antes de la primera apertura de la versión Python.

## Arquitectura resultante

- `core`: modelos, escáner e identificador basado en reglas.
- `data`: inicialización SQLite, migraciones y repositorio.
- `ui`: ventana PyQt5 y trabajador QThread.
- `app.py`: punto de entrada y resolución de la carpeta de datos.

## Limitaciones conocidas

- No se ha ejecutado la interfaz PyQt5 en este entorno porque el entorno de trabajo no tiene PyQt5 instalado. El usuario confirma que sí lo tiene en su instalación local de Python 3.12.10.
- No se pudo verificar el comportamiento gráfico en Windows.
- El identificador es inicial y conservador; no debe autorizar movimientos.
- No hay todavía organizador, simulación ni operaciones de movimiento.
- La marca visual definitiva se reserva para Fase 8 y se hará en Figma/Canva.
