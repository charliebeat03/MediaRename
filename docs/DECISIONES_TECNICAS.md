# Decisiones técnicas y reglas no negociables

1. RC4.4 es la base de trabajo. No reemplazar la interfaz ni la barra ondulada por versiones antiguas.
2. No borrar ni reiniciar SQLite al arrancar. Las migraciones deben preservar datos, alias, historial y preferencias.
3. Solo mover archivos identificados como serie o novela con confianza alta o confirmación explícita.
4. Un vídeo desconocido, ambiguo o de otra categoría se queda exactamente en su ubicación y con su nombre originales.
5. Los nombres de series se normalizan con la plantilla configurada. Ejemplo: `banshee 3x09.mkv` -> `banshee/banshee T3/09-banshee T3.mkv`.
6. Los directorios de colección y temporada ya existentes se reutilizan, comparando sin distinguir mayúsculas/minúsculas.
7. No sobrescribir destinos existentes. Las colisiones deben bloquear la operación y registrarse.
8. Una cancelación debe detener trabajo futuro. Durante copia entre volúmenes, el archivo original se conserva hasta completar y verificar la copia.
9. No eliminar el original si la copia no se ha verificado.
10. No modificar la UI sin pruebas que demuestren que la barra, el pulso y el estado de cancelación siguen funcionando.
11. No integrar a `main` ni publicar un ZIP de distribución con CI rojo.
12. Cada corrección debe incluir prueba de regresión y anotación en `CHANGELOG.md`.
