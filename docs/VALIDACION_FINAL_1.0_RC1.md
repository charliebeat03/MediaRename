# MediaRename 1.0.0-rc1 — Informe de validación

Fecha de revisión: 23 de noviembre de 2026

## Alcance

Se revisó el código fuente entregado como `MediaRename_0.9_Historial_Recuperacion_PyQt5.zip`, incluyendo el núcleo de identificación, persistencia SQLite, organización, historial/recuperación, interfaz y pruebas automatizadas.

## Resultados reproducibles en este entorno

| Comprobación | Resultado |
|---|---|
| Archivos Python compilados sintácticamente | 21, sin errores |
| Suite automatizada existente | 41/41 pruebas superadas |
| Núcleo y persistencia | Cubiertos por la suite automatizada |
| Importación/ejecución visual PyQt5 | No ejecutable en este entorno: PyQt5 no está instalado |
| Construcción del EXE Windows | Pendiente de ejecutar en Windows 10/11 x64 |
| Validación con bibliotecas multimedia reales del usuario | Pendiente |

Comando utilizado para las pruebas:

```powershell
python -m pytest -q
```

## Herramientas añadidas

- `verificar_y_ejecutar_windows.bat`: comprueba Python 3.12, PyQt5 y SQLite e inicia la aplicación.
- `crear_ejecutable_windows.bat`: crea un entorno de compilación separado, instala dependencias, ejecuta las pruebas y construye `dist\MediaRename\MediaRename.exe` mediante PyInstaller en modo `onedir`.

La carpeta completa `dist\MediaRename` debe distribuirse; no se debe copiar únicamente el EXE porque PyInstaller coloca dependencias y recursos junto a él.

## Condiciones para declarar la versión final

Antes de considerar MediaRename lista para distribución general, ejecutar en Windows:

1. `verificar_y_ejecutar_windows.bat` y abrir/cerrar cada diálogo.
2. Analizar una carpeta de prueba que contenga vídeos y archivos no multimedia; verificar que estos últimos no se modifican.
3. Confirmar elementos en el Centro de revisión y comprobar la persistencia al reiniciar.
4. Revisar capítulos faltantes y exportar el TXT.
5. Simular organización, verificar todas las rutas y ejecutar con una colección de prueba.
6. Repetir con destinos existentes, duplicados, nombres ambiguos y archivos pendientes.
7. Revertir un movimiento desde Historial; comprobar que una ruta original ocupada bloquea la reversión.
8. Interrumpir una operación de prueba y verificar la reconciliación desde Historial.
9. Construir el EXE y probarlo en un equipo Windows sin Python instalado.

## Limitaciones conocidas de la validación

La ejecución de 41 pruebas valida el comportamiento cubierto por esas pruebas, pero no sustituye una prueba gráfica real en Windows. En este entorno no se pudo importar PyQt5 ni ejecutar PyInstaller, por lo que no se declara construido ni validado el ejecutable. La validación visual final debe hacerse en el Windows del usuario.

## Conclusión

El código recibido supera la suite automatizada incluida y no presenta errores de sintaxis en los módulos Python inspeccionados. Se prepara como candidato de versión 1.0 (RC1), no como distribución final certificada, hasta completar la comprobación gráfica y el empaquetado en Windows.
