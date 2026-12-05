MEDIARENAME 1.0.0 RC4.5 - INSTRUCCIONES

1) USAR LA VERSION PORTABLE
   Abre la carpeta MediaRename y ejecuta:
     Media Rename.exe
   No necesitas instalar Python, PyQt5, PyInstaller ni dependencias de IA.
   Mantén juntos el EXE y todos los archivos internos de esa carpeta.

2) CREAR EL EJECUTABLE DESDE EL CODIGO
   En Windows 10/11 x64 con Python 3.12, ejecuta:
     crear_ejecutable_windows.bat
   El BAT crea .venv-build, instala las herramientas de compilación, ejecuta
   las pruebas y genera:
     dist\MediaRename\Media Rename.exe
   Distribuye la carpeta MediaRename completa, no solo el EXE.

3) MODELO ADAPTATIVO LOCAL
   MediaRename incluye un modelo ligero de similitud de títulos y un pequeño
   catálogo semilla. No descarga pesos ni requiere Internet o paquetes ML.
   Cada identificación que confirmes se guarda en SQLite; los alias que
   añadas también se convierten en ejemplos para futuros análisis.
   El modelo propone candidatos, pero nunca autoriza movimientos por sí solo.
   No es un catálogo universal: aprende gradualmente con las correcciones de
   tu propia biblioteca.
   Además aprende la estructura numérica del nombre confirmado: qué número
   representa el capítulo y cuál la temporada. Puede reutilizar el patrón en
   otros nombres equivalentes, tanto de series como de novelas. Las huellas
   contradictorias no se aplican automáticamente.

4) CONFIGURACION
   En la pantalla principal selecciona:
     - Mis vídeos: carpeta que contiene las series y novelas.
     - Guardar en: destino de la biblioteca. Es opcional.
   En Preferencias verás una explicación y una vista previa de cada plantilla.
   Los valores iniciales ya están preparados para series y novelas.

5) MEDIARENAME REVISAR
   Los vídeos dudosos aparecen en la bandeja MediaRename Revisar.
   Selecciona uno, corrige el título, el tipo, la temporada y el número de
   episodio/capítulo y pulsa "Guardar corrección y aprender".
   La revisión guarda metadatos y aprendizaje local; no mueve el archivo
   original desde esa pantalla. Los vídeos desconocidos o ambiguos permanecen
   en su ubicación original hasta que exista una identificación confirmada.

6) SEGURIDAD Y DATOS
   La base de datos se guarda en:
     %LOCALAPPDATA%\MediaRename\mediarename.db
   El historial, las preferencias, los alias y el aprendizaje se conservan.
   No elimines esa carpeta si quieres mantener tus correcciones.
   MediaRename no sobrescribe archivos existentes.

7) EJEMPLOS DE NOMBRES ACEPTADOS EN RC4.5
   Banshee 3x009.mkv
   banshee 3x6.mkv
   3x009 BANSHEE.mkv
   CAP 009 - Banshee - T03.mkv
   Banshee T3 CAP 009.mkv
   Banshee S03E009.mkv
   SUITS 04T7.mkv
   Banshee T3 006.mkv
   Banshee 3-005.mkv
   Los patrones adicionales que confirmes manualmente se guardan para futuros
   episodios y novelas cuando su estructura coincida exactamente.
   Los ceros iniciales se convierten al número real del capítulo y el título
   se normaliza sin distinguir mayúsculas/minúsculas.
