from pathlib import Path
from mediarename.data.database import Database
from mediarename.core.models import VideoFile, Identification
from mediarename.core.organizer import Organizer


def _force_cross_volume_stats(monkeypatch, source, destination):
    """Simula st_dev distinto para forzar copia incluso en runners Windows."""
    original_stat = Path.stat

    class StatProxy:
        def __init__(self, original, device):
            self._original = original
            self.st_dev = device

        def __getattr__(self, name):
            return getattr(self._original, name)

    def fake_stat(path, *args, **kwargs):
        result = original_stat(path, *args, **kwargs)
        if path == source:
            return StatProxy(result, 101)
        if path == destination.parent:
            return StatProxy(result, 202)
        return result

    monkeypatch.setattr(Path, 'stat', fake_stat)


def _scan(db, tmp_path, name, info, destination=None):
    source = tmp_path / name
    source.write_bytes(b'video-fixture')
    dest = destination or tmp_path / 'library'
    dest.mkdir(exist_ok=True)
    job = db.start_scan(str(tmp_path), str(dest))
    video = VideoFile(str(source), name, source.suffix, source.stat().st_size, '2026-01-01T00:00:00+00:00')
    db.store_scan(job, [video], [])
    db.save_identifications(job, [info])
    db.finish_scan(job, 1, 'completed')
    return job, source


def test_series_plan_uses_requested_season_folder_and_episode_number(tmp_path):
    db = Database(tmp_path / 'db.sqlite')
    path = tmp_path / 'Show S01E03.mkv'
    info = Identification(str(path), 'La Casa de Papel', 1, 3, 'series', 'S01E03', 98, 'auto_candidate')
    job, source = _scan(db, tmp_path, path.name, info)
    plan = Organizer(db).build_plan(job)
    assert len(plan) == 1
    assert plan[0].category == 'organizado'
    from pathlib import Path
    assert Path(plan[0].destination).parts[-3:] == (
        'La Casa de Papel', 'La Casa de Papel T1', '03-La Casa de Papel T1.mkv'
    )
    assert source.exists()


def test_novel_plan_preserves_qualifier_and_uses_canonical_filename(tmp_path):
    db = Database(tmp_path / 'db.sqlite')
    path = tmp_path / 'Amor Negro Capitulo 3.mp4'
    info = Identification(str(path), 'Amor Negro (Corea)', None, 3, 'novel', 'chapter', 96, 'confirmed')
    job, source = _scan(db, tmp_path, path.name, info)
    plan = Organizer(db).build_plan(job)
    assert '(Corea)' in plan[0].destination
    assert plan[0].destination.endswith('003-Amor Negro (Corea).mp4')


def test_existing_destination_blocks_execution_without_overwrite(tmp_path):
    db = Database(tmp_path / 'db.sqlite')
    path = tmp_path / 'Show S01E03.mkv'
    info = Identification(str(path), 'Show', 1, 3, 'series', 'S01E03', 99, 'confirmed')
    job, source = _scan(db, tmp_path, path.name, info)
    plan = Organizer(db).build_plan(job)
    destination = __import__('pathlib').Path(plan[0].destination)
    destination.parent.mkdir(parents=True)
    destination.write_bytes(b'keep-existing')
    moved, errors = Organizer(db).execute(plan)
    assert moved == 0 and errors
    assert source.exists()
    assert destination.read_bytes() == b'keep-existing'


def test_execute_moves_file_and_records_history(tmp_path):
    db = Database(tmp_path / 'db.sqlite')
    path = tmp_path / 'Show S01E03.mkv'
    info = Identification(str(path), 'Show', 1, 3, 'series', 'S01E03', 99, 'confirmed')
    job, source = _scan(db, tmp_path, path.name, info)
    organizer = Organizer(db)
    plan = organizer.build_plan(job)
    moved, errors = organizer.execute(plan)
    assert moved == 1 and not errors
    assert not source.exists()
    from pathlib import Path
    destination = Path(plan[0].destination)
    assert destination.is_file() and destination.read_bytes() == b'video-fixture'
    with db.connect() as conn:
        operation = conn.execute('SELECT status FROM file_operations ORDER BY id DESC LIMIT 1').fetchone()
        history = conn.execute('SELECT COUNT(*) FROM operation_history').fetchone()[0]
        media = conn.execute('SELECT current_path,status FROM media_files ORDER BY id DESC LIMIT 1').fetchone()
    assert operation['status'] == 'completed'
    assert history == 2
    assert media['current_path'] == str(destination) and media['status'] == 'organized'


def test_unresolved_review_is_left_completely_untouched(tmp_path):
    db = Database(tmp_path / 'db.sqlite')
    path = tmp_path / 'Desconocido Capitulo 03.mp4'
    path.write_bytes(b'video')
    job = db.start_scan(str(tmp_path), str(tmp_path / 'library'))
    video = VideoFile(str(path), path.name, '.mp4', 5, '2026-01-01T00:00:00+00:00')
    db.store_scan(job, [video], [])
    item = Identification(str(path), 'Desconocido', None, 3, 'unknown', 'chapter', 75, 'review', ('Tipo no confirmado',))
    db.save_identifications(job, [item])
    db.finish_scan(job, 1, 'completed')
    plan = Organizer(db).build_plan(job)
    assert plan == []
    assert path.exists()
    assert path.read_bytes() == b'video'


def test_reverse_restores_original_path_and_keeps_audit_trail(tmp_path):
    db = Database(tmp_path / 'db.sqlite')
    path = tmp_path / 'Show S01E03.mkv'
    info = Identification(str(path), 'Show', 1, 3, 'series', 'S01E03', 99, 'confirmed')
    job, source = _scan(db, tmp_path, path.name, info)
    organizer = Organizer(db)
    moved, errors = organizer.execute(organizer.build_plan(job))
    assert moved == 1 and not errors
    original = db.list_file_operations()[0]
    ok, message = organizer.reverse(original['id'])
    assert ok, message
    assert source.is_file() and source.read_bytes() == b'video-fixture'
    assert not __import__('pathlib').Path(original['destination_path']).exists()
    operations = db.list_file_operations()
    assert len(operations) == 2
    assert {x['operation_type'] for x in operations} == {'move', 'move_back'}
    with db.connect() as conn:
        media = conn.execute('SELECT current_path,status FROM media_files').fetchone()
    assert media['current_path'] == str(source) and media['status'] == 'restored'


def test_reverse_refuses_to_overwrite_recreated_original_path(tmp_path):
    db = Database(tmp_path / 'db.sqlite')
    path = tmp_path / 'Show S01E03.mkv'
    info = Identification(str(path), 'Show', 1, 3, 'series', 'S01E03', 99, 'confirmed')
    job, source = _scan(db, tmp_path, path.name, info)
    organizer = Organizer(db)
    organizer.execute(organizer.build_plan(job))
    operation = db.list_file_operations()[0]
    source.write_bytes(b'new-file-must-survive')
    ok, message = organizer.reverse(operation['id'])
    assert not ok and 'ocupada' in message
    assert source.read_bytes() == b'new-file-must-survive'
    assert __import__('pathlib').Path(operation['destination_path']).read_bytes() == b'video-fixture'


def _running_operation(db, media_id, source, destination):
    with db.connect() as conn:
        cur = conn.execute("INSERT INTO file_operations(media_file_id,operation_type,source_path,destination_path,status) VALUES(?,?,?,?, 'running')",
            (media_id, 'move', str(source), str(destination)))
        operation_id = cur.lastrowid
        conn.execute("INSERT INTO operation_history(operation_id,event_type,details) VALUES(?,?,?)",
            (operation_id, 'started', 'test interrupted'))
    return operation_id


def test_recovery_marks_not_started_operation_failed_without_touching_source(tmp_path):
    db = Database(tmp_path / 'db.sqlite')
    path = tmp_path / 'input.mp4'; path.write_bytes(b'original')
    job = db.start_scan(str(tmp_path), str(tmp_path / 'dest'))
    video = VideoFile(str(path), path.name, '.mp4', path.stat().st_size, '2026-01-01T00:00:00+00:00')
    db.store_scan(job, [video], []); db.finish_scan(job, 1, 'completed')
    operation_id = _running_operation(db, 1, path, tmp_path / 'dest' / 'input.mp4')
    messages = Organizer(db).recover_interrupted()
    assert messages and path.exists()
    assert db.get_file_operation(operation_id)['status'] == 'failed'


def test_recovery_detects_completed_filesystem_move_and_syncs_database(tmp_path):
    db = Database(tmp_path / 'db.sqlite')
    path = tmp_path / 'input.mp4'; path.write_bytes(b'original')
    dest = tmp_path / 'dest' / 'input.mp4'; dest.parent.mkdir()
    job = db.start_scan(str(tmp_path), str(dest.parent))
    video = VideoFile(str(path), path.name, '.mp4', path.stat().st_size, '2026-01-01T00:00:00+00:00')
    db.store_scan(job, [video], []); db.finish_scan(job, 1, 'completed')
    operation_id = _running_operation(db, 1, path, dest)
    dest.write_bytes(path.read_bytes()); path.unlink()
    Organizer(db).recover_interrupted()
    assert db.get_file_operation(operation_id)['status'] == 'completed'
    with db.connect() as conn:
        media = conn.execute('SELECT current_path FROM media_files WHERE id=1').fetchone()
    assert media['current_path'] == str(dest)


def test_recovery_flags_both_existing_paths_for_manual_review(tmp_path):
    db = Database(tmp_path / 'db.sqlite')
    path = tmp_path / 'input.mp4'; path.write_bytes(b'original')
    dest = tmp_path / 'dest' / 'input.mp4'; dest.parent.mkdir()
    job = db.start_scan(str(tmp_path), str(dest.parent))
    video = VideoFile(str(path), path.name, '.mp4', path.stat().st_size, '2026-01-01T00:00:00+00:00')
    db.store_scan(job, [video], []); db.finish_scan(job, 1, 'completed')
    operation_id = _running_operation(db, 1, path, dest)
    dest.write_bytes(b'copy')
    Organizer(db).recover_interrupted()
    assert db.get_file_operation(operation_id)['status'] == 'needs_review'
    assert path.read_bytes() == b'original' and dest.read_bytes() == b'copy'


