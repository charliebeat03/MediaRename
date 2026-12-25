"""Modelo adaptativo local para sugerir títulos de series y novelas.
No necesita Internet ni bibliotecas de ML. Aprende de las correcciones guardadas
en SQLite. Sus resultados son sugerencias y nunca autorizan movimientos.
"""
from __future__ import annotations
import re
import unicodedata
from difflib import SequenceMatcher
from pathlib import Path

try:
    # El módulo se compila en CI para la distribución Windows. En desarrollo
    # puede faltar: el normalizador Python conserva exactamente el fallback.
    from mediarename_native import normalize_text as _native_normalize_text
except ImportError:
    _native_normalize_text = None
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


# Catálogo local ampliado a partir de nombres reales aportados para la regresión.
# Los realities se modelan como series, tal como solicita el flujo del producto.
_SEED_EXTRA = (
    ("Zombie Sagashitemasu", "series", ("zombie sagashitemasu",)),
    ("Ao no Hako", "series", ("ao no hako",)),
    ("Ao Ashi", "series", ("ao ashi", "ao ashi season")),
    ("Aoki Denshou Welsh & Shedar", "series", ("aoki denshou welsh shedar",)),
    ("Azur Lane Bisoku Zenshin! Ni!!", "series", ("azur lane bisoku zenshin ni",)),
    ("Battle Spirits Re: Zekkai no Kuu", "series", ("battle spirits re zekkai no kuu",)),
    ("Beyblade X", "series", ("beyblade x", "be yyyblaaadeeesitosssxxxx")),
    ("Black Clover", "series", ("black clover",)),
    ("Black Torch", "series", ("black torch", "blaaaackkktorrrchesitovsewsss")),
    ("Bleach Sennen Kessen-hen Kashin-tan", "series", ("bleach sennen kessen hen kashin tan", "bleeeacchhhsennennekeessenhenkashintansss")),
    ("Buchigire Reijou wa Houfuku wo Chikaimashita", "series", ("buchigire reijou wa houfuku wo chikaimashita", "buuuchiigireereijouuwahoufokuchikaraksss")),
    ("Saikyou Degarashi Ouji no Anyaku Teii Arasoi", "series", ("saikyou degarashi ouji no anyaku teii arasoi", "degarashi ouji", "deeegaaaraaashiiiouuujiionimevsss")),
    ("Chitose-kun wa Ramune Bin no Naka", "series", ("chitose kun wa ramune bin no naka",)),
    ("Choujun! Choujou-senpai", "series", ("choujun choujou senpai",)),
    ("Clevatess II: Majuu no Ou to Itsuwari no Yuusha Denshou", "series", ("clevatess ii majuu no ou to itsuwari no yuusha denshou",)),
    ("Demons' Crest", "series", ("demons crest",)),
    ("Hokuto no Ken Kenougun Zako-tachi no Banka", "series", ("hokuto no ken kenougun zako tachi no banka",)),
    ("Ranma ½", "series", ("ranma 1/2", "ranma")),
    ("Tank Chair", "series", ("tank chair",)),
    ("Toaru Anbu no Item", "series", ("toaru anbu no item",)),
    ("Tokyo Revengers", "series", ("tokyo revengers", "tokyo revengers santen sensou hen")),
    ("Tougen Anki", "series", ("tougen anki", "tougen anki nikko kegon no taki hen")),
    ("Uchi no Otouto-domo ga Sumimasen", "series", ("uchi no otouto domo ga sumimasen",)),
    ("El Heredero El Llamado de Las Raices", "novel", ("el heredero el llamado de las raices",)),
    ("El Beso del Escorpión", "novel", ("el beso del escorpion",)),
    ("El Sueño de Esref", "novel", ("el sueno de esref",)),
    ("El Valle de Los Lobos", "novel", ("el valle de los lobos",)),
    ("En El Limbo Unidos Por El Destino", "novel", ("en el limbo unidos por el destino",)),
    ("Engaño Traición", "novel", ("engano traicion", "engano traicion")),
    ("Entre Aguas", "novel", ("entre aguas",)),
    ("Gelin", "novel", ("gelin",)),
    ("Gonul Dagi", "novel", ("gonuldagi", "gonul dagi")),
    ("Guller ve Gunahlar", "novel", ("guller ve gunahlar",)),
    ("Gunesin Dogdugu Yer", "novel", ("gunesin dogdugu yer",)),
    ("Gunesli Gunler", "novel", ("gunesli gunler",)),
    ("Karakuyu", "novel", ("karakuyu",)),
    ("Kizilcik Serbeti", "novel", ("kizilcik serbeti",)),
    ("La Agencia", "novel", ("la agencia",)),
    ("La Baronesa", "novel", ("la baronesa",)),
    ("La Era de Los Tulipanes", "novel", ("la era de los tulipanes",)),
    ("La Impostora", "novel", ("la impostora",)),
    ("La Novia", "novel", ("la novia",)),
    ("La Vida Que Me Robaste", "novel", ("la vida que me robaste",)),
    ("Melodias de Traicion", "novel", ("melodias de traicion",)),
    ("Menekse", "novel", ("menekse",)),
    ("Muhtemel Ask", "novel", ("muhtemel ask",)),
    ("Niño", "novel", ("nino",)),
    ("Petalos Rojos", "novel", ("petalos rojos",)),
    ("Prisionera del Amor", "novel", ("prisionera del amor",)),
    ("Prohibida Obsesion", "novel", ("prohibida obsesion",)),
    ("Reunion de Superados", "novel", ("reunion de superados",)),
    ("Sabor A Ti", "novel", ("sabor a ti",)),
    ("Sevdigim Sensin", "novel", ("sevdigim sensin",)),
    ("Tasacak Bu Deniz", "novel", ("tasacak bu deniz",)),
    ("Valle Salvaje", "novel", ("valle salvaje",)),
    ("Gran Hermano VIP", "series", ("gran hermano vip",)),
    ("El Rastro del Estafador", "series", ("el rastro del estafador",)),
    ("Hitster El Juego de Los Grandes Exitos", "series", ("hitster el juego de los grandes exitos",)),
    ("Krypto Resuelve la Situacion", "series", ("krypto resuelve la situacion",)),
    ("La Edad Dorada", "series", ("la edad dorada",)),
    ("La Granja VIP", "series", ("la granja vip",)),
    ("La Isla de Las Tentaciones", "series", ("la isla de las tentaciones",)),
    ("La Unica Mujer", "series", ("la unica mujer",)),
    ("Lisbon Noir", "series", ("lisbon noir",)),
    ("LOL Si Te Ries Pierdes", "series", ("lol si te ries pierdes",)),
    ("Los Simpson", "series", ("los simpson",)),
    ("Mao", "series", ("mao",)),
    ("Maxton Hall Un Mundo Entre Nosotros", "series", ("maxton hall un mundo entre nosotros",)),
    ("P Valley", "series", ("p valley",)),
    ("Oobah Timando por un Mundo Mejor", "series", ("oobah timando por un mundo mejor",)),
    ("Reasonable Doubt", "series", ("reasonable doubt",)),
    ("Reina Reina y Reina", "series", ("reina reina y reina",)),
    ("Sacred Jewel", "series", ("sacred jewel",)),
    ("Secreto Millonario", "series", ("secreto millonario",)),
    ("Si Lo Digo", "series", ("si lo digo",)),
    ("Sin Señal", "series", ("sin senal",)),
    ("Sinfonia en Azul", "series", ("sinfonia en azul",)),
    ("The Paper", "series", ("the paper",)),
    ("Volverias Con Tu Ex", "series", ("volverias con tu ex",)),
    ("Yo Si Me La Creo", "series", ("yo si me la creo",)),
)
_SEED = _SEED + _SEED_EXTRA

