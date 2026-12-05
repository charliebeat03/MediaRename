from mediarename.core.identification import identify

def test_sxxexx_series():
    item = identify(r'C:\Videos\La.Casa.de.Papel.S01E03.1080p.WEB-DL.mkv')
    assert item.title == 'La Casa de Papel'
    assert item.season == 1 and item.episode == 3
    assert item.collection_type == 'series'
    assert item.confidence >= 90
    assert item.status == 'auto_candidate'

def test_nx_n_pattern():
    item = identify('/tmp/La Casa de Papel 1x03.mkv')
    assert item.season == 1 and item.episode == 3
    assert item.collection_type == 'series'

def test_novel_qualifier_is_preserved():
    item = identify('/tmp/Amor Negro (Corea) Capitulo 003.mp4')
    assert item.title == 'Amor Negro (Corea)'
    assert item.episode == 3
    assert item.collection_type == 'unknown'
    assert item.status == 'review'

def test_bare_number_is_not_episode():
    item = identify('/tmp/Una novela 03.mp4')
    assert item.episode is None
    assert item.status == 'review'

def test_e_number_requires_review():
    item = identify('/tmp/La Casa E03.mkv')
    assert item.episode == 3
    assert item.confidence < 90
    assert item.status == 'review'

def test_t1e03_series():
    item = identify('/tmp/Serie T1E03.mkv')
    assert item.title == 'Serie'
    assert item.season == 1 and item.episode == 3
    assert item.collection_type == 'series'

def test_season_episode_words():
    item = identify('/tmp/Serie Temporada 1 Capítulo 03.mp4')
    assert item.title == 'Serie'
    assert item.season == 1 and item.episode == 3
    assert item.status == 'auto_candidate'

def test_episode_label_is_review_without_season_context():
    item = identify('/tmp/Juan Pela (turca) Episode 03.mp4')
    assert item.title == 'Juan Pela (turca)'
    assert item.episode == 3
    assert item.status == 'review'


def test_conflicting_episode_markers_force_manual_review():
    item = identify('/tmp/Serie S01E03 1x04.mkv')
    assert item.season == 1 and item.episode == 3
    assert item.confidence < 70
    assert item.status == 'review'
    assert any('contradictorios' in reason for reason in item.reasons)


def test_specific_season_episode_pattern_is_not_confused_by_nested_episode_marker():
    item = identify('/tmp/Serie Season 1 Episode 03.mkv')
    assert item.season == 1 and item.episode == 3
    assert item.status == 'auto_candidate'


def test_parent_folder_supplies_missing_title_but_requires_review(tmp_path):
    from mediarename.core.identification import identify
    path = tmp_path / 'La Casa de Papel' / 'S01E04.mkv'
    result = identify(str(path), parent_name='La Casa de Papel T1')
    assert result.title == 'La Casa de Papel'
    assert result.season == 1
    assert result.episode == 4
    assert result.status == 'review'
    assert result.confidence < 90


def test_explicit_filename_title_conflicting_with_parent_is_not_overwritten(tmp_path):
    from mediarename.core.identification import identify
    path = tmp_path / 'La Casa de Papel Corea S01E04.mkv'
    result = identify(str(path), parent_name='La Casa de Papel T1')
    assert result.title == 'La Casa de Papel Corea'
    assert result.status == 'review'
    assert result.confidence <= 69
    assert any('contradice' in reason for reason in result.reasons)


def test_confirmed_alias_is_exact_and_preserves_qualifiers(tmp_path):
    from mediarename.core.identification import identify
    path = tmp_path / 'LCP S01E03.mkv'
    result = identify(str(path), aliases={'lcp': 'La Casa de Papel'})
    assert result.title == 'La Casa de Papel'
    assert any('alias confirmado' in reason for reason in result.reasons)
    other = identify(str(tmp_path / 'LCP Corea S01E03.mkv'), aliases={'lcp': 'La Casa de Papel'})
    assert other.title == 'LCP Corea'


def test_sibling_consensus_supplies_title_only_as_review_evidence(tmp_path):
    from mediarename.core.identification import identify
    path = tmp_path / 'Episode 04.mkv'
    result = identify(str(path), sibling_titles=('Novela X', 'Novela X', 'Otro título'))
    assert result.title == 'Novela X'
    assert result.episode == 4
    assert result.status == 'review'
    assert result.confidence < 90