def test_recovery_marks_missing_both_paths_without_deleting_or_fabricating_files(tmp_path):
    db = Database(tmp_path / 'db.sqlite')
    path = tmp_path / 'input.mp4'; path.write_bytes(b'original')
    dest = tmp_path / 'dest' / 'input.mp4'; dest.parent.mkdir()
    job = db.start_scan(str(tmp_path), str(dest.parent))
    video = VideoFile(str(path), path.name, '.mp4', path.stat().st_size, '2026-01-01T00:00:00+00:00')
    db.store_scan(job, [video], []); db.finish_scan(job, 1, 'completed')
    operation_id = _running_operation(db, 1, path, dest)
    path.unlink()
    messages = Organizer(db).recover_interrupted()
    assert db.get_file_operation(operation_id)['status'] == 'needs_review'
    assert not path.exists() and not dest.exists()
    assert messages and 'no localizado' in messages[0]


def test_custom_folder_and_filename_templates_are_applied(tmp_path):
    db = Database(tmp_path / 'db.sqlite')
    db.save_setting('root_folder_template', 'Biblioteca {title}')
    db.save_setting('season_folder_template', 'Temporada {season}')
    db.save_setting('series_filename_template', '{title}_cap{episode:04d}{ext}')
    path = tmp_path / 'Show S02E07.mkv'
    info = Identification(str(path), 'Banshee', 2, 7, 'series', 'SxxExx', 98, 'auto_candidate')
    job, source = _scan(db, tmp_path, path.name, info)
    item = Organizer(db).build_plan(job)[0]
    from pathlib import Path
    assert Path(item.destination).parts[-3:] == (
        'Biblioteca Banshee', 'Temporada 2', 'Banshee_cap0007.mkv'
    )
    assert source.exists()


def test_hardlink_failure_uses_exclusive_copy_fallback(tmp_path, monkeypatch):
    import mediarename.core.organizer as organizer_module
    db = Database(tmp_path / 'db.sqlite')
    path = tmp_path / 'Show S01E03.mkv'
    info = Identification(str(path), 'Show', 1, 3, 'series', 'SxxExx', 98, 'auto_candidate')
    job, source = _scan(db, tmp_path, path.name, info)
    real_link = organizer_module.os.link

    def unsupported_link(_src, _dst):
        raise OSError('hard links unsupported by filesystem')

    monkeypatch.setattr(organizer_module.os, 'link', unsupported_link)
    moved, errors = Organizer(db).execute(Organizer(db).build_plan(job))
    assert moved == 1 and not errors
    destination = tmp_path / 'library' / 'Show' / 'Show T1' / '03-Show T1.mkv'
    assert not source.exists()
    assert destination.read_bytes() == b'video-fixture'
    monkeypatch.setattr(organizer_module.os, 'link', real_link)


def test_unlink_failure_marks_both_paths_for_review_without_losing_data(tmp_path, monkeypatch):
    from pathlib import Path
    db = Database(tmp_path / 'db.sqlite')
    path = tmp_path / 'Show S01E03.mkv'
    info = Identification(str(path), 'Show', 1, 3, 'series', 'SxxExx', 98, 'auto_candidate')
    job, source = _scan(db, tmp_path, path.name, info)
    original_unlink = Path.unlink

    def blocked_unlink(self, *args, **kwargs):
        if self == source:
            raise PermissionError('archivo bloqueado por otro proceso')
        return original_unlink(self, *args, **kwargs)

    monkeypatch.setattr(Path, 'unlink', blocked_unlink)
    moved, errors = Organizer(db).execute(Organizer(db).build_plan(job))
    assert moved == 0 and errors
    destination = tmp_path / 'library' / 'Show' / 'Show T1' / '03-Show T1.mkv'
    assert source.exists() and destination.exists()
    assert source.read_bytes() == destination.read_bytes() == b'video-fixture'
    operation = db.list_file_operations()[0]
    assert operation['status'] == 'needs_review'


def test_cancelled_copy_preserves_original_and_removes_partial_destination(tmp_path, monkeypatch):
    import threading
    import pytest
    from mediarename.core.organizer import MoveCancelled

    source = tmp_path / 'large-source.mkv'
    destination_dir = tmp_path / 'other-volume-simulation'
    destination_dir.mkdir()
    destination = destination_dir / 'large-destination.mkv'
    source.write_bytes(b'x' * (10 * 1024 * 1024))
    # Fuerza st_dev distinto para probar la copia entre volúmenes también en Windows.
    _force_cross_volume_stats(monkeypatch, source, destination)
    cancel = threading.Event()

    def cancel_after_first_chunk(copied, total):
        if copied >= 4 * 1024 * 1024:
            cancel.set()

    with pytest.raises(MoveCancelled):
        Organizer._move_without_overwrite(source, destination, cancel, cancel_after_first_chunk)

    assert source.is_file()
    assert not destination.exists()


def test_cancelled_move_before_start_does_not_touch_source_or_destination(tmp_path):
    import threading
    import pytest
    from mediarename.core.organizer import MoveCancelled

    source = tmp_path / 'episode.mkv'
    destination_dir = tmp_path / 'library'
    destination_dir.mkdir()
    destination = destination_dir / 'episode.mkv'
    source.write_bytes(b'video')
    cancel = threading.Event()
    cancel.set()

    with pytest.raises(MoveCancelled):
        Organizer._move_without_overwrite(source, destination, cancel)

    assert source.read_bytes() == b'video'
    assert not destination.exists()


def test_execute_records_cancelled_operation_and_keeps_source(tmp_path, monkeypatch):
    import threading
    import pytest
    from mediarename.core.organizer import MoveCancelled

    db = Database(tmp_path / 'db.sqlite')
    source = tmp_path / 'Show S01E03.mkv'
    info = Identification(str(source), 'La Casa de Papel', 1, 3, 'series', 'S01E03', 98, 'auto_candidate')
    job, source = _scan(db, tmp_path, source.name, info)
    organizer = Organizer(db)
    plan = organizer.build_plan(job)
    cancel = threading.Event()
    destination = Path(plan[0].destination)
    _force_cross_volume_stats(monkeypatch, source, destination)

    def stop_during_copy(index, total, copied, total_bytes, filename):
        cancel.set()

    with pytest.raises(MoveCancelled):
        organizer.execute(plan, cancel_event=cancel, copy_progress_callback=stop_during_copy)

    assert source.is_file()
    assert not Path(plan[0].destination).exists()
    with db.connect() as conn:
        operation = conn.execute('SELECT status FROM file_operations ORDER BY id DESC LIMIT 1').fetchone()
    assert operation['status'] == 'cancelled'


def test_explicit_series_filename_is_normalized_when_moved(tmp_path):
    db = Database(tmp_path / 'db.sqlite')
    path = tmp_path / 'entrada' / 'La Casa de Papel S01E03.mkv'
    path.parent.mkdir()
    path.write_bytes(b'video')
    job = db.start_scan(str(path.parent), str(tmp_path / 'library'))
    video = VideoFile(str(path), path.name, '.mkv', 5, '2026-01-01T00:00:00+00:00')
    db.store_scan(job, [video], [])
    info = Identification(str(path), 'La Casa de Papel', 1, 3, 'series', 'SxxExx', 98, 'auto_candidate')
    db.save_identifications(job, [info])
    db.finish_scan(job, 1, 'completed')
    plan = Organizer(db).build_plan(job)
    assert len(plan) == 1 and plan[0].category == 'organizado'
    assert Path(plan[0].destination).name == '03-La Casa de Papel T1.mkv'


def test_fake_intermediate_extension_is_removed_but_real_extension_is_preserved(tmp_path):
    db = Database(tmp_path / 'db.sqlite')
    path = tmp_path / 'entrada' / 'La Casa de Papel S01E03.TS.avi'
    path.parent.mkdir()
    path.write_bytes(b'video')
    job = db.start_scan(str(path.parent), str(tmp_path / 'library'))
    video = VideoFile(str(path), path.name, '.avi', 5, '2026-01-01T00:00:00+00:00')
    db.store_scan(job, [video], [])
    info = Identification(str(path), 'La Casa de Papel', 1, 3, 'series', 'SxxExx', 98, 'auto_candidate')
    db.save_identifications(job, [info])
    db.finish_scan(job, 1, 'completed')
    plan = Organizer(db).build_plan(job)
    assert Path(plan[0].destination).name == '03-La Casa de Papel T1.avi'


def test_already_organized_series_is_skipped_without_moving_or_review(tmp_path):
    db = Database(tmp_path / 'db.sqlite')
    season_dir = tmp_path / 'Show' / 'Show T1'
    season_dir.mkdir(parents=True)
    source = season_dir / '03-Show T1.mkv'
    source.write_bytes(b'video')
    dest = tmp_path / 'library'
    dest.mkdir()
    job = db.start_scan(str(tmp_path), str(dest))
    video = VideoFile(str(source), source.name, source.suffix, source.stat().st_size, '2026-01-01T00:00:00+00:00')
    db.store_scan(job, [video], [])
    info = Identification(str(source), 'Show', 1, 3, 'series', 'canonical_series', 99, 'auto_candidate')
    db.save_identifications(job, [info])
    db.finish_scan(job, 1, 'completed')

    organizer = Organizer(db)
    plan = organizer.build_plan(job)
    assert plan == []
    assert organizer.skipped_already_organized == 1
    assert source.is_file() and source.read_bytes() == b'video'
    with db.connect() as conn:
        assert conn.execute('SELECT status FROM media_files').fetchone()['status'] == 'organized'
    assert not (dest / 'Show').exists()


