from __future__ import annotations
import sqlite3
import logging
import os
from pathlib import Path
from contextlib import contextmanager

SCHEMA_VERSION = 7

class DatabaseCancelled(Exception):
    pass

class UnsupportedDatabaseVersionError(RuntimeError):
    """La base pertenece a una versión más nueva de MediaRename."""


class Database:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.initialize()

    @contextmanager
    def connect(self):
        conn = sqlite3.connect(self.path, timeout=30)
        conn.row_factory = sqlite3.Row
        conn.execute('PRAGMA foreign_keys=ON')
        conn.execute('PRAGMA busy_timeout=30000')
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def initialize(self):
        with self.connect() as db:
            version = db.execute('PRAGMA user_version').fetchone()[0]
            if version > SCHEMA_VERSION:
                raise UnsupportedDatabaseVersionError(
                    f'La base de datos usa el esquema {version}, pero esta versión de '
                    f'MediaRename solo admite hasta el esquema {SCHEMA_VERSION}. '
                    'Actualiza MediaRename antes de abrir esta base. '
                    'No se han modificado sus datos.'
                )
            if 0 < version < SCHEMA_VERSION:
                backup_path = self.path.with_name(
                    f"{self.path.name}.pre-v{SCHEMA_VERSION}.bak"
                )
                if not backup_path.exists():
                    temporary_backup = backup_path.with_name(backup_path.name + ".tmp")
                    temporary_backup.unlink(missing_ok=True)
                    backup = sqlite3.connect(temporary_backup)
                    try:
                        db.backup(backup)
                    finally:
                        backup.close()
                    temporary_backup.replace(backup_path)
            db.execute('PRAGMA journal_mode=WAL')
            if version < 1:
                db.executescript('''
                CREATE TABLE IF NOT EXISTS app_settings(setting_key TEXT PRIMARY KEY, setting_value TEXT NOT NULL, updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
                CREATE TABLE IF NOT EXISTS scan_jobs(id INTEGER PRIMARY KEY, source_path TEXT NOT NULL, destination_path TEXT NOT NULL, started_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, finished_at TEXT, status TEXT NOT NULL DEFAULT 'running', files_scanned INTEGER NOT NULL DEFAULT 0, files_for_review INTEGER NOT NULL DEFAULT 0, error_message TEXT);
                CREATE TABLE IF NOT EXISTS collections(id INTEGER PRIMARY KEY, title TEXT NOT NULL, normalized_title TEXT NOT NULL, collection_type TEXT NOT NULL CHECK(collection_type IN ('series','novel','unknown')), destination_path TEXT, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, UNIQUE(normalized_title, collection_type));
                CREATE TABLE IF NOT EXISTS seasons(id INTEGER PRIMARY KEY, collection_id INTEGER NOT NULL REFERENCES collections(id), season_number INTEGER NOT NULL CHECK(season_number >= 0), display_name TEXT, destination_path TEXT, UNIQUE(collection_id, season_number));
                CREATE TABLE IF NOT EXISTS media_files(id INTEGER PRIMARY KEY, scan_job_id INTEGER REFERENCES scan_jobs(id), original_path TEXT NOT NULL, current_path TEXT NOT NULL, original_name TEXT NOT NULL, extension TEXT NOT NULL, file_size INTEGER NOT NULL, modified_utc TEXT NOT NULL, collection_id INTEGER REFERENCES collections(id), season_id INTEGER REFERENCES seasons(id), episode_number INTEGER, confidence REAL, status TEXT NOT NULL DEFAULT 'scanned', context_signature TEXT NOT NULL DEFAULT '', UNIQUE(current_path));
                CREATE TABLE IF NOT EXISTS aliases(id INTEGER PRIMARY KEY, collection_id INTEGER NOT NULL REFERENCES collections(id) ON DELETE CASCADE, alias TEXT NOT NULL, normalized_alias TEXT NOT NULL, UNIQUE(collection_id, normalized_alias));
                CREATE TABLE IF NOT EXISTS learned_rules(id INTEGER PRIMARY KEY, scope TEXT NOT NULL CHECK(scope IN ('global','collection','provider')), collection_id INTEGER REFERENCES collections(id) ON DELETE CASCADE, provider_key TEXT, rule_type TEXT NOT NULL, rule_value TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
                CREATE TABLE IF NOT EXISTS identification_results(id INTEGER PRIMARY KEY, media_file_id INTEGER NOT NULL REFERENCES media_files(id) ON DELETE CASCADE, title_candidate TEXT, season_number INTEGER, episode_number INTEGER, collection_type TEXT NOT NULL, matched_pattern TEXT, confidence INTEGER NOT NULL CHECK(confidence BETWEEN 0 AND 100), status TEXT NOT NULL, reasons TEXT, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, UNIQUE(media_file_id));
                CREATE TABLE IF NOT EXISTS review_items(id INTEGER PRIMARY KEY, media_file_id INTEGER NOT NULL REFERENCES media_files(id) ON DELETE CASCADE, reason TEXT NOT NULL, description TEXT, status TEXT NOT NULL DEFAULT 'pending', resolution TEXT, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
                CREATE TABLE IF NOT EXISTS expected_episodes(id INTEGER PRIMARY KEY, collection_id INTEGER NOT NULL REFERENCES collections(id) ON DELETE CASCADE, season_number INTEGER, expected_total INTEGER NOT NULL CHECK(expected_total > 0), UNIQUE(collection_id, season_number));
                CREATE TABLE IF NOT EXISTS missing_episodes(id INTEGER PRIMARY KEY, collection_id INTEGER NOT NULL REFERENCES collections(id) ON DELETE CASCADE, season_number INTEGER, episode_number INTEGER NOT NULL, detected_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, UNIQUE(collection_id, season_number, episode_number));
                CREATE TABLE IF NOT EXISTS file_operations(id INTEGER PRIMARY KEY, media_file_id INTEGER NOT NULL REFERENCES media_files(id), operation_type TEXT NOT NULL, source_path TEXT NOT NULL, destination_path TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'pending', error_message TEXT, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, completed_at TEXT);
                CREATE TABLE IF NOT EXISTS operation_history(id INTEGER PRIMARY KEY, operation_id INTEGER NOT NULL REFERENCES file_operations(id), event_type TEXT NOT NULL, details TEXT, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
                CREATE INDEX IF NOT EXISTS ix_media_collection ON media_files(collection_id);
                CREATE INDEX IF NOT EXISTS ix_media_season_episode ON media_files(season_id, episode_number);
                CREATE INDEX IF NOT EXISTS ix_review_status ON review_items(status);
                PRAGMA user_version=1;
                ''')
                version = 1
            if version < 2:
                db.executescript('''
                CREATE TABLE IF NOT EXISTS scan_job_warnings(id INTEGER PRIMARY KEY, scan_job_id INTEGER NOT NULL REFERENCES scan_jobs(id) ON DELETE CASCADE, message TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
                CREATE INDEX IF NOT EXISTS ix_scan_jobs_started ON scan_jobs(started_at DESC);
                PRAGMA user_version=2;
                ''')
                version = 2
            if version < 3:
                db.executescript('''
                -- Completa esquemas creados por las versiones C# 0.1/0.2.
                CREATE TABLE IF NOT EXISTS aliases(id INTEGER PRIMARY KEY, collection_id INTEGER NOT NULL REFERENCES collections(id) ON DELETE CASCADE, alias TEXT NOT NULL, normalized_alias TEXT NOT NULL, UNIQUE(collection_id, normalized_alias));
                CREATE TABLE IF NOT EXISTS learned_rules(id INTEGER PRIMARY KEY, scope TEXT NOT NULL CHECK(scope IN ('global','collection','provider')), collection_id INTEGER REFERENCES collections(id) ON DELETE CASCADE, provider_key TEXT, rule_type TEXT NOT NULL, rule_value TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
                CREATE TABLE IF NOT EXISTS identification_results(id INTEGER PRIMARY KEY, media_file_id INTEGER NOT NULL REFERENCES media_files(id) ON DELETE CASCADE, title_candidate TEXT, season_number INTEGER, episode_number INTEGER, collection_type TEXT NOT NULL, matched_pattern TEXT, confidence INTEGER NOT NULL CHECK(confidence BETWEEN 0 AND 100), status TEXT NOT NULL, reasons TEXT, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, UNIQUE(media_file_id));
                CREATE TABLE IF NOT EXISTS expected_episodes(id INTEGER PRIMARY KEY, collection_id INTEGER NOT NULL REFERENCES collections(id) ON DELETE CASCADE, season_number INTEGER, expected_total INTEGER NOT NULL CHECK(expected_total > 0), UNIQUE(collection_id, season_number));
                CREATE TABLE IF NOT EXISTS missing_episodes(id INTEGER PRIMARY KEY, collection_id INTEGER NOT NULL REFERENCES collections(id) ON DELETE CASCADE, season_number INTEGER, episode_number INTEGER NOT NULL, detected_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, UNIQUE(collection_id, season_number, episode_number));
                CREATE INDEX IF NOT EXISTS ix_media_scan_job ON media_files(scan_job_id);
                CREATE INDEX IF NOT EXISTS ix_identification_status ON identification_results(status);
                CREATE INDEX IF NOT EXISTS ix_alias_normalized ON aliases(normalized_alias);
                PRAGMA user_version=3;
                ''')
                version = 3
            if version < 4:
                columns = {row['name'] for row in db.execute('PRAGMA table_info(media_files)').fetchall()}
                if 'context_signature' not in columns:
                    db.execute("ALTER TABLE media_files ADD COLUMN context_signature TEXT NOT NULL DEFAULT ''")
                db.execute('PRAGMA user_version=4')
                version = 4
            if version < 5:
                db.executescript('''
                CREATE INDEX IF NOT EXISTS ix_expected_collection_season ON expected_episodes(collection_id, season_number);
                CREATE INDEX IF NOT EXISTS ix_missing_collection_season ON missing_episodes(collection_id, season_number, episode_number);
                PRAGMA user_version=5;
                ''')
                version = 5
            if version < 6:
                db.executescript('''
                CREATE INDEX IF NOT EXISTS ix_file_operations_status ON file_operations(status, created_at DESC);
                CREATE INDEX IF NOT EXISTS ix_file_operations_media ON file_operations(media_file_id, created_at DESC);
                CREATE INDEX IF NOT EXISTS ix_operation_history_operation ON operation_history(operation_id, created_at);
                PRAGMA user_version=6;
                ''')
                version = 6
            if version < 7:
                db.executescript('''
                CREATE INDEX IF NOT EXISTS ix_learned_rules_type_id
                    ON learned_rules(rule_type, id);
                CREATE INDEX IF NOT EXISTS ix_pending_review_media
                    ON review_items(status, media_file_id);
                ''')
                self._repair_ao_ashi_collection(db)
                db.execute('PRAGMA user_version=7')

            # Índices idempotentes también para bases que ya estaban en v7.
            db.execute('CREATE INDEX IF NOT EXISTS ix_media_current_path ON media_files(current_path)')
            db.execute('CREATE INDEX IF NOT EXISTS ix_identification_media ON identification_results(media_file_id)')

    @staticmethod
    def _repair_ao_ashi_collection(db):
        """Repara la colección creada por el alias accidental «Ao Ashi Season»."""
        wrong_rows = db.execute(
            """SELECT id FROM collections
               WHERE normalized_title='ao ashi season' AND collection_type='series'"""
        ).fetchall()
        for wrong in wrong_rows:
            old_id = int(wrong['id'])
            correct = db.execute(
                """SELECT id FROM collections
                   WHERE normalized_title='ao ashi' AND collection_type='series'
                   ORDER BY id LIMIT 1"""
            ).fetchone()
            if not correct:
                db.execute(
                    "UPDATE collections SET title='Ao Ashi', normalized_title='ao ashi' WHERE id=?",
                    (old_id,),
                )
                continue

            target_id = int(correct['id'])
            # Reutiliza las temporadas existentes para no romper las referencias
            # de archivos cuando ya existe una temporada equivalente.
            old_seasons = db.execute(
                "SELECT id, season_number FROM seasons WHERE collection_id=?",
                (old_id,),
            ).fetchall()
            for old_season in old_seasons:
                target_season = db.execute(
                    "SELECT id FROM seasons WHERE collection_id=? AND season_number=?",
                    (target_id, old_season['season_number']),
                ).fetchone()
                if target_season:
                    db.execute(
                        "UPDATE media_files SET season_id=? WHERE season_id=?",
                        (target_season['id'], old_season['id']),
                    )
                    db.execute("DELETE FROM seasons WHERE id=?", (old_season['id'],))
                else:
                    db.execute(
                        "UPDATE seasons SET collection_id=? WHERE id=?",
                        (target_id, old_season['id']),
                    )

            db.execute(
                "UPDATE media_files SET collection_id=? WHERE collection_id=?",
                (target_id, old_id),
            )
            aliases = db.execute(
                "SELECT alias, normalized_alias FROM aliases WHERE collection_id=?",
                (old_id,),
            ).fetchall()
            for alias in aliases:
                db.execute(
                    """INSERT OR IGNORE INTO aliases(collection_id,alias,normalized_alias)
                       VALUES(?,?,?)""",
                    (target_id, alias['alias'], alias['normalized_alias']),
                )
            db.execute("DELETE FROM aliases WHERE collection_id=?", (old_id,))
            db.execute(
                "UPDATE learned_rules SET collection_id=? WHERE collection_id=?",
                (target_id, old_id),
            )
            db.execute(
                """INSERT OR IGNORE INTO expected_episodes(
                       collection_id,season_number,expected_total
                   ) SELECT ?,season_number,expected_total
                     FROM expected_episodes WHERE collection_id=?""",
                (target_id, old_id),
            )
            db.execute("DELETE FROM expected_episodes WHERE collection_id=?", (old_id,))
            db.execute(
                """INSERT OR IGNORE INTO missing_episodes(
                       collection_id,season_number,episode_number,detected_at
                   ) SELECT ?,season_number,episode_number,detected_at
                     FROM missing_episodes WHERE collection_id=?""",
                (target_id, old_id),
            )
            db.execute("DELETE FROM missing_episodes WHERE collection_id=?", (old_id,))
            db.execute("DELETE FROM collections WHERE id=?", (old_id,))

    def save_confirmed_alias(self, collection_title: str, collection_type: str, alias: str) -> int:
        """Guarda un alias confirmado asociado a una colección, no globalmente."""
        from mediarename.core.identification import normalize_collection_name
        title = collection_title.strip()
        alias_text = alias.strip()
        if not title or not alias_text:
            raise ValueError('El nombre de colección y el alias son obligatorios.')
        if collection_type not in {'series', 'novel', 'unknown'}:
            raise ValueError('Tipo de colección no válido.')
        normalized_title = normalize_collection_name(title)
        normalized_alias = normalize_collection_name(alias_text)
        if not normalized_title or not normalized_alias:
            raise ValueError('El nombre o alias no contiene caracteres válidos.')
        with self.connect() as db:
            collection = db.execute('SELECT id FROM collections WHERE normalized_title=? AND collection_type=? ORDER BY id LIMIT 1',
                                    (normalized_title, collection_type)).fetchone()
            if collection:
                collection_id = int(collection['id'])
                db.execute('UPDATE collections SET title=? WHERE id=?', (title, collection_id))
            else:
                cursor = db.execute('INSERT INTO collections(title,normalized_title,collection_type) VALUES(?,?,?)',
                                   (title, normalized_title, collection_type))
                collection_id = int(cursor.lastrowid)
            existing_alias = db.execute('SELECT id FROM aliases WHERE collection_id=? AND normalized_alias=? ORDER BY id LIMIT 1',
                                        (collection_id, normalized_alias)).fetchone()
            if existing_alias:
                db.execute('UPDATE aliases SET alias=? WHERE id=?', (alias_text, existing_alias['id']))
            else:
                db.execute('INSERT INTO aliases(collection_id,alias,normalized_alias) VALUES(?,?,?)',
                           (collection_id, alias_text, normalized_alias))
            return collection_id

    def get_confirmed_aliases(self) -> dict[str, str]:
        """Devuelve alias exactos; si hay colisión entre colecciones se omite."""
        from mediarename.core.identification import normalize_collection_name
        with self.connect() as db:
            rows = db.execute("""SELECT a.normalized_alias, c.title
                FROM aliases a JOIN collections c ON c.id=a.collection_id
                ORDER BY a.id""").fetchall()
        candidates: dict[str, set[str]] = {}
        for row in rows:
            key = row['normalized_alias'] or normalize_collection_name(row['title'])
            candidates.setdefault(key, set()).add(row['title'])
        return {key: next(iter(titles)) for key, titles in candidates.items() if len(titles) == 1}

    def get_confirmed_alias_details(self) -> dict[str, tuple[str, str]]:
        """Devuelve nombres y alias de colecciones; colisiones quedan sin aplicar."""
        from mediarename.core.identification import normalize_collection_name
        with self.connect() as db:
            rows = db.execute("""SELECT c.normalized_title AS normalized_alias, c.title, c.collection_type
                FROM collections c WHERE c.collection_type IN ('series','novel')
                UNION ALL
                SELECT a.normalized_alias, c.title, c.collection_type
                FROM aliases a JOIN collections c ON c.id=a.collection_id
                WHERE c.collection_type IN ('series','novel')
                ORDER BY normalized_alias""").fetchall()
        candidates: dict[str, set[tuple[str, str]]] = {}
        for row in rows:
            key = row['normalized_alias'] or normalize_collection_name(row['title'])
            candidates.setdefault(key, set()).add((row['title'], row['collection_type']))
        return {key: next(iter(values)) for key, values in candidates.items() if len(values) == 1}

    def list_aliases(self):
        with self.connect() as db:
            return [dict(row) for row in db.execute("""SELECT a.id, a.alias, c.title AS collection_title,
                c.collection_type FROM aliases a JOIN collections c ON c.id=a.collection_id
                ORDER BY c.title COLLATE NOCASE, a.alias COLLATE NOCASE""").fetchall()]

    def delete_alias(self, alias_id: int) -> bool:
        with self.connect() as db:
            cursor = db.execute('DELETE FROM aliases WHERE id=?', (alias_id,))
            return cursor.rowcount > 0

    def list_learned_patterns(self):
        """Devuelve patrones aprendidos con estado y conflictos detectados."""
        import json
        from mediarename.core.learned_patterns import decode_pattern
        with self.connect() as db:
            rows = db.execute("""SELECT id, rule_value, created_at FROM learned_rules
                WHERE rule_type='filename_pattern' ORDER BY id""").fetchall()
            setting = db.execute("SELECT setting_value FROM app_settings WHERE setting_key='disabled_learned_pattern_ids'").fetchone()
        try:
            disabled = {int(value) for value in json.loads(setting['setting_value'])} if setting else set()
        except (TypeError, ValueError):
            disabled = set()
        records = []
        for row in rows:
            pattern = decode_pattern(row['rule_value'])
            if not pattern:
                continue
            records.append({
                'id': int(row['id']), 'pattern': pattern,
                'enabled': int(row['id']) not in disabled,
                'created_at': row['created_at'],
            })
        # Un mismo diseño estructural con asignaciones distintas es conflictivo.
        groups = {}
        for item in records:
            p = item['pattern']
            key = (str(p.get('title', '')).casefold(), p.get('signature'), p.get('number_count'))
            mapping = (p.get('collection_type'), p.get('episode_index'),
                       p.get('season_index'), p.get('title'))
            groups.setdefault(key, set()).add(mapping)
        for item in records:
            p = item['pattern']
            key = (str(p.get('title', '')).casefold(), p.get('signature'), p.get('number_count'))
            item['conflict'] = len(groups.get(key, ())) > 1
        return records

    def set_learned_pattern_enabled(self, pattern_id: int, enabled: bool) -> bool:
        """Activa/desactiva una regla individual sin borrar el aprendizaje."""
        import json
        with self.connect() as db:
            exists = db.execute("""SELECT 1 FROM learned_rules
                WHERE id=? AND rule_type='filename_pattern'""", (int(pattern_id),)).fetchone()
            if not exists:
                return False
            row = db.execute("""SELECT setting_value FROM app_settings
                WHERE setting_key='disabled_learned_pattern_ids'""").fetchone()
            try:
                disabled = {int(value) for value in json.loads(row['setting_value'])} if row else set()
            except (TypeError, ValueError):
                disabled = set()
            if enabled:
                disabled.discard(int(pattern_id))
            else:
                disabled.add(int(pattern_id))
            value = json.dumps(sorted(disabled), separators=(',', ':'))
            db.execute("""INSERT INTO app_settings(setting_key,setting_value)
                VALUES('disabled_learned_pattern_ids',?)
                ON CONFLICT(setting_key) DO UPDATE SET setting_value=excluded.setting_value,
                updated_at=CURRENT_TIMESTAMP""", (value,))
            return True

    def get_enabled_learned_pattern_ids(self) -> set[int]:
        import json
        with self.connect() as db:
            row = db.execute("""SELECT setting_value FROM app_settings
                WHERE setting_key='disabled_learned_pattern_ids'""").fetchone()
        try:
            disabled = {int(value) for value in json.loads(row['setting_value'])} if row else set()
        except (TypeError, ValueError):
            disabled = set()
        return disabled

    def get_setting(self, key: str, default: str = '') -> str:
        with self.connect() as db:
            row = db.execute('SELECT setting_value FROM app_settings WHERE setting_key=?', (key,)).fetchone()
            return row['setting_value'] if row else default

    def save_setting(self, key: str, value: str):
        with self.connect() as db:
            db.execute('''INSERT INTO app_settings(setting_key,setting_value) VALUES(?,?)
                ON CONFLICT(setting_key) DO UPDATE SET setting_value=excluded.setting_value, updated_at=CURRENT_TIMESTAMP''', (key, value))

    def start_scan(self, source: str, destination: str) -> int:
        with self.connect() as db:
            cur = db.execute('INSERT INTO scan_jobs(source_path,destination_path,status) VALUES(?,?,?)', (str(Path(source).resolve()), str(Path(destination).resolve()), 'running'))
            return int(cur.lastrowid)

    def get_cached_scan_titles(self):
        """Lee de una vez los títulos ya validados para reutilizarlos en reescaneos idénticos."""
        with self.connect() as db:
            rows = db.execute(
                """SELECT m.current_path,m.file_size,m.modified_utc,m.context_signature,
                          i.title_candidate,i.status AS identification_status
                   FROM media_files m
                   LEFT JOIN identification_results i ON i.media_file_id=m.id
                   WHERE m.status NOT IN ('missing_on_disk','deleted')
                   ORDER BY m.id DESC"""
            ).fetchall()
        cached = {}
        for row in rows:
            cached.setdefault(row['current_path'], dict(row))
        return cached

    def store_scan(self, job_id: int, videos, warnings, context_signatures: dict[str, str] | None = None, cancel_event=None):
        """Actualiza la caché en O(n) y devuelve vídeos nuevos, modificados o sin identificar.

        Las reasociaciones por renombrado manual solo se hacen cuando tamaño+mtime
        identifican exactamente un origen ausente y un archivo nuevo.
        """
        pending_identification = []
        signatures = context_signatures or {}

        def path_key(value):
            return os.path.normcase(os.path.abspath(os.fspath(value)))

        with self.connect() as db:
            scan = db.execute('SELECT source_path FROM scan_jobs WHERE id=?', (job_id,)).fetchone()
            source_root = Path(scan['source_path']).resolve() if scan else None
            root_key = path_key(source_root) if source_root else None
            observed = {path_key(video.full_path) for video in videos}

            # Una sola lectura de rutas existentes. El mapa evita una consulta
            # SQLite por cada archivo al recorrer bibliotecas grandes.
            old_rows = db.execute(
                'SELECT id,current_path,file_size,modified_utc,original_name,context_signature FROM media_files ORDER BY id DESC'
            ).fetchall()
            existing_by_path = {}
            for row in old_rows:
                existing_by_path.setdefault(path_key(row['current_path']), row)

            missing_rows = []
            if root_key:
                for row in old_rows:
                    key = path_key(row['current_path'])
                    try:
                        if os.path.commonpath((key, root_key)) != root_key:
                            continue
                    except ValueError:
                        continue
                    if key not in observed and not os.path.lexists(row['current_path']):
                        missing_rows.append(row)

            new_videos = [video for video in videos if path_key(video.full_path) not in existing_by_path]
            missing_by_identity = {}
            new_by_identity = {}
            for row in missing_rows:
                identity = (int(row['file_size']), str(row['modified_utc']))
                missing_by_identity.setdefault(identity, []).append(row)
            for video in new_videos:
                identity = (int(video.size_bytes), str(video.modified_utc))
                new_by_identity.setdefault(identity, []).append(video)

            reassociated_old_ids = set()
            for identity, old_group in missing_by_identity.items():
                new_group = new_by_identity.get(identity, ())
                if len(old_group) != 1 or len(new_group) != 1:
                    continue
                old, video = old_group[0], new_group[0]
                signature = signatures.get(video.full_path, '')
                db.execute(
                    """UPDATE media_files SET scan_job_id=?,original_path=?,current_path=?,
                       original_name=?,extension=?,context_signature=?,status='scanned' WHERE id=?""",
                    (job_id, video.full_path, video.full_path, video.file_name,
                     video.extension, signature, old['id']),
                )
                db.execute(
                    "UPDATE review_items SET status='pending' WHERE media_file_id=? AND status='stale'",
                    (old['id'],),
                )
                existing_by_path[path_key(video.full_path)] = {
                    'id': old['id'], 'current_path': video.full_path,
                    'file_size': old['file_size'], 'modified_utc': old['modified_utc'],
                    'context_signature': signature,
                }
                reassociated_old_ids.add(int(old['id']))

            unresolved_missing = [
                row for row in missing_rows if int(row['id']) not in reassociated_old_ids
            ]
            if unresolved_missing:
                db.executemany(
                    "UPDATE media_files SET status='missing_on_disk' WHERE id=?",
                    [(int(row['id']),) for row in unresolved_missing],
                )
                db.executemany(
                    "UPDATE review_items SET status='stale' WHERE media_file_id=? AND status='pending'",
                    [(int(row['id']),) for row in unresolved_missing],
                )

            identified_ids = {
                int(row['media_file_id'])
                for row in db.execute('SELECT media_file_id FROM identification_results').fetchall()
            }
            update_rows = []
            insert_rows = []
            changed_media_ids = []
            for index, video in enumerate(videos, 1):
                if cancel_event is not None and index % 100 == 0 and cancel_event.is_set():
                    raise DatabaseCancelled('Escaneo cancelado durante el registro de archivos.')
                key = path_key(video.full_path)
                signature = signatures.get(video.full_path, '')
                existing = existing_by_path.get(key)
                if existing:
                    media_id = int(existing['id'])
                    unchanged = (
                        int(existing['file_size']) == int(video.size_bytes)
                        and str(existing['modified_utc']) == str(video.modified_utc)
                        and str(existing['context_signature'] or '') == signature
                    )
                    update_rows.append((
                        job_id, video.full_path, video.file_name, video.extension,
                        video.size_bytes, video.modified_utc, signature, media_id,
                    ))
                    if not unchanged or media_id not in identified_ids:
                        pending_identification.append(video)
                        changed_media_ids.append(media_id)
                else:
                    insert_rows.append((
                        job_id, video.full_path, video.full_path, video.file_name,
                        video.extension, video.size_bytes, video.modified_utc, signature,
                    ))
                    pending_identification.append(video)

            if update_rows:
                db.executemany(
                    """UPDATE media_files SET scan_job_id=?,original_path=?,original_name=?,
                       extension=?,file_size=?,modified_utc=?,context_signature=?,status='scanned'
                       WHERE id=?""",
                    update_rows,
                )
            if insert_rows:
                db.executemany(
                    """INSERT INTO media_files(scan_job_id,original_path,current_path,original_name,
                       extension,file_size,modified_utc,context_signature,status)
                       VALUES(?,?,?,?,?,?,?,?, 'scanned')""",
                    insert_rows,
                )
            if changed_media_ids:
                db.executemany(
                    "DELETE FROM identification_results WHERE media_file_id=?",
                    [(media_id,) for media_id in changed_media_ids],
                )
                db.executemany(
                    "UPDATE review_items SET status='stale' WHERE media_file_id=? AND status='pending'",
                    [(media_id,) for media_id in changed_media_ids],
                )
            if warnings:
                db.executemany(
                    'INSERT INTO scan_job_warnings(scan_job_id,message) VALUES(?,?)',
                    [(job_id, warning) for warning in warnings],
                )

            logging.getLogger('mediarename.scan').info(
                'Caché optimizada: job=%s vídeos=%s reasociados=%s ausentes=%s nuevos_o_modificados=%s',
                job_id, len(videos), len(reassociated_old_ids), len(unresolved_missing),
                len(pending_identification),
            )
        return pending_identification

    def reconcile_database_with_disk(self, source_root: str | Path | None = None):
        """Marca rutas ausentes y pendientes viejos como obsoletos sin borrar historial."""
        root = Path(source_root).resolve() if source_root else None
        missing = []
        with self.connect() as db:
            rows = db.execute("""SELECT id,current_path FROM media_files
                WHERE status NOT IN ('missing_on_disk','deleted')""").fetchall()
            for row in rows:
                path = Path(row['current_path'])
                if root:
                    try:
                        path.resolve().relative_to(root)
                    except (ValueError, OSError):
                        continue
                if not path.is_file():
                    db.execute("UPDATE media_files SET status='missing_on_disk' WHERE id=?", (row['id'],))
                    db.execute("UPDATE review_items SET status='stale' WHERE media_file_id=? AND status='pending'", (row['id'],))
                    missing.append(str(path))
        logging.getLogger('mediarename.scan').info('Reconciliación explícita disco/SQLite: ausentes=%s raíz=%r',len(missing),str(root) if root else None)
        return missing

    def get_latest_scan_candidates(self, limit: int | None = 500):
        """Devuelve los resultados más recientes para la vista, sin cargar 20k filas en Qt."""
        with self.connect() as db:
            job = db.execute("SELECT id FROM scan_jobs ORDER BY id DESC LIMIT 1").fetchone()
            if not job:
                return []
            query = """SELECT m.id AS media_id,m.current_path,m.original_name,m.status,
                    i.title_candidate,i.season_number,i.episode_number,i.collection_type,i.confidence,
                    i.status AS identification_status,
                    EXISTS(SELECT 1 FROM review_items r WHERE r.media_file_id=m.id AND r.status='pending') AS pending_review
                FROM media_files m LEFT JOIN identification_results i ON i.media_file_id=m.id
                WHERE m.scan_job_id=? ORDER BY m.current_path COLLATE NOCASE"""
            params = (job['id'],)
            if limit is not None:
                query += " LIMIT ?"
                params += (max(1, int(limit)),)
            rows = db.execute(query, params).fetchall()
        return [dict(row) for row in rows if Path(row['current_path']).is_file()]


    def load_identifications(self, job_id: int):
        from mediarename.core.models import Identification
        with self.connect() as db:
            rows = db.execute("""SELECT m.current_path, r.title_candidate, r.season_number,
                r.episode_number, r.collection_type, r.matched_pattern, r.confidence, r.status, r.reasons
                FROM media_files m JOIN identification_results r ON r.media_file_id=m.id
                WHERE m.scan_job_id=? ORDER BY m.current_path COLLATE NOCASE""", (job_id,)).fetchall()
        results = {}
        for row in rows:
            reasons = tuple(part.strip() for part in (row['reasons'] or '').split('|') if part.strip())
            results[row['current_path']] = Identification(
                row['current_path'], row['title_candidate'], row['season_number'], row['episode_number'],
                row['collection_type'], row['matched_pattern'], row['confidence'], row['status'], reasons)
        return results

    def flag_duplicate_episodes(self, job_id: int, identifications, cancel_event=None):
        """Marca coincidencias de colección/temporada/episodio para revisión manual."""
        from collections import defaultdict
        from dataclasses import replace
        from mediarename.core.identification import normalize_collection_name
        groups = defaultdict(list)
        for index, item in enumerate(identifications, 1):
            if cancel_event is not None and index % 100 == 0 and cancel_event.is_set():
                raise DatabaseCancelled('Análisis de duplicados cancelado.')
            if item.title and item.episode is not None:
                key = (normalize_collection_name(item.title), item.season, item.episode, item.collection_type)
                groups[key].append(item)
        duplicates = {item.original_path for group in groups.values() if len(group) > 1 for item in group}
        if not duplicates:
            return identifications
        updated = []
        with self.connect() as db:
            for index, item in enumerate(identifications, 1):
                if cancel_event is not None and index % 100 == 0 and cancel_event.is_set():
                    raise DatabaseCancelled('Actualización de duplicados cancelada.')
                if item.original_path not in duplicates:
                    updated.append(item)
                    continue
                reason = 'Posible duplicado: existe otro archivo con la misma colección, temporada y episodio.'
                media = db.execute('SELECT id FROM media_files WHERE scan_job_id=? AND current_path=? ORDER BY id DESC LIMIT 1',
                                   (job_id, item.original_path)).fetchone()
                if media:
                    row = db.execute('SELECT reasons FROM identification_results WHERE media_file_id=?',
                                     (media['id'],)).fetchone()
                    existing_reasons = row['reasons'] or '' if row else ''
                    combined = ' | '.join(part for part in (existing_reasons, reason) if part)
                    db.execute("UPDATE identification_results SET status='review', reasons=? WHERE media_file_id=?",
                               (combined, media['id']))
                    pending = db.execute("SELECT 1 FROM review_items WHERE media_file_id=? AND status='pending' LIMIT 1",
                                         (media['id'],)).fetchone()
                    if not pending:
                        db.execute('INSERT INTO review_items(media_file_id,reason) VALUES(?,?)', (media['id'], reason))
                reasons = tuple(dict.fromkeys((*item.reasons, reason)))
                updated.append(replace(item, status='review', reasons=reasons))
        return updated

    def list_pending_reviews(self):
        """Lista pendientes existentes sin invalidar rutas ausentes antes de un reescaneo.

        Un archivo puede haber sido renombrado manualmente. La reasociación por
        tamaño+fecha de modificación solo puede confirmarse durante store_scan;
        esta consulta nunca debe convertir prematuramente esos pendientes en stale.
        """
        with self.connect() as db:
            rows = db.execute("""SELECT r.id AS review_id, r.reason, r.description,
                m.id AS media_id, m.current_path, m.original_name,
                i.title_candidate, i.season_number, i.episode_number,
                i.collection_type, i.confidence, i.reasons
                FROM review_items r JOIN media_files m ON m.id=r.media_file_id
                LEFT JOIN identification_results i ON i.media_file_id=m.id
                WHERE r.status='pending' ORDER BY r.created_at, r.id""").fetchall()
        return [dict(row) for row in rows if Path(row['current_path']).is_file()]

    def resolve_review(self, review_id: int, *, title: str, collection_type: str,
                       season: int | None, episode: int, save_alias: str | None = None):
        """Confirma manualmente una identificación; no mueve ni renombra el archivo."""
        from mediarename.core.identification import normalize_collection_name, format_collection_display_name
        title = format_collection_display_name(title.strip())
        if not title or collection_type not in {'series', 'novel'}:
            raise ValueError('Indica un título y selecciona serie o novela.')
        if episode < 1 or (season is not None and season < 0):
            raise ValueError('Temporada o episodio no válido.')
        normalized = normalize_collection_name(title)
        if not normalized:
            raise ValueError('El título no contiene caracteres válidos.')
        logging.getLogger('mediarename.learning').info('Confirmación manual: review_id=%s title=%r type=%s season=%r episode=%s alias=%r', review_id, title, collection_type, season, episode, save_alias)
        with self.connect() as db:
            review = db.execute("""SELECT r.media_file_id, m.original_name, m.current_path FROM review_items r
                JOIN media_files m ON m.id=r.media_file_id
                WHERE r.id=? AND r.status='pending'""", (review_id,)).fetchone()
            if not review:
                raise ValueError('La revisión ya no está pendiente o no existe.')
            db.execute("""INSERT INTO collections(title,normalized_title,collection_type)
                VALUES(?,?,?) ON CONFLICT(normalized_title,collection_type) DO UPDATE SET title=excluded.title""",
                (title, normalized, collection_type))
            collection_id = db.execute('SELECT id FROM collections WHERE normalized_title=? AND collection_type=?',
                                       (normalized, collection_type)).fetchone()['id']
            season_id = None
            if season is not None:
                db.execute("""INSERT INTO seasons(collection_id,season_number,display_name)
                    VALUES(?,?,?) ON CONFLICT(collection_id,season_number) DO NOTHING""",
                    (collection_id, season, f'Temporada {season}'))
                season_id = db.execute('SELECT id FROM seasons WHERE collection_id=? AND season_number=?',
                                       (collection_id, season)).fetchone()['id']
            db.execute('UPDATE media_files SET collection_id=?,season_id=?,episode_number=?,status=? WHERE id=?',
                       (collection_id, season_id, episode, 'reviewed', review['media_file_id']))
            db.execute("""UPDATE identification_results SET title_candidate=?,season_number=?,episode_number=?,
                collection_type=?,confidence=100,status='confirmed',reasons=? WHERE media_file_id=?""",
                (title, season, episode, collection_type, 'Confirmado manualmente por el usuario.', review['media_file_id']))
            # Puede haber más de una incidencia pendiente para el mismo archivo
            # (por reescaneos/versiones anteriores). Una confirmación resuelve todas.
            db.execute("""UPDATE review_items SET status='resolved',resolution=?,description=?
                WHERE media_file_id=? AND status='pending'""",
                       ('Identificación confirmada manualmente', title, review['media_file_id']))
            # Aprende automáticamente el título extraído del nombre original.
            # Así no depende de que el usuario rellene manualmente el campo Alias.
            from mediarename.core.identification import extract_title_candidate
            automatic_alias = extract_title_candidate(review['original_name'])
            aliases_to_save = [automatic_alias]
            if save_alias and save_alias.strip():
                user_alias = save_alias.strip()
                aliases_to_save.append(user_alias)
                # Si el usuario pegó el nombre completo del archivo, guardar
                # también el título limpio que se puede comparar al escanear.
                parsed_user_alias = extract_title_candidate(user_alias)
                if parsed_user_alias and normalize_collection_name(parsed_user_alias) != normalize_collection_name(user_alias):
                    aliases_to_save.append(parsed_user_alias)
            for alias in dict.fromkeys(value for value in aliases_to_save if value):
                alias_norm = normalize_collection_name(alias)
                if alias_norm:
                    db.execute("""INSERT INTO aliases(collection_id,alias,normalized_alias) VALUES(?,?,?)
                        ON CONFLICT(collection_id,normalized_alias) DO UPDATE SET alias=excluded.alias""",
                        (collection_id, alias, alias_norm))
            db.execute("""INSERT INTO learned_rules(scope,collection_id,rule_type,rule_value)
                VALUES('collection',?,'manual_confirmation',?)""",
                (collection_id, f"{review['original_name']} => {title} [{collection_type}]"))
            # Aprende también la estructura del nombre, no solo el alias del título.
            # Esto permite reconocer formatos nuevos con los mismos marcadores y
            # posiciones numéricas en futuras series o novelas.
            from mediarename.core.learned_patterns import build_pattern, encode_pattern
            learned_pattern = build_pattern(review['original_name'], title, collection_type, season, episode,
                context_title=title if save_alias and save_alias.strip() else Path(review['current_path']).parent.name,
                source_title=automatic_alias)
            logging.getLogger('mediarename.learning').debug('Aprendizaje construido: archivo=%r alias_auto=%r alias_user=%r pattern=%r', review['original_name'], automatic_alias, save_alias, learned_pattern)
            if learned_pattern:
                db.execute("""INSERT INTO learned_rules(scope,collection_id,rule_type,rule_value)
                    VALUES('global',NULL,'filename_pattern',?)""",
                    (encode_pattern(learned_pattern),))
                logging.getLogger('mediarename.learning').info('Patrón filename_pattern guardado en SQLite para colección=%r', title)
            else:
                logging.getLogger('mediarename.learning').warning('No se pudo construir patrón de aprendizaje para archivo=%r title=%r type=%s season=%r episode=%s', review['original_name'], title, collection_type, season, episode)


    def dismiss_review(self, review_id: int, reason: str = 'Descartado por el usuario') -> bool:
        with self.connect() as db:
            cursor = db.execute("UPDATE review_items SET status='dismissed',resolution=? WHERE id=? AND status='pending'",
                                (reason, review_id))
            return cursor.rowcount > 0

    def finish_scan(self, job_id: int, count: int, status: str, error: str | None = None, review_count: int = 0):
        with self.connect() as db:
            db.execute('UPDATE scan_jobs SET finished_at=CURRENT_TIMESTAMP,status=?,files_scanned=?,files_for_review=?,error_message=? WHERE id=?', (status,count,review_count,error,job_id))

    def save_expected_total(self, title: str, collection_type: str, season_number: int | None, expected_total: int) -> int:
        """Registra el total conocido; no modifica ni renumera archivos."""
        from mediarename.core.identification import normalize_collection_name
        title = title.strip()
        if not title or collection_type not in {"series", "novel"}:
            raise ValueError("Indica un título y un tipo de colección válido.")
        if expected_total < 1:
            raise ValueError("El total esperado debe ser mayor que cero.")
        if collection_type == "novel" and season_number is not None:
            raise ValueError("Las novelas no utilizan temporadas.")
        if collection_type == "series" and season_number is None:
            raise ValueError("Para una serie debes indicar la temporada.")
        normalized = normalize_collection_name(title)
        with self.connect() as db:
            existing = db.execute('SELECT id FROM collections WHERE normalized_title=? AND collection_type=? ORDER BY id LIMIT 1',
                                   (normalized, collection_type)).fetchone()
            if existing:
                collection_id = existing['id']
                db.execute('UPDATE collections SET title=? WHERE id=?', (title, collection_id))
            else:
                collection_id = db.execute('INSERT INTO collections(title,normalized_title,collection_type) VALUES(?,?,?)',
                                           (title, normalized, collection_type)).lastrowid
            db.execute("""INSERT INTO expected_episodes(collection_id,season_number,expected_total) VALUES(?,?,?)
                ON CONFLICT(collection_id,season_number) DO UPDATE SET expected_total=excluded.expected_total""",
                (collection_id, season_number, expected_total))
            return int(collection_id)

    def get_missing_episode_report(self, scan_job_id: int | None = None):
        """Calcula faltantes SOLO para colecciones/temporadas presentes en el escaneo indicado.

        Si scan_job_id es None conserva el modo histórico global para herramientas internas.
        La interfaz siempre debe pasar el ID del escaneo recién ejecutado.
        """
        with self.connect() as db:
            where_job = " AND m.scan_job_id=?" if scan_job_id is not None else ""
            params = (scan_job_id,) if scan_job_id is not None else ()
            rows = db.execute("""SELECT c.id collection_id,c.title,c.collection_type,
                i.season_number season_number,i.episode_number episode_number,
                m.status media_status,i.status identification_status,i.confidence
                FROM media_files m JOIN identification_results i ON i.media_file_id=m.id
                JOIN collections c ON c.id=m.collection_id
                WHERE i.episode_number IS NOT NULL AND i.episode_number > 0
                  AND i.status IN ('auto_candidate','confirmed')
                  AND (i.status='confirmed' OR i.confidence>=90)""" + where_job +
                " ORDER BY c.title COLLATE NOCASE,i.season_number,i.episode_number", params).fetchall()
            # No incorporar temporadas que solo existan en la base histórica:
            # los totales esperados se aplican únicamente a grupos observados.
            expected_rows = db.execute("""SELECT e.collection_id,e.season_number,e.expected_total,c.title,c.collection_type
                FROM expected_episodes e JOIN collections c ON c.id=e.collection_id""").fetchall()
        grouped = {}
        for row in rows:
            key = (row['collection_id'], row['season_number'])
            grouped.setdefault(key, {
                'collection_id': row['collection_id'], 'title': row['title'],
                'collection_type': row['collection_type'], 'season': row['season_number'],
                'episodes': set(), 'expected_total': None
            })['episodes'].add(int(row['episode_number']))
        for row in expected_rows:
            key = (row['collection_id'], row['season_number'])
            # Un catálogo de episodios nunca debe crear un faltante de una
            # temporada que el usuario no incluyó en esta operación.
            if key in grouped:
                grouped[key]['expected_total'] = int(row['expected_total'])
        report = []
        with self.connect() as db:
            db.execute('DELETE FROM missing_episodes')
            for item in grouped.values():
                episodes = item['episodes']
                expected = item['expected_total']
                if not episodes:
                    missing = list(range(1, expected + 1)) if expected else []
                else:
                    upper = expected if expected is not None else max(episodes)
                    # La numeración de capítulos comienza en 1. Sin total esperado
                    # se detectan huecos desde el primer capítulo hasta el último visto;
                    # no se inventan capítulos finales que aún no se han declarado.
                    lower = 1
                    missing = [n for n in range(lower, upper + 1) if n not in episodes]
                item['episodes'] = sorted(episodes)
                item['missing'] = missing
                if missing:
                    for number in missing:
                        db.execute("""INSERT OR IGNORE INTO missing_episodes(collection_id,season_number,episode_number)
                            VALUES(?,?,?)""", (item['collection_id'], item['season'], number))
                report.append(item)
        return sorted(report, key=lambda x: (x['title'].casefold(), -1 if x['season'] is None else x['season']))

    def export_missing_episodes_txt(self, destination: str | Path, scan_job_id: int | None = None) -> int:
        """Exporta el informe del escaneo indicado; evita mezclar ejecuciones anteriores."""
        report = self.get_missing_episode_report(scan_job_id)
        lines = ["MEDIARENAME - CAPÍTULOS FALTANTES", "=" * 36, ""]
        groups_with_missing = [item for item in report if item['missing']]
        if not groups_with_missing:
            lines.append("No se detectaron capítulos faltantes con la información disponible.")
        for item in groups_with_missing:
            kind = "Serie" if item['collection_type'] == 'series' else "Novela"
            label = f"[{kind}] {item['title']}"
            if item['collection_type'] == 'series' and item['season'] is not None:
                label += f" - Temporada {item['season']}"
            lines.append(label)
            lines.append("Faltan: " + ", ".join(f"{n:02d}" for n in item['missing']))
            if item['expected_total'] is None:
                lines.append("Nota: solo se comprobaron huecos entre episodios identificados; no se infieren episodios finales.")
            lines.append("")
        path = Path(destination)
        path.write_text("\n".join(lines), encoding="utf-8-sig")
        return len(groups_with_missing)

    def save_identifications(self, job_id: int, identifications, cancel_event=None):
        """Persiste identificaciones en una transacción con mapas precargados."""
        from mediarename.core.identification import normalize_collection_name

        with self.connect() as db:
            media_by_path = {}
            for row in db.execute(
                "SELECT id,current_path FROM media_files WHERE scan_job_id=? ORDER BY id DESC",
                (job_id,),
            ).fetchall():
                media_by_path.setdefault(row['current_path'], int(row['id']))

            collection_cache = {
                (row['normalized_title'], row['collection_type']): int(row['id'])
                for row in db.execute(
                    "SELECT id,normalized_title,collection_type FROM collections"
                ).fetchall()
            }
            season_cache = {
                (int(row['collection_id']), int(row['season_number'])): int(row['id'])
                for row in db.execute(
                    "SELECT id,collection_id,season_number FROM seasons"
                ).fetchall()
            }
            pending_reviews = {
                int(row['media_file_id'])
                for row in db.execute(
                    """SELECT r.media_file_id FROM review_items r
                       JOIN media_files m ON m.id=r.media_file_id
                       WHERE m.scan_job_id=? AND r.status='pending'""",
                    (job_id,),
                ).fetchall()
            }

            for index, item in enumerate(identifications, 1):
                if cancel_event is not None and index % 100 == 0 and cancel_event.is_set():
                    raise DatabaseCancelled('Guardado de identificaciones cancelado.')
                media_id = media_by_path.get(item.original_path)
                if media_id is None:
                    continue

                if (item.title and item.collection_type in {'series', 'novel'}
                        and item.episode is not None
                        and (item.status == 'confirmed'
                             or (item.status == 'auto_candidate' and item.confidence >= 90))):
                    normalized_title = normalize_collection_name(item.title)
                    collection_key = (normalized_title, item.collection_type)
                    collection_id = collection_cache.get(collection_key)
                    if collection_id is None:
                        cursor = db.execute(
                            """INSERT OR IGNORE INTO collections(title,normalized_title,collection_type)
                               VALUES(?,?,?)""",
                            (item.title, normalized_title, item.collection_type),
                        )
                        if cursor.rowcount:
                            collection_id = int(cursor.lastrowid)
                        else:
                            found = db.execute(
                                "SELECT id FROM collections WHERE normalized_title=? AND collection_type=? ORDER BY id LIMIT 1",
                                collection_key,
                            ).fetchone()
                            if not found:
                                continue
                            collection_id = int(found['id'])
                        collection_cache[collection_key] = collection_id
                    else:
                        db.execute("UPDATE collections SET title=? WHERE id=?", (item.title, collection_id))

                    season_id = None
                    if item.season is not None:
                        season_key = (collection_id, int(item.season))
                        season_id = season_cache.get(season_key)
                        if season_id is None:
                            cursor = db.execute(
                                """INSERT OR IGNORE INTO seasons(collection_id,season_number,display_name)
                                   VALUES(?,?,?)""",
                                (collection_id, item.season, f'Temporada {item.season}'),
                            )
                            if cursor.rowcount:
                                season_id = int(cursor.lastrowid)
                            else:
                                found = db.execute(
                                    "SELECT id FROM seasons WHERE collection_id=? AND season_number=? ORDER BY id LIMIT 1",
                                    season_key,
                                ).fetchone()
                                if found:
                                    season_id = int(found['id'])
                            if season_id is not None:
                                season_cache[season_key] = season_id
                    db.execute(
                        "UPDATE media_files SET collection_id=?,season_id=?,episode_number=?,confidence=?,status=? WHERE id=?",
                        (collection_id, season_id, item.episode, item.confidence, item.status, media_id),
                    )

                db.execute(
                    """INSERT INTO identification_results(media_file_id,title_candidate,season_number,
                       episode_number,collection_type,matched_pattern,confidence,status,reasons)
                       VALUES(?,?,?,?,?,?,?,?,?)
                       ON CONFLICT(media_file_id) DO UPDATE SET
                       title_candidate=excluded.title_candidate,season_number=excluded.season_number,
                       episode_number=excluded.episode_number,collection_type=excluded.collection_type,
                       matched_pattern=excluded.matched_pattern,confidence=excluded.confidence,
                       status=excluded.status,reasons=excluded.reasons,created_at=CURRENT_TIMESTAMP""",
                    (media_id,item.title,item.season,item.episode,item.collection_type,item.pattern,
                     item.confidence,item.status,' | '.join(item.reasons)),
                )
                if item.status == 'review':
                    if media_id not in pending_reviews:
                        reason = ' | '.join(item.reasons) or 'Identificación requiere confirmación.'
                        db.execute(
                            "INSERT INTO review_items(media_file_id,reason) VALUES(?,?)",
                            (media_id, reason),
                        )
                        pending_reviews.add(media_id)
                elif item.status in {'auto_candidate', 'confirmed'} and media_id in pending_reviews:
                    db.execute(
                        """UPDATE review_items SET status='resolved',
                           resolution='Identificación reconocida tras actualizar el aprendizaje'
                           WHERE media_file_id=? AND status='pending'""",
                        (media_id,),
                    )
                    pending_reviews.discard(media_id)


    def mark_media_organized(self, media_id: int) -> None:
        """Mantiene el estado semántico al volver a comprobar un archivo canónico."""
        with self.connect() as db:
            db.execute("UPDATE media_files SET status='organized' WHERE id=?", (int(media_id),))

    def get_organized_paths(self) -> set[str]:
        """Rutas actuales que ya organizó MediaRename; evita procesarlas otra vez."""
        import os
        with self.connect() as db:
            rows = db.execute("SELECT current_path FROM media_files WHERE status='organized'").fetchall()
        return {os.path.normcase(os.path.abspath(row['current_path'])) for row in rows}

    def get_latest_completed_scan_id(self):
        with self.connect() as db:
            row = db.execute("SELECT id FROM scan_jobs WHERE status='completed' ORDER BY id DESC LIMIT 1").fetchone()
            return int(row['id']) if row else None

    def get_organizer_candidates(self, job_id: int, limit: int | None = None):
        with self.connect() as db:
            query = """SELECT m.id AS media_id,m.current_path,r.title_candidate,r.season_number,
                r.episode_number,r.collection_type,r.matched_pattern,r.confidence,r.status,j.destination_path,
                EXISTS(SELECT 1 FROM review_items v WHERE v.media_file_id=m.id AND v.status='pending') AS pending_review
                FROM media_files m JOIN identification_results r ON r.media_file_id=m.id
                JOIN scan_jobs j ON j.id=m.scan_job_id WHERE m.scan_job_id=?
                ORDER BY m.current_path COLLATE NOCASE"""
            params = (job_id,)
            if limit is not None:
                query += " LIMIT ?"
                params += (max(1, int(limit)),)
            rows = db.execute(query, params).fetchall()
            return [dict(row) for row in rows]


    def mark_media_organized_many(self, media_ids):
        """Actualiza en una sola transacción los archivos que ya estaban en destino."""
        values=[(int(media_id),) for media_id in media_ids]
        if not values:
            return 0
        with self.connect() as db:
            db.executemany("UPDATE media_files SET status='organized' WHERE id=?", values)
        return len(values)

    def begin_file_operations(self, items):
        """Registra en bloque las operaciones antes de tocar el sistema de archivos.

        Si el proceso se interrumpe, todas las filas running pueden reconciliarse
        comparando origen y destino al siguiente arranque.
        """
        operation_ids={}
        with self.connect() as db:
            history=[]
            for item in items:
                cursor=db.execute(
                    "INSERT INTO file_operations(media_file_id,operation_type,source_path,destination_path,status) VALUES(?,?,?,?, 'running')",
                    (int(item.media_id),'move',str(item.source),str(item.destination)),
                )
                operation_id=int(cursor.lastrowid)
                operation_ids[int(item.media_id)]=operation_id
                history.append((operation_id,'started','Movimiento iniciado tras simulación y validación.'))
            db.executemany(
                "INSERT INTO operation_history(operation_id,event_type,details) VALUES(?,?,?)",
                history,
            )
        return operation_ids

    def complete_file_operations(self, completed):
        """Sincroniza lotes de movimientos físicos en una sola transacción."""
        values=[(int(operation_id),int(media_id),str(destination))
                for operation_id,media_id,destination in completed]
        if not values:
            return 0
        with self.connect() as db:
            db.executemany(
                "UPDATE file_operations SET status='completed',completed_at=CURRENT_TIMESTAMP WHERE id=?",
                [(item[0],) for item in values],
            )
            db.executemany(
                "UPDATE media_files SET current_path=?,status='organized' WHERE id=?",
                [(item[2],item[1]) for item in values],
            )
            db.executemany(
                "INSERT INTO operation_history(operation_id,event_type,details) VALUES(?,?,?)",
                [(item[0],'completed',f'Archivo verificado en: {item[2]}') for item in values],
            )
        return len(values)

    def fail_file_operations(self, failed):
        """Registra errores/cancelaciones en lote sin perder el detalle por archivo."""
        values=[(str(error),str(status),int(operation_id))
                for operation_id,error,status in failed]
        if not values:
            return 0
        if any(status not in {'failed','needs_review','cancelled'} for _,status,_ in values):
            raise ValueError('Estado de operación no válido.')
        with self.connect() as db:
            db.executemany(
                "UPDATE file_operations SET status=?,error_message=? WHERE id=?",
                [(status,error,operation_id) for error,status,operation_id in values],
            )
            db.executemany(
                "INSERT INTO operation_history(operation_id,event_type,details) VALUES(?,?,?)",
                [(operation_id,status,error) for error,status,operation_id in values],
            )
        return len(values)

    def begin_file_operation(self, media_id: int, source: str, destination: str) -> int:
        with self.connect() as db:
            operation_id = db.execute("INSERT INTO file_operations(media_file_id,operation_type,source_path,destination_path,status) VALUES(?,?,?,?, 'running')",
                                       (media_id,'move',source,destination)).lastrowid
            db.execute("INSERT INTO operation_history(operation_id,event_type,details) VALUES(?,?,?)",
                       (operation_id,'started','Movimiento iniciado tras simulación y validación.'))
            return int(operation_id)

    def complete_file_operation(self, operation_id: int, media_id: int, destination: str):
        with self.connect() as db:
            db.execute("UPDATE file_operations SET status='completed',completed_at=CURRENT_TIMESTAMP WHERE id=?", (operation_id,))
            db.execute("UPDATE media_files SET current_path=?,status='organized' WHERE id=?", (destination,media_id))
            db.execute("INSERT INTO operation_history(operation_id,event_type,details) VALUES(?,?,?)",
                       (operation_id,'completed',f'Archivo verificado en: {destination}'))

    def fail_file_operation(self, operation_id: int, error: str, status: str = 'failed'):
        if status not in {'failed', 'needs_review', 'cancelled'}:
            raise ValueError('Estado de operación no válido.')
        with self.connect() as db:
            db.execute('UPDATE file_operations SET status=?,error_message=? WHERE id=?', (status,error,operation_id))
            db.execute("INSERT INTO operation_history(operation_id,event_type,details) VALUES(?,?,?)",
                       (operation_id,status,error))

    def mark_operation_sync_pending(self, operation_id: int, details: str):
        """Registra un fallo de sincronización sin sacar la operación de recuperación."""
        with self.connect() as db:
            cursor = db.execute(
                "UPDATE file_operations SET error_message=? WHERE id=? AND status='running'",
                (details, operation_id),
            )
            if cursor.rowcount:
                db.execute(
                    "INSERT INTO operation_history(operation_id,event_type,details) VALUES(?,?,?)",
                    (operation_id, 'sync_pending', details),
                )


    def list_file_operations(self, limit: int = 500):
        with self.connect() as db:
            rows = db.execute("""SELECT o.id,o.media_file_id,o.operation_type,o.source_path,o.destination_path,
                o.status,o.error_message,o.created_at,o.completed_at,m.current_path,m.original_name,
                (SELECT h.details FROM operation_history h WHERE h.operation_id=o.id ORDER BY h.id DESC LIMIT 1) AS latest_detail
                FROM file_operations o LEFT JOIN media_files m ON m.id=o.media_file_id
                ORDER BY o.id DESC LIMIT ?""", (max(1, min(int(limit), 5000)),)).fetchall()
            return [dict(row) for row in rows]

    def get_file_operation(self, operation_id: int):
        with self.connect() as db:
            row = db.execute("SELECT * FROM file_operations WHERE id=?", (operation_id,)).fetchone()
            return dict(row) if row else None

    def begin_reversal(self, original: dict) -> int:
        with self.connect() as db:
            cursor = db.execute("INSERT INTO file_operations(media_file_id,operation_type,source_path,destination_path,status) VALUES(?,?,?,?, 'running')",
                (original['media_file_id'], 'move_back', original['destination_path'], original['source_path']))
            operation_id = int(cursor.lastrowid)
            db.execute("INSERT INTO operation_history(operation_id,event_type,details) VALUES(?,?,?)",
                (operation_id, 'reversal_started', f"Reversión de operación #{original['id']}"))
            db.execute("INSERT INTO operation_history(operation_id,event_type,details) VALUES(?,?,?)",
                (original['id'], 'reversal_started', f"Reversión iniciada como operación #{operation_id}"))
            return operation_id

    def complete_reversal(self, operation_id: int, media_id: int, destination: str):
        with self.connect() as db:
            db.execute("UPDATE file_operations SET status='completed',completed_at=CURRENT_TIMESTAMP WHERE id=?", (operation_id,))
            db.execute("UPDATE media_files SET current_path=?,status='restored' WHERE id=?", (destination, media_id))
            db.execute("INSERT INTO operation_history(operation_id,event_type,details) VALUES(?,?,?)",
                (operation_id, 'reversal_completed', f'Archivo restaurado en: {destination}'))

    def fail_reversal(self, operation_id: int, error: str, status: str = 'failed'):
        if status not in {'failed', 'needs_review'}:
            raise ValueError('Estado de reversión no válido.')
        with self.connect() as db:
            db.execute('UPDATE file_operations SET status=?,error_message=? WHERE id=?', (status, error, operation_id))
            db.execute("INSERT INTO operation_history(operation_id,event_type,details) VALUES(?,?,?)",
                (operation_id, 'reversal_' + status, error))

    def running_file_operations(self):
        with self.connect() as db:
            rows = db.execute("""SELECT o.*, m.file_size AS expected_file_size
                FROM file_operations o
                JOIN media_files m ON m.id=o.media_file_id
                WHERE o.status='running' ORDER BY o.id""").fetchall()
            return [dict(row) for row in rows]

    def reconcile_operation(self, operation_id: int, status: str, details: str, current_path: str | None = None):
        if status not in {'failed', 'completed', 'needs_review'}:
            raise ValueError('Estado de recuperación no válido.')
        with self.connect() as db:
            if status == 'completed':
                db.execute("UPDATE file_operations SET status='completed',completed_at=CURRENT_TIMESTAMP,error_message=NULL WHERE id=?", (operation_id,))
            else:
                db.execute("UPDATE file_operations SET status=?,error_message=? WHERE id=?", (status, details, operation_id))
            if current_path is not None:
                operation = db.execute(
                    'SELECT media_file_id,operation_type FROM file_operations WHERE id=?',
                    (operation_id,),
                ).fetchone()
                media_status = 'restored' if operation['operation_type'] == 'move_back' else 'organized'
                db.execute(
                    'UPDATE media_files SET current_path=?,status=? WHERE id=?',
                    (current_path, media_status, operation['media_file_id']),
                )
            db.execute("INSERT INTO operation_history(operation_id,event_type,details) VALUES(?,?,?)",
                (operation_id, 'recovery_' + status, details))

    def get_operation_history(self, operation_id: int):
        with self.connect() as db:
            return [dict(row) for row in db.execute("SELECT * FROM operation_history WHERE operation_id=? ORDER BY id", (operation_id,)).fetchall()]