def test_confirmed_novel_alias_can_classify_chapter_pattern():
    from mediarename.core.identification import identify
    result = identify('/tmp/Amor Negro Capitulo 003.mp4',
                      aliases={'amor negro': ('Amor Negro', 'novel')})
    assert result.title == 'Amor Negro'
    assert result.collection_type == 'novel'
    assert result.status == 'auto_candidate'
    assert result.episode == 3


def test_chapter_then_season_suffix_format():
    item = identify('/tmp/Banshee CAP 3 T3.mkv')
    assert item.title == 'Banshee'
    assert item.episode == 3 and item.season == 3
    assert item.collection_type == 'series'
    assert item.status == 'auto_candidate'


def test_season_prefix_then_chapter_format():
    item = identify('/tmp/Banshee T3 CAP 03.mkv')
    assert item.title == 'Banshee'
    assert item.episode == 3 and item.season == 3
    assert item.collection_type == 'series'


def test_hd_and_full_hd_are_noise_not_part_of_collection_title():
    normal = identify('/tmp/Banshee T3 CAP 01.mkv')
    hd = identify('/tmp/Banshee HD T3 CAP 02.mkv')
    full_hd = identify('/tmp/Banshee Full.HD T3 CAP 03.mkv')
    assert normal.title == hd.title == full_hd.title == 'Banshee'
    assert (hd.season, hd.episode) == (3, 2)
    assert (full_hd.season, full_hd.episode) == (3, 3)


def test_embedded_title_model_works_without_external_model_files(tmp_path):
    from mediarename.core.title_model import OptionalTitleModel
    model = OptionalTitleModel(model_dir=tmp_path / 'modelo_inexistente')
    assert model.enabled is True
    suggestion = model.suggest('Banshee T3 CAP 01')
    assert suggestion is not None
    assert suggestion['title'] == 'Banshee'
    assert suggestion['collection_type'] == 'series'




def test_already_organized_series_filename_is_recognized_without_review():
    item = identify('/tmp/03-La Casa de Papel T1.mkv')
    assert item.title == 'La Casa de Papel'
    assert item.season == 1 and item.episode == 3
    assert item.collection_type == 'series'
    assert item.pattern == 'canonical_series'
    assert item.status == 'auto_candidate'


def test_fake_intermediate_video_extension_is_ignored_during_identification():
    item = identify('/tmp/La Casa de Papel S01E03.TS.avi')
    assert item.title == 'La Casa de Papel'
    assert item.season == 1 and item.episode == 3
    assert item.pattern == 'SxxExx'
    assert item.status == 'auto_candidate'


def test_canonical_novel_filename_is_recognized_only_when_it_matches_parent_folder(tmp_path):
    from mediarename.core.identification import identify
    valid = identify(str(tmp_path / '003-Amor Negro (Corea).mp4'), parent_name='Amor Negro (Corea)')
    assert valid.collection_type == 'novel'
    assert valid.title == 'Amor Negro (Corea)'
    assert valid.episode == 3
    assert valid.pattern == 'canonical_novel'

    ambiguous = identify(str(tmp_path / '003-Otra Cosa.mp4'), parent_name='Amor Negro (Corea)')
    assert ambiguous.pattern != 'canonical_novel'


def test_zero_padded_episode_prefix_is_removed_without_corrupting_numeric_title():
    prefixed = identify('/tmp/009 banshee 3x09.mkv')
    assert prefixed.title == 'Banshee'
    assert prefixed.season == 3 and prefixed.episode == 9
    numeric_title = identify('/tmp/1899 S01E01.mkv')
    assert numeric_title.title == '1899'
    assert numeric_title.season == 1 and numeric_title.episode == 1


def test_zero_episode_number_requires_manual_review():
    item = identify('/tmp/Banshee S03E00.mkv')
    assert item.episode == 0
    assert item.status == 'review'
    assert item.confidence < 90
    assert any('mayor que cero' in reason for reason in item.reasons)


def test_canonical_series_zero_episode_requires_review():
    item = identify('/tmp/00-Show T1.mkv')
    assert item.pattern == 'canonical_series'
    assert item.episode == 0
    assert item.status == 'review'