def test_mixed_organized_series_only_plans_the_file_out_of_place(tmp_path):
    db = Database(tmp_path / 'db.sqlite')
    season_dir = tmp_path / 'Show' / 'Show T1'
    season_dir.mkdir(parents=True)
    good = season_dir / '03-Show T1.mkv'
    good.write_bytes(b'good')
    bad = tmp_path / 'Show S01E04.mkv'
    bad.write_bytes(b'bad')
    dest = tmp_path / 'library'
    dest.mkdir()
    job = db.start_scan(str(tmp_path), str(dest))
    videos = [VideoFile(str(path), path.name, path.suffix, path.stat().st_size, '2026-01-01T00:00:00+00:00') for path in (good, bad)]
    db.store_scan(job, videos, [])
    infos = [
        Identification(str(good), 'Show', 1, 3, 'series', 'canonical_series', 99, 'auto_candidate'),
        Identification(str(bad), 'Show', 1, 4, 'series', 'SxxExx', 98, 'auto_candidate'),
    ]
    db.save_identifications(job, infos)
    db.finish_scan(job, 2, 'completed')

    organizer = Organizer(db)
    plan = organizer.build_plan(job)
    assert organizer.skipped_already_organized == 1
    assert len(plan) == 1 and plan[0].source == str(bad)
    assert good.is_file()


def test_already_organized_novel_folder_is_skipped(tmp_path):
    db = Database(tmp_path / 'db.sqlite')
    root = tmp_path / 'Amor Negro (Corea)'
    root.mkdir()
    source = root / '003-Amor Negro (Corea).mp4'
    source.write_bytes(b'novel')
    dest = tmp_path / 'library'
    dest.mkdir()
    job = db.start_scan(str(tmp_path), str(dest))
    video = VideoFile(str(source), source.name, source.suffix, source.stat().st_size, '2026-01-01T00:00:00+00:00')
    db.store_scan(job, [video], [])
    info = Identification(str(source), 'Amor Negro (Corea)', None, 3, 'novel', 'canonical_novel', 99, 'auto_candidate')
    db.save_identifications(job, [info])
    db.finish_scan(job, 1, 'completed')

    organizer = Organizer(db)
    assert organizer.build_plan(job) == []
    assert organizer.skipped_already_organized == 1
    assert source.is_file()


def test_banshee_3x09_is_renamed_to_requested_canonical_format(tmp_path):
    db = Database(tmp_path / 'db.sqlite')
    path = tmp_path / 'banshee 3x09.mkv'
    info = Identification(str(path), 'banshee', 3, 9, 'series', 'NxN', 96, 'auto_candidate')
    job, source = _scan(db, tmp_path, path.name, info)
    plan = Organizer(db).build_plan(job)
    assert len(plan) == 1
    assert Path(plan[0].destination).parts[-3:] == (
        'Banshee', 'Banshee T3', '09-Banshee T3.mkv'
    )
    assert source.is_file()


def test_existing_library_folder_is_reused_and_zero_padded_prefix_is_removed(tmp_path):
    db = Database(tmp_path / 'db.sqlite')
    path = tmp_path / '009 banshee 3x09.mkv'
    info = Identification(str(path), 'banshee', 3, 9, 'series', 'NxN', 96, 'auto_candidate')
    job, source = _scan(db, tmp_path, path.name, info)
    library = tmp_path / 'library'
    existing = library / 'Banshee' / 'Banshee T3'
    existing.mkdir(parents=True)
    # La carpeta ya existe: el plan debe reutilizarla, no crear una variante.
    db.save_setting('root_folder_template', '{title}')
    db.save_setting('season_folder_template', '{title} T{season}')
    plan = Organizer(db).build_plan(job)
    assert Path(plan[0].destination).parent == existing
    assert Path(plan[0].destination).name == '09-Banshee T3.mkv'
    assert source.exists()


def test_already_organized_but_misnamed_series_is_replanned_for_rename(tmp_path):
    db = Database(tmp_path / 'db.sqlite')
    folder = tmp_path / 'Show' / 'Show T1'
    folder.mkdir(parents=True)
    source = folder / 'Show S01E03.mkv'
    source.write_bytes(b'video')
    dest = tmp_path / 'library'
    dest.mkdir()
    job = db.start_scan(str(tmp_path), str(dest))
    video = VideoFile(str(source), source.name, source.suffix, source.stat().st_size, '2026-01-01T00:00:00+00:00')
    db.store_scan(job, [video], [])
    info = Identification(str(source), 'Show', 1, 3, 'series', 'SxxExx', 98, 'auto_candidate')
    db.save_identifications(job, [info])
    db.finish_scan(job, 1, 'completed')
    organizer = Organizer(db)
    plan = organizer.build_plan(job)
    assert len(plan) == 1
    assert Path(plan[0].destination).name == '03-Show T1.mkv'


def test_cancel_after_hardlink_keeps_original_and_removes_link(tmp_path, monkeypatch):
    import threading
    import pytest
    import mediarename.core.organizer as organizer_module
    from mediarename.core.organizer import MoveCancelled
    source = tmp_path / 'source.mkv'
    destination_dir = tmp_path / 'library'
    destination_dir.mkdir()
    destination = destination_dir / 'source.mkv'
    source.write_bytes(b'important')
    cancel = threading.Event()
    real_link = organizer_module.os.link
    def link_then_cancel(src, dst):
        real_link(src, dst)
        cancel.set()
    monkeypatch.setattr(organizer_module.os, 'link', link_then_cancel)
    with pytest.raises(MoveCancelled):
        Organizer._move_without_overwrite(source, destination, cancel)
    assert source.read_bytes() == b'important'
    assert not destination.exists()


def test_real_identification_and_organizing_pipeline_handles_banshee_3x09(tmp_path):
    from mediarename.core.identification import identify
    db = Database(tmp_path / 'db.sqlite')
    source = tmp_path / 'banshee 3x09.mkv'
    source.write_bytes(b'episode')
    identification = identify(str(source))
    assert (identification.title, identification.season, identification.episode) == ('Banshee', 3, 9)
    assert identification.collection_type == 'series'
    job = db.start_scan(str(tmp_path), str(tmp_path / 'library'))
    video = VideoFile(str(source), source.name, source.suffix, source.stat().st_size, '2026-01-01T00:00:00+00:00')
    db.store_scan(job, [video], [])
    db.save_identifications(job, [identification])
    db.finish_scan(job, 1, 'completed')
    plan = Organizer(db).build_plan(job)
    assert len(plan) == 1
    assert Path(plan[0].destination).parts[-3:] == ('Banshee', 'Banshee T3', '09-Banshee T3.mkv')


def test_real_identification_and_organizing_pipeline_handles_009_prefix(tmp_path):
    from mediarename.core.identification import identify
    db = Database(tmp_path / 'db.sqlite')
    source = tmp_path / '009 banshee 3x09.mkv'
    source.write_bytes(b'episode')
    identification = identify(str(source))
    assert identification.title == 'Banshee'
    job = db.start_scan(str(tmp_path), str(tmp_path / 'library'))
    video = VideoFile(str(source), source.name, source.suffix, source.stat().st_size, '2026-01-01T00:00:00+00:00')
    db.store_scan(job, [video], [])
    db.save_identifications(job, [identification])
    db.finish_scan(job, 1, 'completed')
    plan = Organizer(db).build_plan(job)
    assert len(plan) == 1
    assert Path(plan[0].destination).name == '09-Banshee T3.mkv'


def test_launcher_does_not_delete_or_reset_existing_sqlite_database():
    from pathlib import Path
    launcher = (Path(__file__).resolve().parents[1] / 'ejecutar_mediarename.bat').read_text(encoding='utf-8')
    lowered = launcher.casefold()
    assert 'rc3_first_clean_done.flag' not in lowered
    assert 'del /q "%dbdir%\\mediarename.db"' not in lowered
    assert 'se conservaran la base de datos' in lowered


def test_previously_organized_misnamed_file_is_rescanned_and_replanned(tmp_path):
    from mediarename.core.scanner import VideoScanner
    db = Database(tmp_path / 'db.sqlite')
    library = tmp_path / 'library'
    season = library / 'Show' / 'Show T1'
    season.mkdir(parents=True)
    source = season / 'Show S01E03.mkv'
    source.write_bytes(b'episode')
    first_job = db.start_scan(str(library), str(library))
    initial_scan = VideoScanner().scan(str(library))
    assert len(initial_scan.videos) == 1
    video = initial_scan.videos[0]
    db.store_scan(first_job, [video], [])
    info = Identification(str(source), 'Show', 1, 3, 'series', 'SxxExx', 98, 'auto_candidate')
    db.save_identifications(first_job, [info])
    db.finish_scan(first_job, 1, 'completed')
    with db.connect() as conn:
        conn.execute("UPDATE media_files SET status='organized' WHERE current_path=?", (str(source),))

    # La segunda ejecución debe volver a descubrirlo, aunque SQLite lo recuerde
    # como organizado. El organizador decidirá que el nombre no es canónico.
    scan = VideoScanner().scan(str(library))
    assert len(scan.videos) == 1
    second_job = db.start_scan(str(library), str(library))
    db.store_scan(second_job, scan.videos, [])
    plan = Organizer(db).build_plan(second_job)
    assert len(plan) == 1
    assert plan[0].source == str(source)
    assert Path(plan[0].destination).name == '03-Show T1.mkv'


def test_destination_collisions_are_detected_case_insensitively_for_windows(tmp_path):
    db = Database(tmp_path / 'db.sqlite')
    source_a = tmp_path / 'input_a'
    source_b = tmp_path / 'input_b'
    source_a.mkdir()
    source_b.mkdir()
    destination = tmp_path / 'library'
    destination.mkdir()
    paths = [source_a / 'Show S01E03.mkv', source_b / 'show S01E03.mkv']
    for path in paths:
        path.write_bytes(b'episode')
    job = db.start_scan(str(tmp_path), str(destination))
    videos = [VideoFile(str(path), path.name, path.suffix, path.stat().st_size, '2026-01-01T00:00:00+00:00') for path in paths]
    db.store_scan(job, videos, [])
    db.save_identifications(job, [
        Identification(str(paths[0]), 'Show', 1, 3, 'series', 'SxxExx', 98, 'auto_candidate'),
        Identification(str(paths[1]), 'show', 1, 3, 'series', 'SxxExx', 98, 'auto_candidate'),
    ])
    db.finish_scan(job, 2, 'completed')
    plan = Organizer(db).build_plan(job)
    assert len(plan) == 2
    assert all(item.category == 'conflicto' for item in plan)


