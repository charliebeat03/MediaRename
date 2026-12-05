"""Matriz final de regresión para formatos y distractores de identificación."""

import pytest

from mediarename.core.identification import identify


@pytest.mark.parametrize(
    ("filename", "season", "episode"),
    [
        ("SUITS 04T7.mkv", 7, 4),
        ("Banshee T3 006.mkv", 3, 6),
        ("Banshee 3-005.mkv", 3, 5),
        ("Banshee Season 3 Episode 6.mkv", 3, 6),
        ("Banshee Temporada 3 Capítulo 006.mkv", 3, 6),
        ("Banshee Session 3 006.mkv", 3, 6),
        ("Banshee Su3 006.mkv", 3, 6),
        ("Banshee 3x006.mkv", 3, 6),
    ],
)
def test_documented_series_formats_remain_identifiable(filename, season, episode):
    result = identify(filename)
    assert result.season == season
    assert result.episode == episode
    assert result.collection_type == "series"
    assert result.status == "auto_candidate"


@pytest.mark.parametrize(
    "qualifier",
    [
        "Volume 2",
        "Vol. 2",
        "Tomo 2",
        "Parte 2",
        "Part 2",
        "Libro 2",
        "Book 2",
    ],
)
def test_volume_and_part_qualifiers_alone_never_become_episode_or_season(qualifier):
    result = identify(f"Una Historia {qualifier}.mkv")
    assert result.season is None
    assert result.episode is None
    assert result.status == "review"


def test_release_and_quality_metadata_do_not_replace_explicit_episode_marker():
    result = identify(
        "Banshee 2024 1080p WEB-DL x265 HEVC AAC S03E06.mkv"
    )
    assert result.title == "Banshee 2024"
    assert result.season == 3
    assert result.episode == 6
    assert result.collection_type == "series"
    assert result.status == "auto_candidate"


@pytest.mark.parametrize(
    "filename",
    [
        "Banshee S03E06 1x07.mkv",
        "Banshee T3 006 Episode 007.mkv",
    ],
)
def test_conflicting_episode_evidence_always_requires_manual_review(filename):
    result = identify(filename)
    assert result.status == "review"
    assert result.confidence < 90
    assert any("contradictorios" in reason for reason in result.reasons)


def test_bare_year_and_release_numbers_are_not_episode_evidence():
    for filename in (
        "1899.mkv",
        "Banshee 2024.mkv",
        "Banshee 1080p x265.mkv",
        "Banshee Volume 2 2024.mkv",
    ):
        result = identify(filename)
        assert result.season is None
        assert result.episode is None
        assert result.status == "review"
