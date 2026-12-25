"""Reclasificación inmediata de pendientes después de una corrección aprendida."""
from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from mediarename.core.identification import identify, normalize_collection_name
from mediarename.core.title_model import OptionalTitleModel


def refresh_pending_reviews(database, *, media_id: int) -> int:
    """Actualiza los pendientes del mismo escaneo sin cerrar/reiniciar la app.

    Solo una huella estructural aprendida con coincidencia exacta puede convertir
    otro pendiente en candidato automático. Las sugerencias por similitud siguen
    en revisión y nunca habilitan movimientos.
    """
    with database.connect() as conn:
        source = conn.execute(
            "SELECT scan_job_id FROM media_files WHERE id=?", (int(media_id),)
        ).fetchone()
        if not source or source["scan_job_id"] is None:
            return 0
        job_id = int(source["scan_job_id"])
        rows = conn.execute(
            """SELECT m.current_path, m.original_name, j.source_path
               FROM review_items r
               JOIN media_files m ON m.id=r.media_file_id
               JOIN scan_jobs j ON j.id=m.scan_job_id
               WHERE r.status='pending' AND m.scan_job_id=?
               ORDER BY r.id""",
            (job_id,),
        ).fetchall()

    if not rows:
        return 0

    model = OptionalTitleModel(database)
    aliases = model.alias_details()
    refreshed = []
    for row in rows:
        path = row["current_path"]
        parent = Path(path).parent
        parent_name = parent.name if parent != Path(row["source_path"]) else None
        item = identify(path, parent_name=parent_name, aliases=aliases)
        suggestion = model.suggest(Path(path).name)
        learned = model.identify_from_learned_pattern(Path(path).name, parent_name)

        if learned and (
            item.status == "review"
            or item.collection_type != learned["collection_type"]
            or normalize_collection_name(item.title or "") != normalize_collection_name(learned["title"])
            or item.season != learned["season"]
            or item.episode != learned["episode"]
        ):
            item = replace(
                item,
                title=learned["title"],
                collection_type=learned["collection_type"],
                season=learned["season"],
                episode=learned["episode"],
                pattern=learned["pattern"],
                confidence=learned["confidence"],
                status="auto_candidate",
                reasons=item.reasons + (
                    "Patrón exacto aprendido tras una corrección confirmada.",
                ),
            )
        elif not learned and suggestion and suggestion["score"] >= 0.55 and suggestion["margin"] >= 0.04:
            disagrees = bool(item.title) and (
                normalize_collection_name(item.title)
                != normalize_collection_name(suggestion["title"])
            )
            if not item.title or (
                disagrees and suggestion["score"] >= 0.62 and suggestion["margin"] >= 0.06
            ):
                item = replace(
                    item,
                    title=suggestion["title"],
                    collection_type=suggestion["collection_type"],
                    confidence=min(85, max(70, int(suggestion["score"] * 100))),
                    status="review",
                    reasons=item.reasons + (
                        "Candidato sugerido por el catálogo/aprendizaje local; requiere confirmación manual.",
                    ),
                )
            elif not disagrees and item.title != suggestion["title"]:
                item = replace(item, title=suggestion["title"])
        refreshed.append(item)

    # Una sola transacción por escaneo evita abrir SQLite una vez por archivo.
    database.save_identifications(job_id, refreshed)
    return len(refreshed)
