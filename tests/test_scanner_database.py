from pathlib import Path
from mediarename.core.scanner import VideoScanner
from mediarename.data.database import Database

def test_scanner_filters_and_recurses(tmp_path):
    (tmp_path / 'sub').mkdir()
    (tmp_path / 'a.mkv').write_bytes(b'not read')
    (tmp_path / 'sub' / 'b.MP4').write_bytes(b'not read')
    (tmp_path / 'sub' / 'notes.txt').write_text('leave me')
    result = VideoScanner().scan(str(tmp_path))
    assert len(result.videos) == 2
    assert all(Path(v.full_path).suffix.lower() in {'.mkv', '.mp4'} for v in result.videos)

def test_database_migrations_and_scan(tmp_path):
    db = Database(tmp_path / 'db' / 'test.sqlite')
    assert db.get_setting('missing') == ''
    db.save_setting('last_input_directory', str(tmp_path))
    assert db.get_setting('last_input_directory') == str(tmp_path)
    job = db.start_scan(str(tmp_path), str(tmp_path))
    db.finish_scan(job, 0, 'completed')
    with db.connect() as conn:
        assert conn.execute('PRAGMA user_version').fetchone()[0] == 7
        assert conn.execute('SELECT status FROM scan_jobs WHERE id=?', (job,)).fetchone()['status'] == 'completed'
        tables = {row['name'] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    required = {'collections','seasons','media_files','aliases','learned_rules','scan_jobs','identification_results','review_items','missing_episodes','expected_episodes','file_operations','operation_history','app_settings'}
    assert required.issubset(tables)

def test_destination_subfolder_can_be_excluded(tmp_path):
    destination = tmp_path / 'organized'
    destination.mkdir()
    (destination / 'already.mkv').write_bytes(b'untouched')
    (tmp_path / 'incoming.mp4').write_bytes(b'untouched')
    result = VideoScanner().scan(str(tmp_path), exclude_directories={str(destination)})
    assert [v.file_name for v in result.videos] == ['incoming.mp4']

def test_database_migrates_legacy_v2_shape(tmp_path):
    import sqlite3
    db_path = tmp_path / 'legacy.sqlite'
    conn = sqlite3.connect(db_path)
    conn.executescript('''
      CREATE TABLE app_settings(setting_key TEXT PRIMARY KEY, setting_value TEXT NOT NULL, updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
      CREATE TABLE scan_jobs(id INTEGER PRIMARY KEY, source_path TEXT NOT NULL, destination_path TEXT NOT NULL, started_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, finished_at TEXT, status TEXT NOT NULL DEFAULT 'pending', files_scanned INTEGER NOT NULL DEFAULT 0, files_for_review INTEGER NOT NULL DEFAULT 0, error_message TEXT);
      CREATE TABLE collections(id INTEGER PRIMARY KEY, title TEXT NOT NULL, normalized_title TEXT NOT NULL, collection_type TEXT NOT NULL, destination_path TEXT, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
      CREATE TABLE seasons(id INTEGER PRIMARY KEY, collection_id INTEGER NOT NULL REFERENCES collections(id), season_number INTEGER NOT NULL, display_name TEXT, destination_path TEXT);
      CREATE TABLE media_files(id INTEGER PRIMARY KEY, scan_job_id INTEGER REFERENCES scan_jobs(id), original_path TEXT NOT NULL, current_path TEXT NOT NULL UNIQUE, original_name TEXT NOT NULL, extension TEXT NOT NULL, file_size INTEGER NOT NULL, modified_utc TEXT NOT NULL, collection_id INTEGER REFERENCES collections(id), season_id INTEGER REFERENCES seasons(id), episode_number INTEGER, confidence REAL, status TEXT NOT NULL DEFAULT 'pending');
      CREATE TABLE review_items(id INTEGER PRIMARY KEY, media_file_id INTEGER NOT NULL REFERENCES media_files(id), reason TEXT NOT NULL, description TEXT, status TEXT NOT NULL DEFAULT 'pending', resolution TEXT, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
      CREATE TABLE file_operations(id INTEGER PRIMARY KEY, media_file_id INTEGER NOT NULL REFERENCES media_files(id), operation_type TEXT NOT NULL, source_path TEXT NOT NULL, destination_path TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'pending', error_message TEXT, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, completed_at TEXT);
      CREATE TABLE operation_history(id INTEGER PRIMARY KEY, operation_id INTEGER NOT NULL REFERENCES file_operations(id), event_type TEXT NOT NULL, details TEXT, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
      CREATE TABLE scan_job_warnings(id INTEGER PRIMARY KEY, scan_job_id INTEGER NOT NULL REFERENCES scan_jobs(id), message TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
      PRAGMA user_version=2;
    ''')
    conn.close()
    db = Database(db_path)
    with db.connect() as upgraded:
        assert upgraded.execute('PRAGMA user_version').fetchone()[0] == 7
        tables = {r['name'] for r in upgraded.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        assert {'aliases','learned_rules','identification_results','expected_episodes','missing_episodes'} <= tables

def test_identification_results_and_review_are_persisted(tmp_path):
    from mediarename.core.models import VideoFile
    from mediarename.core.identification import identify
    db = Database(tmp_path / 'identification.sqlite')
    job = db.start_scan(str(tmp_path), str(tmp_path))
    video = VideoFile(str(tmp_path / 'Novel Cap 03.mp4'), 'Novel Cap 03.mp4', '.mp4', 123, '2026-01-01T00:00:00+00:00')
    db.store_scan(job, [video], [])
    db.save_identifications(job, [identify(video.full_path)])
    db.finish_scan(job, 1, 'completed', review_count=1)
    with db.connect() as conn:
        assert conn.execute('SELECT COUNT(*) FROM identification_results').fetchone()[0] == 1
        assert conn.execute("SELECT COUNT(*) FROM review_items WHERE status='pending'").fetchone()[0] == 1
        assert conn.execute('SELECT files_for_review FROM scan_jobs WHERE id=?', (job,)).fetchone()[0] == 1


def test_legacy_csharp_v01_database_without_path_unique_index_is_supported(tmp_path):
    """La BD C# 0.1 no tenía user_version ni UNIQUE(current_path)."""
    import sqlite3
    legacy = tmp_path / 'mediarename-legacy-v01.sqlite'
    conn = sqlite3.connect(legacy)
    conn.executescript('''
      CREATE TABLE app_settings(setting_key TEXT PRIMARY KEY, setting_value TEXT NOT NULL, updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
      CREATE TABLE scan_jobs(id INTEGER PRIMARY KEY AUTOINCREMENT, source_path TEXT NOT NULL, destination_path TEXT NOT NULL, started_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, finished_at TEXT, status TEXT NOT NULL DEFAULT 'pending', files_scanned INTEGER NOT NULL DEFAULT 0, files_for_review INTEGER NOT NULL DEFAULT 0, error_message TEXT);
      CREATE TABLE collections(id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, normalized_title TEXT NOT NULL, collection_type TEXT NOT NULL, destination_path TEXT, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
      CREATE TABLE seasons(id INTEGER PRIMARY KEY AUTOINCREMENT, collection_id INTEGER NOT NULL REFERENCES collections(id), season_number INTEGER NOT NULL, display_name TEXT, destination_path TEXT);
      CREATE TABLE media_files(id INTEGER PRIMARY KEY AUTOINCREMENT, scan_job_id INTEGER REFERENCES scan_jobs(id), original_path TEXT NOT NULL, current_path TEXT NOT NULL, original_name TEXT NOT NULL, extension TEXT NOT NULL, file_size INTEGER NOT NULL, modified_utc TEXT NOT NULL, collection_id INTEGER REFERENCES collections(id), season_id INTEGER REFERENCES seasons(id), episode_number INTEGER, confidence REAL, status TEXT NOT NULL DEFAULT 'pending');
      CREATE TABLE review_items(id INTEGER PRIMARY KEY AUTOINCREMENT, media_file_id INTEGER NOT NULL REFERENCES media_files(id), reason TEXT NOT NULL, description TEXT, status TEXT NOT NULL DEFAULT 'pending', resolution TEXT, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
      CREATE TABLE file_operations(id INTEGER PRIMARY KEY AUTOINCREMENT, media_file_id INTEGER NOT NULL REFERENCES media_files(id), operation_type TEXT NOT NULL, source_path TEXT NOT NULL, destination_path TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'pending', error_message TEXT, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, completed_at TEXT);
      CREATE TABLE operation_history(id INTEGER PRIMARY KEY AUTOINCREMENT, operation_id INTEGER NOT NULL REFERENCES file_operations(id), event_type TEXT NOT NULL, details TEXT, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
    ''')
    conn.execute("INSERT INTO app_settings(setting_key,setting_value) VALUES('last_input_directory','legacy-folder')")
    conn.execute("INSERT INTO scan_jobs(source_path,destination_path,status) VALUES('old-in','old-out','completed')")
    conn.execute("INSERT INTO media_files(scan_job_id,original_path,current_path,original_name,extension,file_size,modified_utc,status) VALUES(1,'old-file','old-file','old-file.mkv','.mkv',99,'2025-01-01T00:00:00Z','scanned')")
    conn.commit(); conn.close()

    db = Database(legacy)
    assert db.get_setting('last_input_directory') == 'legacy-folder'
    with db.connect() as migrated:
        assert migrated.execute("SELECT COUNT(*) FROM media_files WHERE current_path='old-file'").fetchone()[0] == 1
    job = db.start_scan(str(tmp_path), str(tmp_path))
    from mediarename.core.models import VideoFile
    from mediarename.core.identification import identify
    video = VideoFile(str(tmp_path / 'Legacy S01E01.mkv'), 'Legacy S01E01.mkv', '.mkv', 42, '2026-11-23T00:00:00+00:00')
    assert db.store_scan(job, [video], []) == [video]
    db.save_identifications(job, [identify(video.full_path)])
    assert db.load_identifications(job)[video.full_path].episode == 1


def test_incremental_scan_reuses_unchanged_identification_and_rechecks_changed_file(tmp_path):
    from mediarename.core.models import VideoFile
    from mediarename.core.identification import identify
    db = Database(tmp_path / 'incremental.sqlite')
    path = str(tmp_path / 'Serie S01E01.mkv')
    first = VideoFile(path, 'Serie S01E01.mkv', '.mkv', 100, '2026-11-23T00:00:00+00:00')
    job1 = db.start_scan(str(tmp_path), str(tmp_path))
    assert db.store_scan(job1, [first], []) == [first]
    db.save_identifications(job1, [identify(path)])

    job2 = db.start_scan(str(tmp_path), str(tmp_path))
    assert db.store_scan(job2, [first], []) == []
    assert db.load_identifications(job2)[path].episode == 1

    changed = VideoFile(path, 'Serie S01E01.mkv', '.mkv', 101, '2026-11-23T00:00:00+00:00')
    job3 = db.start_scan(str(tmp_path), str(tmp_path))
    assert db.store_scan(job3, [changed], []) == [changed]
    assert db.load_identifications(job3) == {}


def test_possible_duplicate_episodes_are_flagged_not_removed(tmp_path):
    from mediarename.core.models import VideoFile
    from mediarename.core.identification import identify
    db = Database(tmp_path / 'duplicates.sqlite')
    job = db.start_scan(str(tmp_path), str(tmp_path))
    videos = [
        VideoFile(str(tmp_path / 'Serie S01E03.mkv'), 'Serie S01E03.mkv', '.mkv', 100, '2026-11-23T00:00:00+00:00'),
        VideoFile(str(tmp_path / 'Serie 1x03.mp4'), 'Serie 1x03.mp4', '.mp4', 120, '2026-11-23T00:00:00+00:00'),
    ]
    db.store_scan(job, videos, [])
    identifications = [identify(video.full_path) for video in videos]
    db.save_identifications(job, identifications)
    reviewed = db.flag_duplicate_episodes(job, identifications)
    assert len(reviewed) == 2
    assert all(item.status == 'review' for item in reviewed)
    with db.connect() as conn:
        assert conn.execute('SELECT COUNT(*) FROM media_files WHERE scan_job_id=?', (job,)).fetchone()[0] == 2
        assert conn.execute("SELECT COUNT(*) FROM review_items WHERE status='pending'").fetchone()[0] == 2


def test_confirmed_alias_is_collection_scoped_and_collision_is_omitted(tmp_path):
    db = Database(tmp_path / 'aliases.sqlite')
    db.save_confirmed_alias('La Casa de Papel', 'series', 'LCP')
    assert db.get_confirmed_aliases()['lcp'] == 'La Casa de Papel'
    assert len(db.list_aliases()) == 1
    db.save_confirmed_alias('Love, Crime & Passion', 'novel', 'LCP')
    assert 'lcp' not in db.get_confirmed_aliases()
    alias_id = db.list_aliases()[0]['id']
    assert db.delete_alias(alias_id) is True


def test_context_change_invalidates_identification_cache_without_video_change(tmp_path):
    from mediarename.core.models import VideoFile
    from mediarename.core.identification import identify
    db = Database(tmp_path / 'context-cache.sqlite')
    path = str(tmp_path / 'S01E02.mkv')
    video = VideoFile(path, 'S01E02.mkv', '.mkv', 120, '2026-11-23T00:00:00+00:00')
    job1 = db.start_scan(str(tmp_path), str(tmp_path))
    assert db.store_scan(job1, [video], [], {path: 'parent=Series A'}) == [video]
    db.save_identifications(job1, [identify(path, parent_name='Series A')])
    job2 = db.start_scan(str(tmp_path), str(tmp_path))
    assert db.store_scan(job2, [video], [], {path: 'parent=Series A'}) == []
    job3 = db.start_scan(str(tmp_path), str(tmp_path))
    assert db.store_scan(job3, [video], [], {path: 'parent=Series B'}) == [video]


def test_scanner_skips_paths_already_organized_by_mediarename(tmp_path):
    from mediarename.core.scanner import VideoScanner
    source = tmp_path / 'library'
    source.mkdir()
    organized = source / 'Banshee' / 'Banshee T1' / '01-Banshee T1.mkv'
    organized.parent.mkdir(parents=True)
    organized.write_bytes(b'video')
    fresh = source / 'incoming S01E02.mkv'
    fresh.write_bytes(b'video')
    result = VideoScanner().scan(str(source), exclude_files={str(organized)})
    assert [item.full_path for item in result.videos] == [str(fresh)]


def test_manual_rename_reconciles_existing_cache_record(tmp_path):
    from mediarename.core.models import VideoFile
    db = Database(tmp_path / 'rename-cache.sqlite')
    old = tmp_path / 'Anime' / 'old-provider-name 02.mkv'
    new = tmp_path / 'Anime' / 'Anime Title T1 - 02.mkv'
    old.parent.mkdir()
    old.write_bytes(b'video-data-same')
    stat = old.stat()
    stamp = '2026-12-27T00:00:00+00:00'
    first_job = db.start_scan(str(tmp_path), str(tmp_path))
    db.store_scan(first_job, [VideoFile(str(old), old.name, '.mkv', stat.st_size, stamp)], [])
    with db.connect() as conn:
        first_id = conn.execute('SELECT id FROM media_files WHERE current_path=?', (str(old),)).fetchone()['id']
    old.rename(new)
    second_job = db.start_scan(str(tmp_path), str(tmp_path))
    db.store_scan(second_job, [VideoFile(str(new), new.name, '.mkv', stat.st_size, stamp)], [])
    with db.connect() as conn:
        rows = conn.execute('SELECT id,current_path,original_name,scan_job_id FROM media_files').fetchall()
    assert len(rows) == 1
    assert rows[0]['id'] == first_id
    assert rows[0]['current_path'] == str(new)
    assert rows[0]['original_name'] == new.name
    assert rows[0]['scan_job_id'] == second_job


def test_manual_refresh_does_not_stale_review_before_rename_reconciliation(tmp_path):
    from mediarename.core.models import VideoFile, Identification

    source = tmp_path / "anime"
    source.mkdir()
    old_path = source / "provider-name-08.mkv"
    new_path = source / "Demon Slayer T1 - 08.mkv"
    old_path.write_bytes(b"same-media-content")
    stamp = "2026-12-27T00:00:00+00:00"
    size = old_path.stat().st_size
    db = Database(tmp_path / "review-rename.sqlite")
    first_job = db.start_scan(str(source), str(tmp_path / "output"))
    db.store_scan(first_job, [
        VideoFile(str(old_path), old_path.name, ".mkv", size, stamp)
    ], [])
    db.save_identifications(first_job, [
        Identification(str(old_path), "Demon Slayer", None, 8, "series",
                       "anime_provider_episode", 55, "review", ("Confirmar",))
    ])
    assert len(db.list_pending_reviews()) == 1

    old_path.rename(new_path)
    # La actualización de pantalla oculta temporalmente la ruta ausente,
    # pero no invalida el pendiente: el siguiente escaneo puede reasociarlo.
    assert db.list_pending_reviews() == []
    with db.connect() as conn:
        state = conn.execute("SELECT status FROM review_items").fetchone()["status"]
    assert state == "pending"

    second_job = db.start_scan(str(source), str(tmp_path / "output"))
    db.store_scan(second_job, [
        VideoFile(str(new_path), new_path.name, ".mkv", size, stamp)
    ], [])
    pending = db.list_pending_reviews()
    assert len(pending) == 1
    assert pending[0]["current_path"] == str(new_path)
    with db.connect() as conn:
        rows = conn.execute("SELECT id,current_path FROM media_files").fetchall()
        assert len(rows) == 1
        assert rows[0]["current_path"] == str(new_path)
        assert conn.execute("SELECT status FROM review_items").fetchone()["status"] == "pending"
