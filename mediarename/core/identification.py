from __future__ import annotations
import re
import unicodedata
from pathlib import Path, PureWindowsPath
from .models import Identification

# Marcadores explícitos. Un número aislado nunca se interpreta como episodio.
PATTERNS = [
    ('SxxExx', re.compile(r'(?i)(?<![A-Z0-9])S(?P<season>\d{1,2})\s*E(?P<episode>\d{1,4})(?!\d)'), 98, 'series'),
    ('TxxExx', re.compile(r'(?i)(?<![A-Z0-9])T(?P<season>\d{1,2})\s*E(?P<episode>\d{1,4})(?!\d)'), 98, 'series'),
    ('NxN', re.compile(r'(?<!\d)(?P<season>\d{1,2})\s*[xX]\s*(?P<episode>\d{1,4})(?!\d)'), 96, 'series'),
    ('season_episode', re.compile(r'(?i)\b(?:temporada|season)\s*(?P<season>\d{1,2})\D{0,12}(?:cap[ií]tulo|cap|chapter|episodio|episode|ep)\s*(?P<episode>\d{1,4})\b'), 97, 'series'),
    ('chapter_season_suffix', re.compile(r'(?i)\b(?:cap[ií]tulo|cap)\s*[-_. ]?0*(?P<episode>\d{1,4})\s*(?:[-_. ]{1,3})?(?:T|temporada|season)\s*0*(?P<season>\d{1,2})\b'), 97, 'series'),
    ('season_chapter_prefix', re.compile(r'(?i)(?<![A-Z0-9])T(?P<season>\d{1,2})\s*(?:cap[ií]tulo|cap)\s*[-_. ]?0*(?P<episode>\d{1,4})\b'), 97, 'series'),
    ('chapter', re.compile(r'(?i)\b(?:cap[ií]tulo|cap|chapter)\s*[-_. ]?0*(?P<episode>\d{1,4})\b'), 90, 'unknown'),
    ('episode', re.compile(r'(?i)\b(?:episodio|episode|ep)\s*[-_. ]?0*(?P<episode>\d{1,4})\b'), 90, 'unknown'),
    ('E-number', re.compile(r'(?i)(?<![A-Z0-9])E(?P<episode>\d{1,4})(?!\d)'), 82, 'unknown'),
]

