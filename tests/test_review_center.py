from mediarename.data.database import Database


def _pending_review(db, tmp_path):
    input_dir = tmp_path / 'input'
    input_dir.mkdir(exist_ok=True)
    file_path = input_dir / 'AmorNegro003.mp4'
    file_path.write_bytes(b'test-media')
    job = db.start_scan(str(input_dir), str(tmp_path / 'output'))
    with db.connect() as conn:
        cur = conn.execute("""INSERT INTO media_files(scan_job_id,original_path,current_path,original_name,extension,file_size,modified_utc,status)
            VALUES(?,?,?,?,?,?,?,?)""", (job, '/input/AmorNegro003.mp4', '/input/AmorNegro003.mp4',
            (job, str(file_path), str(file_path), 'AmorNegro003.mp4', '.mp4', 100, '2026-01-01T00:00:00', 'scanned'))
        media_id = cur.lastrowid
        conn.execute("""INSERT INTO identification_results(media_file_id,title_candidate,season_number,episode_number,
            collection_type,matched_pattern,confidence,status,reasons) VALUES(?,?,?,?,?,?,?,?,?)""",
            (media_id, 'Amor Negro', None, 3, 'unknown', 'chapter', 90, 'review', 'Tipo sin confirmar'))
        conn.execute("INSERT INTO review_items(media_file_id,reason) VALUES(?,?)", (media_id, 'Tipo sin confirmar'))
        review_id = conn.execute('SELECT id FROM review_items WHERE media_file_id=?', (media_id,)).fetchone()['id']
    return review_id, media_id


def test_review_can_be_confirmed_and_alias_saved(tmp_path):
    db = Database(tmp_path / 'review.db')
    review_id, media_id = _pending_review(db, tmp_path)
    assert len(db.list_pending_reviews()) == 1
    db.resolve_review(review_id, title='Amor Negro (Corea)', collection_type='novel',
                      season=None, episode=3, save_alias='AN Corea')
    assert db.list_pending_reviews() == []
    aliases = db.get_confirmed_alias_details()
    assert aliases['an corea'] == ('Amor Negro (Corea)', 'novel')
    with db.connect() as conn:
        info = conn.execute('SELECT title_candidate,collection_type,status FROM identification_results WHERE media_file_id=?',
                            (media_id,)).fetchone()
        media = conn.execute('SELECT collection_id,episode_number,status FROM media_files WHERE id=?',
                             (media_id,)).fetchone()
        review = conn.execute('SELECT status FROM review_items WHERE id=?', (review_id,)).fetchone()
    assert tuple(info) == ('Amor Negro (Corea)', 'novel', 'confirmed')
    assert media['collection_id'] is not None and media['episode_number'] == 3
    assert media['status'] == 'reviewed' and review['status'] == 'resolved'


def test_dismiss_review_does_not_delete_file(tmp_path):
    db = Database(tmp_path / 'dismiss.db')
    review_id, media_id = _pending_review(db, tmp_path)
    assert db.dismiss_review(review_id)
    with db.connect() as conn:
        assert conn.execute('SELECT COUNT(*) FROM media_files WHERE id=?', (media_id,)).fetchone()[0] == 1
        assert conn.execute('SELECT status FROM review_items WHERE id=?', (review_id,)).fetchone()[0] == 'dismissed'
