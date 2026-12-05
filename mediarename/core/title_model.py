"""Modelo adaptativo local para sugerir títulos de series y novelas.
No necesita Internet ni bibliotecas de ML. Aprende de las correcciones guardadas
en SQLite. Sus resultados son sugerencias y nunca autorizan movimientos.
"""
from __future__ import annotations
import re
import unicodedata
from difflib import SequenceMatcher
from pathlib import Path
from mediarename.core.identification import extract_title_candidate
from mediarename.core.learned_patterns import apply_pattern, decode_pattern

_SEED = (
    ("Banshee", "series", ("banshee",)),
    ("Breaking Bad", "series", ("breaking bad", "breakingbad")),
    ("Game of Thrones", "series", ("game of thrones", "got")),
    ("The Walking Dead", "series", ("the walking dead", "walking dead", "twd")),
    ("Stranger Things", "series", ("stranger things",)),
    ("Dark", "series", ("dark",)),
    ("1899", "series", ("1899",)),
    ("La casa de papel", "series", ("la casa de papel", "money heist")),
    ("Yo soy Betty, la fea", "novel", ("yo soy betty la fea", "betty la fea")),
    ("Pasión de gavilanes", "novel", ("pasion de gavilanes",)),
    ("La reina del flow", "novel", ("la reina del flow",)),
    ("Café con aroma de mujer", "novel", ("cafe con aroma de mujer",)),
)

def _plain(value: str) -> str:
    value = unicodedata.normalize("NFKD", str(value or ""))
    value = "".join(char for char in value if not unicodedata.combining(char))
    return re.sub(r"[^a-z0-9]+", " ", value.casefold()).strip()

class OptionalTitleModel:
    """Clasificador ligero de similitud con aprendizaje incremental local."""
    def __init__(self, database=None, model_dir: str | Path | None = None):
        self.model_dir = Path(model_dir) if model_dir else None
        self.database = database
        self.enabled = True
        self.error = None
        self.examples: list[tuple[str, str, str]] = []
        self.learned_patterns: list[dict] = []
        for title, kind, aliases in _SEED:
            for alias in (title, *aliases):
                self._add(alias, title, kind)
        self._load_local_learning()

    def _add(self, alias: str, title: str, kind: str):
        alias_key = _plain(alias)
        title = str(title or "").strip()
        if alias_key and title and kind in {"series", "novel"}:
            record = (alias_key, title, kind)
            if record not in self.examples:
                self.examples.append(record)

    def _load_local_learning(self):
        if self.database is None:
            return
        try:
            with self.database.connect() as db:
                rows = db.execute(
                    """SELECT a.alias, c.title, c.collection_type
                       FROM aliases a JOIN collections c ON c.id=a.collection_id
                       WHERE c.collection_type IN ('series','novel')"""
                ).fetchall()
                for row in rows:
                    self._add(row["alias"], row["title"], row["collection_type"])
                    self._add(row["title"], row["title"], row["collection_type"])
                # Toda colección identificada previamente es también un ejemplo
                # canónico, aunque el usuario no haya creado un alias explícito.
                collections = db.execute(
                    """SELECT title, collection_type FROM collections
                       WHERE collection_type IN ('series','novel')"""
                ).fetchall()
                for row in collections:
                    self._add(row["title"], row["title"], row["collection_type"])
                learned = db.execute(
                    """SELECT rule_value FROM learned_rules
                       WHERE rule_type='manual_confirmation' ORDER BY id"""
                ).fetchall()
                pattern_rows = db.execute(
                    """SELECT rule_value FROM learned_rules
                       WHERE rule_type='filename_pattern' ORDER BY id"""
                ).fetchall()
                for row in pattern_rows:
                    pattern = decode_pattern(row["rule_value"])
                    if pattern:
                        self.learned_patterns.append(pattern)
                for row in learned:
                    value = str(row["rule_value"] or "")
                    match = re.match(r"^(.*?)\s*=>\s*(.*?)\s*\[(series|novel)\]\s*$", value)
                    if match:
                        original, title, kind = match.groups()
                        self._add(self._query(original), title, kind)
                        self._add(title, title, kind)
        except Exception as exc:
            self.error = str(exc)

    @staticmethod
    def _query(value: str) -> str:
        # Comparte la extracción tolerante del identificador principal:
        # funciona con rutas Windows y marcadores antes o después del título.
        return _plain(extract_title_candidate(str(value)))

    def identify_from_learned_pattern(self, filename: str, title: str | None = None):
        """Recupera temporada/capítulo de un patrón confirmado previamente.

        La huella debe coincidir exactamente y el título debe estar confirmado
        por el modelo de alias o por la carpeta padre.
        """
        result = apply_pattern(filename, self.learned_patterns)
        if not result:
            return None
        if title and _plain(title) == _plain(result["title"]):
            return result
        suggestion = self.suggest(filename)
        if suggestion and _plain(suggestion["title"]) == _plain(result["title"]) \
                and suggestion["score"] >= 0.72 and suggestion["margin"] >= 0.08:
            return result
        return None

    @staticmethod
    def _similarity(left: str, right: str) -> float:
        if not left or not right:
            return 0.0
        if left == right:
            return 1.0
        sequence = SequenceMatcher(None, left, right).ratio()
        left_tokens, right_tokens = set(left.split()), set(right.split())
        token = len(left_tokens & right_tokens) / len(left_tokens | right_tokens) if left_tokens | right_tokens else 0.0
        def grams(value: str):
            padded = "  " + value + "  "
            return {padded[i:i + 3] for i in range(max(0, len(padded) - 2))}
        a, b = grams(left), grams(right)
        ngram = len(a & b) / len(a | b) if a | b else 0.0
        return 0.45 * sequence + 0.25 * token + 0.30 * ngram

    def suggest(self, filename: str):
        query = self._query(filename)
        if len(query) < 2:
            return None
        ranked: dict[tuple[str, str], float] = {}
        for alias, title, kind in self.examples:
            score = self._similarity(query, alias)
            key = (title, kind)
            ranked[key] = max(score, ranked.get(key, 0.0))
        if not ranked:
            return None
        best = sorted(ranked.items(), key=lambda item: item[1], reverse=True)
        (title, kind), score = best[0]
        margin = score - (best[1][1] if len(best) > 1 else 0.0)
        if score < 0.48:
            return None
        return {"title": title, "collection_type": kind, "score": score,
                "margin": margin, "identity_key": _plain(title)}