NOISE = re.compile(r'(?i)(?<![\w])(?:2160p|1080p|720p|480p|Full[ ._-]?HD|HD|WEB[- .]?DL|WEBRip|BluRay|BRRip|x264|x265|H\.?264|H\.?265|HEVC|AAC|AC3|DVDRip)(?![\w])')
PROVIDER_TAIL = re.compile(
    r'(?i)\s*(?:sub\s+(?:español|espanol|latino|lat|inglés|ingles)\b.*'
    r'|online\s+gratis\b.*'
    r'|[-–—|]\s*jkanime(?:_\d+)?\b.*)(r'[._]+')
MULTISPACE = re.compile(r'\s{2,}')
VIDEO_SUFFIXES = {'.mkv', '.mp4', '.avi', '.mov', '.wmv', '.m4v', '.mpeg', '.mpg', '.ts', '.webm', '.m2ts', '.flv', '.3gp', '.ogv', '.vob'}

def _effective_stem(path_obj: Path | PureWindowsPath) -> str:
    stem = path_obj.stem
    match = re.search(r'(?i)\.([a-z0-9]{2,5})$', stem)
    if match and f".{match.group(1).lower()}" in VIDEO_SUFFIXES:
        stem = stem[:match.start()]
    return stem


def _clean_title(raw: str) -> str:
    # Algunos proveedores anteponen el número del episodio duplicado:
    # "009 Banshee 3x09". Solo se elimina un prefijo con cero inicial,
    # nunca números que formen parte del título (por ejemplo, "1899").
    text = re.sub(r'(?i)^\s*0\d{1,3}\s*[-_. ]+\s*(?=[A-ZÁÉÍÓÚÜÑ])', '', raw)
    text = NOISE.sub(' ', text)
    # Los calificadores explícitos de volumen no forman parte del título ni
    # representan por sí solos un capítulo.
    text = re.sub(
        r'(?i)\b(?:vol(?:umen)?\.?|volume|tomo|parte|part|libro|book)\s*[-_. ]*0*\d{1,3}\b',
        ' ',
        text,
    )
    text = re.sub(r'\[(?:\s*(?:1080p|720p|480p|x264|x265|hevc|web[- .]?dl)\s*)\]', ' ', text, flags=re.I)
    text = SEPARATORS.sub(' ', text)
    text = re.sub(r'^[\s\-–—]+|[\s\-–—]+$', '', text)
    return MULTISPACE.sub(' ', text).strip()


def normalize_collection_name(value: str) -> str:
    """Clave conservadora para comparar nombres; no elimina calificadores."""
    normalized = unicodedata.normalize('NFKD', value.casefold())
    normalized = ''.join(ch for ch in normalized if not unicodedata.combining(ch))
    return re.sub(r'[^a-z0-9]+', ' ', normalized).strip()

def format_collection_display_name(value: str) -> str:
    """Normaliza títulos totalmente en minúsculas o mayúsculas a estilo legible.

    Usa capitalización de título en español (primera palabra en mayúscula) y
    conserva la capitalización mixta deliberada, por ejemplo iZombie.
    """
    text = re.sub(r'\s+', ' ', str(value or '')).strip()
    letters = ''.join(char for char in text if char.isalpha())
    if not letters or not (letters.islower() or letters.isupper()):
        return text
    words = text.lower().split(' ')
    if not words:
        return text
    return ' '.join([words[0][:1].upper() + words[0][1:], *words[1:]])


def extract_title_candidate(filename: str) -> str:
    """Extrae el nombre probable de una producción sin depender del orden."""
    path_obj = PureWindowsPath(filename) if '\\' in filename else Path(filename)
    text = _strip_provider_tail(_effective_stem(path_obj))
    text = re.sub(r'^\s*#+\s*', '', text)
    text = NOISE.sub(' ', text)
    text = re.sub(r'\[[^]]*(?:1080p|720p|480p|2160p|x264|x265|hevc|web[- .]?dl)[^]]*\]', ' ', text, flags=re.I)
    marker_patterns = (
        r'(?<![a-z0-9])s\s*0*\d{1,2}\s*e\s*0*\d{1,4}(?!\d)',
        r'(?<![a-z0-9])t\s*0*\d{1,2}\s*e\s*0*\d{1,4}(?!\d)',
        r'(?<!\d)0*\d{1,2}\s*[x×]\s*0*\d{1,4}(?!\d)',
        r'\b(?:temporada|season)\s*0*\d{1,2}\b',
        r'\b0*\d{1,2}(?:st|nd|rd|th)\s+season\b',
        r'\b(?:part|parte)\s*0*\d{1,2}\b',
        r'\b0*\d{1,2}\s*(?:ª|a|ra)?\s*temporada\b',
        r'\b(?:cap[ií]tulo|cap|chapter|episodio|episode|ep)\s*[-_. ]*0*\d{1,4}\b',
        r'(?<![a-z0-9])t\s*0*\d{1,2}(?![a-z0-9])',
        r'(?<![a-z0-9])s\s*0*\d{1,2}(?![a-z0-9])',
        r'(?<![a-z0-9])(?:su|sess(?:ion)?)\s*0*\d{1,2}(?!\d)',
        r'(?<![a-z0-9])e\s*0*\d{1,4}(?!\d)',
        r'(?<![a-z0-9])0*\d{1,3}\s*(?:su|sess(?:ion)?|temp(?:orada)?|season|session|t|s)\s*0*\d{1,2}(?!\d)',
        r'(?<![a-z0-9])(?:su|sess(?:ion)?|t|s|temp(?:orada)?|season|session)\s*0*\d{1,2}\s*[-_. ]+\s*0*\d{1,4}(?!\d)',
        r'(?<![a-z0-9])[1-9]\d?\s*[-_.]\s*0*\d{1,4}(?!\d)',
    )
    for pattern in marker_patterns:
        text = re.sub(pattern, ' ', text, flags=re.I)
    text = re.sub(r'(?i)^\s*0*\d{1,4}\s*[-_. ]+\s*', '', text)
    text = re.sub(r'(?i)\s*[-_. ]+\d{1,4}\s*$', '', text)
    text = re.sub(r'\[[^]]*\]|\([^)]*(?:yts|rarbg|eztv|web-dl)[^)]*\)', ' ', text, flags=re.I)
    text = SEPARATORS.sub(' ', text)
    text = re.sub(r'^[\s\-–—]+|[\s\-–—]+$', '', text)
    return format_collection_display_name(MULTISPACE.sub(' ', text).strip())

def identify(path: str, *, parent_name: str | None = None, sibling_titles: tuple[str, ...] = (),
             aliases: dict[str, str | tuple[str, str]] | None = None) -> Identification:
    path_obj = PureWindowsPath(path) if '\\' in path else Path(path)
    name = NOISE.sub(lambda match: ' ' * len(match.group()), _strip_provider_tail(_effective_stem(path_obj))).rstrip()
    name = re.sub(r'^\s*#+\s*', '', name)

    # Formato ya organizado por MediaRename: 03-Título T1.
    canonical = re.match(r'(?i)^(?P<episode>\d{1,4})\s*[-_.]\s*(?P<title>.+?)\s+(?:T|temporada|season)\s*0*(?P<season>\d{1,2})$', name.strip())
    if canonical:
        canonical_title = format_collection_display_name(_clean_title(canonical.group('title')))
        season_number = int(canonical.group('season'))
        episode_number = int(canonical.group('episode'))
        if canonical_title and episode_number > 0:
            if aliases:
                alias_value = aliases.get(normalize_collection_name(canonical_title))
                if alias_value:
                    if isinstance(alias_value, tuple):
                        alias_title, alias_type = alias_value
                        if alias_type not in {None, 'series'}:
                            return Identification(path, canonical_title, season_number, episode_number,
                                'unknown', 'canonical_series', 69, 'review',
                                ('El alias confirmado pertenece a un tipo distinto de colección.',))
                        canonical_title = alias_title
                    else:
                        canonical_title = alias_value
            return Identification(path, canonical_title, season_number, episode_number, 'series',
                'canonical_series', 99, 'auto_candidate',
                ('Formato canónico de serie reconocido; se validará ubicación y nombre final.',))
        if canonical_title:
            return Identification(path, canonical_title, season_number, episode_number, 'series',
                'canonical_series', 60, 'review',
                ('El número de episodio debe ser mayor que cero.',))

    # Formato canónico de novela: 003-Título, validado contra la carpeta padre.
    # Sin esa coincidencia no se interpreta un número inicial como capítulo.
    novel_canonical = re.match(r'(?i)^(?P<episode>\d{1,4})\s*[-_.]\s*(?P<title>.+)$', name.strip())
    if novel_canonical and parent_name:
        novel_title = _clean_title(novel_canonical.group('title'))
        episode_number = int(novel_canonical.group('episode'))
        if novel_title and normalize_collection_name(novel_title) == normalize_collection_name(parent_name):
            if episode_number <= 0:
                return Identification(path, parent_name, None, episode_number, 'novel',
                    'canonical_novel', 60, 'review',
                    ('El número de capítulo debe ser mayor que cero.',))
            canonical_novel_title = parent_name
            if aliases:
                alias_value = aliases.get(normalize_collection_name(parent_name))
                if alias_value:
                    if isinstance(alias_value, tuple):
                        alias_title, alias_type = alias_value
                        if alias_type not in {None, 'novel'}:
                            return Identification(path, parent_name, None, episode_number,
                                'unknown', 'canonical_novel', 69, 'review',
                                ('El alias confirmado pertenece a un tipo distinto de colección.',))
                        canonical_novel_title = alias_title
                    else:
                        canonical_novel_title = alias_value
            return Identification(path, canonical_novel_title, None, episode_number, 'novel',
                'canonical_novel', 99, 'auto_candidate',
                ('Nombre canónico de novela validado con su carpeta.',))

    matches = []
    for pattern_name, regex, score, kind in PATTERNS:
        for match in regex.finditer(name):
            season = int(match.group('season')) if 'season' in match.groupdict() and match.group('season') else None
            matches.append({
                'name': pattern_name, 'start': match.start(), 'end': match.end(),
                'season': season, 'episode': int(match.group('episode')),
                'score': score, 'kind': kind,
            })
    # Algunos proveedores separan el capítulo y la temporada con el título
    # en medio: "CAP 009 - Banshee - T03". Reconoce ambos marcadores aunque
    # no estén contiguos y extrae el título quitando los marcadores.
    if not any(item['season'] is not None for item in matches):
        season_markers = list(re.finditer(
            r'(?i)(?<![a-z0-9])(?:su|sess(?:ion)?|s|t)\s*0*(\d{1,2})(?!\d)|\b(?:temporada|season|session)\s*0*(\d{1,2})\b|\b0*(\d{1,2})\s*(?:ª|a|ra)?\s*temporada\b',
            name,
        ))
        episode_markers = list(re.finditer(
            r'(?i)(?:\b(?:cap[ií]tulo|cap|episodio|episode|ep)\s*[-_. ]*|(?<![a-z0-9])e\s*)0*(\d{1,4})(?!\d)',
            name,
        ))
        if len(season_markers) == 1 and len(episode_markers) == 1:
            sm, em = season_markers[0], episode_markers[0]
            season_value = int(next(group for group in sm.groups() if group))
            episode_value = int(em.group(1))
            matches.append({
                'name': 'loose_season_chapter',
                'start': min(sm.start(), em.start()),
                'end': max(sm.end(), em.end()),
                'season': season_value,
                'episode': episode_value,
                'score': 95,
                'kind': 'series',
            })

    # Realities con número de gala dentro de un bloque descriptivo.
    reality_patterns = (
        re.compile(r'(?i)(?<![a-z0-9])\[T(?P<season>\d{1,2})\].*?\[(?:Gala|Tentaciones\s+Prive)\s*[-:]\s*0*(?P<episode>\d{1,4})\]'),
        re.compile(r'(?i)(?<![a-z0-9])(?P<season>[1-9]\d?)\s*[-–—]\s*\[Gala\s*[-:]\s*0*(?P<episode>\d{1,4})\]'),
        re.compile(r'(?i)\[(?:\d{4})\]\s*[-–—]\s*\[(?:Gala|Tentaciones\s+Prive)\s*[-:]\s*0*(?P<episode>\d{1,4})\]'),
    )
    for regex in reality_patterns:
        for match in regex.finditer(name):
            season_value = int(match.group('season')) if 'season' in match.groupdict() and match.group('season') else None
            matches.append({
                'name': 'reality_gala', 'start': match.start(), 'end': match.end(),
                'season': season_value, 'episode': int(match.group('episode')),
                'score': 94 if season_value is not None else 82,
                'kind': 'series' if season_value is not None else 'unknown',
            })

    # Temporadas ordinales en inglés: "Black Clover 2nd Season 4".
    ordinal_season_then_episode = re.compile(
        r'(?i)(?<![a-z0-9])0*(?P<season>\d{1,2})(?:st|nd|rd|th)\s+season\s*[-_. ]+\s*0*(?P<episode>\d{1,4})    # "SUITS 04T7" = capítulo 4, temporada 7.
    compact_pair = re.compile(
        r'(?i)(?<![a-z0-9])0*(?P<episode>\d{1,3})\s*(?:Su|Sess(?:ion)?|Temp(?:orada)?|Season|T|S)\s*0*(?P<season>\d{1,2})(?!\d)'
    )
    for match in compact_pair.finditer(name):
        matches.append({'name': 'episode_before_season', 'start': match.start(),
            'end': match.end(), 'season': int(match.group('season')),
            'episode': int(match.group('episode')), 'score': 96, 'kind': 'series'})

    # "Banshee T3 006", "Banshee S03 6", "Banshee Temp 3 - 006".
    season_then_episode = re.compile(
        r'(?i)(?<![a-z0-9])(?:Su|Sess(?:ion)?|T|S|temp(?:orada)?|season|session)\s*0*(?P<season>\d{1,2})'
        r'\s*[-_. ]+\s*0*(?P<episode>\d{1,4})$'
    )
    for match in season_then_episode.finditer(name):
        matches.append({'name': 'season_then_unlabelled_episode', 'start': match.start(),
            'end': match.end(), 'season': int(match.group('season')),
            'episode': int(match.group('episode')), 'score': 95, 'kind': 'series'})

    # "Banshee 3-005", "Banshee 3.5": temporada sin cero inicial y capítulo final.
    numeric_pair = re.compile(
        r'(?i)(?<![a-z0-9])0*(?P<season>[1-9]\d?)\s*[-_.]\s*0*(?P<episode>\d{1,4})$'
    )
    for match in numeric_pair.finditer(name):
        if match.start() > 0:
            matches.append({'name': 'numeric_season_episode', 'start': match.start(),
                'end': match.end(), 'season': int(match.group('season')),
                'episode': int(match.group('episode')), 'score': 92, 'kind': 'series'})

    # Un número final solo se interpreta como capítulo/episodio cuando el
    # título coincide exactamente con un alias tipado (catálogo o aprendizaje).
    # Así no convertimos números de películas ni títulos como "1899" en episodios.
    if not matches and aliases:
        trailing = re.search(r'(?<!\d)(?P<episode>0*\d{1,4})
    matches.sort(key=lambda item: (item['start'], -(item['end'] - item['start']), -item['score']))
    # Un marcador general contenido dentro de uno más específico (Episode 03
    # dentro de Season 1 Episode 03) no constituye una segunda evidencia.
    filtered = []
    for candidate in matches:
        if any(candidate['start'] < accepted['end'] and candidate['end'] > accepted['start']
               for accepted in filtered):
            continue
        filtered.append(candidate)
    matches = filtered
    primary = matches[0]
    title = _clean_title(name[:primary['start']])
    if not title:
        # Admite marcadores al principio y también separados por el título.
        next_start = matches[1]['start'] if len(matches) > 1 else len(name)
        title = _clean_title(name[primary['end']:next_start])
    if not title or primary['name'] == 'loose_season_chapter':
        extracted = extract_title_candidate(name)
        if extracted:
            title = extracted

    reasons: list[str] = []
    conflicting = any(
        (item['season'], item['episode'], item['kind']) !=
        (primary['season'], primary['episode'], primary['kind'])
        for item in matches[1:]
    )
    if conflicting:
        reasons.append('Se encontraron marcadores de episodio contradictorios en el mismo nombre.')
    if not title:
        reasons.append('No se pudo extraer un título con seguridad.')
    if primary['kind'] == 'unknown' and primary['season'] is None:
        reasons.append('El patrón no permite determinar si es serie o novela.')
    if primary['name'] == 'E-number':
        reasons.append('El marcador E## puede ser ambiguo según el proveedor.')

    confidence = primary['score']
    if primary['episode'] <= 0:
        reasons.append('El número de episodio/capítulo debe ser mayor que cero.')
        confidence = min(confidence, 69)
    if conflicting or not title:
        confidence = min(confidence, 69)
    collection_type = primary['kind']
    status = 'auto_candidate' if confidence >= 90 and title and collection_type != 'unknown' and not conflicting else 'review'

    # Alias explícito previamente confirmado: solo reemplaza una coincidencia
    # exacta normalizada, nunca un título parecido.
    if title and aliases:
        alias_value = aliases.get(normalize_collection_name(title))
        if alias_value:
            if isinstance(alias_value, tuple):
                canonical, alias_type = alias_value
            else:
                canonical, alias_type = alias_value, None
            title = canonical
            if alias_type in {'series', 'novel'}:
                if collection_type == 'unknown':
                    collection_type = alias_type
                    reasons = [reason for reason in reasons if reason != 'El patrón no permite determinar si es serie o novela.']
                    reasons.append(f'Tipo {alias_type} confirmado mediante alias de colección.')
                elif collection_type != alias_type:
                    collection_type = 'unknown'
                    confidence = min(confidence, 69)
                    reasons.append('El tipo del alias confirmado contradice el patrón del archivo; requiere revisión.')
            reasons.append('Título reconocido mediante alias confirmado.')

    # Contexto de carpeta: se usa como evidencia, nunca para contradecir en
    # silencio un título explícito extraído del nombre del archivo.
    folder_title = _clean_title(parent_name or '')
    folder_title = re.sub(r'(?i)\b(?:temporada|season|t)\s*\d{1,2}\b', ' ', folder_title)
    folder_title = MULTISPACE.sub(' ', folder_title).strip(' -_')
    if folder_title and aliases:
        folder_alias = aliases.get(normalize_collection_name(folder_title))
        if isinstance(folder_alias, tuple):
            folder_title = folder_alias[0]
        elif isinstance(folder_alias, str):
            folder_title = folder_alias
    if folder_title and normalize_collection_name(folder_title) not in {'downloads', 'download', 'videos', 'video', 'peliculas', 'movies', 'media'}:
        if not title:
            title = folder_title
            confidence = min(max(confidence, 76), 89)
            reasons.append('Título provisional obtenido de la carpeta padre; requiere confirmación.')
        elif normalize_collection_name(title) != normalize_collection_name(folder_title):
            confidence = min(confidence, 69)
            status = 'review'
            reasons.append('El título explícito del archivo contradice el nombre de la carpeta padre.')

    # Los vecinos solo aportan título cuando al menos dos archivos coinciden
    # inequívocamente; no se usa el vecino para decidir temporada/episodio.
    if not title and sibling_titles:
        normalized = [normalize_collection_name(value) for value in sibling_titles if value.strip()]
        if normalized:
            counts: dict[str, int] = {}
            originals: dict[str, str] = {}
            for value in sibling_titles:
                key = normalize_collection_name(value)
                if key:
                    counts[key] = counts.get(key, 0) + 1
                    originals.setdefault(key, value)
            winner = max(counts, key=counts.get)
            if counts[winner] >= 2:
                title = originals[winner]
                confidence = min(max(confidence, 72), 84)
                status = 'review'
                reasons.append('Título provisional inferido de archivos vecinos; requiere confirmación.')

    # Vuelve a comprobar alias después de inferir título desde carpeta/vecinos.
    if title and aliases:
        alias_value = aliases.get(normalize_collection_name(title))
        if alias_value:
            if isinstance(alias_value, tuple):
                canonical, alias_type = alias_value
            else:
                canonical, alias_type = alias_value, None
            title = canonical
            if alias_type in {'series', 'novel'}:
                if collection_type == 'unknown':
                    collection_type = alias_type
                    reasons = [reason for reason in reasons if reason != 'El patrón no permite determinar si es serie o novela.']
                    reasons.append(f'Tipo {alias_type} confirmado mediante alias de colección.')
                elif collection_type != alias_type:
                    collection_type = 'unknown'
                    confidence = min(confidence, 69)
                    reasons.append('El tipo del alias confirmado contradice el patrón del archivo; requiere revisión.')
            alias_reason = 'Título reconocido mediante alias confirmado.'
            if alias_reason not in reasons:
                reasons.append(alias_reason)

    if conflicting or not title or collection_type == 'unknown' or confidence < 90:
        status = 'review'
    else:
        status = 'auto_candidate'
    title = format_collection_display_name(title) if title else title
    return Identification(path, title or None, primary['season'], primary['episode'], collection_type,
                          primary['name'], confidence, status, tuple(dict.fromkeys(reasons)))


)


def _strip_provider_tail(value: str) -> str:
    """Retira la cola publicitaria de proveedores sin tocar el título."""
    return PROVIDER_TAIL.sub('', value).strip()


SEPARATORS = re.compile(r'[._]+')
MULTISPACE = re.compile(r'\s{2,}')
VIDEO_SUFFIXES = {'.mkv', '.mp4', '.avi', '.mov', '.wmv', '.m4v', '.mpeg', '.mpg', '.ts', '.webm', '.m2ts', '.flv', '.3gp', '.ogv', '.vob'}

def _effective_stem(path_obj: Path | PureWindowsPath) -> str:
    stem = path_obj.stem
    match = re.search(r'(?i)\.([a-z0-9]{2,5})$', stem)
    if match and f".{match.group(1).lower()}" in VIDEO_SUFFIXES:
        stem = stem[:match.start()]
    return stem


def _clean_title(raw: str) -> str:
    # Algunos proveedores anteponen el número del episodio duplicado:
    # "009 Banshee 3x09". Solo se elimina un prefijo con cero inicial,
    # nunca números que formen parte del título (por ejemplo, "1899").
    text = re.sub(r'(?i)^\s*0\d{1,3}\s*[-_. ]+\s*(?=[A-ZÁÉÍÓÚÜÑ])', '', raw)
    text = NOISE.sub(' ', text)
    # Los calificadores explícitos de volumen no forman parte del título ni
    # representan por sí solos un capítulo.
    text = re.sub(
        r'(?i)\b(?:vol(?:umen)?\.?|volume|tomo|parte|part|libro|book)\s*[-_. ]*0*\d{1,3}\b',
        ' ',
        text,
    )
    text = re.sub(r'\[(?:\s*(?:1080p|720p|480p|x264|x265|hevc|web[- .]?dl)\s*)\]', ' ', text, flags=re.I)
    text = SEPARATORS.sub(' ', text)
    text = re.sub(r'^[\s\-–—]+|[\s\-–—]+$', '', text)
    return MULTISPACE.sub(' ', text).strip()


def normalize_collection_name(value: str) -> str:
    """Clave conservadora para comparar nombres; no elimina calificadores."""
    normalized = unicodedata.normalize('NFKD', value.casefold())
    normalized = ''.join(ch for ch in normalized if not unicodedata.combining(ch))
    return re.sub(r'[^a-z0-9]+', ' ', normalized).strip()

def format_collection_display_name(value: str) -> str:
    """Normaliza títulos totalmente en minúsculas o mayúsculas a estilo legible.

    Usa capitalización de título en español (primera palabra en mayúscula) y
    conserva la capitalización mixta deliberada, por ejemplo iZombie.
    """
    text = re.sub(r'\s+', ' ', str(value or '')).strip()
    letters = ''.join(char for char in text if char.isalpha())
    if not letters or not (letters.islower() or letters.isupper()):
        return text
    words = text.lower().split(' ')
    if not words:
        return text
    return ' '.join([words[0][:1].upper() + words[0][1:], *words[1:]])


def extract_title_candidate(filename: str) -> str:
    """Extrae el nombre probable de una producción sin depender del orden."""
    path_obj = PureWindowsPath(filename) if '\\' in filename else Path(filename)
    text = _effective_stem(path_obj)
    text = NOISE.sub(' ', text)
    text = re.sub(r'\[[^]]*(?:1080p|720p|480p|2160p|x264|x265|hevc|web[- .]?dl)[^]]*\]', ' ', text, flags=re.I)
    marker_patterns = (
        r'(?<![a-z0-9])s\s*0*\d{1,2}\s*e\s*0*\d{1,4}(?!\d)',
        r'(?<![a-z0-9])t\s*0*\d{1,2}\s*e\s*0*\d{1,4}(?!\d)',
        r'(?<!\d)0*\d{1,2}\s*[x×]\s*0*\d{1,4}(?!\d)',
        r'\b(?:temporada|season)\s*0*\d{1,2}\b',
        r'\b0*\d{1,2}\s*(?:ª|a|ra)?\s*temporada\b',
        r'\b(?:cap[ií]tulo|cap|chapter|episodio|episode|ep)\s*[-_. ]*0*\d{1,4}\b',
        r'(?<![a-z0-9])t\s*0*\d{1,2}(?![a-z0-9])',
        r'(?<![a-z0-9])s\s*0*\d{1,2}(?![a-z0-9])',
        r'(?<![a-z0-9])(?:su|sess(?:ion)?)\s*0*\d{1,2}(?!\d)',
        r'(?<![a-z0-9])e\s*0*\d{1,4}(?!\d)',
        r'(?<![a-z0-9])0*\d{1,3}\s*(?:su|sess(?:ion)?|temp(?:orada)?|season|session|t|s)\s*0*\d{1,2}(?!\d)',
        r'(?<![a-z0-9])(?:su|sess(?:ion)?|t|s|temp(?:orada)?|season|session)\s*0*\d{1,2}\s*[-_. ]+\s*0*\d{1,4}(?!\d)',
        r'(?<![a-z0-9])[1-9]\d?\s*[-_.]\s*0*\d{1,4}(?!\d)',
    )
    for pattern in marker_patterns:
        text = re.sub(pattern, ' ', text, flags=re.I)
    text = re.sub(r'(?i)^\s*0*\d{1,4}\s*[-_. ]+\s*', '', text)
    text = re.sub(r'(?i)\s*[-_. ]+\d{1,4}\s*$', '', text)
    text = re.sub(r'\[[^]]*\]|\([^)]*(?:yts|rarbg|eztv|web-dl)[^)]*\)', ' ', text, flags=re.I)
    text = SEPARATORS.sub(' ', text)
    text = re.sub(r'^[\s\-–—]+|[\s\-–—]+$', '', text)
    return format_collection_display_name(MULTISPACE.sub(' ', text).strip())

def identify(path: str, *, parent_name: str | None = None, sibling_titles: tuple[str, ...] = (),
             aliases: dict[str, str | tuple[str, str]] | None = None) -> Identification:
    path_obj = PureWindowsPath(path) if '\\' in path else Path(path)
    name = NOISE.sub(lambda match: ' ' * len(match.group()), _effective_stem(path_obj)).rstrip()

    # Formato ya organizado por MediaRename: 03-Título T1.
    canonical = re.match(r'(?i)^(?P<episode>\d{1,4})\s*[-_.]\s*(?P<title>.+?)\s+(?:T|temporada|season)\s*0*(?P<season>\d{1,2})$', name.strip())
    if canonical:
        canonical_title = format_collection_display_name(_clean_title(canonical.group('title')))
        season_number = int(canonical.group('season'))
        episode_number = int(canonical.group('episode'))
        if canonical_title and episode_number > 0:
            if aliases:
                alias_value = aliases.get(normalize_collection_name(canonical_title))
                if alias_value:
                    if isinstance(alias_value, tuple):
                        alias_title, alias_type = alias_value
                        if alias_type not in {None, 'series'}:
                            return Identification(path, canonical_title, season_number, episode_number,
                                'unknown', 'canonical_series', 69, 'review',
                                ('El alias confirmado pertenece a un tipo distinto de colección.',))
                        canonical_title = alias_title
                    else:
                        canonical_title = alias_value
            return Identification(path, canonical_title, season_number, episode_number, 'series',
                'canonical_series', 99, 'auto_candidate',
                ('Formato canónico de serie reconocido; se validará ubicación y nombre final.',))
        if canonical_title:
            return Identification(path, canonical_title, season_number, episode_number, 'series',
                'canonical_series', 60, 'review',
                ('El número de episodio debe ser mayor que cero.',))

    # Formato canónico de novela: 003-Título, validado contra la carpeta padre.
    # Sin esa coincidencia no se interpreta un número inicial como capítulo.
    novel_canonical = re.match(r'(?i)^(?P<episode>\d{1,4})\s*[-_.]\s*(?P<title>.+)$', name.strip())
    if novel_canonical and parent_name:
        novel_title = _clean_title(novel_canonical.group('title'))
        episode_number = int(novel_canonical.group('episode'))
        if novel_title and normalize_collection_name(novel_title) == normalize_collection_name(parent_name):
            if episode_number <= 0:
                return Identification(path, parent_name, None, episode_number, 'novel',
                    'canonical_novel', 60, 'review',
                    ('El número de capítulo debe ser mayor que cero.',))
            canonical_novel_title = parent_name
            if aliases:
                alias_value = aliases.get(normalize_collection_name(parent_name))
                if alias_value:
                    if isinstance(alias_value, tuple):
                        alias_title, alias_type = alias_value
                        if alias_type not in {None, 'novel'}:
                            return Identification(path, parent_name, None, episode_number,
                                'unknown', 'canonical_novel', 69, 'review',
                                ('El alias confirmado pertenece a un tipo distinto de colección.',))
                        canonical_novel_title = alias_title
                    else:
                        canonical_novel_title = alias_value
            return Identification(path, canonical_novel_title, None, episode_number, 'novel',
                'canonical_novel', 99, 'auto_candidate',
                ('Nombre canónico de novela validado con su carpeta.',))

    matches = []
    for pattern_name, regex, score, kind in PATTERNS:
        for match in regex.finditer(name):
            season = int(match.group('season')) if 'season' in match.groupdict() and match.group('season') else None
            matches.append({
                'name': pattern_name, 'start': match.start(), 'end': match.end(),
                'season': season, 'episode': int(match.group('episode')),
                'score': score, 'kind': kind,
            })
    # Algunos proveedores separan el capítulo y la temporada con el título
    # en medio: "CAP 009 - Banshee - T03". Reconoce ambos marcadores aunque
    # no estén contiguos y extrae el título quitando los marcadores.
    if not any(item['season'] is not None for item in matches):
        season_markers = list(re.finditer(
            r'(?i)(?<![a-z0-9])(?:su|sess(?:ion)?|s|t)\s*0*(\d{1,2})(?!\d)|\b(?:temporada|season|session)\s*0*(\d{1,2})\b|\b0*(\d{1,2})\s*(?:ª|a|ra)?\s*temporada\b',
            name,
        ))
        episode_markers = list(re.finditer(
            r'(?i)(?:\b(?:cap[ií]tulo|cap|episodio|episode|ep)\s*[-_. ]*|(?<![a-z0-9])e\s*)0*(\d{1,4})(?!\d)',
            name,
        ))
        if len(season_markers) == 1 and len(episode_markers) == 1:
            sm, em = season_markers[0], episode_markers[0]
            season_value = int(next(group for group in sm.groups() if group))
            episode_value = int(em.group(1))
            matches.append({
                'name': 'loose_season_chapter',
                'start': min(sm.start(), em.start()),
                'end': max(sm.end(), em.end()),
                'season': season_value,
                'episode': episode_value,
                'score': 95,
                'kind': 'series',
            })

    # Formatos de proveedores que omiten una de las etiquetas:
    # "SUITS 04T7" = capítulo 4, temporada 7.
    compact_pair = re.compile(
        r'(?i)(?<![a-z0-9])0*(?P<episode>\d{1,3})\s*(?:Su|Sess(?:ion)?|Temp(?:orada)?|Season|T|S)\s*0*(?P<season>\d{1,2})(?!\d)'
    )
    for match in compact_pair.finditer(name):
        matches.append({'name': 'episode_before_season', 'start': match.start(),
            'end': match.end(), 'season': int(match.group('season')),
            'episode': int(match.group('episode')), 'score': 96, 'kind': 'series'})

    # "Banshee T3 006", "Banshee S03 6", "Banshee Temp 3 - 006".
    season_then_episode = re.compile(
        r'(?i)(?<![a-z0-9])(?:Su|Sess(?:ion)?|T|S|temp(?:orada)?|season|session)\s*0*(?P<season>\d{1,2})'
        r'\s*[-_. ]+\s*0*(?P<episode>\d{1,4})$'
    )
    for match in season_then_episode.finditer(name):
        matches.append({'name': 'season_then_unlabelled_episode', 'start': match.start(),
            'end': match.end(), 'season': int(match.group('season')),
            'episode': int(match.group('episode')), 'score': 95, 'kind': 'series'})

    # "Banshee 3-005", "Banshee 3.5": temporada sin cero inicial y capítulo final.
    numeric_pair = re.compile(
        r'(?i)(?<![a-z0-9])0*(?P<season>[1-9]\d?)\s*[-_.]\s*0*(?P<episode>\d{1,4})$'
    )
    for match in numeric_pair.finditer(name):
        if match.start() > 0:
            matches.append({'name': 'numeric_season_episode', 'start': match.start(),
                'end': match.end(), 'season': int(match.group('season')),
                'episode': int(match.group('episode')), 'score': 92, 'kind': 'series'})

    if not matches:
        return Identification(path, None, None, None, 'unknown', None, 0, 'review',
                              ('No se encontró un patrón explícito de episodio.',))

    matches.sort(key=lambda item: (item['start'], -(item['end'] - item['start']), -item['score']))
    # Un marcador general contenido dentro de uno más específico (Episode 03
    # dentro de Season 1 Episode 03) no constituye una segunda evidencia.
    filtered = []
    for candidate in matches:
        if any(candidate['start'] < accepted['end'] and candidate['end'] > accepted['start']
               for accepted in filtered):
            continue
        filtered.append(candidate)
    matches = filtered
    primary = matches[0]
    title = _clean_title(name[:primary['start']])
    if not title:
        # Admite marcadores al principio y también separados por el título.
        next_start = matches[1]['start'] if len(matches) > 1 else len(name)
        title = _clean_title(name[primary['end']:next_start])
    if not title or primary['name'] == 'loose_season_chapter':
        extracted = extract_title_candidate(name)
        if extracted:
            title = extracted

    reasons: list[str] = []
    conflicting = any(
        (item['season'], item['episode'], item['kind']) !=
        (primary['season'], primary['episode'], primary['kind'])
        for item in matches[1:]
    )
    if conflicting:
        reasons.append('Se encontraron marcadores de episodio contradictorios en el mismo nombre.')
    if not title:
        reasons.append('No se pudo extraer un título con seguridad.')
    if primary['kind'] == 'unknown' and primary['season'] is None:
        reasons.append('El patrón no permite determinar si es serie o novela.')
    if primary['name'] == 'E-number':
        reasons.append('El marcador E## puede ser ambiguo según el proveedor.')

    confidence = primary['score']
    if primary['episode'] <= 0:
        reasons.append('El número de episodio/capítulo debe ser mayor que cero.')
        confidence = min(confidence, 69)
    if conflicting or not title:
        confidence = min(confidence, 69)
    collection_type = primary['kind']
    status = 'auto_candidate' if confidence >= 90 and title and collection_type != 'unknown' and not conflicting else 'review'

    # Alias explícito previamente confirmado: solo reemplaza una coincidencia
    # exacta normalizada, nunca un título parecido.
    if title and aliases:
        alias_value = aliases.get(normalize_collection_name(title))
        if alias_value:
            if isinstance(alias_value, tuple):
                canonical, alias_type = alias_value
            else:
                canonical, alias_type = alias_value, None
            title = canonical
            if alias_type in {'series', 'novel'}:
                if collection_type == 'unknown':
                    collection_type = alias_type
                    reasons = [reason for reason in reasons if reason != 'El patrón no permite determinar si es serie o novela.']
                    reasons.append(f'Tipo {alias_type} confirmado mediante alias de colección.')
                elif collection_type != alias_type:
                    collection_type = 'unknown'
                    confidence = min(confidence, 69)
                    reasons.append('El tipo del alias confirmado contradice el patrón del archivo; requiere revisión.')
            reasons.append('Título reconocido mediante alias confirmado.')

    # Contexto de carpeta: se usa como evidencia, nunca para contradecir en
    # silencio un título explícito extraído del nombre del archivo.
    folder_title = _clean_title(parent_name or '')
    folder_title = re.sub(r'(?i)\b(?:temporada|season|t)\s*\d{1,2}\b', ' ', folder_title)
    folder_title = MULTISPACE.sub(' ', folder_title).strip(' -_')
    if folder_title and aliases:
        folder_alias = aliases.get(normalize_collection_name(folder_title))
        if isinstance(folder_alias, tuple):
            folder_title = folder_alias[0]
        elif isinstance(folder_alias, str):
            folder_title = folder_alias
    if folder_title and normalize_collection_name(folder_title) not in {'downloads', 'download', 'videos', 'video', 'peliculas', 'movies', 'media'}:
        if not title:
            title = folder_title
            confidence = min(max(confidence, 76), 89)
            reasons.append('Título provisional obtenido de la carpeta padre; requiere confirmación.')
        elif normalize_collection_name(title) != normalize_collection_name(folder_title):
            confidence = min(confidence, 69)
            status = 'review'
            reasons.append('El título explícito del archivo contradice el nombre de la carpeta padre.')

    # Los vecinos solo aportan título cuando al menos dos archivos coinciden
    # inequívocamente; no se usa el vecino para decidir temporada/episodio.
    if not title and sibling_titles:
        normalized = [normalize_collection_name(value) for value in sibling_titles if value.strip()]
        if normalized:
            counts: dict[str, int] = {}
            originals: dict[str, str] = {}
            for value in sibling_titles:
                key = normalize_collection_name(value)
                if key:
                    counts[key] = counts.get(key, 0) + 1
                    originals.setdefault(key, value)
            winner = max(counts, key=counts.get)
            if counts[winner] >= 2:
                title = originals[winner]
                confidence = min(max(confidence, 72), 84)
                status = 'review'
                reasons.append('Título provisional inferido de archivos vecinos; requiere confirmación.')

    # Vuelve a comprobar alias después de inferir título desde carpeta/vecinos.
    if title and aliases:
        alias_value = aliases.get(normalize_collection_name(title))
        if alias_value:
            if isinstance(alias_value, tuple):
                canonical, alias_type = alias_value
            else:
                canonical, alias_type = alias_value, None
            title = canonical
            if alias_type in {'series', 'novel'}:
                if collection_type == 'unknown':
                    collection_type = alias_type
                    reasons = [reason for reason in reasons if reason != 'El patrón no permite determinar si es serie o novela.']
                    reasons.append(f'Tipo {alias_type} confirmado mediante alias de colección.')
                elif collection_type != alias_type:
                    collection_type = 'unknown'
                    confidence = min(confidence, 69)
                    reasons.append('El tipo del alias confirmado contradice el patrón del archivo; requiere revisión.')
            alias_reason = 'Título reconocido mediante alias confirmado.'
            if alias_reason not in reasons:
                reasons.append(alias_reason)

    if conflicting or not title or collection_type == 'unknown' or confidence < 90:
        status = 'review'
    else:
        status = 'auto_candidate'
    title = format_collection_display_name(title) if title else title
    return Identification(path, title or None, primary['season'], primary['episode'], collection_type,
                          primary['name'], confidence, status, tuple(dict.fromkeys(reasons)))


    )
    for match in ordinal_season_then_episode.finditer(name):
        matches.append({'name': 'ordinal_season_episode', 'start': match.start(),
            'end': match.end(), 'season': int(match.group('season')),
            'episode': int(match.group('episode')), 'score': 96, 'kind': 'series'})

    # Formatos de proveedores que omiten una de las etiquetas:
    # "SUITS 04T7" = capítulo 4, temporada 7.
    compact_pair = re.compile(
        r'(?i)(?<![a-z0-9])0*(?P<episode>\d{1,3})\s*(?:Su|Sess(?:ion)?|Temp(?:orada)?|Season|T|S)\s*0*(?P<season>\d{1,2})(?!\d)'
    )
    for match in compact_pair.finditer(name):
        matches.append({'name': 'episode_before_season', 'start': match.start(),
            'end': match.end(), 'season': int(match.group('season')),
            'episode': int(match.group('episode')), 'score': 96, 'kind': 'series'})

    # "Banshee T3 006", "Banshee S03 6", "Banshee Temp 3 - 006".
    season_then_episode = re.compile(
        r'(?i)(?<![a-z0-9])(?:Su|Sess(?:ion)?|T|S|temp(?:orada)?|season|session)\s*0*(?P<season>\d{1,2})'
        r'\s*[-_. ]+\s*0*(?P<episode>\d{1,4})$'
    )
    for match in season_then_episode.finditer(name):
        matches.append({'name': 'season_then_unlabelled_episode', 'start': match.start(),
            'end': match.end(), 'season': int(match.group('season')),
            'episode': int(match.group('episode')), 'score': 95, 'kind': 'series'})

    # "Banshee 3-005", "Banshee 3.5": temporada sin cero inicial y capítulo final.
    numeric_pair = re.compile(
        r'(?i)(?<![a-z0-9])0*(?P<season>[1-9]\d?)\s*[-_.]\s*0*(?P<episode>\d{1,4})$'
    )
    for match in numeric_pair.finditer(name):
        if match.start() > 0:
            matches.append({'name': 'numeric_season_episode', 'start': match.start(),
                'end': match.end(), 'season': int(match.group('season')),
                'episode': int(match.group('episode')), 'score': 92, 'kind': 'series'})

    if not matches:
        return Identification(path, None, None, None, 'unknown', None, 0, 'review',
                              ('No se encontró un patrón explícito de episodio.',))

    matches.sort(key=lambda item: (item['start'], -(item['end'] - item['start']), -item['score']))
    # Un marcador general contenido dentro de uno más específico (Episode 03
    # dentro de Season 1 Episode 03) no constituye una segunda evidencia.
    filtered = []
    for candidate in matches:
        if any(candidate['start'] < accepted['end'] and candidate['end'] > accepted['start']
               for accepted in filtered):
            continue
        filtered.append(candidate)
    matches = filtered
    primary = matches[0]
    title = _clean_title(name[:primary['start']])
    if not title:
        # Admite marcadores al principio y también separados por el título.
        next_start = matches[1]['start'] if len(matches) > 1 else len(name)
        title = _clean_title(name[primary['end']:next_start])
    if not title or primary['name'] == 'loose_season_chapter':
        extracted = extract_title_candidate(name)
        if extracted:
            title = extracted

    reasons: list[str] = []
    conflicting = any(
        (item['season'], item['episode'], item['kind']) !=
        (primary['season'], primary['episode'], primary['kind'])
        for item in matches[1:]
    )
    if conflicting:
        reasons.append('Se encontraron marcadores de episodio contradictorios en el mismo nombre.')
    if not title:
        reasons.append('No se pudo extraer un título con seguridad.')
    if primary['kind'] == 'unknown' and primary['season'] is None:
        reasons.append('El patrón no permite determinar si es serie o novela.')
    if primary['name'] == 'E-number':
        reasons.append('El marcador E## puede ser ambiguo según el proveedor.')

    confidence = primary['score']
    if primary['episode'] <= 0:
        reasons.append('El número de episodio/capítulo debe ser mayor que cero.')
        confidence = min(confidence, 69)
    if conflicting or not title:
        confidence = min(confidence, 69)
    collection_type = primary['kind']
    status = 'auto_candidate' if confidence >= 90 and title and collection_type != 'unknown' and not conflicting else 'review'

    # Alias explícito previamente confirmado: solo reemplaza una coincidencia
    # exacta normalizada, nunca un título parecido.
    if title and aliases:
        alias_value = aliases.get(normalize_collection_name(title))
        if alias_value:
            if isinstance(alias_value, tuple):
                canonical, alias_type = alias_value
            else:
                canonical, alias_type = alias_value, None
            title = canonical
            if alias_type in {'series', 'novel'}:
                if collection_type == 'unknown':
                    collection_type = alias_type
                    reasons = [reason for reason in reasons if reason != 'El patrón no permite determinar si es serie o novela.']
                    reasons.append(f'Tipo {alias_type} confirmado mediante alias de colección.')
                elif collection_type != alias_type:
                    collection_type = 'unknown'
                    confidence = min(confidence, 69)
                    reasons.append('El tipo del alias confirmado contradice el patrón del archivo; requiere revisión.')
            reasons.append('Título reconocido mediante alias confirmado.')

    # Contexto de carpeta: se usa como evidencia, nunca para contradecir en
    # silencio un título explícito extraído del nombre del archivo.
    folder_title = _clean_title(parent_name or '')
    folder_title = re.sub(r'(?i)\b(?:temporada|season|t)\s*\d{1,2}\b', ' ', folder_title)
    folder_title = MULTISPACE.sub(' ', folder_title).strip(' -_')
    if folder_title and aliases:
        folder_alias = aliases.get(normalize_collection_name(folder_title))
        if isinstance(folder_alias, tuple):
            folder_title = folder_alias[0]
        elif isinstance(folder_alias, str):
            folder_title = folder_alias
    if folder_title and normalize_collection_name(folder_title) not in {'downloads', 'download', 'videos', 'video', 'peliculas', 'movies', 'media'}:
        if not title:
            title = folder_title
            confidence = min(max(confidence, 76), 89)
            reasons.append('Título provisional obtenido de la carpeta padre; requiere confirmación.')
        elif normalize_collection_name(title) != normalize_collection_name(folder_title):
            confidence = min(confidence, 69)
            status = 'review'
            reasons.append('El título explícito del archivo contradice el nombre de la carpeta padre.')

    # Los vecinos solo aportan título cuando al menos dos archivos coinciden
    # inequívocamente; no se usa el vecino para decidir temporada/episodio.
    if not title and sibling_titles:
        normalized = [normalize_collection_name(value) for value in sibling_titles if value.strip()]
        if normalized:
            counts: dict[str, int] = {}
            originals: dict[str, str] = {}
            for value in sibling_titles:
                key = normalize_collection_name(value)
                if key:
                    counts[key] = counts.get(key, 0) + 1
                    originals.setdefault(key, value)
            winner = max(counts, key=counts.get)
            if counts[winner] >= 2:
                title = originals[winner]
                confidence = min(max(confidence, 72), 84)
                status = 'review'
                reasons.append('Título provisional inferido de archivos vecinos; requiere confirmación.')

    # Vuelve a comprobar alias después de inferir título desde carpeta/vecinos.
    if title and aliases:
        alias_value = aliases.get(normalize_collection_name(title))
        if alias_value:
            if isinstance(alias_value, tuple):
                canonical, alias_type = alias_value
            else:
                canonical, alias_type = alias_value, None
            title = canonical
            if alias_type in {'series', 'novel'}:
                if collection_type == 'unknown':
                    collection_type = alias_type
                    reasons = [reason for reason in reasons if reason != 'El patrón no permite determinar si es serie o novela.']
                    reasons.append(f'Tipo {alias_type} confirmado mediante alias de colección.')
                elif collection_type != alias_type:
                    collection_type = 'unknown'
                    confidence = min(confidence, 69)
                    reasons.append('El tipo del alias confirmado contradice el patrón del archivo; requiere revisión.')
            alias_reason = 'Título reconocido mediante alias confirmado.'
            if alias_reason not in reasons:
                reasons.append(alias_reason)

    if conflicting or not title or collection_type == 'unknown' or confidence < 90:
        status = 'review'
    else:
        status = 'auto_candidate'
    title = format_collection_display_name(title) if title else title
    return Identification(path, title or None, primary['season'], primary['episode'], collection_type,
                          primary['name'], confidence, status, tuple(dict.fromkeys(reasons)))


)


