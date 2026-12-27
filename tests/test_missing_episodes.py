from mediarename.data.database import Database
from mediarename.core.models import VideoFile, Identification


def _add(db, tmp_path, title, season, episode, kind='series'):
    job = db.start_scan(str(tmp_path), str(tmp_path))
    name = f'{title} S{season:02d}E{episode:02d}.mkv' if season is not None else f'{title} Capitulo {episode:03d}.mkv'
    path = str(tmp_path / name)
    (tmp_path / name).write_bytes(f'{kind}-{season}-{episode}'.encode('utf-8'))
    video = VideoFile(path, name, '.mkv', 100, '2026-01-01T00:00:00+00:00')
    db.store_scan(job, [video], [])
    item = Identification(path, title, season, episode, kind, 'test', 98, 'auto_candidate', ())
    db.save_identifications(job, [item])
    db.finish_scan(job, 1, 'completed')


def test_detects_only_internal_gaps_without_expected_total(tmp_path):
    db = Database(tmp_path / 'db.sqlite')
    for episode in (1, 2, 3, 5, 6, 9):
        _add(db, tmp_path, 'Serie Ejemplo', 1, episode)
    report = db.get_missing_episode_report()
    assert len(report) == 1
    assert report[0]['missing'] == [4, 7, 8]
    assert report[0]['expected_total'] is None


def test_expected_total_includes_missing_final_episodes_and_exports(tmp_path):
    db = Database(tmp_path / 'db.sqlite')
    for episode in (1, 2, 4):
        _add(db, tmp_path, 'Novela Ejemplo', None, episode, 'novel')
    db.save_expected_total('Novela Ejemplo', 'novel', None, 6)
    report = db.get_missing_episode_report()
    assert report[0]['missing'] == [3, 5, 6]
    output = tmp_path / 'faltantes.txt'
    assert db.export_missing_episodes_txt(output) == 1
    content = output.read_text(encoding='utf-8-sig')
    assert 'Novela Ejemplo' in content
    assert '03, 05, 06' in content


def test_series_requires_season_for_expected_total(tmp_path):
    db = Database(tmp_path / 'db.sqlite')
    try:
        db.save_expected_total('Serie', 'series', None, 12)
    except ValueError as exc:
        assert 'temporada' in str(exc).lower()
    else:
        raise AssertionError('Se esperaba validación de temporada')


def test_reports_missing_initial_episodes_after_organizing(tmp_path):
    db = Database(tmp_path / 'missing_initial.sqlite')
    job = db.start_scan(str(tmp_path), str(tmp_path))
    from mediarename.core.models import VideoFile, Identification
    videos = []
    ids = []
    for episode in (3, 4, 6):
        name = f'Banshee S01E{episode:02d}.mkv'
        path = tmp_path / name
        path.write_bytes(b'x')
        videos.append(VideoFile(str(path), name, '.mkv', 1, '2026-01-01T00:00:00+00:00'))
        ids.append(Identification(str(path), 'Banshee', 1, episode, 'series', 'SxxExx', 99, 'auto_candidate'))
    db.store_scan(job, videos, [])
    db.save_identifications(job, ids)
    db.finish_scan(job, len(videos), 'completed')
    report = db.get_missing_episode_report()
    assert report[0]['missing'] == [1, 2, 5]


def test_missing_report_is_limited_to_seasons_in_current_scan(tmp_path):
    db = Database(tmp_path / 'scoped.sqlite')
    # Datos históricos: T2 tuvo una expectativa de 100 capítulos, pero no
    # debe aparecer al organizar únicamente T3 y T4.
    old_job = db.start_scan(str(tmp_path), str(tmp_path))
    old_video = VideoFile(str(tmp_path / 'Banshee T2 CAP 01.mkv'), 'Banshee T2 CAP 01.mkv', '.mkv', 1, '2026-01-01')
    db.store_scan(old_job, [old_video], [])
    db.save_identifications(old_job, [Identification(old_video.full_path, 'Banshee', 2, 1, 'series', 'test', 98, 'auto_candidate')])
    db.finish_scan(old_job, 1, 'completed')
    db.save_expected_total('Banshee', 'series', 2, 100)

    current_job = db.start_scan(str(tmp_path), str(tmp_path))
    videos, ids = [], []
    for season, episode in ((3, 1), (3, 3), (4, 1), (4, 2)):
        name = f'Banshee T{season} CAP {episode:02d}.mkv'
        path = str(tmp_path / name)
        videos.append(VideoFile(path, name, '.mkv', 1, '2026-01-02'))
        ids.append(Identification(path, 'Banshee', season, episode, 'series', 'test', 98, 'auto_candidate'))
    db.store_scan(current_job, videos, [])
    db.save_identifications(current_job, ids)
    db.finish_scan(current_job, len(videos), 'completed')

    report = db.get_missing_episode_report(current_job)
    assert {item['season'] for item in report} == {3, 4}
    assert all(item['season'] != 2 for item in report)
    assert db.get_missing_episode_report(old_job)[0]['season'] == 2


def test_homonymous_series_and_novel_missing_reports_are_distinguishable(tmp_path):
    db = Database(tmp_path / 'homonyms.sqlite')
    for episode in (1,):
        _add(db, tmp_path, 'Aurora', 1, episode, 'series')
        _add(db, tmp_path, 'Aurora', None, episode, 'novel')
    db.save_expected_total('Aurora', 'series', 1, 3)
    db.save_expected_total('Aurora', 'novel', None, 3)

    report = db.get_missing_episode_report()
    assert len(report) == 2
    assert {item['collection_type'] for item in report} == {'series', 'novel'}
    assert all(item['missing'] == [2, 3] for item in report)

    output = tmp_path / 'homonyms.txt'
    assert db.export_missing_episodes_txt(output) == 2
    content = output.read_text(encoding='utf-8-sig')
    assert '[Serie] Aurora - Temporada 1' in content
    assert '[Novela] Aurora' in content