def test_existing_season_folder_named_temporada_is_reused(tmp_path):
    db = Database(tmp_path / 'db.sqlite')
    source = tmp_path / 'banshee 3x09.mkv'
    source.write_bytes(b'episode')
    library = tmp_path / 'library'
    existing = library / 'Banshee' / 'Temporada 3'
    existing.mkdir(parents=True)
    info = Identification(str(source), 'Banshee', 3, 9, 'series', 'NxN', 96, 'auto_candidate')
    job, _ = _scan(db, tmp_path, source.name, info, destination=library)
    plan = Organizer(db).build_plan(job)
    assert len(plan) == 1
    assert Path(plan[0].destination).parent == existing
    assert Path(plan[0].destination).name == '09-Banshee T3.mkv'


def test_already_organized_file_in_season_alias_is_skipped(tmp_path):
    db = Database(tmp_path / 'db.sqlite')
    library = tmp_path / 'library'
    existing = library / 'Banshee' / 'Season 3'
    existing.mkdir(parents=True)
    source = existing / '09-Banshee T3.mkv'
    source.write_bytes(b'episode')
    job = db.start_scan(str(library), str(library))
    video = VideoFile(str(source), source.name, source.suffix, source.stat().st_size, '2026-01-01T00:00:00+00:00')
    db.store_scan(job, [video], [])
    info = Identification(str(source), 'Banshee', 3, 9, 'series', 'canonical_series', 99, 'auto_candidate')
    db.save_identifications(job, [info])
    db.finish_scan(job, 1, 'completed')
    organizer = Organizer(db)
    assert organizer.build_plan(job) == []
    assert organizer.skipped_already_organized == 1



def test_recovery_of_interrupted_reversal_marks_media_as_restored(tmp_path):
    db = Database(tmp_path / 'db.sqlite')
    path = tmp_path / 'Show S01E03.mkv'
    info = Identification(str(path), 'Show', 1, 3, 'series', 'S01E03', 99, 'confirmed')
    job, source = _scan(db, tmp_path, path.name, info)
    organizer = Organizer(db)
    moved, errors = organizer.execute(organizer.build_plan(job))
    assert moved == 1 and not errors

    original = db.list_file_operations()[0]
    reversal_id = db.begin_reversal(original)
    organized_path = Path(original['destination_path'])
    source.parent.mkdir(parents=True, exist_ok=True)
    organized_path.replace(source)

    messages = organizer.recover_interrupted()
    reversal = db.get_file_operation(reversal_id)
    assert messages and reversal['status'] == 'completed'
    assert source.is_file() and not organized_path.exists()
    with db.connect() as conn:
        media = conn.execute('SELECT current_path,status FROM media_files').fetchone()
    assert media['current_path'] == str(source)
    assert media['status'] == 'restored'



def test_recovery_never_follows_symlink_paths(tmp_path):
    import pytest

    for symlink_location in ('source', 'destination'):
        case = tmp_path / symlink_location
        case.mkdir()
        db = Database(case / 'db.sqlite')
        source = case / 'input.mp4'
        destination = case / 'dest' / 'input.mp4'
        destination.parent.mkdir()
        job = db.start_scan(str(case), str(destination.parent))
        media_path = case / 'seed.mp4'
        media_path.write_bytes(b'media')
        video = VideoFile(str(media_path), media_path.name, '.mp4', media_path.stat().st_size, '2026-01-01T00:00:00+00:00')
        db.store_scan(job, [video], [])
        db.finish_scan(job, 1, 'completed')

        target = case / 'external-target.mp4'
        target.write_bytes(b'untouched target')
        link_path = source if symlink_location == 'source' else destination
        link_path.symlink_to(target)
        operation_id = _running_operation(db, 1, source, destination)

        messages = Organizer(db).recover_interrupted()
        operation = db.get_file_operation(operation_id)
        assert operation['status'] == 'needs_review'
        assert link_path.is_symlink()
        assert target.read_bytes() == b'untouched target'
        assert messages and 'enlace simbólico' in messages[0]


def test_recovery_rejects_dangling_symlinks_and_directories_in_both_paths(tmp_path):
    import pytest

    for location in ('source', 'destination'):
        for object_kind in ('dangling_symlink', 'directory'):
            case = tmp_path / location / object_kind
            case.mkdir(parents=True)
            db = Database(case / 'db.sqlite')
            source = case / 'input.mp4'
            destination = case / 'dest' / 'input.mp4'
            destination.parent.mkdir()
            seed = case / 'seed.mp4'
            seed.write_bytes(b'media')
            job = db.start_scan(str(case), str(destination.parent))
            video = VideoFile(str(seed), seed.name, '.mp4', seed.stat().st_size, '2026-01-01T00:00:00+00:00')
            db.store_scan(job, [video], [])
            db.finish_scan(job, 1, 'completed')

            occupied = source if location == 'source' else destination
            if object_kind == 'dangling_symlink':
                try:
                    occupied.symlink_to(case / 'missing-target.mp4')
                except (OSError, NotImplementedError):
                    continue
            else:
                occupied.mkdir()

            operation_id = _running_operation(db, 1, source, destination)
            messages = Organizer(db).recover_interrupted()

            operation = db.get_file_operation(operation_id)
            assert operation['status'] == 'needs_review'
            assert occupied.is_symlink() if object_kind == 'dangling_symlink' else occupied.is_dir()
            assert not (case / 'missing-target.mp4').exists()
            assert messages and 'no se modificó ningún archivo' in messages[0]
            with db.connect() as conn:
                media = conn.execute(
                    'SELECT current_path,status FROM media_files WHERE id=1'
                ).fetchone()
            assert media['current_path'] == str(seed)
            assert media['status'] == 'scanned'


def test_move_remains_recoverable_when_database_sync_fails_after_physical_move(tmp_path, monkeypatch):
    db = Database(tmp_path / 'db.sqlite')
    path = tmp_path / 'Show S01E03.mkv'
    info = Identification(str(path), 'Show', 1, 3, 'series', 'S01E03', 99, 'confirmed')
    job, source = _scan(db, tmp_path, path.name, info)
    organizer = Organizer(db)
    plan = organizer.build_plan(job)
    destination = Path(plan[0].destination)

    def fail_sync(*args, **kwargs):
        raise RuntimeError('SQLite sync temporarily unavailable')

    monkeypatch.setattr(db, 'complete_file_operations', fail_sync)
    moved, errors = organizer.execute(plan)
    assert moved == 0 and errors
    assert not source.exists() and destination.is_file()
    operation = db.list_file_operations()[0]
    assert operation['status'] == 'running'
    assert 'sincronizar SQLite' in operation['error_message']

    messages = organizer.recover_interrupted()
    recovered = db.get_file_operation(operation['id'])
    assert messages and recovered['status'] == 'completed'
    with db.connect() as conn:
        media = conn.execute('SELECT current_path,status FROM media_files').fetchone()
    assert media['current_path'] == str(destination)
    assert media['status'] == 'organized'


def test_reversal_remains_recoverable_when_database_sync_fails_after_restore(tmp_path, monkeypatch):
    db = Database(tmp_path / 'db.sqlite')
    path = tmp_path / 'Show S01E03.mkv'
    info = Identification(str(path), 'Show', 1, 3, 'series', 'S01E03', 99, 'confirmed')
    job, source = _scan(db, tmp_path, path.name, info)
    organizer = Organizer(db)
    moved, errors = organizer.execute(organizer.build_plan(job))
    assert moved == 1 and not errors
    original = db.list_file_operations()[0]
    organized_path = Path(original['destination_path'])

    def fail_sync(*args, **kwargs):
        raise RuntimeError('SQLite reversal sync temporarily unavailable')

    monkeypatch.setattr(db, 'complete_reversal', fail_sync)
    ok, message = organizer.reverse(original['id'])
    assert not ok and 'sincronizar el historial' in message
    assert source.is_file() and not organized_path.exists()

    reversal = db.list_file_operations()[0]
    assert reversal['operation_type'] == 'move_back'
    assert reversal['status'] == 'running'
    assert 'sincronizar SQLite' in reversal['error_message']

    messages = organizer.recover_interrupted()
    recovered = db.get_file_operation(reversal['id'])
    assert messages and recovered['status'] == 'completed'
    with db.connect() as conn:
        media = conn.execute('SELECT current_path,status FROM media_files').fetchone()
    assert media['current_path'] == str(source)
    assert media['status'] == 'restored'



def test_cross_volume_copy_preserves_source_changed_during_copy(tmp_path, monkeypatch):
    import pytest
    source = tmp_path / 'source.mkv'
    destination_dir = tmp_path / 'library'
    destination_dir.mkdir()
    destination = destination_dir / 'source.mkv'
    source.write_bytes(b'A' * 64)
    _force_cross_volume_stats(monkeypatch, source, destination)
    changed = False
    mutation_result = None

    def mutate_after_first_chunk(done, total):
        nonlocal changed, mutation_result
        if not changed:
            changed = True
            # Misma longitud: una simple comparación de tamaño no detectaría el cambio.
            try:
                source.write_bytes(b'B' * 64)
                mutation_result = 'changed'
            except OSError:
                # El sharing mode de Windows puede bloquear o permitir la
                # escritura según el descriptor/FS concreto. Ambos resultados
                # deben conservar el original y limpiar la copia parcial.
                mutation_result = 'blocked'
                raise

    with pytest.raises(OSError):
        Organizer._move_without_overwrite(source, destination, copy_progress_callback=mutate_after_first_chunk)

    assert source.is_file()
    assert mutation_result in {'changed', 'blocked'}
    if mutation_result == 'changed':
        assert source.read_bytes() == b'B' * 64
    else:
        assert source.read_bytes() == b'A' * 64
    # El destino parcial de esta operación se limpia, sin tocar el original.
    assert not destination.exists()