def _strip_provider_tail(value: str) -> str:
    """Retira la cola publicitaria de proveedores sin tocar el título."""
    return PROVIDER_TAIL.sub('', value).strip()


SEPARATORS = re.compile(r'[._]+')
MULTISPACE = re.compile(r'\s{2,}')
VIDEO_SUFFIXES = {'.mkv', '.mp4', '.avi', '.mov', '.wmv', '.m4v', '.mpeg', '.mpg', '.ts', '.webm', '.m2ts', '.flv', '.3gp', '.ogv', '.vob'}

def _effective_stem(path_obj: Path | PureWindowsPath) -> str:
    stem = path_obj.stem
    match = re.search(r'(?i)\.([a-z0-9]{2,5})$', stem)
    if match and f".{match.group(1).lower()}" in VIDEO_SUFFIXES:
        stem = stem[:match.start()]
    return stem


def _clean_title(raw: str) -> str:
    # Algunos proveedores anteponen el número del episodio duplicado:
    # "009 Banshee 3x09". Solo se elimina un prefijo con cero inicial,
    # nunca números que formen parte del título (por ejemplo, "1899").
    text = re.sub(r'(?i)^\s*0\d{1,3}\s*[-_. ]+\s*(?=[A-ZÁÉÍÓÚÜÑ])', '', raw)
    text = NOISE.sub(' ', text)
    # Los calificadores explícitos de volumen no forman parte del título ni
    # representan por sí solos un capítulo.
    text = re.sub(
        r'(?i)\b(?:vol(?:umen)?\.?|volume|tomo|parte|part|libro|book)\s*[-_. ]*0*\d{1,3}\b',
        ' ',
        text,
    )
    text = re.sub(r'\[(?:\s*(?:1080p|720p|480p|x264|x265|hevc|web[- .]?dl)\s*)\]', ' ', text, flags=re.I)
    text = SEPARATORS.sub(' ', text)
    text = re.sub(r'^[\s\-–—]+|[\s\-–—]+$', '', text)
    return MULTISPACE.sub(' ', text).strip()


