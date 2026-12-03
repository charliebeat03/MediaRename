MEDIARENAME RC4.4.1 - INSTRUCCIONES DE ESTA ENTREGA

1) INICIAR EL PROGRAMA
   Ejecuta ejecutar_mediarename.bat.
   En el primer inicio realiza una limpieza inicial de la base SQLite, guardando
   una copia de seguridad en %LOCALAPPDATA%\MediaRename\backups. La limpieza es
   de una sola vez: los siguientes inicios conservan el historial, alias,
   correcciones y preferencias que vayas generando.
   El BAT instala PyQt5 si hace falta y después abre MediaRename.

2) DONDE COPIAR EL MODELO DE GOOGLE COLAB
   Solo copia el ZIP que descarga Colab, sin descomprimir, dentro de la carpeta
   "modelo" que está junto a main.py:

     MediaRename\modelo\mediarename_hybrid_training_bundle.zip

   En el siguiente inicio, ejecutar_mediarename.bat instala las dependencias
   opcionales si faltan y la aplicación extrae los artefactos automáticamente.
   No reemplaces ningún archivo del código fuente ni cambies configuraciones.

   El paquete también conserva catálogos, aliases, episodios, licencias e informes.
   Para el motor de búsqueda son necesarios al menos:
     mediarename_vectorizer.joblib
     mediarename_title_index.npz
     mediarename_training_index.parquet
     mediarename_collections.csv

   Si no copias el modelo, la aplicación funciona con su motor determinista.
   Si el ZIP está dañado o incompleto, la app sigue funcionando sin el modelo.
   Las sugerencias del modelo siempre requieren confirmación manual y nunca
   autorizan movimientos por sí solas.

3) CAPÍTULOS FALTANTES
   El informe ahora queda limitado a las series/temporadas y novelas que tengan
   episodios identificados en la operación que acaba de ejecutarse. Si se
   seleccionan Banshee T3 y T4, no se informa T2 aunque exista un total esperado
   o registros antiguos de T2 en SQLite. Se detectan huecos desde el episodio 1
   hasta el máximo encontrado; no se inventa un total final.

4) HD / FULL HD
   HD y Full HD se eliminan como calificadores técnicos del título, de modo que
   "Banshee HD T3 CAP 02" y "Banshee T3 CAP 01" se reconocen bajo la misma serie
   y temporada. No se crea una carpeta HD independiente.
   Esta versión no inspecciona todavía la resolución real del flujo de vídeo:
   el nombre/extensión no bastan para certificarla.

5) PRUEBAS
   Ejecuta verificar_pruebas_pre_ui.bat o:
     py -3.12 -m pytest -q

6) SEGURIDAD DE ARCHIVOS
   Solo se mueven vídeos identificados con seguridad como series o novelas, o
   cuya identificación haya sido confirmada manualmente. Los vídeos desconocidos
   o ambiguos permanecen en su ubicación original, sin renombrarse ni moverse.
   Los archivos que sí se identifican se renombran según la plantilla configurada.
