from __future__ import annotations
from dataclasses import dataclass, field
from pathlib import Path
from datetime import datetime

@dataclass(frozen=True)
class VideoFile:
    full_path: str
    file_name: str
    extension: str
    size_bytes: int
    modified_utc: str

@dataclass
class ScanResult:
    input_directory: str
    videos: list[VideoFile] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    examined: int = 0

@dataclass(frozen=True)
class Identification:
    original_path: str
    title: str | None
    season: int | None
    episode: int | None
    collection_type: str
    pattern: str | None
    confidence: int
    status: str
    reasons: tuple[str, ...] = ()