def normalize_collection_name(value: str) -> str:
    """Clave conservadora para comparar nombres; no elimina calificadores."""
    normalized = unicodedata.normalize('NFKD', value.casefold())
    normalized = ''.join(ch for ch in normalized if not unicodedata.combining(ch))
    return re.sub(r'[^a-z0-9]+', ' ', normalized).strip()

def format_collection_display_name(value: str) -> str:
    """Normaliza títulos totalmente en minúsculas o mayúsculas a estilo legible.

    Usa capitalización de título en español (primera palabra en mayúscula) y
    conserva la capitalización mixta deliberada, por ejemplo iZombie.
    """
    text = re.sub(r'\s+', ' ', str(value or '')).strip()
    letters = ''.join(char for char in text if char.isalpha())
    if not letters or not (letters.islower() or letters.isupper()):
        return text
    words = text.lower().split(' ')
    if not words:
        return text
    return ' '.join([words[0][:1].upper() + words[0][1:], *words[1:]])


def extract_title_candidate(filename: str) -> str:
    """Extrae el nombre probable de una producción sin depender del orden."""
    path_obj = PureWindowsPath(filename) if '\\' in filename else Path(filename)
    text = _effective_stem(path_obj)
    text = NOISE.sub(' ', text)
    text = re.sub(r'\[[^]]*(?:1080p|720p|480p|2160p|x264|x265|hevc|web[- .]?dl)[^]]*\]', ' ', text, flags=re.I)
    marker_patterns = (
        r'(?<![a-z0-9])s\s*0*\d{1,2}\s*e\s*0*\d{1,4}(?!\d)',
        r'(?<![a-z0-9])t\s*0*\d{1,2}\s*e\s*0*\d{1,4}(?!\d)',
        r'(?<!\d)0*\d{1,2}\s*[x×]\s*0*\d{1,4}(?!\d)',
        r'\b(?:temporada|season)\s*0*\d{1,2}\b',
        r'\b0*\d{1,2}\s*(?:ª|a|ra)?\s*temporada\b',
        r'\b(?:cap[ií]tulo|cap|chapter|episodio|episode|ep)\s*[-_. ]*0*\d{1,4}\b',
        r'(?<![a-z0-9])t\s*0*\d{1,2}(?![a-z0-9])',
        r'(?<![a-z0-9])s\s*0*\d{1,2}(?![a-z0-9])',
        r'(?<![a-z0-9])(?:su|sess(?:ion)?)\s*0*\d{1,2}(?!\d)',
        r'(?<![a-z0-9])e\s*0*\d{1,4}(?!\d)',
        r'(?<![a-z0-9])0*\d{1,3}\s*(?:su|sess(?:ion)?|temp(?:orada)?|season|session|t|s)\s*0*\d{1,2}(?!\d)',
        r'(?<![a-z0-9])(?:su|sess(?:ion)?|t|s|temp(?:orada)?|season|session)\s*0*\d{1,2}\s*[-_. ]+\s*0*\d{1,4}(?!\d)',
        r'(?<![a-z0-9])[1-9]\d?\s*[-_.]\s*0*\d{1,4}(?!\d)',
    )
    for pattern in marker_patterns:
        text = re.sub(pattern, ' ', text, flags=re.I)
    text = re.sub(r'(?i)^\s*0*\d{1,4}\s*[-_. ]+\s*', '', text)
    text = re.sub(r'(?i)\s*[-_. ]+\d{1,4}\s*$', '', text)
    text = re.sub(r'\[[^]]*\]|\([^)]*(?:yts|rarbg|eztv|web-dl)[^)]*\)', ' ', text, flags=re.I)
    text = SEPARATORS.sub(' ', text)
    text = re.sub(r'^[\s\-–—]+|[\s\-–—]+$', '', text)
    return format_collection_display_name(MULTISPACE.sub(' ', text).strip())

