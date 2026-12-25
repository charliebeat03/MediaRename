# RC5.0: reconocimiento, aprendizaje y migración

## Diagnóstico de las capturas

- Los sufijos de proveedor (Sub Español Online gratis — JkAnime) quedaban dentro del nombre y ocultaban los marcadores de episodio.
- La similitud de texto podía preferir el alias local erróneo Ao Ashi Season sobre títulos distintos como Ao no Hako, Choujun! Choujou-senpai o Demons' Crest.
- Los archivos hermanos permanecían en la cola con el resultado del primer análisis. Guardar una corrección actualizaba el aprendizaje persistido, pero no reconstruía el modelo ni recalculaba los otros pendientes del escaneo activo.
- Los números finales de novelas y algunos animes/reality shows no tenían un marcador explícito que el parser reconociera.

## Decisiones funcionales

1. Anime y reality se clasifican como series; las novelas se clasifican como novel.
2. Un capítulo final sin etiqueta solo se interpreta si el título coincide con un alias tipado del catálogo o del aprendizaje local. Un número final desconocido no se inventa como capítulo.
3. Si una serie tiene episodio pero no contiene temporada ni carpeta de temporada, se conserva el título y episodio, pero permanece en revisión. No se inventa una temporada. En un diario de reality se conserva la temporada T9, pero la fecha no se convierte en episodio.
4. Las coincidencias exactas de huellas aprendidas pueden resolver otros archivos del mismo escaneo. Una sugerencia de similitud permanece en revisión y no habilita movimientos.
5. Las etiquetas de proveedor y de idioma/calidad se eliminan antes de extraer el título.
6. Las repeticiones artificiales de letras se reducen a una sola letra para comparar; el nombre original del archivo no se modifica hasta que la identificación y la organización estén confirmadas.
7. Ao Ashi Season se considera una corrección errónea de Ao Ashi. La migración une colecciones si existe la canónica, o renombra la colección errónea si no existe.

## Flujo de aprendizaje inmediato

Después de confirmar una revisión:

1. La corrección se guarda en SQLite con el patrón estructural.
2. refresh_pending_reviews vuelve a construir OptionalTitleModel desde la base de datos ya actualizada.
3. Se reevalúan los demás elementos pendientes del mismo scan_job_id.
4. Se guardan los resultados con el método normal save_identifications, que mantiene las reglas de revisión y los estados de los elementos.
5. Los candidatos que coinciden exactamente con el patrón aprendido pueden salir de la cola; las sugerencias por similitud no.

## Migración y protección de AppData

- Esquema actual: SQLite user_version=7.
- La migración es incremental e idempotente; no elimina ni reinicia la base de datos.
- Antes de migrar una base existente se crea una copia el mismo nombre más el sufijo .pre-v7.bak junto al archivo original. Si la copia no puede completarse, la migración no debe continuar.
- Se crean índices para la consulta de reglas aprendidas y de revisiones pendientes.
- La migración repara la colección Ao Ashi Season y preserva referencias de medios, temporadas, alias, reglas aprendidas, episodios esperados y episodios faltantes.
- El alias histórico Ao Ashi Season queda asociado a la colección canónica Ao Ashi.

## Rust y PyQt

- PyQt5 sigue siendo la interfaz.
- El crate rust/mediarename_engine compila un módulo PyO3 opcional (mediarename_native) para normalización Unicode, reducción de repeticiones y unificación de separadores.
- title_model.py usa Rust cuando el módulo está instalado; de lo contrario usa el mismo algoritmo de respaldo Python.
- GitHub Actions compila/prueba el crate en Windows y Linux y lo incorpora al paquete portable Windows. El equipo de destino no necesita Rust instalado.
- El BAT local sigue pudiendo construir con Python fallback si no dispone de Rust, lo que evita obligar a instalar toolchains pesadas en equipos modestos.

## Validación automatizada

Las regresiones nuevas cubren:
- Ao no Hako Season 2 4 Sub Español ... JkAnime.
- Black Clover 2nd Season 4.
- Novelas con capítulo final simple y ceros iniciales.
- Números desconocidos que deben permanecer sin identificar.
- Anime con episodio sin temporada, que debe permanecer en revisión.
- Nombres estirados de Beyblade X, Black Torch y Bleach.
- Galas de La Granja VIP, La Isla de Las Tentaciones y Volverías con Tu Ex.
- Diario de Gran Hermano VIP sin inventar un episodio.
- Actualización de pendientes tras aprender una corrección.
- Reparación/fusión de Ao Ashi en migración y copia previa de AppData.

Los dos nombres muy deformados adicionales se asocian al anime Buchigire Reijou wa Houfuku wo Chikaimashita y a Saikyou Degarashi Ouji no Anyaku Teii Arasoi, respectivamente. Se conservan también sus formas ruidosas como alias de catálogo para futuras coincidencias.
