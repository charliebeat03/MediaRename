from mediarename.core.identification import identify, normalize_collection_name
from mediarename.core.title_model import OptionalTitleModel
from mediarename.data.database import Database
from mediarename.core.review_learning import refresh_pending_reviews


def _aliases():
    return OptionalTitleModel().alias_details()


def test_jkanime_provider_tail_and_ordinal_season_are_removed():
    aliases = _aliases()
    ao = identify(
        "/videos/Ao no Hako Season 2 4 Sub Español Online gratis — JkAnime.avi",
        aliases=aliases,
    )
    assert (ao.title, ao.season, ao.episode, ao.collection_type) == (
        "Ao no Hako", 2, 4, "series"
    )
    assert ao.status == "auto_candidate"
    ao_suggestion = OptionalTitleModel().suggest(
        "Ao no Hako Season 2 4 Sub Español Online gratis — JkAnime.avi"
    )
    assert ao_suggestion is not None
    assert ao_suggestion["title"] == "Ao no Hako"

    black_clover = identify(
        "/videos/Black Clover 2nd Season 4 Sub Español Online gratis — JkAnime.mkv",
        aliases=aliases,
    )
    assert (black_clover.title, black_clover.season, black_clover.episode) == (
        "Black Clover", 2, 4
    )
    assert black_clover.status == "auto_candidate"


def test_known_novel_with_trailing_number_is_identified_as_chapter():
    item = identify("/videos/El Valle de Los Lobos - 0599.mp4", aliases=_aliases())
    assert item.title == "El Valle de Los Lobos"
    assert item.collection_type == "novel"
    assert item.season is None
    assert item.episode == 599
    assert item.status == "auto_candidate"

    final_chapter = identify(
        "/videos/Prisionera del Amor - 081 [FINAL].mp4", aliases=_aliases()
    )
    assert final_chapter.title == "Prisionera del Amor"
    assert final_chapter.collection_type == "novel"
    assert final_chapter.episode == 81
    assert final_chapter.status == "auto_candidate"


def test_unknown_bare_number_remains_unidentified():
    item = identify("/videos/Una producción desconocida - 0599.mp4", aliases=_aliases())
    assert item.title is None
    assert item.episode is None
    assert item.status == "review"


def test_anime_with_only_episode_number_is_known_series_but_needs_season_review():
    item = identify(
        "/videos/#Zombie Sagashitemasu 4 Sub Español Online gratis — JkAnime.avi",
        aliases=_aliases(),
    )
    assert item.title == "Zombie Sagashitemasu"
    assert item.collection_type == "series"
    assert item.episode == 4
    assert item.season is None
    assert item.status == "review"


def test_stretched_provider_names_resolve_to_canonical_titles():
    aliases = _aliases()
    cases = [
        ("be yyyblaaadeeesitosssxxxx-131.mkv", "Beyblade X", 131),
        ("blaaaackkktorrrchesitovsewsss-09.mkv", "Black Torch", 9),
        ("bleeeacchhhsennennekeessenhenkashintansss-06.mkv", "Bleach Sennen Kessen-hen Kashin-tan", 6),
        ("buuuchiigireereijouuwahoufokuchikaraksss-08.mkv", "Buchigire Reijou wa Houfuku wo Chikaimashita", 8),
        ("deeegaaaraaashiiiouuujiionimevsss-08.avi", "Saikyou Degarashi Ouji no Anyaku Teii Arasoi", 8),
    ]
    model = OptionalTitleModel()
    for filename, title, episode in cases:
        item = identify("/videos/" + filename, aliases=aliases)
        assert item.title == title
        assert item.collection_type == "series"
        assert item.episode == episode
        suggestion = model.suggest(filename)
        assert suggestion is not None
        assert suggestion["title"] == title


def test_anime_arc_and_part_names_keep_their_canonical_series():
    aliases = _aliases()
    cases = [
        ("Chitose-kun wa Ramune Bin no Naka Part 2 10 Sub Español Online gratis — JkAnime.mkv",
         "Chitose-kun wa Ramune Bin no Naka", 10),
        ("Tokyo Revengers- Santen Sensou-hen 12 Sub Español Online gratis — JkAnime.mkv",
         "Tokyo Revengers", 12),
        ("Tougen Anki- Nikko Kegon no Taki-hen 12 Sub Español Online gratis — JkAnime.mkv",
         "Tougen Anki", 12),
        ("Aoki Denshou Welsh & Shedar 4 Sub Español Online gratis — JkAnime_2.mkv",
         "Aoki Denshou Welsh & Shedar", 4),
        ("Azur Lane- Bisoku Zenshin! Ni!! 8 Sub Español Online gratis — JkAnime.mkv",
         "Azur Lane Bisoku Zenshin! Ni!!", 8),
    ]
    for filename, title, episode in cases:
        item = identify("/videos/" + filename, aliases=aliases)
        assert item.title == title
        assert item.collection_type == "series"
        assert item.episode == episode