def identify(path: str, *, parent_name: str | None = None, sibling_titles: tuple[str, ...] = (),
             aliases: dict[str, str | tuple[str, str]] | None = None) -> Identification:
    path_obj = PureWindowsPath(path) if '\\' in path else Path(path)
    name = NOISE.sub(lambda match: ' ' * len(match.group()), _effective_stem(path_obj)).rstrip()

    # Formato ya organizado por MediaRename: 03-Título T1.
    canonical = re.match(r'(?i)^(?P<episode>\d{1,4})\s*[-_.]\s*(?P<title>.+?)\s+(?:T|temporada|season)\s*0*(?P<season>\d{1,2})$', name.strip())
    if canonical:
        canonical_title = format_collection_display_name(_clean_title(canonical.group('title')))
        season_number = int(canonical.group('season'))
        episode_number = int(canonical.group('episode'))
        if canonical_title and episode_number > 0:
            if aliases:
                alias_value = aliases.get(normalize_collection_name(canonical_title))
                if alias_value:
                    if isinstance(alias_value, tuple):
                        alias_title, alias_type = alias_value
                        if alias_type not in {None, 'series'}:
                            return Identification(path, canonical_title, season_number, episode_number,
                                'unknown', 'canonical_series', 69, 'review',
                                ('El alias confirmado pertenece a un tipo distinto de colección.',))
                        canonical_title = alias_title
                    else:
                        canonical_title = alias_value
            return Identification(path, canonical_title, season_number, episode_number, 'series',
                'canonical_series', 99, 'auto_candidate',
                ('Formato canónico de serie reconocido; se validará ubicación y nombre final.',))
        if canonical_title:
            return Identification(path, canonical_title, season_number, episode_number, 'series',
                'canonical_series', 60, 'review',
                ('El número de episodio debe ser mayor que cero.',))

    # Formato canónico de novela: 003-Título, validado contra la carpeta padre.
    # Sin esa coincidencia no se interpreta un número inicial como capítulo.
    novel_canonical = re.match(r'(?i)^(?P<episode>\d{1,4})\s*[-_.]\s*(?P<title>.+)$', name.strip())
    if novel_canonical and parent_name:
        novel_title = _clean_title(novel_canonical.group('title'))
        episode_number = int(novel_canonical.group('episode'))
        if novel_title and normalize_collection_name(novel_title) == normalize_collection_name(parent_name):
            if episode_number <= 0:
                return Identification(path, parent_name, None, episode_number, 'novel',
                    'canonical_novel', 60, 'review',
                    ('El número de capítulo debe ser mayor que cero.',))
            canonical_novel_title = parent_name
            if aliases:
                alias_value = aliases.get(normalize_collection_name(parent_name))
                if alias_value:
                    if isinstance(alias_value, tuple):
                        alias_title, alias_type = alias_value
                        if alias_type not in {None, 'novel'}:
                            return Identification(path, parent_name, None, episode_number,
                                'unknown', 'canonical_novel', 69, 'review',
                                ('El alias confirmado pertenece a un tipo distinto de colección.',))
                        canonical_novel_title = alias_title
                    else:
                        canonical_novel_title = alias_value
            return Identification(path, canonical_novel_title, None, episode_number, 'novel',
                'canonical_novel', 99, 'auto_candidate',
                ('Nombre canónico de novela validado con su carpeta.',))

    matches = []
    for pattern_name, regex, score, kind in PATTERNS:
        for match in regex.finditer(name):
            season = int(match.group('season')) if 'season' in match.groupdict() and match.group('season') else None
            matches.append({
                'name': pattern_name, 'start': match.start(), 'end': match.end(),
                'season': season, 'episode': int(match.group('episode')),
                'score': score, 'kind': kind,
            })
    # Algunos proveedores separan el capítulo y la temporada con el título
    # en medio: "CAP 009 - Banshee - T03". Reconoce ambos marcadores aunque
    # no estén contiguos y extrae el título quitando los marcadores.
    if not any(item['season'] is not None for item in matches):
        season_markers = list(re.finditer(
            r'(?i)(?<![a-z0-9])(?:su|sess(?:ion)?|s|t)\s*0*(\d{1,2})(?!\d)|\b(?:temporada|season|session)\s*0*(\d{1,2})\b|\b0*(\d{1,2})\s*(?:ª|a|ra)?\s*temporada\b',
            name,
        ))
        episode_markers = list(re.finditer(
            r'(?i)(?:\b(?:cap[ií]tulo|cap|episodio|episode|ep)\s*[-_. ]*|(?<![a-z0-9])e\s*)0*(\d{1,4})(?!\d)',
            name,
        ))
        if len(season_markers) == 1 and len(episode_markers) == 1:
            sm, em = season_markers[0], episode_markers[0]
            season_value = int(next(group for group in sm.groups() if group))
            episode_value = int(em.group(1))
            matches.append({
                'name': 'loose_season_chapter',
                'start': min(sm.start(), em.start()),
                'end': max(sm.end(), em.end()),
                'season': season_value,
                'episode': episode_value,
                'score': 95,
                'kind': 'series',
            })

    # Formatos de proveedores que omiten una de las etiquetas:
    # "SUITS 04T7" = capítulo 4, temporada 7.
    compact_pair = re.compile(
        r'(?i)(?<![a-z0-9])0*(?P<episode>\d{1,3})\s*(?:Su|Sess(?:ion)?|Temp(?:orada)?|Season|T|S)\s*0*(?P<season>\d{1,2})(?!\d)'
    )
    for match in compact_pair.finditer(name):
        matches.append({'name': 'episode_before_season', 'start': match.start(),
            'end': match.end(), 'season': int(match.group('season')),
            'episode': int(match.group('episode')), 'score': 96, 'kind': 'series'})

    # "Banshee T3 006", "Banshee S03 6", "Banshee Temp 3 - 006".
    season_then_episode = re.compile(
        r'(?i)(?<![a-z0-9])(?:Su|Sess(?:ion)?|T|S|temp(?:orada)?|season|session)\s*0*(?P<season>\d{1,2})'
        r'\s*[-_. ]+\s*0*(?P<episode>\d{1,4})$'
    )
    for match in season_then_episode.finditer(name):
        matches.append({'name': 'season_then_unlabelled_episode', 'start': match.start(),
            'end': match.end(), 'season': int(match.group('season')),
            'episode': int(match.group('episode')), 'score': 95, 'kind': 'series'})

    # "Banshee 3-005", "Banshee 3.5": temporada sin cero inicial y capítulo final.
    numeric_pair = re.compile(
        r'(?i)(?<![a-z0-9])0*(?P<season>[1-9]\d?)\s*[-_.]\s*0*(?P<episode>\d{1,4})$'
    )
    for match in numeric_pair.finditer(name):
        if match.start() > 0:
            matches.append({'name': 'numeric_season_episode', 'start': match.start(),
                'end': match.end(), 'season': int(match.group('season')),
                'episode': int(match.group('episode')), 'score': 92, 'kind': 'series'})

    if not matches:
        return Identification(path, None, None, None, 'unknown', None, 0, 'review',
                              ('No se encontró un patrón explícito de episodio.',))

    matches.sort(key=lambda item: (item['start'], -(item['end'] - item['start']), -item['score']))
    # Un marcador general contenido dentro de uno más específico (Episode 03
    # dentro de Season 1 Episode 03) no constituye una segunda evidencia.
    filtered = []
    for candidate in matches:
        if any(candidate['start'] < accepted['end'] and candidate['end'] > accepted['start']
               for accepted in filtered):
            continue
        filtered.append(candidate)
    matches = filtered
    primary = matches[0]
    title = _clean_title(name[:primary['start']])
    if not title:
        # Admite marcadores al principio y también separados por el título.
        next_start = matches[1]['start'] if len(matches) > 1 else len(name)
        title = _clean_title(name[primary['end']:next_start])
    if not title or primary['name'] == 'loose_season_chapter':
        extracted = extract_title_candidate(name)
        if extracted:
            title = extracted

    reasons: list[str] = []
    conflicting = any(
        (item['season'], item['episode'], item['kind']) !=
        (primary['season'], primary['episode'], primary['kind'])
        for item in matches[1:]
    )
    if conflicting:
        reasons.append('Se encontraron marcadores de episodio contradictorios en el mismo nombre.')
    if not title:
        reasons.append('No se pudo extraer un título con seguridad.')
    if primary['kind'] == 'unknown' and primary['season'] is None:
        reasons.append('El patrón no permite determinar si es serie o novela.')
    if primary['name'] == 'E-number':
        reasons.append('El marcador E## puede ser ambiguo según el proveedor.')

    confidence = primary['score']
    if primary['episode'] <= 0:
        reasons.append('El número de episodio/capítulo debe ser mayor que cero.')
        confidence = min(confidence, 69)
    if conflicting or not title:
        confidence = min(confidence, 69)
    collection_type = primary['kind']
    status = 'auto_candidate' if confidence >= 90 and title and collection_type != 'unknown' and not conflicting else 'review'

    # Alias explícito previamente confirmado: solo reemplaza una coincidencia
    # exacta normalizada, nunca un título parecido.
    if title and aliases:
        alias_value = aliases.get(normalize_collection_name(title))
        if alias_value:
            if isinstance(alias_value, tuple):
                canonical, alias_type = alias_value
            else:
                canonical, alias_type = alias_value, None
            title = canonical
            if alias_type in {'series', 'novel'}:
                if collection_type == 'unknown':
                    collection_type = alias_type
                    reasons = [reason for reason in reasons if reason != 'El patrón no permite determinar si es serie o novela.']
                    reasons.append(f'Tipo {alias_type} confirmado mediante alias de colección.')
                elif collection_type != alias_type:
                    collection_type = 'unknown'
                    confidence = min(confidence, 69)
                    reasons.append('El tipo del alias confirmado contradice el patrón del archivo; requiere revisión.')
            reasons.append('Título reconocido mediante alias confirmado.')

    # Contexto de carpeta: se usa como evidencia, nunca para contradecir en
    # silencio un título explícito extraído del nombre del archivo.
    folder_title = _clean_title(parent_name or '')
    folder_title = re.sub(r'(?i)\b(?:temporada|season|t)\s*\d{1,2}\b', ' ', folder_title)
    folder_title = MULTISPACE.sub(' ', folder_title).strip(' -_')
    if folder_title and aliases:
        folder_alias = aliases.get(normalize_collection_name(folder_title))
        if isinstance(folder_alias, tuple):
            folder_title = folder_alias[0]
        elif isinstance(folder_alias, str):
            folder_title = folder_alias
    if folder_title and normalize_collection_name(folder_title) not in {'downloads', 'download', 'videos', 'video', 'peliculas', 'movies', 'media'}:
        if not title:
            title = folder_title
            confidence = min(max(confidence, 76), 89)
            reasons.append('Título provisional obtenido de la carpeta padre; requiere confirmación.')
        elif normalize_collection_name(title) != normalize_collection_name(folder_title):
            confidence = min(confidence, 69)
            status = 'review'
            reasons.append('El título explícito del archivo contradice el nombre de la carpeta padre.')

    # Los vecinos solo aportan título cuando al menos dos archivos coinciden
    # inequívocamente; no se usa el vecino para decidir temporada/episodio.
    if not title and sibling_titles:
        normalized = [normalize_collection_name(value) for value in sibling_titles if value.strip()]
        if normalized:
            counts: dict[str, int] = {}
            originals: dict[str, str] = {}
            for value in sibling_titles:
                key = normalize_collection_name(value)
                if key:
                    counts[key] = counts.get(key, 0) + 1
                    originals.setdefault(key, value)
            winner = max(counts, key=counts.get)
            if counts[winner] >= 2:
                title = originals[winner]
                confidence = min(max(confidence, 72), 84)
                status = 'review'
                reasons.append('Título provisional inferido de archivos vecinos; requiere confirmación.')

    # Vuelve a comprobar alias después de inferir título desde carpeta/vecinos.
    if title and aliases:
        alias_value = aliases.get(normalize_collection_name(title))
        if alias_value:
            if isinstance(alias_value, tuple):
                canonical, alias_type = alias_value
            else:
                canonical, alias_type = alias_value, None
            title = canonical
            if alias_type in {'series', 'novel'}:
                if collection_type == 'unknown':
                    collection_type = alias_type
                    reasons = [reason for reason in reasons if reason != 'El patrón no permite determinar si es serie o novela.']
                    reasons.append(f'Tipo {alias_type} confirmado mediante alias de colección.')
                elif collection_type != alias_type:
                    collection_type = 'unknown'
                    confidence = min(confidence, 69)
                    reasons.append('El tipo del alias confirmado contradice el patrón del archivo; requiere revisión.')
            alias_reason = 'Título reconocido mediante alias confirmado.'
            if alias_reason not in reasons:
                reasons.append(alias_reason)

    if conflicting or not title or collection_type == 'unknown' or confidence < 90:
        status = 'review'
    else:
        status = 'auto_candidate'
    title = format_collection_display_name(title) if title else title
    return Identification(path, title or None, primary['season'], primary['episode'], collection_type,
                          primary['name'], confidence, status, tuple(dict.fromkeys(reasons)))

, name)
        if trailing:
            raw_title = _clean_title(name[:trailing.start()])
            alias_value = aliases.get(normalize_collection_name(raw_title))
            if alias_value:
                if isinstance(alias_value, tuple):
                    canonical_title, alias_type = alias_value
                else:
                    canonical_title, alias_type = alias_value, 'unknown'
                if alias_type in {'series', 'novel'}:
                    season_value = None
                    score = 94 if alias_type == 'novel' else 82
                    if alias_type == 'series':
                        parent_season = re.search(
                            r'(?i)(?<![a-z0-9])(?:T|S|season|temporada)\s*0*(\d{1,2})(?!\d)',
                            parent_name or '',
                        )
                        if parent_season:
                            season_value = int(parent_season.group(1))
                            score = 94
                    matches.append({
                        'name': 'catalog_trailing_number', 'start': trailing.start(),
                        'end': trailing.end(), 'season': season_value,
                        'episode': int(trailing.group('episode')), 'score': score,
                        'kind': alias_type,
                    })

    if not matches:
        return Identification(path, None, None, None, 'unknown', None, 0, 'review',
                              ('No se encontró un patrón explícito de episodio.',))

    matches.sort(key=lambda item: (item['start'], -(item['end'] - item['start']), -item['score']))
    # Un marcador general contenido dentro de uno más específico (Episode 03
    # dentro de Season 1 Episode 03) no constituye una segunda evidencia.
    filtered = []
    for candidate in matches:
        if any(candidate['start'] < accepted['end'] and candidate['end'] > accepted['start']
               for accepted in filtered):
            continue
        filtered.append(candidate)
    matches = filtered
    primary = matches[0]
    title = _clean_title(name[:primary['start']])
    if not title:
        # Admite marcadores al principio y también separados por el título.
        next_start = matches[1]['start'] if len(matches) > 1 else len(name)
        title = _clean_title(name[primary['end']:next_start])
    if not title or primary['name'] == 'loose_season_chapter':
        extracted = extract_title_candidate(name)
        if extracted:
            title = extracted

    reasons: list[str] = []
    conflicting = any(
        (item['season'], item['episode'], item['kind']) !=
        (primary['season'], primary['episode'], primary['kind'])
        for item in matches[1:]
    )
    if conflicting:
        reasons.append('Se encontraron marcadores de episodio contradictorios en el mismo nombre.')
    if not title:
        reasons.append('No se pudo extraer un título con seguridad.')
    if primary['kind'] == 'unknown' and primary['season'] is None:
        reasons.append('El patrón no permite determinar si es serie o novela.')
    if primary['name'] == 'E-number':
        reasons.append('El marcador E## puede ser ambiguo según el proveedor.')

    confidence = primary['score']
    if primary['episode'] <= 0:
        reasons.append('El número de episodio/capítulo debe ser mayor que cero.')
        confidence = min(confidence, 69)
    if conflicting or not title:
        confidence = min(confidence, 69)
    collection_type = primary['kind']
    status = 'auto_candidate' if confidence >= 90 and title and collection_type != 'unknown' and not conflicting else 'review'

    # Alias explícito previamente confirmado: solo reemplaza una coincidencia
    # exacta normalizada, nunca un título parecido.
    if title and aliases:
        alias_value = aliases.get(normalize_collection_name(title))
        if alias_value:
            if isinstance(alias_value, tuple):
                canonical, alias_type = alias_value
            else:
                canonical, alias_type = alias_value, None
            title = canonical
            if alias_type in {'series', 'novel'}:
                if collection_type == 'unknown':
                    collection_type = alias_type
                    reasons = [reason for reason in reasons if reason != 'El patrón no permite determinar si es serie o novela.']
                    reasons.append(f'Tipo {alias_type} confirmado mediante alias de colección.')
                elif collection_type != alias_type:
                    collection_type = 'unknown'
                    confidence = min(confidence, 69)
                    reasons.append('El tipo del alias confirmado contradice el patrón del archivo; requiere revisión.')
            reasons.append('Título reconocido mediante alias confirmado.')

    # Contexto de carpeta: se usa como evidencia, nunca para contradecir en
    # silencio un título explícito extraído del nombre del archivo.
    folder_title = _clean_title(parent_name or '')
    folder_title = re.sub(r'(?i)\b(?:temporada|season|t)\s*\d{1,2}\b', ' ', folder_title)
    folder_title = MULTISPACE.sub(' ', folder_title).strip(' -_')
    if folder_title and aliases:
        folder_alias = aliases.get(normalize_collection_name(folder_title))
        if isinstance(folder_alias, tuple):
            folder_title = folder_alias[0]
        elif isinstance(folder_alias, str):
            folder_title = folder_alias
    if folder_title and normalize_collection_name(folder_title) not in {'downloads', 'download', 'videos', 'video', 'peliculas', 'movies', 'media'}:
        if not title:
            title = folder_title
            confidence = min(max(confidence, 76), 89)
            reasons.append('Título provisional obtenido de la carpeta padre; requiere confirmación.')
        elif normalize_collection_name(title) != normalize_collection_name(folder_title):
            confidence = min(confidence, 69)
            status = 'review'
            reasons.append('El título explícito del archivo contradice el nombre de la carpeta padre.')

    # Los vecinos solo aportan título cuando al menos dos archivos coinciden
    # inequívocamente; no se usa el vecino para decidir temporada/episodio.
    if not title and sibling_titles:
        normalized = [normalize_collection_name(value) for value in sibling_titles if value.strip()]
        if normalized:
            counts: dict[str, int] = {}
            originals: dict[str, str] = {}
            for value in sibling_titles:
                key = normalize_collection_name(value)
                if key:
                    counts[key] = counts.get(key, 0) + 1
                    originals.setdefault(key, value)
            winner = max(counts, key=counts.get)
            if counts[winner] >= 2:
                title = originals[winner]
                confidence = min(max(confidence, 72), 84)
                status = 'review'
                reasons.append('Título provisional inferido de archivos vecinos; requiere confirmación.')

    # Vuelve a comprobar alias después de inferir título desde carpeta/vecinos.
    if title and aliases:
        alias_value = aliases.get(normalize_collection_name(title))
        if alias_value:
            if isinstance(alias_value, tuple):
                canonical, alias_type = alias_value
            else:
                canonical, alias_type = alias_value, None
            title = canonical
            if alias_type in {'series', 'novel'}:
                if collection_type == 'unknown':
                    collection_type = alias_type
                    reasons = [reason for reason in reasons if reason != 'El patrón no permite determinar si es serie o novela.']
                    reasons.append(f'Tipo {alias_type} confirmado mediante alias de colección.')
                elif collection_type != alias_type:
                    collection_type = 'unknown'
                    confidence = min(confidence, 69)
                    reasons.append('El tipo del alias confirmado contradice el patrón del archivo; requiere revisión.')
            alias_reason = 'Título reconocido mediante alias confirmado.'
            if alias_reason not in reasons:
                reasons.append(alias_reason)

    if conflicting or not title or collection_type == 'unknown' or confidence < 90:
        status = 'review'
    else:
        status = 'auto_candidate'
    title = format_collection_display_name(title) if title else title
    return Identification(path, title or None, primary['season'], primary['episode'], collection_type,
                          primary['name'], confidence, status, tuple(dict.fromkeys(reasons)))


)