def test_canonical_novel_zero_chapter_requires_review(tmp_path):
    item = identify(str(tmp_path / '000-Amor Negro.mp4'), parent_name='Amor Negro')
    assert item.pattern == 'canonical_novel'
    assert item.episode == 0
    assert item.status == 'review'


def test_canonical_series_applies_confirmed_alias():
    item = identify('/tmp/03-LCP T1.mkv', aliases={'lcp': ('La Casa de Papel', 'series')})
    assert item.title == 'La Casa de Papel'
    assert item.collection_type == 'series'
    assert item.status == 'auto_candidate'


def test_canonical_series_rejects_alias_confirmed_as_novel():
    item = identify('/tmp/03-LCP T1.mkv', aliases={'lcp': ('Love Crime Passion', 'novel')})
    assert item.status == 'review'
    assert item.collection_type == 'unknown'


def test_explicit_series_marker_rejects_alias_confirmed_as_novel():
    item = identify('/tmp/LCP S01E03.mkv', aliases={'lcp': ('Love Crime Passion', 'novel')})
    assert item.status == 'review'
    assert item.collection_type == 'unknown'
    assert item.confidence < 90
    assert any('contradice el patrón' in reason for reason in item.reasons)


def test_nx_n_accepts_zero_padded_and_short_episode_numbers_in_any_case():
    for filename, expected_episode in [
        ("Banshee 3x009.mkv", 9),
        ("banshee 3x6.mkv", 6),
        ("BANSHEE 03X0006.mkv", 6),
        ("3x009 BANSHEE.mkv", 9),
        ("009 banshee 3x009.mkv", 9),
    ]:
        item = identify("/tmp/" + filename)
        assert item.title == "Banshee"
        assert item.season == 3
        assert item.episode == expected_episode
        assert item.collection_type == "series"
        assert item.status == "auto_candidate"


def test_season_and_chapter_labels_can_be_separated_by_title():
    for filename, expected_episode in [
        ("CAP 009 - banshee - T03.mkv", 9),
        ("Banshee CAP 6 T3.mkv", 6),
        ("T03 - CAP 0009 - BANSHEE.mkv", 9),
    ]:
        item = identify("/tmp/" + filename)
        assert item.title == "Banshee"
        assert item.season == 3
        assert item.episode == expected_episode
        assert item.collection_type == "series"
        assert item.status == "auto_candidate"


def test_all_lowercase_or_uppercase_titles_get_normalized_display_case():
    lower = identify("/tmp/suits 1x02.mkv")
    upper = identify("/tmp/SUITS 1x03.mkv")
    assert lower.title == upper.title == "Suits"
    spanish_lower = identify("/tmp/la casa de papel 1x02.mkv")
    assert spanish_lower.title == "La casa de papel"


def test_committed_compact_provider_formats_are_recognized():
    cases = [
        ("SUITS 04T7.mkv", "Suits", 7, 4),
        ("Banshee T3 006.mkv", "Banshee", 3, 6),
        ("Banshee 3-005.mkv", "Banshee", 3, 5),
    ]
    for filename, title, season, episode in cases:
        item = identify("/tmp/" + filename)
        assert item.title == title
        assert item.season == season
        assert item.episode == episode
        assert item.collection_type == "series"
        assert item.status == "auto_candidate"


def test_session_and_spanish_season_episode_marker_variants():
    cases = [
        ("Show Session 2 Episode 07.mkv", 2, 7),
        ("Show Su 2 Cap 08.mkv", 2, 8),
        ("Show Season 2 Chapter 09.mkv", 2, 9),
        ("Show Temporada 2 Episodio 10.mkv", 2, 10),
    ]
    for filename, season, episode in cases:
        item = identify("/tmp/" + filename)
        assert item.title == "Show"
        assert item.season == season
        assert item.episode == episode
        assert item.collection_type == "series"
        assert item.status == "auto_candidate"


def test_volume_part_book_and_tomo_numbers_never_become_episodes():
    for qualifier in ("Volume 2", "Vol. 3", "Tomo 4", "Parte 5", "Part 6", "Libro 7", "Book 8"):
        item = identify("/tmp/Obra " + qualifier + ".mkv")
        assert item.episode is None
        assert item.season is None
        assert item.status == "review"
