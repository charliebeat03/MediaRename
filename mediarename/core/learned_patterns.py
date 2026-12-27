"""Aprendizaje estructural de formatos de nombres confirmados manualmente.

No intenta adivinar títulos ni inventa números: aprende la posición de los
números respecto a marcadores y separadores de un ejemplo confirmado.
"""
from __future__ import annotations

import json
import re
import unicodedata
from pathlib import PureWindowsPath, Path


_TOKEN = re.compile(r"[^\W\d_]+|\d+|[^\w\s]", re.UNICODE)
_NOISE = {
    "mkv", "mp4", "avi", "mov", "wmv", "m4v", "mpeg", "mpg", "ts",
    "webm", "m2ts", "flv", "3gp", "ogv", "vob", "1080p", "720p",
    "480p", "2160p", "hd", "uhd", "web", "webrip", "webdl",
    "bluray", "brrip", "x264", "x265", "hevc", "aac", "ac3",
}


def _fold(value: str) -> str:
    value = unicodedata.normalize("NFKD", str(value or "").casefold())
    return "".join(char for char in value if not unicodedata.combining(char))


def _tokens(value: str) -> list[str]:
    path = PureWindowsPath(value) if "\\" in value else Path(value)
    stem = path.stem
    return [token.casefold() for token in _TOKEN.findall(stem)]


def build_pattern(filename: str, title: str, collection_type: str,
                  season: int | None, episode: int, context_title: str | None = None,
                  source_title: str | None = None) -> dict | None:
    """Crea una huella sin el título y asocia cada número a su significado."""
    if collection_type not in {"series", "novel"} or episode < 1:
        return None
    if season is not None and season < 0:
        return None

    # La forma del nombre que llega del proveedor puede ser distinta al título
    # canónico (fansub, arco, letras repetidas). Retiramos esa forma al crear
    # y aplicar la huella aprendida.
    pattern_title = source_title or title
    title_words = [word for word in re.findall(r"[^\W\d_]+", _fold(pattern_title), re.UNICODE)
                   if word]
    remaining_title = list(title_words)
    tokens = []
    numeric_values = []
    for token in _tokens(filename):
        folded = _fold(token)
        if folded in _NOISE:
            continue
        if folded.isalpha() and folded in remaining_title:
            remaining_title.remove(folded)
            continue
        if token.isdigit():
            tokens.append("#")
            numeric_values.append(int(token))
        else:
            tokens.append(folded)

    # Rechaza ejemplos donde no se pudo retirar el título: la huella quedaría
    # ligada accidentalmente a un nombre concreto y no generalizaría.
    if not numeric_values or len(numeric_values) > 4:
        return None
    title_in_filename = not remaining_title
    if remaining_title and _fold(context_title or "") != _fold(title):
        # Los nombres de fansub pueden deformar/repetir el título original.
        # Solo se permite ese caso si el episodio y temporada fueron asignados
        # de forma inequívoca y el título confirmado se valida en la carpeta.
        if not source_title or not context_title or _fold(context_title) != _fold(title):
            return None
        title_in_filename = False

    episode_positions = [i for i, value in enumerate(numeric_values) if value == episode]
    season_positions = ([i for i, value in enumerate(numeric_values) if value == season]
                        if season is not None else [])
    if not episode_positions:
        return None
    # Si temporada y episodio tienen el mismo valor, solo se acepta cuando
    # existe una única asignación inequívoca por orden y tipo.
    if season is not None and season == episode:
        return None
    if len(episode_positions) != 1:
        return None
    episode_index = episode_positions[0]
    season_index = None
    if season is not None:
        if len(season_positions) != 1 or season_positions[0] == episode_index:
            return None
        season_index = season_positions[0]

    return {
        "signature": " ".join(tokens),
        "number_count": len(numeric_values),
        "episode_index": episode_index,
        "season_index": season_index,
        "collection_type": collection_type,
        "title": title,
        "title_in_filename": title_in_filename,
        "source_title": pattern_title,
        "season": season,
        "example": Path(filename).name,
    }


def apply_pattern(filename: str, patterns: list[dict], parent_name: str | None = None) -> dict | None:
    """Aplica huellas exactas ignorando el título que cambia entre colecciones."""
    candidates = []
    for item in patterns:
        title_words = [word for word in re.findall(r"[^\W\d_]+", _fold(item.get("source_title") or item.get("title", "")), re.UNICODE)
                       if word]
        remaining_title = list(title_words)
        signature_tokens = []
        numbers = []
        for token in _tokens(filename):
            folded = _fold(token)
            if folded in _NOISE:
                continue
            if folded.isalpha() and folded in remaining_title:
                remaining_title.remove(folded)
                continue
            if token.isdigit():
                signature_tokens.append("#")
                numbers.append(int(token))
            else:
                signature_tokens.append(folded)
        signature = " ".join(signature_tokens)
        if remaining_title and _fold(parent_name or "") != _fold(item.get("title", "")):
            # Pattern learned from a distorted provider/fansub alias. Restrict
            # to the confirmed collection folder to prevent cross-series matches.
            if not item.get("source_title") or not parent_name or _fold(parent_name) != _fold(item.get("title", "")):
                continue
        if item.get("signature") == signature and int(item.get("number_count", -1)) == len(numbers):
            candidates.append((item, numbers))

    if not candidates:
        return None
    mappings = {
        (item.get("collection_type"), item.get("episode_index"), item.get("season_index"),
         item.get("title"))
        for item, _ in candidates
    }
    # Si la misma huella tiene asignaciones distintas, no se aplica.
    if len(mappings) != 1:
        return None

    kind, episode_index, season_index, title = next(iter(mappings))
    numbers = candidates[0][1]
    try:
        episode = numbers[int(episode_index)]
        season = numbers[int(season_index)] if season_index is not None else None
    except (IndexError, TypeError, ValueError):
        return None
    if episode < 1 or (season is not None and season < 0):
        return None
    return {
        "title": title,
        "collection_type": kind,
        "season": season,
        "episode": episode,
        "pattern": "learned_pattern",
        "confidence": 94,
        "signature": candidates[0][0]["signature"],
    }


def encode_pattern(pattern: dict) -> str:
    return json.dumps(pattern, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def decode_pattern(value: str) -> dict | None:
    try:
        item = json.loads(value)
    except (TypeError, ValueError):
        return None
    required = {"signature", "number_count", "episode_index", "collection_type", "title"}
    return item if isinstance(item, dict) and required.issubset(item) else None