def _strip_provider_tail(value: str) -> str:
    """Retira la cola publicitaria de proveedores sin tocar el título."""
    return PROVIDER_TAIL.sub('', value).strip()


SEPARATORS = re.compile(r'[._]+')
MULTISPACE = re.compile(r'\s{2,}')
VIDEO_SUFFIXES = {'.mkv', '.mp4', '.avi', '.mov', '.wmv', '.m4v', '.mpeg', '.mpg', '.ts', '.webm', '.m2ts', '.flv', '.3gp', '.ogv', '.vob'}

def _effective_stem(path_obj: Path | PureWindowsPath) -> str:
    stem = path_obj.stem
    match = re.search(r'(?i)\.([a-z0-9]{2,5})$', stem)
    if match and f".{match.group(1).lower()}" in VIDEO_SUFFIXES:
        stem = stem[:match.start()]
    return stem


def _clean_title(raw: str) -> str:
    # Algunos proveedores anteponen el número del episodio duplicado:
    # "009 Banshee 3x09". Solo se elimina un prefijo con cero inicial,
    # nunca números que formen parte del título (por ejemplo, "1899").
    text = re.sub(r'(?i)^\s*0\d{1,3}\s*[-_. ]+\s*(?=[A-ZÁÉÍÓÚÜÑ])', '', raw)
    text = NOISE.sub(' ', text)
    # Los calificadores explícitos de volumen no forman parte del título ni
    # representan por sí solos un capítulo.
    text = re.sub(
        r'(?i)\b(?:vol(?:umen)?\.?|volume|tomo|parte|part|libro|book)\s*[-_. ]*0*\d{1,3}\b',
        ' ',
        text,
    )
    text = re.sub(r'\[(?:\s*(?:1080p|720p|480p|x264|x265|hevc|web[- .]?dl)\s*)\]', ' ', text, flags=re.I)
    text = SEPARATORS.sub(' ', text)
    text = re.sub(r'^[\s\-–—]+|[\s\-–—]+$', '', text)
    return MULTISPACE.sub(' ', text).strip()


def normalize_collection_name(value: str) -> str:
    """Clave conservadora para comparar nombres; no elimina calificadores."""
    normalized = unicodedata.normalize('NFKD', value.casefold())
    normalized = ''.join(ch for ch in normalized if not unicodedata.combining(ch))
    return re.sub(r'[^a-z0-9]+', ' ', normalized).strip()

def format_collection_display_name(value: str) -> str:
    """Normaliza títulos totalmente en minúsculas o mayúsculas a estilo legible.

    Usa capitalización de título en español (primera palabra en mayúscula) y
    conserva la capitalización mixta deliberada, por ejemplo iZombie.
    """
    text = re.sub(r'\s+', ' ', str(value or '')).strip()
    letters = ''.join(char for char in text if char.isalpha())
    if not letters or not (letters.islower() or letters.isupper()):
        return text
    words = text.lower().split(' ')
    if not words:
        return text
    return ' '.join([words[0][:1].upper() + words[0][1:], *words[1:]])


def extract_title_candidate(filename: str) -> str:
    """Extrae el nombre probable de una producción sin depender del orden."""
    path_obj = PureWindowsPath(filename) if '\\' in filename else Path(filename)
    text = _effective_stem(path_obj)
    text = NOISE.sub(' ', text)
    text = re.sub(r'\[[^]]*(?:1080p|720p|480p|2160p|x264|x265|hevc|web[- .]?dl)[^]]*\]', ' ', text, flags=re.I)
    marker_patterns = (
        r'(?<![a-z0-9])s\s*0*\d{1,2}\s*e\s*0*\d{1,4}(?!\d)',
        r'(?<![a-z0-9])t\s*0*\d{1,2}\s*e\s*0*\d{1,4}(?!\d)',
        r'(?<!\d)0*\d{1,2}\s*[x×]\s*0*\d{1,4}(?!\d)',
        r'\b(?:temporada|season)\s*0*\d{1,2}\b',
        r'\b0*\d{1,2}\s*(?:ª|a|ra)?\s*temporada\b',
        r'\b(?:cap[ií]tulo|cap|chapter|episodio|episode|ep)\s*[-_. ]*0*\d{1,4}\b',
        r'(?<![a-z0-9])t\s*0*\d{1,2}(?![a-z0-9])',
        r'(?<![a-z0-9])s\s*0*\d{1,2}(?![a-z0-9])',
        r'(?<![a-z0-9])(?:su|sess(?:ion)?)\s*0*\d{1,2}(?!\d)',
        r'(?<![a-z0-9])e\s*0*\d{1,4}(?!\d)',
        r'(?<![a-z0-9])0*\d{1,3}\s*(?:su|sess(?:ion)?|temp(?:orada)?|season|session|t|s)\s*0*\d{1,2}(?!\d)',
        r'(?<![a-z0-9])(?:su|sess(?:ion)?|t|s|temp(?:orada)?|season|session)\s*0*\d{1,2}\s*[-_. ]+\s*0*\d{1,4}(?!\d)',
        r'(?<![a-z0-9])[1-9]\d?\s*[-_.]\s*0*\d{1,4}(?!\d)',
    )
    for pattern in marker_patterns:
        text = re.sub(pattern, ' ', text, flags=re.I)
    text = re.sub(r'(?i)^\s*0*\d{1,4}\s*[-_. ]+\s*', '', text)
    text = re.sub(r'(?i)\s*[-_. ]+\d{1,4}\s*$', '', text)
    text = re.sub(r'\[[^]]*\]|\([^)]*(?:yts|rarbg|eztv|web-dl)[^)]*\)', ' ', text, flags=re.I)
    text = SEPARATORS.sub(' ', text)
    text = re.sub(r'^[\s\-–—]+|[\s\-–—]+$', '', text)
    return format_collection_display_name(MULTISPACE.sub(' ', text).strip())

