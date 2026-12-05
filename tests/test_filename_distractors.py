"""Simulación masiva de números distractores; usa nombres y archivos sintéticos."""
from mediarename.core.identification import identify


def test_thousands_of_explicit_episode_names_ignore_trailing_numeric_distractors():
    titles = ("Banshee", "Suits", "Dark", "1899", "Breaking Bad", "Stranger Things")
    formats = (
        lambda title, season, episode: f"{title} S{season:02d}E{episode:03d}",
        lambda title, season, episode: f"{title} T{season:02d}E{episode:03d}",
        lambda title, season, episode: f"{title} {season}x{episode:03d}",
        lambda title, season, episode: f"{title} Temporada {season} Capítulo {episode:03d}",
        lambda title, season, episode: f"{title} Cap {episode:03d} T{season:02d}",
    )
    distractors = (
        "[2024] Vol 2 Part 3 Disc 1 Tome 4 Edition 5 1080p WEB-DL x265",
        "(2021) Volume 12 Part 2 BluRay 720p x264",
        "2023 Disc 2 Edition 7 WEBRip 2160p HEVC",
        "Vol. 3 - Part 4 - 2020 - 10bit AAC",
    )
    checked = 0
    for title in titles:
        for formatter in formats:
            for index in range(100):
                season = index % 8 + 1
                episode = index % 40 + 1
                suffix = distractors[index % len(distractors)]
                filename = f"{formatter(title, season, episode)} {suffix}.mkv"
                result = identify(f"/synthetic/{filename}")
                assert result.title == title, (filename, result)
                assert result.season == season, (filename, result)
                assert result.episode == episode, (filename, result)
                assert result.collection_type == "series", (filename, result)
                assert result.status == "auto_candidate", (filename, result)
                checked += 1
    assert checked == 3000


def test_conflicting_explicit_episode_markers_are_never_auto_accepted():
    cases = (
        "Banshee S03E006 S04E007.mkv",
        "Suits T02E010 3x011.mkv",
        "Dark Temporada 1 Capítulo 2 Season 2 Episode 3.mkv",
    )
    for filename in cases:
        result = identify(f"/synthetic/{filename}")
        assert result.status == "review", (filename, result)
        assert result.confidence < 90, (filename, result)


def test_numbers_without_explicit_episode_marker_remain_unidentified():
    cases = (
        "Banshee 2024 Vol 2 Part 3 Disc 1.mkv",
        "Suits 2023 Edition 4 Tome 2.mkv",
        "Dark 1899 2020 1080p.mkv",
    )
    for filename in cases:
        result = identify(f"/synthetic/{filename}")
        assert result.status == "review", (filename, result)
        assert result.episode is None, (filename, result)