def test_cross_volume_copy_preserves_replacement_at_source_path(tmp_path, monkeypatch):
    import os
    import pytest
    if os.name == 'nt':
        pytest.skip('Windows no permite reemplazar la ruta mientras el descriptor está abierto.')
    source = tmp_path / 'source.mkv'
    destination_dir = tmp_path / 'library'
    destination_dir.mkdir()
    destination = destination_dir / 'source.mkv'
    source.write_bytes(b'original-content')
    _force_cross_volume_stats(monkeypatch, source, destination)
    replaced = False

    def replace_source_after_copy(done, total):
        nonlocal replaced
        if not replaced:
            replaced = True
            replacement = source.with_suffix('.replacement')
            replacement.write_bytes(b'new-file')
            replacement.replace(source)

    with pytest.raises(OSError, match='(cambió|sustituida)'):
        Organizer._move_without_overwrite(source, destination, copy_progress_callback=replace_source_after_copy)

    assert source.read_bytes() == b'new-file'
    # El original copiado queda en destino para revisión, no se elimina el archivo nuevo.
    assert destination.is_file()
    assert destination.read_bytes() == b'original-content'


def test_cross_volume_copy_refuses_dangling_destination_symlink(tmp_path, monkeypatch):
    import pytest
    source = tmp_path / 'source.mkv'
    destination_dir = tmp_path / 'library'
    destination_dir.mkdir()
    destination = destination_dir / 'source.mkv'
    source.write_bytes(b'original')
    target = tmp_path / 'missing-target.mkv'
    try:
        destination.symlink_to(target)
    except (OSError, NotImplementedError):
        pytest.skip('El entorno no permite crear enlaces simbólicos.')
    _force_cross_volume_stats(monkeypatch, source, destination)

    with pytest.raises(FileExistsError):
        Organizer._move_without_overwrite(source, destination)

    assert source.read_bytes() == b'original'
    assert destination.is_symlink()
    assert not target.exists()