def identify(path: str, *, parent_name: str | None = None, sibling_titles: tuple[str, ...] = (),
             aliases: dict[str, str | tuple[str, str]] | None = None) -> Identification:
    path_obj = PureWindowsPath(path) if '\\' in path else Path(path)
    name = NOISE.sub(lambda match: ' ' * len(match.group()), _effective_stem(path_obj)).rstrip()

    # Formato ya organizado por MediaRename: 03-Título T1.
    canonical = re.match(r'(?i)^(?P<episode>\d{1,4})\s*[-_.]\s*(?P<title>.+?)\s+(?:T|temporada|season)\s*0*(?P<season>\d{1,2})$', name.strip())
    if canonical:
        canonical_title = format_collection_display_name(_clean_title(canonical.group('title')))
        season_number = int(canonical.group('season'))
        episode_number = int(canonical.group('episode'))
        if canonical_title and episode_number > 0:
            if aliases:
                alias_value = aliases.get(normalize_collection_name(canonical_title))
                if alias_value:
                    if isinstance(alias_value, tuple):
                        alias_title, alias_type = alias_value
                        if alias_type not in {None, 'series'}:
                            return Identification(path, canonical_title, season_number, episode_number,
                                'unknown', 'canonical_series', 69, 'review',
                                ('El alias confirmado pertenece a un tipo distinto de colección.',))
                        canonical_title = alias_title
                    else:
                        canonical_title = alias_value
            return Identification(path, canonical_title, season_number, episode_number, 'series',
                'canonical_series', 99, 'auto_candidate',
                ('Formato canónico de serie reconocido; se validará ubicación y nombre final.',))
        if canonical_title:
            return Identification(path, canonical_title, season_number, episode_number, 'series',
                'canonical_series', 60, 'review',
                ('El número de episodio debe ser mayor que cero.',))

    # Formato canónico de novela: 003-Título, validado contra la carpeta padre.
    # Sin esa coincidencia no se interpreta un número inicial como capítulo.
    novel_canonical = re.match(r'(?i)^(?P<episode>\d{1,4})\s*[-_.]\s*(?P<title>.+)$', name.strip())
    if novel_canonical and parent_name:
        novel_title = _clean_title(novel_canonical.group('title'))
        episode_number = int(novel_canonical.group('episode'))
        if novel_title and normalize_collection_name(novel_title) == normalize_collection_name(parent_name):
            if episode_number <= 0:
                return Identification(path, parent_name, None, episode_number, 'novel',
                    'canonical_novel', 60, 'review',
                    ('El número de capítulo debe ser mayor que cero.',))
            canonical_novel_title = parent_name
            if aliases:
                alias_value = aliases.get(normalize_collection_name(parent_name))
                if alias_value:
                    if isinstance(alias_value, tuple):
                        alias_title, alias_type = alias_value
                        if alias_type not in {None, 'novel'}:
                            return Identification(path, parent_name, None, episode_number,
                                'unknown', 'canonical_novel', 69, 'review',
                                ('El alias confirmado pertenece a un tipo distinto de colección.',))
                        canonical_novel_title = alias_title
                    else:
                        canonical_novel_title = alias_value
            return Identification(path, canonical_novel_title, None, episode_number, 'novel',
                'canonical_novel', 99, 'auto_candidate',
                ('Nombre canónico de novela validado con su carpeta.',))

    matches = []
    for pattern_name, regex, score, kind in PATTERNS:
        for match in regex.finditer(name):
            season = int(match.group('season')) if 'season' in match.groupdict() and match.group('season') else None
            matches.append({
                'name': pattern_name, 'start': match.start(), 'end': match.end(),
                'season': season, 'episode': int(match.group('episode')),
                'score': score, 'kind': kind,
            })
    # Algunos proveedores separan el capítulo y la temporada con el título
    # en medio: "CAP 009 - Banshee - T03". Reconoce ambos marcadores aunque
    # no estén contiguos y extrae el título quitando los marcadores.
    if not any(item['season'] is not None for item in matches):
        season_markers = list(re.finditer(
            r'(?i)(?<![a-z0-9])(?:su|sess(?:ion)?|s|t)\s*0*(\d{1,2})(?!\d)|\b(?:temporada|season|session)\s*0*(\d{1,2})\b|\b0*(\d{1,2})\s*(?:ª|a|ra)?\s*temporada\b',
            name,
        ))
        episode_markers = list(re.finditer(
            r'(?i)(?:\b(?:cap[ií]tulo|cap|episodio|episode|ep)\s*[-_. ]*|(?<![a-z0-9])e\s*)0*(\d{1,4})(?!\d)',
            name,
        ))
        if len(season_markers) == 1 and len(episode_markers) == 1:
            sm, em = season_markers[0], episode_markers[0]
            season_value = int(next(group for group in sm.groups() if group))
            episode_value = int(em.group(1))
            matches.append({
                'name': 'loose_season_chapter',
                'start': min(sm.start(), em.start()),
                'end': max(sm.end(), em.end()),
                'season': season_value,
                'episode': episode_value,
                'score': 95,
                'kind': 'series',
            })

    # Formatos de proveedores que omiten una de las etiquetas:
    # "SUITS 04T7" = capítulo 4, temporada 7.
    compact_pair = re.compile(
        r'(?i)(?<![a-z0-9])0*(?P<episode>\d{1,3})\s*(?:Su|Sess(?:ion)?|Temp(?:orada)?|Season|T|S)\s*0*(?P<season>\d{1,2})(?!\d)'
    )
    for match in compact_pair.finditer(name):
        matches.append({'name': 'episode_before_season', 'start': match.start(),
            'end': match.end(), 'season': int(match.group('season')),
            'episode': int(match.group('episode')), 'score': 96, 'kind': 'series'})

    # "Banshee T3 006", "Banshee S03 6", "Banshee Temp 3 - 006".
    season_then_episode = re.compile(
        r'(?i)(?<![a-z0-9])(?:Su|Sess(?:ion)?|T|S|temp(?:orada)?|season|session)\s*0*(?P<season>\d{1,2})'
        r'\s*[-_. ]+\s*0*(?P<episode>\d{1,4})$'
    )
    for match in season_then_episode.finditer(name):
        matches.append({'name': 'season_then_unlabelled_episode', 'start': match.start(),
            'end': match.end(), 'season': int(match.group('season')),
            'episode': int(match.group('episode')), 'score': 95, 'kind': 'series'})

    # "Banshee 3-005", "Banshee 3.5": temporada sin cero inicial y capítulo final.
    numeric_pair = re.compile(
        r'(?i)(?<![a-z0-9])0*(?P<season>[1-9]\d?)\s*[-_.]\s*0*(?P<episode>\d{1,4})$'
    )
    for match in numeric_pair.finditer(name):
        if match.start() > 0:
            matches.append({'name': 'numeric_season_episode', 'start': match.start(),
                'end': match.end(), 'season': int(match.group('season')),
                'episode': int(match.group('episode')), 'score': 92, 'kind': 'series'})

    if not matches:
        return Identification(path, None, None, None, 'unknown', None, 0, 'review',
                              ('No se encontró un patrón explícito de episodio.',))

    matches.sort(key=lambda item: (item['start'], -(item['end'] - item['start']), -item['score']))
    # Un marcador general contenido dentro de uno más específico (Episode 03
    # dentro de Season 1 Episode 03) no constituye una segunda evidencia.
    filtered = []
    for candidate in matches:
        if any(candidate['start'] < accepted['end'] and candidate['end'] > accepted['start']
               for accepted in filtered):
            continue
        filtered.append(candidate)
    matches = filtered
    primary = matches[0]
    title = _clean_title(name[:primary['start']])
    if not title:
        # Admite marcadores al principio y también separados por el título.
        next_start = matches[1]['start'] if len(matches) > 1 else len(name)
        title = _clean_title(name[primary['end']:next_start])
    if not title or primary['name'] == 'loose_season_chapter':
        extracted = extract_title_candidate(name)
        if extracted:
            title = extracted

    reasons: list[str] = []
    conflicting = any(
        (item['season'], item['episode'], item['kind']) !=
        (primary['season'], primary['episode'], primary['kind'])
        for item in matches[1:]
    )
    if conflicting:
        reasons.append('Se encontraron marcadores de episodio contradictorios en el mismo nombre.')
    if not title:
        reasons.append('No se pudo extraer un título con seguridad.')
    if primary['kind'] == 'unknown' and primary['season'] is None:
        reasons.append('El patrón no permite determinar si es serie o novela.')
    if primary['name'] == 'E-number':
        reasons.append('El marcador E## puede ser ambiguo según el proveedor.')

    confidence = primary['score']
    if primary['episode'] <= 0:
        reasons.append('El número de episodio/capítulo debe ser mayor que cero.')
        confidence = min(confidence, 69)
    if conflicting or not title:
        confidence = min(confidence, 69)
    collection_type = primary['kind']
    status = 'auto_candidate' if confidence >= 90 and title and collection_type != 'unknown' and not conflicting else 'review'

    # Alias explícito previamente confirmado: solo reemplaza una coincidencia
    # exacta normalizada, nunca un título parecido.
    if title and aliases:
        alias_value = aliases.get(normalize_collection_name(title))
        if alias_value:
            if isinstance(alias_value, tuple):
                canonical, alias_type = alias_value
            else:
                canonical, alias_type = alias_value, None
            title = canonical
            if alias_type in {'series', 'novel'}:
                if collection_type == 'unknown':
                    collection_type = alias_type
                    reasons = [reason for reason in reasons if reason != 'El patrón no permite determinar si es serie o novela.']
                    reasons.append(f'Tipo {alias_type} confirmado mediante alias de colección.')
                elif collection_type != alias_type:
                    collection_type = 'unknown'
                    confidence = min(confidence, 69)
                    reasons.append('El tipo del alias confirmado contradice el patrón del archivo; requiere revisión.')
            reasons.append('Título reconocido mediante alias confirmado.')

    # Contexto de carpeta: se usa como evidencia, nunca para contradecir en
    # silencio un título explícito extraído del nombre del archivo.
    folder_title = _clean_title(parent_name or '')
    folder_title = re.sub(r'(?i)\b(?:temporada|season|t)\s*\d{1,2}\b', ' ', folder_title)
    folder_title = MULTISPACE.sub(' ', folder_title).strip(' -_')
    if folder_title and aliases:
        folder_alias = aliases.get(normalize_collection_name(folder_title))
        if isinstance(folder_alias, tuple):
            folder_title = folder_alias[0]
        elif isinstance(folder_alias, str):
            folder_title = folder_alias
    if folder_title and normalize_collection_name(folder_title) not in {'downloads', 'download', 'videos', 'video', 'peliculas', 'movies', 'media'}:
        if not title:
            title = folder_title
            confidence = min(max(confidence, 76), 89)
            reasons.append('Título provisional obtenido de la carpeta padre; requiere confirmación.')
        elif normalize_collection_name(title) != normalize_collection_name(folder_title):
            confidence = min(confidence, 69)
            status = 'review'
            reasons.append('El título explícito del archivo contradice el nombre de la carpeta padre.')

    # Los vecinos solo aportan título cuando al menos dos archivos coinciden
    # inequívocamente; no se usa el vecino para decidir temporada/episodio.
    if not title and sibling_titles:
        normalized = [normalize_collection_name(value) for value in sibling_titles if value.strip()]
        if normalized:
            counts: dict[str, int] = {}
            originals: dict[str, str] = {}
            for value in sibling_titles:
                key = normalize_collection_name(value)
                if key:
                    counts[key] = counts.get(key, 0) + 1
                    originals.setdefault(key, value)
            winner = max(counts, key=counts.get)
            if counts[winner] >= 2:
                title = originals[winner]
                confidence = min(max(confidence, 72), 84)
                status = 'review'
                reasons.append('Título provisional inferido de archivos vecinos; requiere confirmación.')

    # Vuelve a comprobar alias después de inferir título desde carpeta/vecinos.
    if title and aliases:
        alias_value = aliases.get(normalize_collection_name(title))
        if alias_value:
            if isinstance(alias_value, tuple):
                canonical, alias_type = alias_value
            else:
                canonical, alias_type = alias_value, None
            title = canonical
            if alias_type in {'series', 'novel'}:
                if collection_type == 'unknown':
                    collection_type = alias_type
                    reasons = [reason for reason in reasons if reason != 'El patrón no permite determinar si es serie o novela.']
                    reasons.append(f'Tipo {alias_type} confirmado mediante alias de colección.')
                elif collection_type != alias_type:
                    collection_type = 'unknown'
                    confidence = min(confidence, 69)
                    reasons.append('El tipo del alias confirmado contradice el patrón del archivo; requiere revisión.')
            alias_reason = 'Título reconocido mediante alias confirmado.'
            if alias_reason not in reasons:
                reasons.append(alias_reason)

    if conflicting or not title or collection_type == 'unknown' or confidence < 90:
        status = 'review'
    else:
        status = 'auto_candidate'
    title = format_collection_display_name(title) if title else title
    return Identification(path, title or None, primary['season'], primary['episode'], collection_type,
                          primary['name'], confidence, status, tuple(dict.fromkeys(reasons)))


    )
    for match in ordinal_season_then_episode.finditer(name):
        matches.append({'name': 'ordinal_season_episode', 'start': match.start(),
            'end': match.end(), 'season': int(match.group('season')),
            'episode': int(match.group('episode')), 'score': 96, 'kind': 'series'})

    # Formatos de proveedores que omiten una de las etiquetas:
    # "SUITS 04T7" = capítulo 4, temporada 7.
    compact_pair = re.compile(
        r'(?i)(?<![a-z0-9])0*(?P<episode>\d{1,3})\s*(?:Su|Sess(?:ion)?|Temp(?:orada)?|Season|T|S)\s*0*(?P<season>\d{1,2})(?!\d)'
    )
    for match in compact_pair.finditer(name):
        matches.append({'name': 'episode_before_season', 'start': match.start(),
            'end': match.end(), 'season': int(match.group('season')),
            'episode': int(match.group('episode')), 'score': 96, 'kind': 'series'})

    # "Banshee T3 006", "Banshee S03 6", "Banshee Temp 3 - 006".
    season_then_episode = re.compile(
        r'(?i)(?<![a-z0-9])(?:Su|Sess(?:ion)?|T|S|temp(?:orada)?|season|session)\s*0*(?P<season>\d{1,2})'
        r'\s*[-_. ]+\s*0*(?P<episode>\d{1,4})$'
    )
    for match in season_then_episode.finditer(name):
        matches.append({'name': 'season_then_unlabelled_episode', 'start': match.start(),
            'end': match.end(), 'season': int(match.group('season')),
            'episode': int(match.group('episode')), 'score': 95, 'kind': 'series'})

    # "Banshee 3-005", "Banshee 3.5": temporada sin cero inicial y capítulo final.
    numeric_pair = re.compile(
        r'(?i)(?<![a-z0-9])0*(?P<season>[1-9]\d?)\s*[-_.]\s*0*(?P<episode>\d{1,4})$'
    )
    for match in numeric_pair.finditer(name):
        if match.start() > 0:
            matches.append({'name': 'numeric_season_episode', 'start': match.start(),
                'end': match.end(), 'season': int(match.group('season')),
                'episode': int(match.group('episode')), 'score': 92, 'kind': 'series'})

    if not matches:
        return Identification(path, None, None, None, 'unknown', None, 0, 'review',
                              ('No se encontró un patrón explícito de episodio.',))

    matches.sort(key=lambda item: (item['start'], -(item['end'] - item['start']), -item['score']))
    # Un marcador general contenido dentro de uno más específico (Episode 03
    # dentro de Season 1 Episode 03) no constituye una segunda evidencia.
    filtered = []
    for candidate in matches:
        if any(candidate['start'] < accepted['end'] and candidate['end'] > accepted['start']
               for accepted in filtered):
            continue
        filtered.append(candidate)
    matches = filtered
    primary = matches[0]
    title = _clean_title(name[:primary['start']])
    if not title:
        # Admite marcadores al principio y también separados por el título.
        next_start = matches[1]['start'] if len(matches) > 1 else len(name)
        title = _clean_title(name[primary['end']:next_start])
    if not title or primary['name'] == 'loose_season_chapter':
        extracted = extract_title_candidate(name)
        if extracted:
            title = extracted

    reasons: list[str] = []
    conflicting = any(
        (item['season'], item['episode'], item['kind']) !=
        (primary['season'], primary['episode'], primary['kind'])
        for item in matches[1:]
    )
    if conflicting:
        reasons.append('Se encontraron marcadores de episodio contradictorios en el mismo nombre.')
    if not title:
        reasons.append('No se pudo extraer un título con seguridad.')
    if primary['kind'] == 'unknown' and primary['season'] is None:
        reasons.append('El patrón no permite determinar si es serie o novela.')
    if primary['name'] == 'E-number':
        reasons.append('El marcador E## puede ser ambiguo según el proveedor.')

    confidence = primary['score']
    if primary['episode'] <= 0:
        reasons.append('El número de episodio/capítulo debe ser mayor que cero.')
        confidence = min(confidence, 69)
    if conflicting or not title:
        confidence = min(confidence, 69)
    collection_type = primary['kind']
    status = 'auto_candidate' if confidence >= 90 and title and collection_type != 'unknown' and not conflicting else 'review'

    # Alias explícito previamente confirmado: solo reemplaza una coincidencia
    # exacta normalizada, nunca un título parecido.
    if title and aliases:
        alias_value = aliases.get(normalize_collection_name(title))
        if alias_value:
            if isinstance(alias_value, tuple):
                canonical, alias_type = alias_value
            else:
                canonical, alias_type = alias_value, None
            title = canonical
            if alias_type in {'series', 'novel'}:
                if collection_type == 'unknown':
                    collection_type = alias_type
                    reasons = [reason for reason in reasons if reason != 'El patrón no permite determinar si es serie o novela.']
                    reasons.append(f'Tipo {alias_type} confirmado mediante alias de colección.')
                elif collection_type != alias_type:
                    collection_type = 'unknown'
                    confidence = min(confidence, 69)
                    reasons.append('El tipo del alias confirmado contradice el patrón del archivo; requiere revisión.')
            reasons.append('Título reconocido mediante alias confirmado.')

    # Contexto de carpeta: se usa como evidencia, nunca para contradecir en
    # silencio un título explícito extraído del nombre del archivo.
    folder_title = _clean_title(parent_name or '')
    folder_title = re.sub(r'(?i)\b(?:temporada|season|t)\s*\d{1,2}\b', ' ', folder_title)
    folder_title = MULTISPACE.sub(' ', folder_title).strip(' -_')
    if folder_title and aliases:
        folder_alias = aliases.get(normalize_collection_name(folder_title))
        if isinstance(folder_alias, tuple):
            folder_title = folder_alias[0]
        elif isinstance(folder_alias, str):
            folder_title = folder_alias
    if folder_title and normalize_collection_name(folder_title) not in {'downloads', 'download', 'videos', 'video', 'peliculas', 'movies', 'media'}:
        if not title:
            title = folder_title
            confidence = min(max(confidence, 76), 89)
            reasons.append('Título provisional obtenido de la carpeta padre; requiere confirmación.')
        elif normalize_collection_name(title) != normalize_collection_name(folder_title):
            confidence = min(confidence, 69)
            status = 'review'
            reasons.append('El título explícito del archivo contradice el nombre de la carpeta padre.')

    # Los vecinos solo aportan título cuando al menos dos archivos coinciden
    # inequívocamente; no se usa el vecino para decidir temporada/episodio.
    if not title and sibling_titles:
        normalized = [normalize_collection_name(value) for value in sibling_titles if value.strip()]
        if normalized:
            counts: dict[str, int] = {}
            originals: dict[str, str] = {}
            for value in sibling_titles:
                key = normalize_collection_name(value)
                if key:
                    counts[key] = counts.get(key, 0) + 1
                    originals.setdefault(key, value)
            winner = max(counts, key=counts.get)
            if counts[winner] >= 2:
                title = originals[winner]
                confidence = min(max(confidence, 72), 84)
                status = 'review'
                reasons.append('Título provisional inferido de archivos vecinos; requiere confirmación.')

    # Vuelve a comprobar alias después de inferir título desde carpeta/vecinos.
    if title and aliases:
        alias_value = aliases.get(normalize_collection_name(title))
        if alias_value:
            if isinstance(alias_value, tuple):
                canonical, alias_type = alias_value
            else:
                canonical, alias_type = alias_value, None
            title = canonical
            if alias_type in {'series', 'novel'}:
                if collection_type == 'unknown':
                    collection_type = alias_type
                    reasons = [reason for reason in reasons if reason != 'El patrón no permite determinar si es serie o novela.']
                    reasons.append(f'Tipo {alias_type} confirmado mediante alias de colección.')
                elif collection_type != alias_type:
                    collection_type = 'unknown'
                    confidence = min(confidence, 69)
                    reasons.append('El tipo del alias confirmado contradice el patrón del archivo; requiere revisión.')
            alias_reason = 'Título reconocido mediante alias confirmado.'
            if alias_reason not in reasons:
                reasons.append(alias_reason)

    if conflicting or not title or collection_type == 'unknown' or confidence < 90:
        status = 'review'
    else:
        status = 'auto_candidate'
    title = format_collection_display_name(title) if title else title
    return Identification(path, title or None, primary['season'], primary['episode'], collection_type,
                          primary['name'], confidence, status, tuple(dict.fromkeys(reasons)))


)


def _strip_provider_tail(value: str) -> str:
    """Retira la cola publicitaria de proveedores sin tocar el título."""
    return PROVIDER_TAIL.sub('', value).strip()


SEPARATORS = re.compile(r'[._]+')
MULTISPACE = re.compile(r'\s{2,}')
VIDEO_SUFFIXES = {'.mkv', '.mp4', '.avi', '.mov', '.wmv', '.m4v', '.mpeg', '.mpg', '.ts', '.webm', '.m2ts', '.flv', '.3gp', '.ogv', '.vob'}

def _effective_stem(path_obj: Path | PureWindowsPath) -> str:
    stem = path_obj.stem
    match = re.search(r'(?i)\.([a-z0-9]{2,5})$', stem)
    if match and f".{match.group(1).lower()}" in VIDEO_SUFFIXES:
        stem = stem[:match.start()]
    return stem


def _clean_title(raw: str) -> str:
    # Algunos proveedores anteponen el número del episodio duplicado:
    # "009 Banshee 3x09". Solo se elimina un prefijo con cero inicial,
    # nunca números que formen parte del título (por ejemplo, "1899").
    text = re.sub(r'(?i)^\s*0\d{1,3}\s*[-_. ]+\s*(?=[A-ZÁÉÍÓÚÜÑ])', '', raw)
    text = NOISE.sub(' ', text)
    # Los calificadores explícitos de volumen no forman parte del título ni
    # representan por sí solos un capítulo.
    text = re.sub(
        r'(?i)\b(?:vol(?:umen)?\.?|volume|tomo|parte|part|libro|book)\s*[-_. ]*0*\d{1,3}\b',
        ' ',
        text,
    )
    text = re.sub(r'\[(?:\s*(?:1080p|720p|480p|x264|x265|hevc|web[- .]?dl)\s*)\]', ' ', text, flags=re.I)
    text = SEPARATORS.sub(' ', text)
    text = re.sub(r'^[\s\-–—]+|[\s\-–—]+$', '', text)
    return MULTISPACE.sub(' ', text).strip()


def normalize_collection_name(value: str) -> str:
    """Clave conservadora para comparar nombres; no elimina calificadores."""
    normalized = unicodedata.normalize('NFKD', value.casefold())
    normalized = ''.join(ch for ch in normalized if not unicodedata.combining(ch))
    return re.sub(r'[^a-z0-9]+', ' ', normalized).strip()

def format_collection_display_name(value: str) -> str:
    """Normaliza títulos totalmente en minúsculas o mayúsculas a estilo legible.

    Usa capitalización de título en español (primera palabra en mayúscula) y
    conserva la capitalización mixta deliberada, por ejemplo iZombie.
    """
    text = re.sub(r'\s+', ' ', str(value or '')).strip()
    letters = ''.join(char for char in text if char.isalpha())
    if not letters or not (letters.islower() or letters.isupper()):
        return text
    words = text.lower().split(' ')
    if not words:
        return text
    return ' '.join([words[0][:1].upper() + words[0][1:], *words[1:]])


