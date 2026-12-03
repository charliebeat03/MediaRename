# Plan de pruebas de MediaRename

## Identificación
- [x] S01E03, T1E03 y 3x09.
- [x] Temporada/Capítulo en texto.
- [x] Conflicto de dos marcadores -> revisión.
- [x] Prefijo de episodio 009 sin contaminar el título.
- [x] Títulos numéricos como 1899.
- [ ] Muestra amplia de nombres de novelas en español, turco, coreano y brasileño.
- [ ] Casos con año, resolución, codec, grupo de release y varios puntos en el nombre.

## Organización
- [x] Renombrar formato explícito a plantilla canónica.
- [x] Reutilizar carpeta existente por comparación case-insensitive.
- [x] Reutilizar variantes `Temporada 3`, `Season 3`, `T3` y `Título T03`.
- [x] Reparar archivo mal nombrado aunque SQLite lo recuerde como organizado.
- [x] Detectar colisiones de destino solo por diferencias de mayúsculas/minúsculas.
- [x] Detectar archivo dentro de biblioteca correcta pero con nombre incorrecto.
- [x] Omitir vídeos desconocidos sin moverlos.
- [x] No sobrescribir destinos existentes.
- [ ] Colisiones entre colecciones con títulos normalizados iguales.
- [ ] Rutas largas y caracteres Unicode en Windows.
- [ ] Volúmenes NTFS, exFAT y unidad externa.

## Cancelación y recuperación
- [x] Cancelación antes de iniciar movimiento.
- [x] Cancelación durante copia por bloques.
- [x] Cancelación tras hard-link, conservando origen.
- [ ] Cancelación con Windows Explorer bloqueando el archivo.
- [ ] Cancelación mientras se actualiza SQLite.
- [ ] Recuperación después de apagar el equipo durante una operación.
- [ ] Reversión de movimientos entre unidades distintas.

## Datos y persistencia
- [x] El BAT ya no borra SQLite al iniciar.
- [x] Prueba estática que impide reintroducir comandos de borrado de la base en el launcher.
- [ ] Migración desde una base de datos real de versiones anteriores.
- [ ] Copia de seguridad y restauración de la base con WAL activo.
- [ ] Comprobar alias, historial, preferencias y totales esperados tras actualizar.

## Interfaz
- [x] Compilar distribución Windows con PyInstaller en GitHub Actions.
- [ ] Abrir la aplicación en Windows 10/11.
- [x] Smoke test Qt offscreen: barra ondulada inicia/detiene animación y conserva valor.
- [x] Smoke test Qt offscreen: brillo del estado inicia/detiene animación.
- [ ] Verificación visual real de la barra y el brillo en Windows.
- [ ] Confirmar progreso indeterminado mientras no se conoce el total.
- [ ] Confirmar avance numérico durante escaneo y movimiento.
- [ ] Cancelar en cada fase y comprobar mensaje final.
- [ ] Minimizar y comprobar notificaciones.
- [ ] Revisar resolución pequeña, escalado DPI y ventanas largas.

## Criterio de salida
La versión candidata solo se aprueba cuando CI Ubuntu y Windows está verde, los escenarios de seguridad del sistema de archivos pasan y la interfaz se verifica manualmente en Windows.
