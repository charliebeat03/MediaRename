"""Pruebas de carga con archivos pequeños sintéticos; no leen multimedia real."""
import os
from mediarename.core.models import VideoFile, Identification
from mediarename.core.organizer import Organizer
from mediarename.data.database import Database


def test_stress_1200_files_scan_database_plan_and_move(tmp_path):
    source_dir = tmp_path / 'entrada'
    destination_dir = tmp_path / 'salida'
    source_dir.mkdir()
    destination_dir.mkdir()
    db = Database(tmp_path / 'db.sqlite')
    job = db.start_scan(str(source_dir), str(destination_dir))
    videos = []
    identifications = []
    # Linux ejecuta la carga completa; Windows conserva una simulación más breve
    # para validar el sistema de archivos sin alargar innecesariamente CI.
    count = 100 if os.environ.get('MEDIARENAME_CI_WINDOWS') == '1' else 1200
    for episode in range(1, count + 1):
        name = f'Banshee S01E{episode:04d}.mkv'
        path = source_dir / name
        path.write_bytes(b'x' * 128)
        videos.append(VideoFile(str(path), name, '.mkv', 128, '2026-01-01T00:00:00+00:00'))
        identifications.append(Identification(str(path), 'Banshee', 1, episode,
            'series', 'SxxExx', 98, 'auto_candidate'))
    db.store_scan(job, videos, [])
    db.save_identifications(job, identifications)
    db.finish_scan(job, len(videos), 'completed')

    organizer = Organizer(db)
    plan = organizer.build_plan(job)
    assert len(plan) == count
    assert not organizer.validate_plan(plan)
    moved, failures = organizer.execute(plan)
    assert moved == count
    assert failures == []
    assert not list(source_dir.glob('*.mkv'))
    assert len(list((destination_dir / 'Banshee' / 'Banshee T1').glob('*.mkv'))) == count
    assert all(not (destination_dir / 'Banshee' / 'Banshee T1' / f'{episode:02d}-Banshee T1.mkv').exists()
               for episode in range(count + 1, count + 10))
    with db.connect() as conn:
        assert conn.execute("SELECT COUNT(*) FROM file_operations WHERE status='completed'").fetchone()[0] == count
        assert conn.execute("SELECT COUNT(*) FROM media_files WHERE status='organized'").fetchone()[0] == count


def test_stress_scan_50000_video_metadata_files(tmp_path):
    """50 000 archivos sintéticos: mide exploración sin leer su contenido."""
    from mediarename.core.scanner import VideoScanner
    source = tmp_path / 'entrada_50k'
    source.mkdir()
    for n in range(50000):
        (source / f'Coleccion S01E{n + 1:05d}.mkv').touch()
    result = VideoScanner().scan(str(source))
    assert result.examined == 50000
    assert len(result.videos) == 50000
    assert not result.warnings
