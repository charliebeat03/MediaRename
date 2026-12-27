from __future__ import annotations

from dataclasses import dataclass
from mediarename.core.identification import format_collection_display_name
from pathlib import Path
import os
import re
import shutil
import stat


class MoveCancelled(Exception):
    """Señala una cancelación segura antes de retirar el archivo original."""


@dataclass(frozen=True)
class MovePlanItem:
    media_id: int
    source: str
    destination: str
    category: str
    reason: str


class Organizer:
    """Planificador y ejecutor conservador de movimientos locales."""

    def __init__(self, database):
        self.database = database
        self.skipped_already_organized = 0
        self._template_cache = None

    DEFAULT_TEMPLATES = {
        'root_folder_template': '{title}',
        'season_folder_template': '{title} T{season}',
        'series_filename_template': '{episode:02d}-{title} T{season}{ext}',
        'novel_filename_template': '{episode:03d}-{title}{ext}',
        'pending_folder_name': 'MediaRename Revisar',
    }

    def _template(self, key: str) -> str:
        if self._template_cache is not None and key in self._template_cache:
            return self._template_cache[key]
        value = self.database.get_setting(key, self.DEFAULT_TEMPLATES[key]).strip()
        return value or self.DEFAULT_TEMPLATES[key]

    @staticmethod
    def _safe_component(value: str) -> str:
        value = re.sub(r'[<>:"/\\|?*\x00-\x1f]', '', value).strip().rstrip('.')
        value = re.sub(r'\s+', ' ', value)
        if not value or value in {'.', '..'}:
            raise ValueError('Nombre de colección no válido para una carpeta.')
        return value[:150]

    @staticmethod
    def _remove_fake_intermediate_extension(filename: str) -> str:
        path = Path(filename)
        real_suffix = path.suffix
        stem = path.stem
        fake_suffixes = {'.ts', '.mkv', '.mp4', '.avi', '.mov', '.wmv', '.m4v', '.mpeg', '.mpg', '.webm', '.m2ts', '.flv', '.3gp', '.ogv', '.vob'}
        if Path(stem).suffix.lower() in fake_suffixes:
            stem = Path(stem).stem
        return stem + real_suffix

    @staticmethod
    def _season_folder_aliases(title: str, season: int) -> set[str]:
        """Nombres equivalentes habituales para una carpeta de temporada."""
        number = int(season)
        clean = title.strip()
        return {
            value.casefold() for value in (
                f"{clean} T{number}", f"{clean} T{number:02d}",
                f"{clean} Temporada {number}", f"{clean} Temporada {number:02d}",
                f"{clean} Season {number}", f"{clean} Season {number:02d}",
                f"Temporada {number}", f"Temporada {number:02d}",
                f"Season {number}", f"Season {number:02d}",
                f"T{number}", f"T{number:02d}",
            )
        }

    @staticmethod
    def _existing_directory(parent: Path, desired_name: str, aliases: set[str] | None = None) -> Path:
        """Reutiliza directorios existentes por nombre exacto o alias equivalente."""
        accepted = {desired_name.casefold()} | {value.casefold() for value in (aliases or set())}
        if not parent.is_dir():
            return parent / desired_name
        try:
            for child in parent.iterdir():
                if child.is_dir() and not child.is_symlink() and child.name.casefold() in accepted:
                    return child
        except OSError:
            # Si no se puede enumerar, se conserva el destino determinista;
            # la validación posterior impedirá sobrescribir datos.
            pass
        return parent / desired_name

    @staticmethod
    def _safe_filename(value: str, original_suffix: str) -> str:
        value = re.sub(r'[<>:"/\\|?*\x00-\x1f]', '', value).strip().rstrip('.')
        value = re.sub(r'\s+', ' ', value)
        if not value or value in {'.', '..'}:
            raise ValueError('La plantilla produjo un nombre de archivo no válido.')
        if not Path(value).suffix:
            value += original_suffix
        return value[:220]

    @staticmethod
    def _stat_identity(stat_result) -> tuple[int, int]:
        """Identidad del objeto abierto; funciona con los stat de Windows y POSIX."""
        return (int(stat_result.st_dev), int(stat_result.st_ino))

    @staticmethod
    def _stat_snapshot(stat_result) -> tuple[int, int, int, int, int]:
        """Metadatos que deben permanecer estables durante una copia."""
        return (
            int(stat_result.st_dev), int(stat_result.st_ino), int(stat_result.st_size),
            int(getattr(stat_result, 'st_mtime_ns', int(stat_result.st_mtime * 1_000_000_000))),
            int(getattr(stat_result, 'st_ctime_ns', int(stat_result.st_ctime * 1_000_000_000))),
        )

    @staticmethod
    def _path_exists(path: Path) -> bool:
        """Incluye enlaces simbólicos colgantes, que Path.exists() no detecta."""
        return os.path.lexists(os.fspath(path))

    @staticmethod
    def _path_presence(path: Path) -> bool | None:
        """Devuelve True/False para rutas verificables y None si no se pudieron inspeccionar."""
        try:
            os.lstat(os.fspath(path))
            return True
        except FileNotFoundError:
            return False
        except OSError:
            return None

    @staticmethod
    def _has_unsafe_parent(path: Path) -> bool:
        """Detecta symlinks, junctions y componentes padre que no sean directorios.

        Se inspeccionan solo los componentes existentes. Ante un error de acceso
        se falla de forma conservadora: no se escribe a través de una ruta que no
        se pudo verificar.
        """
        absolute = Path(os.path.abspath(os.fspath(path))).parent
        current = Path(absolute.anchor)
        for part in absolute.parts[1:]:
            current = current / part
            try:
                info = os.lstat(os.fspath(current))
            except FileNotFoundError:
                continue
            except OSError:
                return True
            is_junction = getattr(current, 'is_junction', None)
            if stat.S_ISLNK(info.st_mode) or (callable(is_junction) and is_junction()):
                return True
            if not stat.S_ISDIR(info.st_mode):
                return True
        return False

    @staticmethod
    def _paths_require_review(source: Path, destination: Path) -> bool:
        """Clasifica conservadoramente estados de ruta tras un fallo físico.

        Solo se considera un fallo ordinario cuando el origen sigue siendo un
        archivo regular y el destino continúa completamente libre. Cualquier
        objeto inesperado, ambas rutas ocupadas o ambas ausentes requiere revisión.
        """
        source_present = Organizer._path_presence(source)
        destination_present = Organizer._path_presence(destination)
        if source_present is None or destination_present is None:
            return True
        source_regular = source_present and not source.is_symlink() and source.is_file()
        destination_regular = destination_present and not destination.is_symlink() and destination.is_file()
        return not (source_regular and not destination_present)

    @staticmethod
    def _move_without_overwrite(source: Path, destination: Path, cancel_event=None, copy_progress_callback=None) -> None:
        """Mueve sin sobrescribir y conserva el original si cambia durante una copia."""
        if cancel_event is not None and cancel_event.is_set():
            raise MoveCancelled('Cancelado antes de iniciar el movimiento.')
        if Organizer._has_unsafe_parent(source) or Organizer._has_unsafe_parent(destination):
            raise OSError('La ruta contiene un directorio padre simbólico, junction o no verificable; se conserva el archivo.')
        if Organizer._path_exists(destination):
            raise FileExistsError('El destino ya existe; no se sobrescribió.')
        source_lstat = os.lstat(os.fspath(source))
        if not source.is_file() or source.is_symlink():
            raise OSError('El origen no es un archivo regular; se conserva sin mover.')

        # En el mismo volumen se intenta primero un hard-link, que permite
        # cancelar antes de retirar el original. Rename es atómico cuando está disponible.
        try:
            if source.stat().st_dev == destination.parent.stat().st_dev:
                try:
                    os.link(source, destination)
                except FileExistsError:
                    raise
                except OSError:
                    if os.name == 'nt':
                        if cancel_event is not None and cancel_event.is_set():
                            raise MoveCancelled('Cancelado antes del movimiento atómico.')
                        os.rename(source, destination)
                        return
                    raise
                if cancel_event is not None and cancel_event.is_set():
                    # El destino es el hard-link creado por esta operación: verificar identidad antes de retirarlo.
                    try:
                        if Organizer._stat_identity(os.lstat(os.fspath(destination))) == Organizer._stat_identity(source_lstat):
                            destination.unlink()
                    except OSError:
                        pass
                    raise MoveCancelled('Cancelado antes de retirar el original; archivo conservado.')
                # No retirar un origen que haya sido sustituido desde la comprobación.
                current_source = os.lstat(os.fspath(source))
                if Organizer._stat_identity(current_source) != Organizer._stat_identity(source_lstat):
                    raise OSError('El origen cambió durante el movimiento; se conservan ambas rutas.')
                source.unlink()
                if Organizer._path_exists(source) or not destination.is_file():
                    raise OSError('No se pudo verificar el movimiento.')
                return
        except FileExistsError:
            raise
        except MoveCancelled:
            raise
        except OSError:
            # Si el enlace ya se creó, no se debe intentar una segunda copia.
            if Organizer._path_exists(destination):
                raise

        # Entre volúmenes se copia desde un descriptor estable y se compara
        # su identidad/metadatos antes de retirar el original.
        created_identity = None
        source_identity = None
        try:
            copied_bytes = 0
            with source.open('rb') as src:
                source_before = os.fstat(src.fileno())
                source_identity = Organizer._stat_identity(source_before)
                if source_identity != Organizer._stat_identity(os.lstat(os.fspath(source))):
                    raise OSError('El origen fue sustituido al iniciar la copia; se conserva.')
                total_bytes = int(source_before.st_size)
                with destination.open('xb') as dst:
                    created_identity = Organizer._stat_identity(os.fstat(dst.fileno()))
                    while True:
                        if cancel_event is not None and cancel_event.is_set():
                            raise MoveCancelled('Movimiento cancelado durante la copia; original conservado.')
                        chunk = src.read(4 * 1024 * 1024)
                        if not chunk:
                            break
                        dst.write(chunk)
                        copied_bytes += len(chunk)
                        if copy_progress_callback is not None:
                            copy_progress_callback(copied_bytes, total_bytes)
                    dst.flush()
                    os.fsync(dst.fileno())
                    destination_identity_after_write = Organizer._stat_identity(os.fstat(dst.fileno()))
                    if destination_identity_after_write != created_identity:
                        raise OSError('El destino cambió durante la copia; se conserva el original.')
                source_after = os.fstat(src.fileno())
                source_path_after = os.lstat(os.fspath(source))
                if Organizer._stat_snapshot(source_before) != Organizer._stat_snapshot(source_after):
                    raise OSError('El archivo original cambió durante la copia; se conserva el original.')
                if Organizer._stat_identity(source_after) != Organizer._stat_identity(source_path_after):
                    raise OSError('La ruta original fue sustituida durante la copia; se conserva.')
                if copied_bytes != int(source_before.st_size):
                    raise OSError('La copia quedó incompleta; se conserva el original.')
                if Organizer._path_exists(destination):
                    destination_stat = os.lstat(os.fspath(destination))
                    if Organizer._stat_identity(destination_stat) != created_identity:
                        raise OSError('El destino fue sustituido durante la copia; se conserva.')
                    if not destination.is_file() or destination.stat().st_size != copied_bytes:
                        raise OSError('La copia no coincide en tamaño; se conserva el original.')
                else:
                    raise OSError('El destino desapareció durante la copia; se conserva el original.')
                try:
                    shutil.copystat(source, destination, follow_symlinks=False)
                except OSError:
                    pass
                # La copia de metadatos puede ceder el control a otro proceso.
                # Verificar de nuevo que el destino siga siendo el archivo creado
                # por esta operación antes de retirar el original.
                try:
                    final_destination = os.lstat(os.fspath(destination))
                except OSError as exc:
                    raise OSError('No se pudo volver a verificar el destino antes de retirar el original.') from exc
                reparse_flag = getattr(stat, 'FILE_ATTRIBUTE_REPARSE_POINT', 0)
                if (
                    Organizer._stat_identity(final_destination) != created_identity
                    or not stat.S_ISREG(final_destination.st_mode)
                    or (reparse_flag and getattr(final_destination, 'st_file_attributes', 0) & reparse_flag)
                    or int(final_destination.st_size) != copied_bytes
                ):
                    raise OSError('El destino fue sustituido o cambió antes de retirar el original; se conserva.')
                if cancel_event is not None and cancel_event.is_set():
                    raise MoveCancelled('Movimiento cancelado antes de retirar el original.')
                # Última comprobación justo antes del unlink. No borrar una ruta
                # que ya no representa el mismo archivo abierto al principio.
                final_source = os.lstat(os.fspath(source))
                if Organizer._stat_identity(final_source) != Organizer._stat_identity(source_before):
                    raise OSError('El origen fue sustituido antes de retirarlo; se conserva.')
                if Organizer._stat_snapshot(os.stat(source, follow_symlinks=False)) != Organizer._stat_snapshot(source_before):
                    raise OSError('El origen cambió antes de retirarlo; se conserva.')
                source.unlink()
            if Organizer._path_exists(source) or not destination.is_file():
                raise OSError('No se pudo verificar el movimiento.')
        except Exception:
            # Eliminar solo el archivo que este proceso creó. Si la ruta fue
            # reemplazada, enlazada o quedó como symlink, no tocarla.
            if created_identity is not None and Organizer._path_exists(destination):
                try:
                    current_destination = os.lstat(os.fspath(destination))
                    source_still_original = False
                    if source_identity is not None and Organizer._path_exists(source):
                        try:
                            source_still_original = (
                                not source.is_symlink()
                                and Organizer._stat_identity(os.lstat(os.fspath(source))) == source_identity
                            )
                        except OSError:
                            source_still_original = False
                    if (not destination.is_symlink()
                            and Organizer._stat_identity(current_destination) == created_identity
                            and source_still_original):
                        destination.unlink()
                except OSError:
                    pass
            raise

    def _is_already_organized(self, row, source: Path, title: str, collection_type: str, season) -> bool:
        """Reconoce archivos ya ubicados en la estructura final esperada.

        La comprobación se hace por archivo: una incidencia en una temporada no
        obliga a mover ni revisar los demás archivos correctos de la colección.
        No se abre ni se calcula hash del vídeo.
        """
        series_patterns = {'SxxExx', 'TxxExx', 'NxN', 'season_episode',
                           'chapter_season_suffix', 'season_chapter_prefix', 'loose_season_chapter',
                           'canonical_series', 'episode_before_season', 'catalog_trailing_number',
                           'season_then_unlabelled_episode', 'numeric_season_episode', 'learned_pattern'}
        novel_patterns = {'chapter', 'episode', 'E-number', 'canonical_novel', 'catalog_trailing_number', 'learned_pattern'}
        allowed_patterns = series_patterns if collection_type == 'series' else novel_patterns
        if row['matched_pattern'] not in allowed_patterns:
            return False
        if row['status'] not in {'confirmed', 'auto_candidate'} or bool(row['pending_review']):
            return False

        values = {'title': self._safe_component(title), 'season': int(season or 0),
                  'episode': int(row['episode_number']), 'ext': source.suffix.lower()}
        root_name = self._safe_component(self._template('root_folder_template').format_map(values))
        if collection_type == 'series':
            if season is None:
                return False
            season_name = self._safe_component(self._template('season_folder_template').format_map(values))
            if source.parent.name.casefold() not in self._season_folder_aliases(title, int(season)) | {season_name.casefold()}:
                return False
            if source.parent.parent.name.casefold() != root_name.casefold():
                return False
            expected_name = self._safe_filename(
                self._template('series_filename_template').format_map(values), source.suffix
            )
            return (source.parent.parent.name.casefold() == root_name.casefold()
                    and source.name.casefold() == expected_name.casefold())
        if collection_type == 'novel':
            expected_name = self._safe_filename(
                self._template('novel_filename_template').format_map(values), source.suffix
            )
            return (source.parent.name.casefold() == root_name.casefold()
                    and source.name.casefold() == expected_name.casefold())
        return False

    def build_plan(self, job_id: int, cancel_event=None) -> list[MovePlanItem]:
        # Cargar las plantillas una sola vez: antes se abría SQLite varias veces
        # por cada vídeo solo para consultar las mismas cuatro preferencias.
        self._template_cache = {
            key: (self.database.get_setting(key, default).strip() or default)
            for key, default in self.DEFAULT_TEMPLATES.items()
        }
        rows = self.database.get_organizer_candidates(job_id)
        plan: list[MovePlanItem] = []
        self.skipped_already_organized = 0
        already_organized_ids = []
        root_cache = {}
        season_cache = {}
        clean_titles = {}
        for index, row in enumerate(rows, 1):
            if cancel_event is not None and index % 100 == 0 and cancel_event.is_set():
                raise MoveCancelled('Preparación de organización cancelada.')
            source = Path(row['current_path'])
            if not source.is_file():
                continue
            title = row['title_candidate']
            collection_type = row['collection_type']
            season = row['season_number']
            episode = row['episode_number']
            is_confirmed = row['status'] == 'confirmed'
            is_safe_candidate = row['status'] == 'auto_candidate' and int(row['confidence'] or 0) >= 90
            pending_review = bool(row['pending_review'])
            safe = (bool(title) and collection_type in {'series', 'novel'} and episode is not None and int(episode) > 0
                    and (collection_type != 'series' or season is not None)
                    and (is_confirmed or is_safe_candidate) and not pending_review)
            if not safe:
                # Los archivos ambiguos permanecen intactos en su ubicación.
                continue
            media_id = int(row['media_id'])
            if self._is_already_organized(row, source, title, collection_type, season):
                self.skipped_already_organized += 1
                already_organized_ids.append(media_id)
                continue

            title_key = (title, collection_type)
            if title_key not in clean_titles:
                clean_titles[title_key] = self._safe_component(format_collection_display_name(title))
            clean_title = clean_titles[title_key]
            values = {'title': clean_title, 'season': int(season or 0),
                      'episode': int(episode), 'ext': source.suffix.lower()}
            destination_root = Path(row['destination_path'])
            root_name = self._safe_component(self._template('root_folder_template').format_map(values))
            root_key = (os.path.normcase(os.path.abspath(destination_root)).casefold(), root_name.casefold())
            if root_key not in root_cache:
                root_cache[root_key] = self._existing_directory(destination_root, root_name)
            root = root_cache[root_key]
            if collection_type == 'series':
                season_name = self._safe_component(self._template('season_folder_template').format_map(values))
                aliases = self._season_folder_aliases(clean_title, int(season))
                season_key = (os.path.normcase(os.path.abspath(root)).casefold(),
                              season_name.casefold(), frozenset(aliases))
                if season_key not in season_cache:
                    season_cache[season_key] = self._existing_directory(root, season_name, aliases)
                folder = season_cache[season_key]
                new_name = self._template('series_filename_template').format_map(values)
            else:
                folder = root
                new_name = self._template('novel_filename_template').format_map(values)
            new_name = self._safe_filename(new_name, source.suffix)
            new_name = self._remove_fake_intermediate_extension(new_name)
            destination = folder / new_name
            plan.append(MovePlanItem(media_id, str(source), str(destination), 'organizado',
                                     'Identificación confirmada o candidata de confianza alta.'))

        # Un solo commit para miles de elementos ya organizados.
        self.database.mark_media_organized_many(already_organized_ids)
        # Colisiones internas: no se resuelve eligiendo un archivo.
        counts: dict[str, int] = {}
        for item in plan:
            key = os.path.normcase(os.path.abspath(item.destination)).casefold()
            counts[key] = counts.get(key, 0) + 1
        return [MovePlanItem(x.media_id, x.source, x.destination, 'conflicto',
                             'Varios archivos producirían la misma ruta de destino.')
                if counts[os.path.normcase(os.path.abspath(x.destination)).casefold()] > 1 else x for x in plan]

    def validate_plan(self, plan: list[MovePlanItem], cancel_event=None) -> list[str]:
        errors = []
        for index, item in enumerate(plan, 1):
            if cancel_event is not None and index % 100 == 0 and cancel_event.is_set():
                raise MoveCancelled('Validación de destinos cancelada.')
            if item.category == 'conflicto':
                errors.append(f'{item.source}: {item.reason}')
                continue
            source = Path(item.source)
            destination = Path(item.destination)
            if Organizer._has_unsafe_parent(source):
                errors.append(f'{item.source}: la ruta de origen contiene un directorio padre simbólico o no verificable.')
            elif not source.is_file() or source.is_symlink():
                errors.append(f'{item.source}: el origen ya no existe o no es un archivo regular.')
            if Organizer._has_unsafe_parent(destination):
                errors.append(f'{item.destination}: la ruta de destino contiene un directorio padre simbólico o no verificable.')
            elif Organizer._path_exists(destination):
                errors.append(f'{item.destination}: el destino ya existe; no se sobrescribirá.')
        return errors

    def execute(self, plan: list[MovePlanItem], progress_callback=None, cancel_event=None, copy_progress_callback=None) -> tuple[int, list[str]]:
        if not plan:
            return 0, []
        errors = self.validate_plan(plan, cancel_event)
        if errors:
            return 0, errors

        # Registrar todas las operaciones en un único commit antes del primer
        # movimiento. Si el proceso cae, recover_interrupted reconcilia cada fila
        # running mirando las rutas reales. Los commits de resultado se agrupan.
        operation_ids = self.database.begin_file_operations(plan)
        moved = 0
        failures = []
        completed_batch = []
        failed_batch = []
        batch_size = 100
        total = len(plan)

        def flush_batches():
            nonlocal completed_batch, failed_batch, moved
            if completed_batch:
                batch = completed_batch
                completed_batch = []
                try:
                    self.database.complete_file_operations(batch)
                    moved += len(batch)
                except Exception as exc:
                    # El movimiento físico ya ocurrió. Dejar la fila running
                    # permite recuperar por presencia/tamaño al reiniciar.
                    for operation_id, media_id, destination in batch:
                        detail = (
                            'El movimiento físico terminó, pero no se pudo sincronizar SQLite. '
                            'La operación permanece pendiente para recuperación automática. '
                            f'Detalle: {exc}'
                        )
                        try:
                            self.database.mark_operation_sync_pending(operation_id, detail)
                        except Exception:
                            pass
                        failures.append(
                            f'{destination}: archivo movido, pero falta sincronizar SQLite; '
                            'se recuperará desde el historial al volver a abrir MediaRename.'
                        )
            if failed_batch:
                self.database.fail_file_operations(failed_batch)
                failed_batch = []

        def cancel_remaining(start_index):
            flush_batches()
            remaining = []
            for pending in plan[start_index:]:
                operation_id = operation_ids.get(int(pending.media_id))
                if operation_id is not None:
                    remaining.append((operation_id,
                        'Cancelado por el usuario antes de iniciar el movimiento; el origen se conserva.',
                        'cancelled'))
            if remaining:
                self.database.fail_file_operations(remaining)

        for index, item in enumerate(plan, 1):
            if cancel_event is not None and cancel_event.is_set():
                cancel_remaining(index - 1)
                raise MoveCancelled('Organización cancelada por el usuario.')
            if progress_callback:
                progress_callback(index - 1, total)

            source, destination = Path(item.source), Path(item.destination)
            operation_id = operation_ids[int(item.media_id)]
            try:
                if Organizer._has_unsafe_parent(source) or Organizer._has_unsafe_parent(destination):
                    raise OSError('La ruta contiene un directorio padre simbólico, junction o no verificable.')
                if not source.is_file() or source.is_symlink():
                    raise FileNotFoundError('El archivo de origen ya no está disponible o es un enlace simbólico.')
                destination.parent.mkdir(parents=True, exist_ok=True)
                if Organizer._has_unsafe_parent(destination):
                    raise OSError('El directorio de destino cambió o contiene un enlace simbólico.')
                if Organizer._path_exists(destination):
                    raise FileExistsError('El destino apareció durante la operación; no se sobrescribió.')

                def report_copy(done, total_bytes):
                    if copy_progress_callback is not None:
                        copy_progress_callback(index, total, done, total_bytes, source.name)

                self._move_without_overwrite(source, destination, cancel_event, report_copy)
                completed_batch.append((operation_id, item.media_id, str(destination)))
            except MoveCancelled:
                failed_batch.append((operation_id,
                    'Cancelado por el usuario; el archivo original se conserva.', 'cancelled'))
                failures.append(f'{source}: movimiento cancelado; archivo original conservado.')
                cancel_remaining(index)
                raise
            except Exception as exc:
                needs_review = Organizer._paths_require_review(source, destination)
                status = 'needs_review' if needs_review else 'failed'
                failed_batch.append((operation_id, str(exc), status))
                failures.append(
                    f'{source}: {exc}' +
                    (' (estado de rutas ambiguo o inseguro; requiere revisión manual)' if needs_review else '')
                )

            # Evita dos transacciones por cada archivo. Un lote corto mantiene
            # pequeñas las ventanas de recuperación tras una interrupción.
            if len(completed_batch) >= batch_size or len(failed_batch) >= batch_size:
                flush_batches()
            if progress_callback:
                progress_callback(index, total)

        flush_batches()
        return moved, failures

    def reverse(self, operation_id: int) -> tuple[bool, str]:
        """Revierte un movimiento completado sin reemplazar nunca el origen."""
        operation = self.database.get_file_operation(operation_id)
        if not operation or operation['status'] != 'completed' or operation['operation_type'] != 'move':
            return False, 'Solo se pueden revertir movimientos originales completados.'
        source = Path(operation['destination_path'])
        destination = Path(operation['source_path'])
        if Organizer._has_unsafe_parent(source) or Organizer._has_unsafe_parent(destination):
            return False, 'La ruta contiene un directorio padre simbólico, junction o no verificable. No se modificó ningún archivo.'
        if not source.is_file() or source.is_symlink():
            return False, 'El archivo organizado no existe o no es un archivo regular.'
        if Organizer._path_exists(destination):
            return False, 'La ruta original ya está ocupada. No se sobrescribirá.'
        operation_id_new = self.database.begin_reversal(operation)
        physical_move_completed = False
        try:
            destination.parent.mkdir(parents=True, exist_ok=True)
            if Organizer._has_unsafe_parent(destination):
                raise OSError('El directorio de restauración cambió o contiene un enlace simbólico.')
            self._move_without_overwrite(source, destination)
            physical_move_completed = True
            self.database.complete_reversal(operation_id_new, int(operation['media_file_id']), str(destination))
            return True, f'Archivo restaurado en: {destination}'
        except Exception as exc:
            if physical_move_completed:
                detail = (
                    'La reversión física terminó, pero no se pudo sincronizar SQLite. '
                    'La operación permanece pendiente para recuperación automática. '
                    f'Detalle: {exc}'
                )
                try:
                    self.database.mark_operation_sync_pending(operation_id_new, detail)
                except Exception:
                    pass
                return False, (
                    'El archivo ya volvió a su ubicación original, pero falta sincronizar el historial. '
                    'MediaRename lo reconciliará al iniciar de nuevo.'
                )
            needs_review = Organizer._paths_require_review(source, destination)
            self.database.fail_reversal(
                operation_id_new, str(exc), status='needs_review' if needs_review else 'failed'
            )
            return False, str(exc) + (
                ' El estado de las rutas es ambiguo o inseguro; requiere revisión manual.'
                if needs_review else ''
            )

    def recover_interrupted(self) -> list[str]:
        """Reconcilia operaciones running según presencia real de ambos caminos."""
        messages = []
        for operation in self.database.running_file_operations():
            source = Path(operation['source_path'])
            destination = Path(operation['destination_path'])
            # Una ruta ocupada por un enlace simbólico, directorio u otro
            # objeto no regular no demuestra que el vídeo esté en ese lugar.
            # Se deriva a revisión sin seguir enlaces ni tocar sus destinos.
            if Organizer._has_unsafe_parent(source) or Organizer._has_unsafe_parent(destination):
                detail = 'Una ruta contiene un directorio padre simbólico, junction o no verificable. Requiere revisión manual.'
                self.database.reconcile_operation(operation['id'], 'needs_review', detail)
                messages.append(f"#{operation['id']}: directorio padre inseguro; no se modificó ningún archivo.")
                continue
            source_present = Organizer._path_presence(source)
            destination_present = Organizer._path_presence(destination)
            if source_present is None or destination_present is None:
                detail = 'No se pudo verificar el estado de una de las rutas por un error de acceso. Requiere revisión manual.'
                self.database.reconcile_operation(operation['id'], 'needs_review', detail)
                messages.append(f"#{operation['id']}: ruta inaccesible o no verificable; requiere revisión manual.")
                continue
            source_exists = source.is_file() and not source.is_symlink()
            destination_exists = destination.is_file() and not destination.is_symlink()
            # Revalidar presencia después de clasificar el tipo. Si otro proceso
            # creó/reemplazó un objeto entre la primera inspección y estas
            # comprobaciones, no tratar una ruta no regular como simplemente ausente.
            source_presence_after = Organizer._path_presence(source)
            destination_presence_after = Organizer._path_presence(destination)
            presence_changed = (
                source_presence_after is None
                or destination_presence_after is None
                or source_presence_after != source_present
                or destination_presence_after != destination_present
            )
            unsafe_path = (
                presence_changed
                or (source_present and not source_exists)
                or (destination_present and not destination_exists)
            )
            if unsafe_path:
                detail = 'Una ruta cambió durante la inspección, no se pudo verificar o contiene un enlace simbólico/objeto no regular. Requiere revisión manual.'
                self.database.reconcile_operation(operation['id'], 'needs_review', detail)
                messages.append(f"#{operation['id']}: ruta no regular, enlace simbólico o cambio durante la inspección; no se modificó ningún archivo.")
            elif source_exists and not destination_exists:
                detail = 'Recuperación: el origen existe y el destino no; el movimiento no llegó a completarse.'
                self.database.reconcile_operation(operation['id'], 'failed', detail)
                messages.append(f"#{operation['id']}: operación no ejecutada; origen conservado.")
            elif not source_exists and destination_exists:
                expected_size = operation.get('expected_file_size')
                try:
                    destination_info = os.lstat(os.fspath(destination))
                    reparse_flag = getattr(stat, 'FILE_ATTRIBUTE_REPARSE_POINT', 0)
                    destination_is_regular = stat.S_ISREG(destination_info.st_mode)
                    destination_is_reparse = bool(
                        reparse_flag and getattr(destination_info, 'st_file_attributes', 0) & reparse_flag
                    )
                    destination_size = destination_info.st_size if destination_is_regular and not destination_is_reparse else None
                except OSError:
                    destination_size = None
                if expected_size is None or destination_size is None or int(destination_size) != int(expected_size):
                    detail = (
                        'La ruta de destino contiene un archivo regular, pero su tamaño no coincide '
                        'con el registrado en el escaneo o no se pudo verificar. No se puede atribuir '
                        'con seguridad a esta operación; requiere revisión manual.'
                    )
                    self.database.reconcile_operation(operation['id'], 'needs_review', detail)
                    messages.append(f"#{operation['id']}: el tamaño del destino no coincide; requiere revisión manual.")
                else:
                    detail = 'Recuperación: el origen no existe y el destino contiene un archivo regular cuyo tamaño coincide con el registrado; se sincronizó el registro.'
                    self.database.reconcile_operation(operation['id'], 'completed', detail, str(destination))
                    messages.append(f"#{operation['id']}: movimiento detectado y tamaño verificado; registro sincronizado.")
            elif source_exists and destination_exists:
                detail = 'Ambas rutas existen; posible interrupción entre creación y retirada del origen. Requiere revisión manual.'
                self.database.reconcile_operation(operation['id'], 'needs_review', detail)
                messages.append(f"#{operation['id']}: ambas rutas existen; no se modificó ningún archivo.")
            else:
                detail = 'Ninguna de las dos rutas existe; archivo no localizado. Requiere revisión manual.'
                self.database.reconcile_operation(operation['id'], 'needs_review', detail)
                messages.append(f"#{operation['id']}: archivo no localizado; requiere revisión.")
        return messages
