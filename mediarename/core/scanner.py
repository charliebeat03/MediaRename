from __future__ import annotations
import os
from datetime import datetime, timezone
from pathlib import Path
from collections.abc import Callable
from .models import ScanResult, VideoFile

VIDEO_EXTENSIONS = frozenset({
    '.mkv', '.mp4', '.avi', '.mov', '.wmv', '.m4v', '.mpeg', '.mpg',
    '.ts', '.webm', '.m2ts', '.flv', '.3gp', '.ogv', '.vob'
})

class ScanCancelled(Exception):
    pass

class VideoScanner:
    """Escaneo recursivo de metadatos; nunca abre el contenido multimedia."""
    def scan(self, input_directory: str, cancel_event=None,
             progress: Callable[[int], None] | None = None,
             exclude_directories: set[str] | None = None,
             exclude_files: set[str] | None = None) -> ScanResult:
        root = Path(input_directory).expanduser().resolve(strict=True)
        if not root.is_dir():
            raise NotADirectoryError(str(root))
        result = ScanResult(input_directory=str(root))
        excluded = {str(Path(item).resolve()).casefold() for item in (exclude_directories or set())}
        excluded_files = {os.path.normcase(os.path.abspath(item)) for item in (exclude_files or set())}
        stack = [root]
        while stack:
            if cancel_event is not None and cancel_event.is_set():
                raise ScanCancelled('El usuario canceló el análisis.')
            current = stack.pop()
            try:
                with os.scandir(current) as entries:
                    for entry in entries:
                        if cancel_event is not None and cancel_event.is_set():
                            raise ScanCancelled('El usuario canceló el análisis.')
                        result.examined += 1
                        try:
                            if entry.is_dir(follow_symlinks=False):
                                # Los enlaces/junctions no se siguen para evitar ciclos o salir del árbol.
                                is_junction = getattr(entry, 'is_junction', lambda: False)()
                                if not entry.is_symlink() and not is_junction:
                                    candidate = Path(entry.path).resolve()
                                    if str(candidate).casefold() not in excluded:
                                        stack.append(candidate)
                            elif entry.is_file(follow_symlinks=False) and Path(entry.name).suffix.lower() in VIDEO_EXTENSIONS:
                                if os.path.normcase(os.path.abspath(entry.path)) in excluded_files:
                                    continue
                                stat = entry.stat(follow_symlinks=False)
                                result.videos.append(VideoFile(
                                    full_path=str(Path(entry.path).resolve()),
                                    file_name=entry.name,
                                    extension=Path(entry.name).suffix.lower(),
                                    size_bytes=stat.st_size,
                                    modified_utc=datetime.fromtimestamp(stat.st_mtime, timezone.utc).isoformat()
                                ))
                        except (PermissionError, OSError) as exc:
                            result.warnings.append(f"No se pudo consultar '{entry.path}': {exc}")
                        if progress and result.examined % 100 == 0:
                            progress(result.examined)
            except (PermissionError, OSError) as exc:
                result.warnings.append(f"No se pudo explorar '{current}': {exc}")
        result.videos.sort(key=lambda item: item.full_path.casefold())
        if progress:
            progress(result.examined)
        return result

    @staticmethod
    def is_video(path: str | Path) -> bool:
        return Path(path).suffix.lower() in VIDEO_EXTENSIONS