def test_reality_gala_files_are_treated_as_series():
    aliases = _aliases()
    cases = [
        ("La Granja VIP [T2] - [Gala - 088].mkv", "La Granja VIP", 2, 88),
        ("La Isla de Las Tentaciones [T11] - [Tentaciones Prive - 006].mkv",
         "La Isla de Las Tentaciones", 11, 6),
        ("Volverias Con Tu Ex 2 - [Gala - 090].mkv", "Volverias Con Tu Ex", 2, 90),
    ]
    for filename, title, season, episode in cases:
        item = identify("/videos/" + filename, aliases=aliases)
        assert (item.title, item.season, item.episode, item.collection_type) == (
            title, season, episode, "series"
        )
        assert item.status == "auto_candidate"

    no_season = identify(
        "/videos/Yo Si Me La Creo [2026] - [Gala - 001].mkv", aliases=aliases
    )
    assert no_season.title == "Yo Si Me La Creo"
    assert no_season.collection_type == "series"
    assert no_season.episode == 1
    assert no_season.season is None
    assert no_season.status == "review"


def test_reality_daily_filename_suggests_series_without_inventing_episode():
    filename = "Gran Hermano VIP [T9] [2026] - [Diario - 18-12-2026].mkv"
    model = OptionalTitleModel()
    suggestion = model.suggest(filename)
    assert suggestion is not None
    assert suggestion["title"] == "Gran Hermano VIP"
    assert suggestion["collection_type"] == "series"

    item = identify("/videos/" + filename, aliases=_aliases())
    assert item.title == "Gran Hermano VIP"
    assert item.collection_type == "series"
    assert item.season == 9
    assert item.episode is None
    assert item.status == "review"


def test_ao_ashi_accidental_season_alias_is_corrected():
    model = OptionalTitleModel()
    assert model.alias_details()[normalize_collection_name("Ao Ashi Season")] == (
        "Ao Ashi", "series"
    )
    assert model.suggest("Ao Ashi Season S02E01.mkv")["title"] == "Ao Ashi"


def test_learning_refreshes_other_pending_files_in_the_same_scan(tmp_path):
    db = Database(tmp_path / "learning-refresh.db")
    source = tmp_path / "input"
    source.mkdir()
    job = db.start_scan(str(source), str(tmp_path / "output"))

    with db.connect() as conn:
        media_ids = []
        for episode in (8, 9):
            name = f"Novela Ejemplo {episode:03d}Q2.mkv"
            (source / name).write_bytes(b'test-media')
            cursor = conn.execute(
                """INSERT INTO media_files(
                    scan_job_id, original_path, current_path, original_name,
                    extension, file_size, modified_utc, status
                ) VALUES(?,?,?,?,?,?,?,?)""",
                (job, str(source / name), str(source / name), name,
                 ".mkv", 10, "2026-12-25T00:00:00Z", "scanned"),
            )
            media_id = cursor.lastrowid
            media_ids.append(media_id)
            conn.execute(
                """INSERT INTO identification_results(
                    media_file_id, title_candidate, season_number, episode_number,
                    collection_type, matched_pattern, confidence, status, reasons
                ) VALUES(?,?,?,?,?,?,?,?,?)""",
                (media_id, None, None, None, "unknown", None, 0,
                 "review", "No se encontró un patrón explícito de episodio."),
            )
            conn.execute(
                "INSERT INTO review_items(media_file_id, reason) VALUES(?,?)",
                (media_id, "No se pudo identificar"),
            )

    first_review = db.list_pending_reviews()[0]
    db.resolve_review(
        first_review["review_id"],
        title="Novela Ejemplo",
        collection_type="novel",
        season=None,
        episode=8,
    )

    refreshed = refresh_pending_reviews(db, media_id=media_ids[0])
    assert refreshed == 1
    assert db.list_pending_reviews() == []
    with db.connect() as conn:
        result = conn.execute(
            """SELECT title_candidate, collection_type, episode_number, status
               FROM identification_results WHERE media_file_id=?""",
            (media_ids[1],),
        ).fetchone()
        review_status = conn.execute(
            "SELECT status FROM review_items WHERE media_file_id=?",
            (media_ids[1],),
        ).fetchone()["status"]
    assert tuple(result) == ("Novela Ejemplo", "novel", 9, "auto_candidate")
    assert review_status == "resolved"


