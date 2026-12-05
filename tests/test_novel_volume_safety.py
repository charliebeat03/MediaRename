import pytest

from mediarename.core.identification import identify


@pytest.mark.parametrize(
    "filename",
    [
        "Amor Negro Volumen 2.mp4",
        "Amor Negro Vol. 2.mp4",
        "Amor Negro Tomo 3.mp4",
        "Amor Negro Parte 4.mp4",
        "Amor Negro Libro 2.mp4",
        "Amor Negro Volume 5.mp4",
        "Amor Negro Book 6.mp4",
        "Amor Negro Part 7.mp4",
    ],
)
def test_novel_volume_part_tome_or_book_number_is_not_a_chapter(filename):
    result = identify(f"/tmp/{filename}")

    assert result.episode is None
    assert result.season is None
    assert result.status == "review"


@pytest.mark.parametrize(
    ("filename", "expected_chapter"),
    [
        ("Amor Negro Volumen 2 Capitulo 003.mp4", 3),
        ("Amor Negro Tomo 4 Cap 015.mp4", 15),
        ("Amor Negro Parte 2 Episodio 007.mp4", 7),
        ("Amor Negro Libro 3 Chapter 021.mp4", 21),
    ],
)
def test_explicit_chapter_marker_wins_without_using_volume_number_as_chapter(
    filename, expected_chapter
):
    result = identify(f"/tmp/{filename}")

    assert result.title == "Amor Negro"
    assert result.episode == expected_chapter
    assert result.season is None
    # A chapter marker alone does not prove whether this is a novel or series.
    # Keep it in review until a confirmed alias or user correction establishes type.
    assert result.collection_type == "unknown"
    assert result.status == "review"


@pytest.mark.parametrize(
    "filename",
    [
        "Volumen 2 - Amor Negro.mp4",
        "Tomo 3 - Amor Negro.mp4",
        "Parte 4 - Amor Negro.mp4",
        "Libro 5 - Amor Negro.mp4",
    ],
)
def test_leading_volume_qualifier_does_not_become_episode_or_season(filename):
    result = identify(f"/tmp/{filename}")

    assert result.episode is None
    assert result.season is None
    assert result.status == "review"


def test_canonical_novel_chapter_stays_bound_to_matching_parent_folder(tmp_path):
    result = identify(
        str(tmp_path / "003-Amor Negro.mp4"),
        parent_name="Amor Negro",
    )

    assert result.collection_type == "novel"
    assert result.title == "Amor Negro"
    assert result.episode == 3
    assert result.season is None
    assert result.status == "auto_candidate"



def test_confirmed_novel_alias_survives_volume_qualifier_and_classifies_chapter():
    result = identify(
        "/tmp/Amor Negro Libro 3 Chapter 021.mp4",
        aliases={"amor negro": ("Amor Negro", "novel")},
    )

    assert result.title == "Amor Negro"
    assert result.episode == 21
    assert result.season is None
    assert result.collection_type == "novel"
    assert result.status == "auto_candidate"