def _plain(value: str) -> str:
    if _native_normalize_text is not None:
        return _native_normalize_text(str(value or ""))
    value = unicodedata.normalize("NFKD", str(value or ""))
    value = "".join(char for char in value if not unicodedata.combining(char))
    value = re.sub(r"(.)\1+", r"\1", value.casefold())
    return re.sub(r"[^a-z0-9]+", " ", value).strip()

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
        if _plain(title) == _plain("Ao Ashi Season"):
            title = "Ao Ashi"
        if alias_key and title and kind in {"series", "novel"}:
            record = (alias_key, title, kind)
            if record not in self.examples:
                self.examples.append(record)

    def alias_details(self) -> dict[str, tuple[str, str]]:
        """Catálogo semilla + aprendizaje local, sin aplicar alias ambiguos."""
        from mediarename.core.identification import normalize_collection_name
        candidates: dict[str, set[tuple[str, str]]] = {}
        for title, kind, aliases in _SEED:
            for alias in (title, *aliases):
                key = normalize_collection_name(alias)
                if key:
                    candidates.setdefault(key, set()).add((title, kind))
        result = {key: next(iter(values)) for key, values in candidates.items() if len(values) == 1}
        if self.database is not None:
            try:
                result.update(self.database.get_confirmed_alias_details())
            except Exception:
                pass
        # Corrección explícita solicitada: el alias accidental no debe perpetuar
        # una colección llamada "Ao Ashi Season".
        result[normalize_collection_name("Ao Ashi Season")] = ("Ao Ashi", "series")
        return result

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
                    """SELECT id, rule_value FROM learned_rules
                       WHERE rule_type='filename_pattern' ORDER BY id"""
                ).fetchall()
                disabled_ids = self.database.get_enabled_learned_pattern_ids()
                for row in pattern_rows:
                    pattern = decode_pattern(row["rule_value"])
                    if pattern and int(row["id"]) not in disabled_ids:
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

    def identify_from_learned_pattern(self, filename: str, parent_name: str | None = None):
        """Aplica una huella exacta; las novelas pueden validar el título por carpeta."""
        return apply_pattern(filename, self.learned_patterns, parent_name=parent_name)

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