def test_learned_anime_pattern_accepts_episode_without_season_and_provider_title(tmp_path):
    from mediarename.core.learned_patterns import build_pattern, apply_pattern
    # El nombre real del fansub no coincide literalmente con el título canónico.
    pattern = build_pattern(
        "#deeeemonssslayerrrssss-08 Sub Español Online gratis — JkAnime.mkv",
        "Demon Slayer", "series", None, 8,
        context_title="Demon Slayer",
        source_title="deeeemonssslayerrrssss",
    )
    assert pattern is not None
    result = apply_pattern(
        "#deeeemonssslayerrrssss-09 Sub Español Online gratis — JkAnime.mkv",
        [pattern], parent_name="Demon Slayer",
    )
    assert result is not None
    assert (result["title"], result["collection_type"], result["season"], result["episode"]) == (
        "Demon Slayer", "series", None, 9
    )


def test_learning_user_pasted_full_filename_creates_clean_alias(tmp_path):
    db = Database(tmp_path / "full-filename-alias.db")
    source = tmp_path / "input"
    source.mkdir()
    job = db.start_scan(str(source), str(tmp_path / "output"))
    filename = "deeeemonssslayerrrssss-08 Sub Español Online gratis — JkAnime.mkv"
    (source / filename).write_bytes(b'test-media')
    with db.connect() as conn:
        cursor = conn.execute(
            "INSERT INTO media_files(scan_job_id,original_path,current_path,original_name,extension,file_size,modified_utc,status) VALUES(?,?,?,?,?,?,?,?)",
            (job, str(source / filename), str(source / filename), filename, ".mkv", 1, "2026-12-27T00:00:00Z", "scanned"),
        )
        media_id = cursor.lastrowid
        conn.execute("INSERT INTO identification_results(media_file_id,title_candidate,season_number,episode_number,collection_type,matched_pattern,confidence,status,reasons) VALUES(?,?,?,?,?,?,?,?,?)",
                     (media_id, None, None, None, "unknown", None, 0, "review", "No identificado"))
        conn.execute("INSERT INTO review_items(media_file_id,reason) VALUES(?,?)", (media_id, "No identificado"))
    review = db.list_pending_reviews()[0]
    db.resolve_review(review["review_id"], title="Demon Slayer", collection_type="series", season=None, episode=8, save_alias=filename)
    aliases = OptionalTitleModel(db).alias_details()
    from mediarename.core.identification import normalize_collection_name, extract_title_candidate
    assert aliases[normalize_collection_name(extract_title_candidate(filename))] == ("Demon Slayer", "series")


def test_unknown_jkanime_title_gets_episode_and_series_type_without_guessing_season():
    item = identify(
        "/videos/Anime Nuevo Arco Especial 012 Sub Español Online gratis — JkAnime.mkv",
        aliases=_aliases(),
    )
    assert item.title == "Anime Nuevo Arco Especial"
    assert item.collection_type == "series"
    assert item.season is None
    assert item.episode == 12
    assert item.status == "review"


def test_unknown_jkanime_provider_title_detects_episode_but_stays_in_review(tmp_path):
    from mediarename.core.identification import identify
    path = tmp_path / "#UnknownAnimeTitle-12 Sub Español Online gratis — JkAnime.mkv"
    result = identify(str(path))
    assert result.episode == 12
    assert result.season is None
    assert result.collection_type == "series"
    assert result.status == "review"
    assert result.pattern == "anime_provider_episode"


def test_unknown_anime_provider_episode_number_after_provider_tag():
    item = identify("/videos/Unknown Anime Sub Español 12 JkAnime.mkv", aliases=_aliases())
    assert item.episode == 12
    assert item.season is None
    assert item.status == "review"


def test_provider_year_and_resolution_are_not_mistaken_for_episode_numbers():
    item = identify(
        "/videos/Anime Desconocido 2024 Sub Español Online gratis — JkAnime 1080p.mkv",
        aliases=_aliases(),
    )
    assert item.episode is None
    assert item.season is None
    assert item.status == "review"