def test_execute_refuses_symlinked_destination_parent(tmp_path):
    import pytest
    db = Database(tmp_path / 'db.sqlite')
    path = tmp_path / 'Show S01E03.mkv'
    info = Identification(str(path), 'Show', 1, 3, 'series', 'S01E03', 99, 'confirmed')
    library = tmp_path / 'library'
    job, source = _scan(db, tmp_path, path.name, info, destination=library)
    external = tmp_path / 'external'
    external.mkdir()
    sentinel = external / '03-Show T1.mkv'
    sentinel.write_bytes(b'external-data')
    link = library / 'Show'
    try:
        link.symlink_to(external, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip('El entorno no permite crear enlaces simbólicos de directorio.')

    plan = Organizer(db).build_plan(job)
    moved, errors = Organizer(db).execute(plan)
    assert moved == 0 and errors
    assert source.read_bytes() == b'video-fixture'
    assert sentinel.read_bytes() == b'external-data'
    assert not (external / 'Show T1' / '03-Show T1.mkv').exists()


def test_reverse_refuses_symlinked_original_parent(tmp_path):
    import pytest
    db = Database(tmp_path / 'db.sqlite')
    path = tmp_path / 'Show S01E03.mkv'
    info = Identification(str(path), 'Show', 1, 3, 'series', 'S01E03', 99, 'confirmed')
    job, source = _scan(db, tmp_path, path.name, info)
    organizer = Organizer(db)
    moved, errors = organizer.execute(organizer.build_plan(job))
    assert moved == 1 and not errors
    original = db.list_file_operations()[0]
    external = tmp_path / 'external-restore'
    external.mkdir()
    sentinel = external / path.name
    sentinel.write_bytes(b'keep-external')
    link = tmp_path / 'restore-alias'
    try:
        link.symlink_to(external, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip('El entorno no permite crear enlaces simbólicos de directorio.')
    with db.connect() as conn:
        conn.execute('UPDATE file_operations SET source_path=? WHERE id=?',
                     (str(link / path.name), original['id']))

    ok, message = organizer.reverse(original['id'])
    assert not ok and 'directorio padre' in message
    organized = Path(original['destination_path'])
    assert organized.is_file() and organized.read_bytes() == b'video-fixture'
    assert sentinel.read_bytes() == b'keep-external'
    assert len(db.list_file_operations()) == 1


def test_reverse_race_with_dangling_symlink_marks_needs_review(tmp_path, monkeypatch):
    import pytest
    import mediarename.core.organizer as organizer_module

    db = Database(tmp_path / 'db.sqlite')
    path = tmp_path / 'Show S01E03.mkv'
    info = Identification(str(path), 'Show', 1, 3, 'series', 'S01E03', 99, 'confirmed')
    job, source = _scan(db, tmp_path, path.name, info)
    organizer = Organizer(db)
    moved, errors = organizer.execute(organizer.build_plan(job))
    assert moved == 1 and not errors
    original = db.list_file_operations()[0]
    organized = Path(original['destination_path'])
    missing_target = tmp_path / 'not-created-target.mkv'
    real_move = Organizer._move_without_overwrite

    def create_collision_then_move(src, dst, *args, **kwargs):
        dst.symlink_to(missing_target)
        return real_move(src, dst, *args, **kwargs)

    monkeypatch.setattr(organizer_module.Organizer, '_move_without_overwrite', staticmethod(create_collision_then_move))
    ok, message = organizer.reverse(original['id'])

    assert not ok
    assert 'revisión manual' in message
    reversal = db.list_file_operations()[0]
    assert reversal['operation_type'] == 'move_back'
    assert reversal['status'] == 'needs_review'
    assert organized.is_file() and organized.read_bytes() == b'video-fixture'
    assert source.is_symlink()
    assert not missing_target.exists()


def test_reverse_collision_with_directory_marks_needs_review(tmp_path, monkeypatch):
    import mediarename.core.organizer as organizer_module

    db = Database(tmp_path / 'db.sqlite')
    path = tmp_path / 'Show S01E03.mkv'
    info = Identification(str(path), 'Show', 1, 3, 'series', 'S01E03', 99, 'confirmed')
    job, source = _scan(db, tmp_path, path.name, info)
    organizer = Organizer(db)
    moved, errors = organizer.execute(organizer.build_plan(job))
    assert moved == 1 and not errors
    original = db.list_file_operations()[0]
    organized = Path(original['destination_path'])
    real_move = Organizer._move_without_overwrite

    def create_directory_collision_then_move(src, dst, *args, **kwargs):
        dst.mkdir(parents=True)
        return real_move(src, dst, *args, **kwargs)

    monkeypatch.setattr(organizer_module.Organizer, '_move_without_overwrite', staticmethod(create_directory_collision_then_move))
    ok, message = organizer.reverse(original['id'])

    assert not ok
    assert 'revisión manual' in message
    reversal = db.list_file_operations()[0]
    assert reversal['status'] == 'needs_review'
    assert organized.is_file() and organized.read_bytes() == b'video-fixture'
    assert source.is_dir()



def test_recovery_does_not_claim_unrelated_destination_with_different_size(tmp_path):
    db = Database(tmp_path / 'db.sqlite')
    source = tmp_path / 'input.mp4'
    source.write_bytes(b'original-media')
    destination = tmp_path / 'dest' / 'input.mp4'
    destination.parent.mkdir()
    job = db.start_scan(str(tmp_path), str(destination.parent))
    video = VideoFile(str(source), source.name, '.mp4', source.stat().st_size, '2026-01-01T00:00:00+00:00')
    db.store_scan(job, [video], [])
    db.finish_scan(job, 1, 'completed')
    operation_id = _running_operation(db, 1, source, destination)

    # Simula que el origen desapareció y otro archivo ocupó el destino
    # antes de que la aplicación pudiera reconciliar el movimiento.
    source.unlink()
    destination.write_bytes(b'unrelated-replacement-with-different-size')
    original_destination = destination.read_bytes()

    messages = Organizer(db).recover_interrupted()
    operation = db.get_file_operation(operation_id)

    assert operation['status'] == 'needs_review'
    assert 'tamaño' in operation['error_message']
    assert messages and 'tamaño del destino no coincide' in messages[0]
    assert destination.read_bytes() == original_destination
    assert not source.exists()
    with db.connect() as conn:
        media = conn.execute('SELECT current_path,status FROM media_files WHERE id=1').fetchone()
    assert media['current_path'] == str(source)
    assert media['status'] == 'scanned'



def test_recovery_rechecks_destination_type_without_following_last_moment_symlink(tmp_path, monkeypatch):
    db = Database(tmp_path / 'db.sqlite')
    source = tmp_path / 'input.mp4'
    source.write_bytes(b'original-media')
    destination = tmp_path / 'dest' / 'input.mp4'
    destination.parent.mkdir()
    job = db.start_scan(str(tmp_path), str(destination.parent))
    video = VideoFile(str(source), source.name, '.mp4', source.stat().st_size, '2026-01-01T00:00:00+00:00')
    db.store_scan(job, [video], [])
    db.finish_scan(job, 1, 'completed')
    operation_id = _running_operation(db, 1, source, destination)

    source.unlink()
    target = tmp_path / 'external-target.mp4'
    target.write_bytes(b'original-media')
    try:
        destination.symlink_to(target)
    except (OSError, NotImplementedError):
        import pytest
        pytest.skip('El entorno no permite crear enlaces simbólicos.')

    # Simula que la comprobación previa observó un archivo regular y que la
    # ruta fue sustituida por un symlink justo antes de consultar lstat().
    original_is_symlink = Path.is_symlink
    def stale_symlink_check(path):
        if path == destination:
            return False
        return original_is_symlink(path)
    monkeypatch.setattr(Path, 'is_symlink', stale_symlink_check)

    Organizer(db).recover_interrupted()
    operation = db.get_file_operation(operation_id)
    assert operation['status'] == 'needs_review'
    assert original_is_symlink(destination)
    assert target.read_bytes() == b'original-media'
    with db.connect() as conn:
        media = conn.execute('SELECT current_path,status FROM media_files WHERE id=1').fetchone()
    assert media['current_path'] == str(source)
    assert media['status'] == 'scanned'


def test_execute_permission_denied_creating_destination_directory_preserves_original(tmp_path, monkeypatch):
    db = Database(tmp_path / 'db.sqlite')
    path = tmp_path / 'Show S01E03.mkv'
    info = Identification(str(path), 'Show', 1, 3, 'series', 'S01E03', 99, 'confirmed')
    job, source = _scan(db, tmp_path, path.name, info)
    organizer = Organizer(db)
    plan = organizer.build_plan(job)
    destination = Path(plan[0].destination)
    original_mkdir = Path.mkdir

    def deny_destination_directory(self, *args, **kwargs):
        if self == destination.parent:
            raise PermissionError('acceso denegado al crear la carpeta')
        return original_mkdir(self, *args, **kwargs)

    monkeypatch.setattr(Path, 'mkdir', deny_destination_directory)
    moved, errors = organizer.execute(plan)

    assert moved == 0 and errors
    assert source.is_file() and source.read_bytes() == b'video-fixture'
    assert not destination.exists()
    operation = db.list_file_operations()[0]
    assert operation['status'] == 'failed'
    with db.connect() as conn:
        media = conn.execute('SELECT current_path FROM media_files WHERE id=1').fetchone()
    assert media['current_path'] == str(source)


def test_execute_permission_denied_reading_source_preserves_original(tmp_path, monkeypatch):
    db = Database(tmp_path / 'db.sqlite')
    path = tmp_path / 'Show S01E03.mkv'
    info = Identification(str(path), 'Show', 1, 3, 'series', 'S01E03', 99, 'confirmed')
    job, source = _scan(db, tmp_path, path.name, info)
    organizer = Organizer(db)
    plan = organizer.build_plan(job)
    destination = Path(plan[0].destination)
    _force_cross_volume_stats(monkeypatch, source, destination)
    original_open = Path.open

    def deny_source_read(self, mode='r', *args, **kwargs):
        if self == source and mode == 'rb':
            raise PermissionError('acceso denegado al leer el original')
        return original_open(self, mode, *args, **kwargs)

    monkeypatch.setattr(Path, 'open', deny_source_read)
    moved, errors = organizer.execute(plan)
    monkeypatch.setattr(Path, 'open', original_open)

    assert moved == 0 and errors
    assert source.is_file() and source.read_bytes() == b'video-fixture'
    assert not destination.exists()
    assert db.list_file_operations()[0]['status'] == 'failed'


def test_execute_permission_denied_creating_destination_file_preserves_original(tmp_path, monkeypatch):
    db = Database(tmp_path / 'db.sqlite')
    path = tmp_path / 'Show S01E03.mkv'
    info = Identification(str(path), 'Show', 1, 3, 'series', 'S01E03', 99, 'confirmed')
    job, source = _scan(db, tmp_path, path.name, info)
    organizer = Organizer(db)
    plan = organizer.build_plan(job)
    destination = Path(plan[0].destination)
    _force_cross_volume_stats(monkeypatch, source, destination)
    original_open = Path.open

    def deny_destination_create(self, mode='r', *args, **kwargs):
        if self == destination and mode == 'xb':
            raise PermissionError('acceso denegado al crear el destino')
        return original_open(self, mode, *args, **kwargs)

    monkeypatch.setattr(Path, 'open', deny_destination_create)
    moved, errors = organizer.execute(plan)

    assert moved == 0 and errors
    assert source.is_file() and source.read_bytes() == b'video-fixture'
    assert not destination.exists()
    assert db.list_file_operations()[0]['status'] == 'failed'


def test_cross_volume_permission_denied_removing_original_cleans_only_its_copy(tmp_path, monkeypatch):
    db = Database(tmp_path / 'db.sqlite')
    path = tmp_path / 'Show S01E03.mkv'
    info = Identification(str(path), 'Show', 1, 3, 'series', 'S01E03', 99, 'confirmed')
    job, source = _scan(db, tmp_path, path.name, info)
    organizer = Organizer(db)
    plan = organizer.build_plan(job)
    destination = Path(plan[0].destination)
    _force_cross_volume_stats(monkeypatch, source, destination)
    original_unlink = Path.unlink

    def deny_source_removal(self, *args, **kwargs):
        if self == source:
            raise PermissionError('archivo original bloqueado por otro proceso')
        return original_unlink(self, *args, **kwargs)

    monkeypatch.setattr(Path, 'unlink', deny_source_removal)
    moved, errors = organizer.execute(plan)

    assert moved == 0 and errors
    assert source.is_file() and source.read_bytes() == b'video-fixture'
    # La copia creada por esta operación se limpia porque el original sigue intacto.
    assert not destination.exists()
    operation = db.list_file_operations()[0]
    assert operation['status'] == 'failed'


def test_reverse_permission_denied_removing_organized_file_keeps_both_copies_for_review(tmp_path, monkeypatch):
    db = Database(tmp_path / 'db.sqlite')
    path = tmp_path / 'Show S01E03.mkv'
    info = Identification(str(path), 'Show', 1, 3, 'series', 'S01E03', 99, 'confirmed')
    job, source = _scan(db, tmp_path, path.name, info)
    organizer = Organizer(db)
    moved, errors = organizer.execute(organizer.build_plan(job))
    assert moved == 1 and not errors
    original = db.list_file_operations()[0]
    organized = Path(original['destination_path'])
    original_unlink = Path.unlink

    def deny_organized_removal(self, *args, **kwargs):
        if self == organized:
            raise PermissionError('archivo organizado bloqueado por otro proceso')
        return original_unlink(self, *args, **kwargs)

    monkeypatch.setattr(Path, 'unlink', deny_organized_removal)
    ok, message = organizer.reverse(original['id'])

    assert not ok and 'revisión manual' in message
    assert organized.is_file() and organized.read_bytes() == b'video-fixture'
    assert source.is_file() and source.read_bytes() == b'video-fixture'
    reversal = db.list_file_operations()[0]
    assert reversal['operation_type'] == 'move_back'
    assert reversal['status'] == 'needs_review'
    history = db.get_operation_history(reversal['id'])
    assert history[-1]['event_type'] == 'reversal_needs_review'
    with db.connect() as conn:
        media = conn.execute('SELECT current_path,status FROM media_files WHERE id=1').fetchone()
    assert media['current_path'] == str(organized)
    assert media['status'] == 'organized'



def test_recovery_marks_inaccessible_final_path_for_manual_review(tmp_path, monkeypatch):
    import os

    db = Database(tmp_path / 'db.sqlite')
    source = tmp_path / 'input.mp4'
    source.write_bytes(b'original-media')
    destination = tmp_path / 'dest' / 'input.mp4'
    destination.parent.mkdir()
    job = db.start_scan(str(tmp_path), str(destination.parent))
    video = VideoFile(str(source), source.name, '.mp4', source.stat().st_size, '2026-01-01T00:00:00+00:00')
    db.store_scan(job, [video], [])
    db.finish_scan(job, 1, 'completed')
    operation_id = _running_operation(db, 1, source, destination)

    real_lstat = os.lstat

    def deny_destination_inspection(path, *args, **kwargs):
        if os.fspath(path) == os.fspath(destination):
            raise PermissionError('access denied while inspecting destination')
        return real_lstat(path, *args, **kwargs)

    monkeypatch.setattr(os, 'lstat', deny_destination_inspection)
    messages = Organizer(db).recover_interrupted()

    operation = db.get_file_operation(operation_id)
    assert operation['status'] == 'needs_review'
    assert 'no se pudo verificar' in operation['error_message'].lower()
    assert messages and 'no verificable' in messages[0]
    assert source.read_bytes() == b'original-media'
    assert not destination.exists()
    with db.connect() as conn:
        media = conn.execute('SELECT current_path,status FROM media_files WHERE id=1').fetchone()
    assert media['current_path'] == str(source)
    assert media['status'] == 'scanned'
    history = db.get_operation_history(operation_id)
    assert history[-1]['event_type'] == 'recovery_needs_review'


def test_recovery_state_matrix_preserves_paths_database_and_history(tmp_path):
    scenarios = (
        ('source_only', 'failed', 'confirmed'),
        ('destination_only', 'completed', 'organized'),
        ('both', 'needs_review', 'confirmed'),
        ('neither', 'needs_review', 'confirmed'),
    )
    for scenario, expected_operation_status, expected_media_status in scenarios:
        case = tmp_path / scenario
        case.mkdir()
        db = Database(case / 'db.sqlite')
        info = Identification(str(case / 'input.mp4'), 'Show', 1, 1, 'series', 'S01E01', 99, 'confirmed')
        job, source = _scan(db, case, 'input.mp4', info)
        destination = case / 'dest' / 'input.mp4'
        destination.parent.mkdir()
        if scenario in {'destination_only', 'both'}:
            destination.write_bytes(b'video-fixture')
        if scenario in {'destination_only', 'neither'}:
            source.unlink()
        elif scenario == 'both':
            destination.write_bytes(b'unrelated-copy')

        operation_id = _running_operation(db, 1, source, destination)
        messages = Organizer(db).recover_interrupted()
        operation = db.get_file_operation(operation_id)
        assert operation['status'] == expected_operation_status
        assert messages
        if scenario in {'source_only', 'both'}:
            assert source.is_file() and source.read_bytes() == b'video-fixture'
        else:
            assert not source.exists()
        if scenario == 'both':
            assert destination.is_file() and destination.read_bytes() == b'unrelated-copy'
        elif scenario == 'destination_only':
            assert destination.is_file() and destination.read_bytes() == b'video-fixture'
        else:
            assert not destination.exists()

        with db.connect() as conn:
            media = conn.execute('SELECT current_path,status FROM media_files WHERE id=1').fetchone()
            events = [row['event_type'] for row in conn.execute(
                'SELECT event_type FROM operation_history WHERE operation_id=? ORDER BY id',
                (operation_id,),
            ).fetchall()]
        assert media['status'] == expected_media_status
        assert media['current_path'] == (
            str(destination) if scenario == 'destination_only' else str(source)
        )
        assert f"recovery_{expected_operation_status}" in events


def test_recovery_rechecks_nonregular_objects_created_after_presence_snapshot(tmp_path, monkeypatch):
    real_presence = Organizer._path_presence
    for location in ('source', 'destination'):
        for object_kind in ('dangling_symlink', 'directory'):
            case = tmp_path / location / object_kind
            case.mkdir(parents=True)
            db = Database(case / 'db.sqlite')
            info = Identification(str(case / 'input.mp4'), 'Show', 1, 1, 'series', 'S01E01', 99, 'confirmed')
            job, source = _scan(db, case, 'input.mp4', info)
            destination = case / 'dest' / 'input.mp4'
            destination.parent.mkdir()
            target = case / 'external-target.mp4'
            target.write_bytes(b'external-data')
            occupied = source if location == 'source' else destination
            injected = False

            def replace_after_snapshot(path):
                nonlocal injected
                result = real_presence(path)
                should_inject = (
                    not injected and path == occupied
                    and ((location == 'source' and result is True)
                         or (location == 'destination' and result is False))
                )
                if should_inject:
                    if location == 'source':
                        occupied.unlink()
                    if object_kind == 'dangling_symlink':
                        occupied.symlink_to(case / 'missing-target.mp4')
                    else:
                        occupied.mkdir()
                    injected = True
                return result

            monkeypatch.setattr(Organizer, '_path_presence', staticmethod(replace_after_snapshot))
            operation_id = _running_operation(db, 1, source, destination)
            try:
                messages = Organizer(db).recover_interrupted()
            except (OSError, NotImplementedError):
                if object_kind != 'dangling_symlink':
                    raise
                monkeypatch.setattr(Organizer, '_path_presence', staticmethod(real_presence))
                continue
            finally:
                monkeypatch.setattr(Organizer, '_path_presence', staticmethod(real_presence))

            operation = db.get_file_operation(operation_id)
            assert injected
            assert operation['status'] == 'needs_review'
            assert messages
            if object_kind == 'dangling_symlink':
                assert occupied.is_symlink()
                assert not (case / 'missing-target.mp4').exists()
            else:
                assert occupied.is_dir()
            assert target.read_bytes() == b'external-data'
            with db.connect() as conn:
                media = conn.execute(
                    'SELECT current_path,status FROM media_files WHERE id=1'
                ).fetchone()
                events = [row['event_type'] for row in conn.execute(
                    'SELECT event_type FROM operation_history WHERE operation_id=? ORDER BY id',
                    (operation_id,),
                ).fetchall()]
            assert media['current_path'] == str(source)
            assert media['status'] == 'confirmed'
            assert 'recovery_needs_review' in events


def test_interrupted_reversal_state_matrix_preserves_media_state_and_history(tmp_path):
    scenarios = (
        ('source_only', 'failed', 'organized'),
        ('destination_only', 'completed', 'restored'),
        ('both', 'needs_review', 'organized'),
        ('neither', 'needs_review', 'organized'),
    )
    for scenario, expected_operation_status, expected_media_status in scenarios:
        case = tmp_path / scenario
        case.mkdir()
        db = Database(case / 'db.sqlite')
        info = Identification(str(case / 'input.mp4'), 'Show', 1, 1, 'series', 'S01E01', 99, 'confirmed')
        job, original_path = _scan(db, case, 'input.mp4', info)
        organizer = Organizer(db)
        moved, errors = organizer.execute(organizer.build_plan(job))
        assert moved == 1 and not errors
        original_operation = db.list_file_operations()[0]
        organized_path = Path(original_operation['destination_path'])
        reversal_id = db.begin_reversal(original_operation)

        if scenario == 'destination_only':
            organized_path.replace(original_path)
        elif scenario == 'both':
            original_path.write_bytes(b'unrelated-original-path')
        elif scenario == 'neither':
            organized_path.unlink()

        messages = organizer.recover_interrupted()
        reversal = db.get_file_operation(reversal_id)
        assert reversal['status'] == expected_operation_status
        assert messages
        if scenario in {'source_only', 'both'}:
            assert organized_path.is_file() and organized_path.read_bytes() == b'video-fixture'
        else:
            assert not organized_path.exists()
        if scenario == 'destination_only':
            assert original_path.is_file() and original_path.read_bytes() == b'video-fixture'
        elif scenario == 'both':
            assert original_path.is_file() and original_path.read_bytes() == b'unrelated-original-path'
        else:
            assert not original_path.exists()

        with db.connect() as conn:
            media = conn.execute(
                'SELECT current_path,status FROM media_files WHERE id=1'
            ).fetchone()
            events = [row['event_type'] for row in conn.execute(
                'SELECT event_type FROM operation_history WHERE operation_id=? ORDER BY id',
                (reversal_id,),
            ).fetchall()]
        assert media['status'] == expected_media_status
        assert media['current_path'] == (
            str(original_path) if scenario == 'destination_only' else str(organized_path)
        )
        assert f"recovery_{expected_operation_status}" in events


def test_cross_volume_move_preserves_source_if_destination_is_replaced_during_metadata_copy(tmp_path, monkeypatch):
    import mediarename.core.organizer as organizer_module
    db = Database(tmp_path / 'db.sqlite')
    path = tmp_path / 'Show S01E03.mkv'
    info = Identification(str(path), 'Show', 1, 3, 'series', 'S01E03', 99, 'confirmed')
    job, source = _scan(db, tmp_path, path.name, info)
    organizer = Organizer(db)
    plan = organizer.build_plan(job)
    destination = Path(plan[0].destination)
    _force_cross_volume_stats(monkeypatch, source, destination)

    displaced_copy = destination.with_name(destination.name + '.displaced')
    def replace_destination(_source, target, *args, **kwargs):
        # Mantener vivo el inode desplazado evita que el FS lo recicle para
        # el archivo externo y vuelve determinista la prueba de identidad.
        target.replace(displaced_copy)
        target.write_bytes(b'foreign-replacement')

    monkeypatch.setattr(organizer_module.shutil, 'copystat', replace_destination)
    moved, errors = organizer.execute(plan)

    assert moved == 0 and errors
    assert source.is_file() and source.read_bytes() == b'video-fixture'
    assert destination.is_file() and destination.read_bytes() == b'foreign-replacement'
    assert displaced_copy.is_file() and displaced_copy.read_bytes() == b'video-fixture'
    operation = db.list_file_operations()[0]
    assert operation['status'] == 'needs_review'
    with db.connect() as conn:
        media = conn.execute('SELECT current_path,status FROM media_files WHERE id=1').fetchone()
    assert media['current_path'] == str(source)
    assert media['status'] == 'confirmed'


def test_reverse_rejects_source_replacement_after_preflight_without_touching_external_data(tmp_path, monkeypatch):
    import pytest
    for replacement_kind in ('dangling_symlink', 'directory'):
        case = tmp_path / replacement_kind
        case.mkdir()
        if replacement_kind == 'dangling_symlink':
            probe = case / 'symlink-probe'
            try:
                probe.symlink_to(case / 'missing-probe-target')
                probe.unlink()
            except (OSError, NotImplementedError):
                continue
        db = Database(case / 'db.sqlite')
        path = case / 'Show S01E03.mkv'
        info = Identification(str(path), 'Show', 1, 3, 'series', 'S01E03', 99, 'confirmed')
        job, original_source = _scan(db, case, path.name, info)
        organizer = Organizer(db)
        moved, errors = organizer.execute(organizer.build_plan(job))
        assert moved == 1 and not errors
        original_operation = db.list_file_operations()[0]
        organized = Path(original_operation['destination_path'])
        original_reverse_move = organizer._move_without_overwrite
        displaced = organized.with_name(organized.name + '.preserved')
        external = case / 'external-target.bin'
        external.write_bytes(b'external-data')

        def replace_source_after_preflight(source, destination, *args, **kwargs):
            source.replace(displaced)
            if replacement_kind == 'dangling_symlink':
                source.symlink_to(case / 'missing-target.bin')
            else:
                source.mkdir()
            return original_reverse_move(source, destination, *args, **kwargs)

        monkeypatch.setattr(organizer, '_move_without_overwrite', replace_source_after_preflight)
        ok, message = organizer.reverse(original_operation['id'])

        assert not ok and 'revisión manual' in message
        assert displaced.is_file() and displaced.read_bytes() == b'video-fixture'
        if replacement_kind == 'dangling_symlink':
            assert organized.is_symlink()
            assert not (case / 'missing-target.bin').exists()
        else:
            assert organized.is_dir()
        assert external.read_bytes() == b'external-data'
        reversal = db.list_file_operations()[0]
        assert reversal['operation_type'] == 'move_back'
        assert reversal['status'] == 'needs_review'
        history = db.get_operation_history(reversal['id'])
        assert history[-1]['event_type'] == 'reversal_needs_review'
        with db.connect() as conn:
            media = conn.execute('SELECT current_path,status FROM media_files WHERE id=1').fetchone()
        assert media['current_path'] == str(organized)
        assert media['status'] == 'organized'
        monkeypatch.setattr(organizer, '_move_without_overwrite', original_reverse_move)


def test_reverse_refuses_destination_created_after_preflight_without_overwriting_it(tmp_path, monkeypatch):
    for replacement_kind in ('foreign_file', 'dangling_symlink', 'directory'):
        case = tmp_path / replacement_kind
        case.mkdir()
        if replacement_kind == 'dangling_symlink':
            probe = case / 'symlink-probe'
            try:
                probe.symlink_to(case / 'missing-probe-target')
                probe.unlink()
            except (OSError, NotImplementedError):
                continue
        db = Database(case / 'db.sqlite')
        path = case / 'Show S01E03.mkv'
        info = Identification(str(path), 'Show', 1, 3, 'series', 'S01E03', 99, 'confirmed')
        job, original_source = _scan(db, case, path.name, info)
        organizer = Organizer(db)
        moved, errors = organizer.execute(organizer.build_plan(job))
        assert moved == 1 and not errors
        original_operation = db.list_file_operations()[0]
        organized = Path(original_operation['destination_path'])
        foreign_destination = Path(original_operation['source_path'])
        external = case / 'external-target.bin'
        external.write_bytes(b'external-data')
        original_reverse_move = organizer._move_without_overwrite

        def create_destination_after_preflight(source, destination, *args, **kwargs):
            if replacement_kind == 'foreign_file':
                destination.write_bytes(b'foreign-data')
            elif replacement_kind == 'dangling_symlink':
                destination.symlink_to(case / 'missing-target.bin')
            else:
                destination.mkdir()
            return original_reverse_move(source, destination, *args, **kwargs)

        monkeypatch.setattr(organizer, '_move_without_overwrite', create_destination_after_preflight)
        ok, message = organizer.reverse(original_operation['id'])

        assert not ok and 'revisión manual' in message
        assert organized.is_file() and organized.read_bytes() == b'video-fixture'
        if replacement_kind == 'foreign_file':
            assert foreign_destination.is_file() and foreign_destination.read_bytes() == b'foreign-data'
        elif replacement_kind == 'dangling_symlink':
            assert foreign_destination.is_symlink()
            assert not (case / 'missing-target.bin').exists()
        else:
            assert foreign_destination.is_dir()
        assert external.read_bytes() == b'external-data'
        reversal = db.list_file_operations()[0]
        assert reversal['operation_type'] == 'move_back'
        assert reversal['status'] == 'needs_review'
        history = db.get_operation_history(reversal['id'])
        assert history[-1]['event_type'] == 'reversal_needs_review'
        with db.connect() as conn:
            media = conn.execute('SELECT current_path,status FROM media_files WHERE id=1').fetchone()
        assert media['current_path'] == str(organized)
        assert media['status'] == 'organized'
        monkeypatch.setattr(organizer, '_move_without_overwrite', original_reverse_move)


def test_cross_volume_reverse_preserves_organized_source_if_restore_destination_is_replaced(tmp_path, monkeypatch):
    import mediarename.core.organizer as organizer_module
    db = Database(tmp_path / 'db.sqlite')
    path = tmp_path / 'Show S01E03.mkv'
    info = Identification(str(path), 'Show', 1, 3, 'series', 'S01E03', 99, 'confirmed')
    job, source = _scan(db, tmp_path, path.name, info)
    organizer = Organizer(db)
    moved, errors = organizer.execute(organizer.build_plan(job))
    assert moved == 1 and not errors
    original_operation = db.list_file_operations()[0]
    organized = Path(original_operation['destination_path'])
    restored_path = Path(original_operation['source_path'])
    _force_cross_volume_stats(monkeypatch, organized, restored_path)
    displaced_copy = restored_path.with_name(restored_path.name + '.displaced')

    def replace_restore_destination(_source, target, *args, **kwargs):
        target.replace(displaced_copy)
        target.write_bytes(b'foreign-replacement')

    monkeypatch.setattr(organizer_module.shutil, 'copystat', replace_restore_destination)
    ok, message = organizer.reverse(original_operation['id'])

    assert not ok and 'revisión manual' in message
    assert organized.is_file() and organized.read_bytes() == b'video-fixture'
    assert restored_path.is_file() and restored_path.read_bytes() == b'foreign-replacement'
    assert displaced_copy.is_file() and displaced_copy.read_bytes() == b'video-fixture'
    reversal = db.list_file_operations()[0]
    assert reversal['operation_type'] == 'move_back'
    assert reversal['status'] == 'needs_review'
    with db.connect() as conn:
        media = conn.execute('SELECT current_path,status FROM media_files WHERE id=1').fetchone()
    assert media['current_path'] == str(organized)
    assert media['status'] == 'organized'



def test_execute_keeps_physical_move_recoverable_when_database_raises_move_cancelled(tmp_path, monkeypatch):
    from mediarename.core.organizer import MoveCancelled

    db = Database(tmp_path / 'db.sqlite')
    path = tmp_path / 'Show S01E03.mkv'
    info = Identification(str(path), 'Show', 1, 3, 'series', 'S01E03', 99, 'confirmed')
    job, source = _scan(db, tmp_path, path.name, info)
    organizer = Organizer(db)
    plan = organizer.build_plan(job)
    destination = Path(plan[0].destination)

    def cancel_during_sync(*args, **kwargs):
        raise MoveCancelled('cancelación tardía inyectada en sincronización')

    monkeypatch.setattr(db, 'complete_file_operations', cancel_during_sync)
    moved, errors = organizer.execute(plan)

    assert moved == 0 and errors
    assert not source.exists()
    assert destination.is_file() and destination.read_bytes() == b'video-fixture'
    operation = db.list_file_operations()[0]
    assert operation['status'] == 'running'
    assert 'sincronizar SQLite' in operation['error_message']
    assert db.get_operation_history(operation['id'])[-1]['event_type'] == 'sync_pending'

    monkeypatch.undo()
    messages = organizer.recover_interrupted()
    recovered = db.get_file_operation(operation['id'])
    assert messages and recovered['status'] == 'completed'
    with db.connect() as conn:
        media = conn.execute('SELECT current_path,status FROM media_files WHERE id=1').fetchone()
    assert media['current_path'] == str(destination)
    assert media['status'] == 'organized'


def test_execute_remains_recoverable_when_sync_pending_recording_also_fails(tmp_path, monkeypatch):
    db = Database(tmp_path / 'db.sqlite')
    path = tmp_path / 'Show S01E03.mkv'
    info = Identification(str(path), 'Show', 1, 3, 'series', 'S01E03', 99, 'confirmed')
    job, source = _scan(db, tmp_path, path.name, info)
    organizer = Organizer(db)
    plan = organizer.build_plan(job)
    destination = Path(plan[0].destination)

    def fail_completion(*args, **kwargs):
        raise RuntimeError('SQLite completion unavailable')

    def fail_pending_record(*args, **kwargs):
        raise RuntimeError('SQLite pending marker unavailable')

    monkeypatch.setattr(db, 'complete_file_operations', fail_completion)
    monkeypatch.setattr(db, 'mark_operation_sync_pending', fail_pending_record)
    moved, errors = organizer.execute(plan)

    assert moved == 0 and errors
    assert not source.exists()
    assert destination.is_file() and destination.read_bytes() == b'video-fixture'
    operation = db.list_file_operations()[0]
    assert operation['status'] == 'running'

    monkeypatch.undo()
    messages = organizer.recover_interrupted()
    recovered = db.get_file_operation(operation['id'])
    assert messages and recovered['status'] == 'completed'
    with db.connect() as conn:
        media = conn.execute('SELECT current_path,status FROM media_files WHERE id=1').fetchone()
    assert media['current_path'] == str(destination)
    assert media['status'] == 'organized'


def test_reverse_remains_recoverable_when_database_raises_move_cancelled_after_restore(tmp_path, monkeypatch):
    from mediarename.core.organizer import MoveCancelled

    db = Database(tmp_path / 'db.sqlite')
    path = tmp_path / 'Show S01E03.mkv'
    info = Identification(str(path), 'Show', 1, 3, 'series', 'S01E03', 99, 'confirmed')
    job, source = _scan(db, tmp_path, path.name, info)
    organizer = Organizer(db)
    moved, errors = organizer.execute(organizer.build_plan(job))
    assert moved == 1 and not errors
    original = db.list_file_operations()[0]
    organized_path = Path(original['destination_path'])

    def cancel_during_sync(*args, **kwargs):
        raise MoveCancelled('cancelación tardía inyectada en sincronización')

    monkeypatch.setattr(db, 'complete_reversal', cancel_during_sync)
    ok, message = organizer.reverse(original['id'])

    assert not ok and 'sincronizar el historial' in message
    assert source.is_file() and source.read_bytes() == b'video-fixture'
    assert not organized_path.exists()
    reversal = db.list_file_operations()[0]
    assert reversal['operation_type'] == 'move_back'
    assert reversal['status'] == 'running'
    assert 'sincronizar SQLite' in reversal['error_message']
    assert db.get_operation_history(reversal['id'])[-1]['event_type'] == 'sync_pending'

    monkeypatch.undo()
    messages = organizer.recover_interrupted()
    recovered = db.get_file_operation(reversal['id'])
    assert messages and recovered['status'] == 'completed'
    with db.connect() as conn:
        media = conn.execute('SELECT current_path,status FROM media_files WHERE id=1').fetchone()
    assert media['current_path'] == str(source)
    assert media['status'] == 'restored'


def test_execute_cancellation_after_last_copied_chunk_keeps_original_and_cleans_copy(tmp_path, monkeypatch):
    import threading
    import pytest
    from mediarename.core.organizer import MoveCancelled

    db = Database(tmp_path / 'db.sqlite')
    path = tmp_path / 'Show S01E03.mkv'
    info = Identification(str(path), 'Show', 1, 3, 'series', 'S01E03', 99, 'confirmed')
    job, source = _scan(db, tmp_path, path.name, info)
    organizer = Organizer(db)
    plan = organizer.build_plan(job)
    destination = Path(plan[0].destination)
    _force_cross_volume_stats(monkeypatch, source, destination)
    cancel = threading.Event()

    def cancel_after_all_bytes(index, total, copied, total_bytes, filename):
        if copied == total_bytes:
            cancel.set()

    with pytest.raises(MoveCancelled):
        organizer.execute(
            plan,
            cancel_event=cancel,
            copy_progress_callback=cancel_after_all_bytes,
        )

    assert source.is_file() and source.read_bytes() == b'video-fixture'
    assert not destination.exists()
    operation = db.list_file_operations()[0]
    assert operation['status'] == 'cancelled'
    with db.connect() as conn:
        media = conn.execute('SELECT current_path,status FROM media_files WHERE id=1').fetchone()
    assert media['current_path'] == str(source)
    assert media['status'] == 'confirmed'


def test_execute_callback_exception_during_copy_cleans_only_partial_destination(tmp_path, monkeypatch):
    db = Database(tmp_path / 'db.sqlite')
    path = tmp_path / 'Show S01E03.mkv'
    info = Identification(str(path), 'Show', 1, 3, 'series', 'S01E03', 99, 'confirmed')
    job, source = _scan(db, tmp_path, path.name, info)
    organizer = Organizer(db)
    plan = organizer.build_plan(job)
    destination = Path(plan[0].destination)
    _force_cross_volume_stats(monkeypatch, source, destination)

    def fail_progress(*args, **kwargs):
        raise RuntimeError('progress callback failed')

    moved, errors = organizer.execute(plan, copy_progress_callback=fail_progress)

    assert moved == 0 and errors
    assert source.is_file() and source.read_bytes() == b'video-fixture'
    assert not destination.exists()
    operation = db.list_file_operations()[0]
    assert operation['status'] == 'failed'
    with db.connect() as conn:
        media = conn.execute('SELECT current_path,status FROM media_files WHERE id=1').fetchone()
    assert media['current_path'] == str(source)
    assert media['status'] == 'confirmed'