def extract_title_candidate(filename: str) -> str:
    """Extrae el nombre probable de una producción sin depender del orden."""
    path_obj = PureWindowsPath(filename) if '\\' in filename else Path(filename)
    text = _effective_stem(path_obj)
    text = NOISE.sub(' ', text)
    text = re.sub(r'\[[^]]*(?:1080p|720p|480p|2160p|x264|x265|hevc|web[- .]?dl)[^]]*\]', ' ', text, flags=re.I)
    marker_patterns = (
        r'(?<![a-z0-9])s\s*0*\d{1,2}\s*e\s*0*\d{1,4}(?!\d)',
        r'(?<![a-z0-9])t\s*0*\d{1,2}\s*e\s*0*\d{1,4}(?!\d)',
        r'(?<!\d)0*\d{1,2}\s*[x×]\s*0*\d{1,4}(?!\d)',
        r'\b(?:temporada|season)\s*0*\d{1,2}\b',
        r'\b0*\d{1,2}\s*(?:ª|a|ra)?\s*temporada\b',
        r'\b(?:cap[ií]tulo|cap|chapter|episodio|episode|ep)\s*[-_. ]*0*\d{1,4}\b',
        r'(?<![a-z0-9])t\s*0*\d{1,2}(?![a-z0-9])',
        r'(?<![a-z0-9])s\s*0*\d{1,2}(?![a-z0-9])',
        r'(?<![a-z0-9])(?:su|sess(?:ion)?)\s*0*\d{1,2}(?!\d)',
        r'(?<![a-z0-9])e\s*0*\d{1,4}(?!\d)',
        r'(?<![a-z0-9])0*\d{1,3}\s*(?:su|sess(?:ion)?|temp(?:orada)?|season|session|t|s)\s*0*\d{1,2}(?!\d)',
        r'(?<![a-z0-9])(?:su|sess(?:ion)?|t|s|temp(?:orada)?|season|session)\s*0*\d{1,2}\s*[-_. ]+\s*0*\d{1,4}(?!\d)',
        r'(?<![a-z0-9])[1-9]\d?\s*[-_.]\s*0*\d{1,4}(?!\d)',
    )
    for pattern in marker_patterns:
        text = re.sub(pattern, ' ', text, flags=re.I)
    text = re.sub(r'(?i)^\s*0*\d{1,4}\s*[-_. ]+\s*', '', text)
    text = re.sub(r'(?i)\s*[-_. ]+\d{1,4}\s*$', '', text)
    text = re.sub(r'\[[^]]*\]|\([^)]*(?:yts|rarbg|eztv|web-dl)[^)]*\)', ' ', text, flags=re.I)
    text = SEPARATORS.sub(' ', text)
    text = re.sub(r'^[\s\-–—]+|[\s\-–—]+$', '', text)
    return format_collection_display_name(MULTISPACE.sub(' ', text).strip())

def identify(path: str, *, parent_name: str | None = None, sibling_titles: tuple[str, ...] = (),
             aliases: dict[str, str | tuple[str, str]] | None = None) -> Identification:
    path_obj = PureWindowsPath(path) if '\\' in path else Path(path)
    name = NOISE.sub(lambda match: ' ' * len(match.group()), _effective_stem(path_obj)).rstrip()

    # Formato ya organizado por MediaRename: 03-Título T1.
    canonical = re.match(r'(?i)^(?P<episode>\d{1,4})\s*[-_.]\s*(?P<title>.+?)\s+(?:T|temporada|season)\s*0*(?P<season>\d{1,2})$', name.strip())
    if canonical:
        canonical_title = format_collection_display_name(_clean_title(canonical.group('title')))
        season_number = int(canonical.group('season'))
        episode_number = int(canonical.group('episode'))
        if canonical_title and episode_number > 0:
            if aliases:
                alias_value = aliases.get(normalize_collection_name(canonical_title))
                if alias_value:
                    if isinstance(alias_value, tuple):
                        alias_title, alias_type = alias_value
                        if alias_type not in {None, 'series'}:
                            return Identification(path, canonical_title, season_number, episode_number,
                                'unknown', 'canonical_series', 69, 'review',
                                ('El alias confirmado pertenece a un tipo distinto de colección.',))
                        canonical_title = alias_title
                    else:
                        canonical_title = alias_value
            return Identification(path, canonical_title, season_number, episode_number, 'series',
                'canonical_series', 99, 'auto_candidate',
                ('Formato canónico de serie reconocido; se validará ubicación y nombre final.',))
        if canonical_title:
            return Identification(path, canonical_title, season_number, episode_number, 'series',
                'canonical_series', 60, 'review',
                ('El número de episodio debe ser mayor que cero.',))

    # Formato canónico de novela: 003-Título, validado contra la carpeta padre.
    # Sin esa coincidencia no se interpreta un número inicial como capítulo.
    novel_canonical = re.match(r'(?i)^(?P<episode>\d{1,4})\s*[-_.]\s*(?P<title>.+)$', name.strip())
    if novel_canonical and parent_name:
        novel_title = _clean_title(novel_canonical.group('title'))
        episode_number = int(novel_canonical.group('episode'))
        if novel_title and normalize_collection_name(novel_title) == normalize_collection_name(parent_name):
            if episode_number <= 0:
                return Identification(path, parent_name, None, episode_number, 'novel',
                    'canonical_novel', 60, 'review',
                    ('El número de capítulo debe ser mayor que cero.',))
            canonical_novel_title = parent_name
            if aliases:
                alias_value = aliases.get(normalize_collection_name(parent_name))
                if alias_value:
                    if isinstance(alias_value, tuple):
                        alias_title, alias_type = alias_value
                        if alias_type not in {None, 'novel'}:
                            return Identification(path, parent_name, None, episode_number,
                                'unknown', 'canonical_novel', 69, 'review',
                                ('El alias confirmado pertenece a un tipo distinto de colección.',))
                        canonical_novel_title = alias_title
                    else:
                        canonical_novel_title = alias_value
            return Identification(path, canonical_novel_title, None, episode_number, 'novel',
                'canonical_novel', 99, 'auto_candidate',
                ('Nombre canónico de novela validado con su carpeta.',))

    matches = []
    for pattern_name, regex, score, kind in PATTERNS:
        for match in regex.finditer(name):
            season = int(match.group('season')) if 'season' in match.groupdict() and match.group('season') else None
            matches.append({
                'name': pattern_name, 'start': match.start(), 'end': match.end(),
                'season': season, 'episode': int(match.group('episode')),
                'score': score, 'kind': kind,
            })
    # Algunos proveedores separan el capítulo y la temporada con el título
    # en medio: "CAP 009 - Banshee - T03". Reconoce ambos marcadores aunque
    # no estén contiguos y extrae el título quitando los marcadores.
    if not any(item['season'] is not None for item in matches):
        season_markers = list(re.finditer(
            r'(?i)(?<![a-z0-9])(?:su|sess(?:ion)?|s|t)\s*0*(\d{1,2})(?!\d)|\b(?:temporada|season|session)\s*0*(\d{1,2})\b|\b0*(\d{1,2})\s*(?:ª|a|ra)?\s*temporada\b',
            name,
        ))
        episode_markers = list(re.finditer(
            r'(?i)(?:\b(?:cap[ií]tulo|cap|episodio|episode|ep)\s*[-_. ]*|(?<![a-z0-9])e\s*)0*(\d{1,4})(?!\d)',
            name,
        ))
        if len(season_markers) == 1 and len(episode_markers) == 1:
            sm, em = season_markers[0], episode_markers[0]
            season_value = int(next(group for group in sm.groups() if group))
            episode_value = int(em.group(1))
            matches.append({
                'name': 'loose_season_chapter',
                'start': min(sm.start(), em.start()),
                'end': max(sm.end(), em.end()),
                'season': season_value,
                'episode': episode_value,
                'score': 95,
                'kind': 'series',
            })

    # Formatos de proveedores que omiten una de las etiquetas:
    # "SUITS 04T7" = capítulo 4, temporada 7.
    compact_pair = re.compile(
        r'(?i)(?<![a-z0-9])0*(?P<episode>\d{1,3})\s*(?:Su|Sess(?:ion)?|Temp(?:orada)?|Season|T|S)\s*0*(?P<season>\d{1,2})(?!\d)'
    )
    for match in compact_pair.finditer(name):
        matches.append({'name': 'episode_before_season', 'start': match.start(),
            'end': match.end(), 'season': int(match.group('season')),
            'episode': int(match.group('episode')), 'score': 96, 'kind': 'series'})

    # "Banshee T3 006", "Banshee S03 6", "Banshee Temp 3 - 006".
    season_then_episode = re.compile(
        r'(?i)(?<![a-z0-9])(?:Su|Sess(?:ion)?|T|S|temp(?:orada)?|season|session)\s*0*(?P<season>\d{1,2})'
        r'\s*[-_. ]+\s*0*(?P<episode>\d{1,4})$'
    )
    for match in season_then_episode.finditer(name):
        matches.append({'name': 'season_then_unlabelled_episode', 'start': match.start(),
            'end': match.end(), 'season': int(match.group('season')),
            'episode': int(match.group('episode')), 'score': 95, 'kind': 'series'})

    # "Banshee 3-005", "Banshee 3.5": temporada sin cero inicial y capítulo final.
    numeric_pair = re.compile(
        r'(?i)(?<![a-z0-9])0*(?P<season>[1-9]\d?)\s*[-_.]\s*0*(?P<episode>\d{1,4})$'
    )
    for match in numeric_pair.finditer(name):
        if match.start() > 0:
            matches.append({'name': 'numeric_season_episode', 'start': match.start(),
                'end': match.end(), 'season': int(match.group('season')),
                'episode': int(match.group('episode')), 'score': 92, 'kind': 'series'})

    if not matches:
        return Identification(path, None, None, None, 'unknown', None, 0, 'review',
                              ('No se encontró un patrón explícito de episodio.',))

    matches.sort(key=lambda item: (item['start'], -(item['end'] - item['start']), -item['score']))
    # Un marcador general contenido dentro de uno más específico (Episode 03
    # dentro de Season 1 Episode 03) no constituye una segunda evidencia.
    filtered = []
    for candidate in matches:
        if any(candidate['start'] < accepted['end'] and candidate['end'] > accepted['start']
               for accepted in filtered):
            continue
        filtered.append(candidate)
    matches = filtered
    primary = matches[0]
    title = _clean_title(name[:primary['start']])
    if not title:
        # Admite marcadores al principio y también separados por el título.
        next_start = matches[1]['start'] if len(matches) > 1 else len(name)
        title = _clean_title(name[primary['end']:next_start])
    if not title or primary['name'] == 'loose_season_chapter':
        extracted = extract_title_candidate(name)
        if extracted:
            title = extracted

    reasons: list[str] = []
    conflicting = any(
        (item['season'], item['episode'], item['kind']) !=
        (primary['season'], primary['episode'], primary['kind'])
        for item in matches[1:]
    )
    if conflicting:
        reasons.append('Se encontraron marcadores de episodio contradictorios en el mismo nombre.')
    if not title:
        reasons.append('No se pudo extraer un título con seguridad.')
    if primary['kind'] == 'unknown' and primary['season'] is None:
        reasons.append('El patrón no permite determinar si es serie o novela.')
    if primary['name'] == 'E-number':
        reasons.append('El marcador E## puede ser ambiguo según el proveedor.')

    confidence = primary['score']
    if primary['episode'] <= 0:
        reasons.append('El número de episodio/capítulo debe ser mayor que cero.')
        confidence = min(confidence, 69)
    if conflicting or not title:
        confidence = min(confidence, 69)
    collection_type = primary['kind']
    status = 'auto_candidate' if confidence >= 90 and title and collection_type != 'unknown' and not conflicting else 'review'

    # Alias explícito previamente confirmado: solo reemplaza una coincidencia
    # exacta normalizada, nunca un título parecido.
    if title and aliases:
        alias_value = aliases.get(normalize_collection_name(title))
        if alias_value:
            if isinstance(alias_value, tuple):
                canonical, alias_type = alias_value
            else:
                canonical, alias_type = alias_value, None
            title = canonical
            if alias_type in {'series', 'novel'}:
                if collection_type == 'unknown':
                    collection_type = alias_type
                    reasons = [reason for reason in reasons if reason != 'El patrón no permite determinar si es serie o novela.']
                    reasons.append(f'Tipo {alias_type} confirmado mediante alias de colección.')
                elif collection_type != alias_type:
                    collection_type = 'unknown'
                    confidence = min(confidence, 69)
                    reasons.append('El tipo del alias confirmado contradice el patrón del archivo; requiere revisión.')
            reasons.append('Título reconocido mediante alias confirmado.')

    # Contexto de carpeta: se usa como evidencia, nunca para contradecir en
    # silencio un título explícito extraído del nombre del archivo.
    folder_title = _clean_title(parent_name or '')
    folder_title = re.sub(r'(?i)\b(?:temporada|season|t)\s*\d{1,2}\b', ' ', folder_title)
    folder_title = MULTISPACE.sub(' ', folder_title).strip(' -_')
    if folder_title and aliases:
        folder_alias = aliases.get(normalize_collection_name(folder_title))
        if isinstance(folder_alias, tuple):
            folder_title = folder_alias[0]
        elif isinstance(folder_alias, str):
            folder_title = folder_alias
    if folder_title and normalize_collection_name(folder_title) not in {'downloads', 'download', 'videos', 'video', 'peliculas', 'movies', 'media'}:
        if not title:
            title = folder_title
            confidence = min(max(confidence, 76), 89)
            reasons.append('Título provisional obtenido de la carpeta padre; requiere confirmación.')
        elif normalize_collection_name(title) != normalize_collection_name(folder_title):
            confidence = min(confidence, 69)
            status = 'review'
            reasons.append('El título explícito del archivo contradice el nombre de la carpeta padre.')

    # Los vecinos solo aportan título cuando al menos dos archivos coinciden
    # inequívocamente; no se usa el vecino para decidir temporada/episodio.
    if not title and sibling_titles:
        normalized = [normalize_collection_name(value) for value in sibling_titles if value.strip()]
        if normalized:
            counts: dict[str, int] = {}
            originals: dict[str, str] = {}
            for value in sibling_titles:
                key = normalize_collection_name(value)
                if key:
                    counts[key] = counts.get(key, 0) + 1
                    originals.setdefault(key, value)
            winner = max(counts, key=counts.get)
            if counts[winner] >= 2:
                title = originals[winner]
                confidence = min(max(confidence, 72), 84)
                status = 'review'
                reasons.append('Título provisional inferido de archivos vecinos; requiere confirmación.')

    # Vuelve a comprobar alias después de inferir título desde carpeta/vecinos.
    if title and aliases:
        alias_value = aliases.get(normalize_collection_name(title))
        if alias_value:
            if isinstance(alias_value, tuple):
                canonical, alias_type = alias_value
            else:
                canonical, alias_type = alias_value, None
            title = canonical
            if alias_type in {'series', 'novel'}:
                if collection_type == 'unknown':
                    collection_type = alias_type
                    reasons = [reason for reason in reasons if reason != 'El patrón no permite determinar si es serie o novela.']
                    reasons.append(f'Tipo {alias_type} confirmado mediante alias de colección.')
                elif collection_type != alias_type:
                    collection_type = 'unknown'
                    confidence = min(confidence, 69)
                    reasons.append('El tipo del alias confirmado contradice el patrón del archivo; requiere revisión.')
            alias_reason = 'Título reconocido mediante alias confirmado.'
            if alias_reason not in reasons:
                reasons.append(alias_reason)

    if conflicting or not title or collection_type == 'unknown' or confidence < 90:
        status = 'review'
    else:
        status = 'auto_candidate'
    title = format_collection_display_name(title) if title else title
    return Identification(path, title or None, primary['season'], primary['episode'], collection_type,
                          primary['name'], confidence, status, tuple(dict.fromkeys(reasons)))

