from __future__ import annotations
import json, threading, logging, math, hashlib, re
from pathlib import Path
from PyQt5.QtCore import QThread, pyqtSignal, Qt, QTimer, QRectF, QUrl
from PyQt5.QtGui import QIcon, QPixmap, QPainter, QColor, QFont, QLinearGradient, QPainterPath, QPen, QBrush
from PyQt5.QtWidgets import (QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QScrollArea, QFrame,
    QPushButton, QFileDialog, QTableWidget, QTableWidgetItem, QHeaderView, QMessageBox,
    QGroupBox, QAbstractItemView, QDialog, QFormLayout, QDialogButtonBox, QTextBrowser,
    QSizePolicy, QSystemTrayIcon, QMenu, QAction)
from PyQt5.QtGui import QDesktopServices
from mediarename.core.scanner import VideoScanner, ScanCancelled
from mediarename.core.identification import identify, normalize_collection_name
from mediarename.core.organizer import Organizer, MoveCancelled
from mediarename.data.database import Database, DatabaseCancelled
from mediarename.ui.review_dialog import ReviewDialog
from mediarename.ui.dialog_layout import fit_dialog_to_screen
from mediarename.core.title_model import OptionalTitleModel
from mediarename.core.diagnostics import configure_diagnostics
from mediarename import __version__


class ShimmerLabel(QLabel):
    """Pasa un reflejo luminoso por las letras del estado actual."""
    def __init__(self, text='', parent=None):
        super().__init__(text, parent)
        self._phase = 0.0
        self._active = False
        self._timer = QTimer(self)
        self._timer.setInterval(30)
        self._timer.timeout.connect(self._advance)

    def setActive(self, active: bool):
        self._active = bool(active)
        if self._active:
            self._timer.start()
        else:
            self._timer.stop()
        self.update()

    def _advance(self):
        self._phase = (self._phase + 0.035) % 1.4
        self.update()

    def paintEvent(self, event):
        super().paintEvent(event)
        if not self._active or not self.text():
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        font = self.font()
        metrics = self.fontMetrics()
        text = metrics.elidedText(self.text(), Qt.ElideRight, max(0, self.width() - 10))
        baseline = (self.height() + metrics.ascent() - metrics.descent()) / 2
        path = QPainterPath()
        path.addText(5, baseline, font, text)
        left = self._phase * (self.width() + 150) - 150
        gradient = QLinearGradient(left, 0, left + 150, 0)
        gradient.setColorAt(0.0, QColor(255, 255, 255, 0))
        gradient.setColorAt(0.42, QColor(255, 255, 255, 12))
        gradient.setColorAt(0.50, QColor(190, 218, 255, 220))
        gradient.setColorAt(0.58, QColor(255, 255, 255, 12))
        gradient.setColorAt(1.0, QColor(255, 255, 255, 0))
        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(gradient))
        painter.drawPath(path)
        painter.end()


class WaveProgressBar(QWidget):
    """Indicador horizontal ondulado, inspirado en descargas móviles, sin anillo."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self._value = 0
        self._phase = 0.0
        self._busy = False
        self.setMinimumHeight(18)
        self.setMaximumHeight(22)
        self._timer = QTimer(self)
        self._timer.setInterval(30)
        self._timer.timeout.connect(self._advance)

    def setValue(self, value: int):
        self._value = max(0, min(100, int(value)))
        self.update()

    def setBusy(self, busy: bool):
        self._busy = bool(busy)
        if self._busy:
            self._timer.start()
        else:
            self._timer.stop()
        self.update()

    def _advance(self):
        self._phase += 0.16
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        w, h = float(self.width()), float(self.height())
        track = QRectF(1, h / 2 - 4, max(1, w - 2), 8)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor('#263750'))
        painter.drawRoundedRect(track, 4, 4)
        right = max(0.0, (w - 2) * self._value / 100.0)
        painter.setClipRect(QRectF(0, 0, right + 2, h))
        left = 0.0
        path = QPainterPath()
        amplitude = 2.0
        step = 4.0
        x = left
        while x <= right + step:
            y = h / 2 + math.sin((x / 17.0) + self._phase) * amplitude
            if x == left:
                path.moveTo(x, y)
            else:
                path.lineTo(x, y)
            x += step
        gradient = QLinearGradient(0, 0, max(1, w), 0)
        gradient.setColorAt(0, QColor('#536DFE'))
        gradient.setColorAt(0.5, QColor('#A9C7FF'))
        gradient.setColorAt(1, QColor('#6D82FF'))
        pen = QPen(QBrush(gradient), 5.0, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(Qt.NoBrush)
        painter.drawPath(path)
        painter.end()



def _requires_contextual_identification(item, parent_name, aliases):
    """Indica si el contexto de carpeta puede cambiar el resultado preliminar.

    Evita ejecutar dos veces el parser completo para archivos cuyo título y
    patrón ya son suficientes, pero conserva la segunda pasada cuando el
    padre puede confirmar una novela canónica, aportar temporada o revelar
    una contradicción.
    """
    if not item.title:
        return True
    if (
        item.pattern == "catalog_trailing_number"
        and item.collection_type == "series"
        and re.search(r"(?i)(?<![a-z0-9])(?:T|S|season|temporada)\\s*0*\\d{1,2}(?!\\d)", str(parent_name or ""))
    ):
        # En este patrón la temporada solo puede venir de una carpeta marcada.
        return True
    if item.pattern == "anime_provider_episode":
        # El parser de proveedor retorna antes de aplicar contexto de carpeta.
        return False

    folder_title = re.sub(
        r"(?i)\b(?:temporada|season|t)\s*\d{1,2}\b",
        " ",
        str(parent_name or ""),
    )
    folder_title = re.sub(r"\s{2,}", " ", folder_title).strip(" -_")
    folder_key = normalize_collection_name(folder_title)
    if not folder_key or folder_key in {
        "downloads", "download", "videos", "video", "peliculas", "movies", "media"
    }:
        return False

    folder_alias = aliases.get(folder_key) if aliases else None
    if isinstance(folder_alias, tuple):
        folder_title = folder_alias[0]
    elif isinstance(folder_alias, str):
        folder_title = folder_alias
    return normalize_collection_name(item.title) != normalize_collection_name(folder_title)


class OrganizeWorker(QThread):
    progress = pyqtSignal(int, str); completed = pyqtSignal(object); failed = pyqtSignal(str); cancelled = pyqtSignal()
    def __init__(self, database, source, destination):
        super().__init__(); self.db=database; self.source=source; self.destination=destination
        self.scanner=VideoScanner(); self.cancel_event=threading.Event()
    def cancel(self): self.cancel_event.set()
    def run(self):
        job=None
        try:
            src=Path(self.source).resolve(); dst=Path(self.destination).resolve(); excluded=set()
            if dst != src:
                try: dst.relative_to(src); excluded.add(str(dst))
                except ValueError: pass
            job=self.db.start_scan(self.source,self.destination)
            if self.cancel_event.is_set(): raise ScanCancelled()
            self.progress.emit(2,'Buscando vídeos…')
            # No excluir rutas solo porque SQLite las marque como organizadas:
            # cada ejecución debe poder reparar archivos cuyo nombre/ruta quedó mal.
            result=self.scanner.scan(self.source,self.cancel_event,
                lambda n:self.progress.emit(min(30,3+n//100),f'Analizando nombres… {n:,} elementos revisados'),
                excluded)
            if self.cancel_event.is_set(): raise ScanCancelled()
            title_model = OptionalTitleModel(self.db)
            # El catálogo semilla se combina con los alias locales. Los alias
            # confirmados por el usuario tienen prioridad, salvo correcciones
            # explícitas de errores conocidos como "Ao Ashi Season".
            aliases = title_model.alias_details()
            # La firma incorpora versión, alias y patrones habilitados. Si el
            # catálogo no cambió y el archivo está intacto, reutilizamos el título
            # validado de SQLite y evitamos repetir el parser en bibliotecas enormes.
            model_payload=json.dumps(
                [__version__, sorted(aliases.items()), title_model.learned_patterns],
                ensure_ascii=False,sort_keys=True,separators=(',',':'))
            alias_signature=hashlib.sha256(model_payload.encode('utf-8')).hexdigest()
            cached_titles=self.db.get_cached_scan_titles()
            preliminary_parent_titles={}
            preliminary_identifications={}
            for index, video in enumerate(result.videos, 1):
                if self.cancel_event.is_set(): raise ScanCancelled()
                parent=str(Path(video.full_path).parent)
                cached=cached_titles.get(video.full_path)
                reusable=bool(
                    cached
                    and int(cached['file_size']) == int(video.size_bytes)
                    and str(cached['modified_utc']) == str(video.modified_utc)
                    and str(cached['context_signature'] or '').startswith(alias_signature + ':')
                    and cached['title_candidate']
                    and cached['identification_status'] in {'auto_candidate','confirmed'}
                )
                if reusable:
                    title = cached['title_candidate']
                else:
                    preliminary = identify(video.full_path, aliases=aliases)
                    preliminary_identifications[video.full_path] = preliminary
                    title = preliminary.title
                if title:
                    preliminary_parent_titles.setdefault(parent,set()).add(title)
                if index % 1000 == 0:
                    self.progress.emit(30, f'Preparando contexto… {index:,}/{len(result.videos):,}')

            # Un conjunto por carpeta evita guardar rutas y títulos duplicados
            # para cada vídeo. La firma de cada carpeta se calcula una sola vez.
            parent_contexts={}; parent_signatures={}
            for parent, titles in preliminary_parent_titles.items():
                parent_path=Path(parent)
                parent_name=parent_path.name if parent_path!=src else None
                siblings=tuple(sorted(titles,key=str.casefold))
                parent_contexts[parent]=(parent_name,siblings)
                context_payload=json.dumps([parent_name,siblings],ensure_ascii=False,separators=(',',':'))
                parent_signatures[parent]=hashlib.sha256(context_payload.encode('utf-8')).hexdigest()
            # Carpetas sin títulos preliminares también necesitan contexto vacío.
            for video in result.videos:
                parent=str(Path(video.full_path).parent)
                if parent not in parent_contexts:
                    parent_path=Path(parent)
                    parent_name=parent_path.name if parent_path!=src else None
                    parent_contexts[parent]=(parent_name,())
                    context_payload=json.dumps([parent_name,()],ensure_ascii=False,separators=(',',':'))
                    parent_signatures[parent]=hashlib.sha256(context_payload.encode('utf-8')).hexdigest()
            signatures={
                video.full_path: f"{alias_signature}:{parent_signatures[str(Path(video.full_path).parent)]}"
                for video in result.videos
            }
            pending=self.db.store_scan(job,result.videos,result.warnings,signatures,self.cancel_event); identified=[]; total=max(1,len(pending))
            for i,v in enumerate(pending,1):
                if self.cancel_event.is_set(): raise ScanCancelled()
                parent_name,siblings=parent_contexts[str(Path(v.full_path).parent)]
                item = preliminary_identifications.get(v.full_path)
                if item is None or _requires_contextual_identification(item, parent_name, aliases):
                    item = identify(v.full_path,parent_name=parent_name,sibling_titles=siblings,aliases=aliases)
                # El modelo se consulta aunque el parser no encuentre episodio:
                # puede proponer el título para revisión, pero nunca inventa temporada
                # ni capítulo ni autoriza movimientos.
                suggestion = (title_model.suggest(Path(v.full_path).name)
                              if item.status == 'review' or not item.title or item.collection_type == 'unknown'
                              else None)
                # Una confirmación manual puede enseñar un patrón estructural nuevo.
                # Solo se aplica si la huella coincide exactamente y el título
                # queda confirmado por alias/modelo o por la carpeta de colección.
                learned = title_model.identify_from_learned_pattern(Path(v.full_path).name, parent_name)
                if learned and (item.status == 'review'
                                or item.collection_type != learned['collection_type']
                                or normalize_collection_name(item.title or '') != normalize_collection_name(learned['title'])
                                or item.season != learned['season']
                                or item.episode != learned['episode']):
                    from dataclasses import replace
                    item = replace(item, title=learned['title'],
                        collection_type=learned['collection_type'],
                        season=learned['season'], episode=learned['episode'],
                        pattern=learned['pattern'], confidence=learned['confidence'],
                        status='auto_candidate',
                        reasons=item.reasons + ('Patrón de nombre aprendido de una confirmación manual anterior.',))
                if not learned and suggestion and suggestion['score'] >= 0.55 and suggestion['margin'] >= 0.04:
                    model_disagrees = bool(item.title) and normalize_collection_name(item.title) != normalize_collection_name(suggestion['title'])
                    same_identity = bool(item.title) and not model_disagrees
                    can_supply = not item.title
                    can_correct = model_disagrees and suggestion['score'] >= 0.62 and suggestion['margin'] >= 0.06
                    if same_identity and item.title != suggestion['title']:
                        # Misma identidad, capitalización canónica del catálogo/aprendizaje.
                        from dataclasses import replace
                        item = replace(item, title=suggestion['title'])
                    elif can_supply or can_correct:
                        from dataclasses import replace
                        item = replace(item, title=suggestion['title'],
                            collection_type=suggestion['collection_type'],
                            confidence=min(85, max(70, int(suggestion['score'] * 100))),
                            status='review', reasons=item.reasons + (
                                f"Candidato sugerido por aprendizaje local ({suggestion['score']:.2f}, margen {suggestion['margin']:.2f}); requiere confirmación manual.",))
                logging.getLogger('mediarename.scan').debug(
                    'FILE [%s/%s] path=%r title=%r type=%s season=%r episode=%r pattern=%r confidence=%s status=%s reasons=%r suggestion=%r learned=%r',
                    i, len(pending), v.full_path, item.title, item.collection_type, item.season,
                    item.episode, item.pattern, item.confidence, item.status, item.reasons,
                    suggestion, learned)
                identified.append(item)
                if i%500==0: self.progress.emit(30+int(20*i/total),f'Identificando… {i:,}/{len(pending):,}')
            logging.getLogger('mediarename.scan').info('Identificación terminada: job=%s total=%s candidatos=%s revisión=%s', job, len(identified), sum(x.status=='auto_candidate' for x in identified), sum(x.status=='review' for x in identified))
            self.db.save_identifications(job,identified,self.cancel_event)
            cached=self.db.load_identifications(job)
            ids=[cached[v.full_path] for v in result.videos if v.full_path in cached]
            ids=self.db.flag_duplicate_episodes(job,ids,self.cancel_event)
            review_count=sum(x.status=='review' for x in ids)
            self.db.finish_scan(job,len(result.videos),'completed',review_count=review_count)
            if self.cancel_event.is_set(): raise ScanCancelled()
            self.progress.emit(55,'Preparando carpetas de destino…')
            organizer=Organizer(self.db); plan=organizer.build_plan(job,self.cancel_event)
            skipped_already_organized=organizer.skipped_already_organized
            if self.cancel_event.is_set(): raise ScanCancelled()
            conflicted=[x for x in plan if x.category=='conflicto']
            safe=[x for x in plan if x.category!='conflicto']
            validation=organizer.validate_plan(safe,self.cancel_event)
            blocked={x.source for x in safe if any(message.startswith(x.source + ':') for message in validation)}
            executable=[x for x in safe if x.source not in blocked]
            self.progress.emit(65,f'Renombrando y moviendo {len(executable):,} archivos…')
            def report_move(current, total):
                # Evita inundar el hilo gráfico con decenas de miles de señales.
                if current == 0 or current % 25 == 0 or current >= total:
                    self.progress.emit(65+int(28*current/max(1,total)), f'Moviendo archivos… {current:,}/{total:,}')
            def report_copy(index, total_files, copied, total_bytes, filename):
                fraction = (copied / total_bytes) if total_bytes else 1.0
                overall = max(0.0, min(float(total_files), index - 1 + fraction))
                percent = int(100 * fraction)
                self.progress.emit(65+int(28*overall/max(1,total_files)), f'Copiando {filename}… {percent}%')
            moved,failures=organizer.execute(executable, report_move, self.cancel_event, report_copy)
            failures += [f'{x.source}: {x.reason}' for x in conflicted]+validation
            self.progress.emit(94,'Calculando capítulos faltantes…')
            missing=self.db.get_missing_episode_report(job)
            self.completed.emit({'job':job,'videos':len(result.videos),'examined':result.examined,'moved':moved,
                'skipped_already_organized':skipped_already_organized,
                'failures':failures,'warnings':result.warnings,'pending':len(self.db.list_pending_reviews()),
                'missing':[x for x in missing if x['missing']]})
        except (ScanCancelled, MoveCancelled, DatabaseCancelled):
            if job is not None:
                try:self.db.finish_scan(job,0,'cancelled','Cancelado por el usuario')
                except Exception:pass
            self.cancelled.emit()
        except Exception as exc:
            logging.exception('Fallo inesperado en OrganizeWorker')
            if job is not None:
                try:self.db.finish_scan(job,0,'failed',str(exc))
                except Exception:
                    logging.exception('No se pudo actualizar el estado del escaneo fallido')
            detail = f'{exc}\\n\\nSe guardó el detalle técnico en el registro de MediaRename.'
            self.failed.emit(detail)


class PreferencesDialog(QDialog):
    def __init__(self, db, parent=None):
        super().__init__(parent)
        self.db = db
        self.setWindowTitle("Configuración de MediaRename")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(8)

        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(2, 2, 8, 2)

        title = QLabel("Configura cómo quieres ordenar tus vídeos")
        title.setObjectName("sectionTitle")
        content_layout.addWidget(title)
        intro = QLabel(
            "La configuración inicial ya está preparada. Normalmente solo tienes que "
            "elegir las carpetas en la pantalla principal. Cambia estas opciones si "
            "quieres personalizar los nombres que tendrán tus carpetas y archivos."
        )
        intro.setWordWrap(True)
        content_layout.addWidget(intro)

        form = QFormLayout()
        self.fields = {}
        defaults = {
            "root_folder_template": "{title}",
            "season_folder_template": "{title} T{season}",
            "series_filename_template": "{episode:02d}-{title} T{season}{ext}",
            "novel_filename_template": "{episode:03d}-{title}{ext}",
            "pending_folder_name": "MediaRename Revisar",
        }
        saved_pending = db.get_setting("pending_folder_name", "MediaRename Revisar")
        if saved_pending == "_PENDIENTE_REVISION":
            saved_pending = "MediaRename Revisar"
        descriptions = {
            "root_folder_template": "Carpeta que agrupa todos los episodios de una producción. Ejemplo: Banshee",
            "season_folder_template": "Subcarpeta de cada temporada. Ejemplo: Banshee T2",
            "series_filename_template": "Nombre final de cada episodio. Ejemplo: 03-Banshee T2.mkv",
            "novel_filename_template": "Nombre final de cada capítulo. Ejemplo: 023-Mi novela.mp4",
            "pending_folder_name": "Nombre visible de la bandeja de revisión. Los vídeos dudosos permanecen en su ubicación original por seguridad.",
        }
        labels = {
            "root_folder_template": "Carpeta de producción",
            "season_folder_template": "Carpeta de temporada",
            "series_filename_template": "Archivo de serie",
            "novel_filename_template": "Archivo de novela",
            "pending_folder_name": "Bandeja de revisión",
        }
        for key, default in defaults.items():
            value = saved_pending if key == "pending_folder_name" else db.get_setting(key, default)
            edit = QLineEdit(value)
            edit.setPlaceholderText(default)
            edit.setToolTip(descriptions[key])
            self.fields[key] = edit
            field_box = QVBoxLayout()
            field_box.addWidget(edit)
            description = QLabel(descriptions[key])
            description.setWordWrap(True)
            description.setObjectName("hint")
            field_box.addWidget(description)
            form.addRow(labels[key] + ":", field_box)
        content_layout.addLayout(form)

        variables = QLabel(
            "Variables disponibles: {title} = nombre de la producción · "
            "{season} = temporada · {episode} = número de episodio/capítulo · "
            "{ext} = extensión original del archivo."
        )
        variables.setWordWrap(True)
        content_layout.addWidget(variables)

        self.preview = QLabel()
        self.preview.setWordWrap(True)
        self.preview.setObjectName("status")
        content_layout.addWidget(self.preview)
        content_layout.addStretch(1)
        for edit in self.fields.values():
            edit.textChanged.connect(self._update_preview)
        self._update_preview()

        scroll.setWidget(content)
        layout.addWidget(scroll, 1)
        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.save)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        fit_dialog_to_screen(self, 760, 680, minimum_width=480, minimum_height=400)

    def _update_preview(self):
        sample = {"title": "Banshee", "season": 2, "episode": 3, "ext": ".mkv"}
        try:
            root = self.fields["root_folder_template"].text().format_map(sample)
            season = self.fields["season_folder_template"].text().format_map(sample)
            series = self.fields["series_filename_template"].text().format_map(sample)
            novel_sample = dict(sample, title="Mi novela", season="")
            novel = self.fields["novel_filename_template"].text().format_map(novel_sample)
            self.preview.setText(
                "VISTA PREVIA\\n"
                f"Serie: {root}/{season}/{series}\\n"
                f"Novela: Mi novela/{novel}\\n"
                f"Revisión: {self.fields['pending_folder_name'].text() or 'MediaRename Revisar'}"
            )
        except Exception as exc:
            self.preview.setText(f"Revisa las variables del formato: {exc}")

    def save(self):
        try:
            values = {key: widget.text().strip() for key, widget in self.fields.items()}
            if any(not value for value in values.values()):
                raise ValueError("No dejes campos vacíos.")
            sample = {"title": "Banshee", "season": 2, "episode": 3, "ext": ".mkv"}
            for key in ("root_folder_template", "season_folder_template",
                        "series_filename_template", "novel_filename_template"):
                values[key].format_map(sample)
            for key, value in values.items():
                self.db.save_setting(key, value)
            self.accept()
        except Exception as exc:
            QMessageBox.warning(self, "No se guardaron los cambios", str(exc))


class LearnedPatternsDialog(QDialog):
    def __init__(self, database, parent=None):
        super().__init__(parent)
        self.database = database
        self.setWindowTitle("Administrar aprendizaje")
        self.resize(980, 540)
        layout = QVBoxLayout(self)
        title = QLabel("Patrones de nombres aprendidos")
        title.setObjectName("sectionTitle")
        layout.addWidget(title)
        intro = QLabel(
            "Cada patrón procede de una confirmación manual. Puedes desactivar una regla "
            "incorrecta sin borrar el historial ni los demás aprendizajes. Los conflictos "
            "se señalan y nunca deben utilizarse para mover archivos automáticamente."
        )
        intro.setWordWrap(True)
        layout.addWidget(intro)
        self.table = QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels([
            "Estado", "Colección", "Tipo", "Ejemplo", "Capítulo", "Temporada", "Diagnóstico"
        ])
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.currentCellChanged.connect(lambda *_: self._update_toggle())
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.Stretch)
        for column in (4, 5, 6):
            self.table.horizontalHeader().setSectionResizeMode(column, QHeaderView.ResizeToContents)
        layout.addWidget(self.table, 1)
        actions = QHBoxLayout()
        self.toggle = QPushButton("Desactivar patrón")
        self.toggle.clicked.connect(self._toggle)
        refresh = QPushButton("Actualizar")
        refresh.clicked.connect(self._load)
        close = QPushButton("Cerrar")
        close.clicked.connect(self.accept)
        actions.addWidget(self.toggle)
        actions.addWidget(refresh)
        actions.addStretch()
        actions.addWidget(close)
        layout.addLayout(actions)
        self._load()

    def _load(self):
        self.patterns = self.database.list_learned_patterns()
        self.table.setRowCount(len(self.patterns))
        for row, item in enumerate(self.patterns):
            pattern = item["pattern"]
            status = "Activo" if item["enabled"] else "Desactivado"
            kind = "Serie" if pattern.get("collection_type") == "series" else "Novela"
            episode = f"Número {int(pattern['episode_index']) + 1}"
            season = (f"Número {int(pattern['season_index']) + 1}"
                      if pattern.get("season_index") is not None else "Sin temporada")
            diagnosis = "Conflicto: asignaciones distintas" if item["conflict"] else "Sin conflictos"
            values = (status, pattern.get("title", ""), kind, pattern.get("example", ""),
                      episode, season, diagnosis)
            for column, value in enumerate(values):
                cell = QTableWidgetItem(str(value))
                cell.setData(Qt.UserRole, item["id"])
                cell.setToolTip(
                    f"Huella: {pattern.get('signature', '')}\n"
                    f"Números detectados: {pattern.get('number_count', 0)}"
                )
                self.table.setItem(row, column, cell)
        self.toggle.setEnabled(bool(self.patterns))
        self._update_toggle()

    def _selected(self):
        row = self.table.currentRow()
        return self.patterns[row] if 0 <= row < len(self.patterns) else None

    def _update_toggle(self):
        item = self._selected()
        self.toggle.setEnabled(item is not None)
        if item:
            self.toggle.setText("Desactivar patrón" if item["enabled"] else "Reactivar patrón")

    def _toggle(self):
        item = self._selected()
        if not item:
            return
        self.database.set_learned_pattern_enabled(item["id"], not item["enabled"])
        self._load()
        self.table.selectRow(next((i for i, value in enumerate(self.patterns)
                                   if value["id"] == item["id"]), 0))

class MissingDialog(QDialog):
    def __init__(self,items,database,scan_job_id,parent=None):
        super().__init__(parent); self.database=database; self.scan_job_id=scan_job_id
        self.setWindowTitle('Capítulos que faltan'); self.resize(700,470); layout=QVBoxLayout(self)
        title=QLabel('Resumen de capítulos faltantes'); title.setObjectName('sectionTitle'); layout.addWidget(title)
        browser=QTextBrowser(); layout.addWidget(browser,1); html=[]
        if not items: html.append('<h3>No se detectaron huecos internos.</h3><p>Solo se revisaron las temporadas y novelas presentes en esta operación. Los episodios finales solo se calculan si se conoce el total esperado.</p>')
        for x in items:
            kind = 'Serie' if x['collection_type'] == 'series' else 'Novela'
            label=f"[{kind}] {x['title']}"+(f" — Temporada {x['season']}" if x['collection_type']=='series' and x['season'] is not None else '')
            nums=', '.join(f'{n:02d}' for n in x['missing'])
            html.append(f"<p><b>{label}</b><br>Faltan {len(x['missing'])} capítulos: {nums}</p>")
        browser.setHtml(''.join(html))
        actions=QHBoxLayout(); export=QPushButton('Exportar a TXT'); export.clicked.connect(self._export); close=QPushButton('Entendido'); close.clicked.connect(self.accept)
        actions.addWidget(export); actions.addStretch(); actions.addWidget(close); layout.addLayout(actions)
    def _export(self):
        path,_=QFileDialog.getSaveFileName(self,'Exportar capítulos faltantes','capitulos_faltantes.txt','Archivo de texto (*.txt)')
        if not path:return
        try:
            count=self.database.export_missing_episodes_txt(Path(path),self.scan_job_id)
            QMessageBox.information(self,'Exportación completada',f'Se exportaron {count} colecciones con faltantes.')
        except Exception as exc:
            QMessageBox.critical(self,'Error de exportación',str(exc))


class MainWindow(QMainWindow):
    def __init__(self,database:Database):
        super().__init__(); self.database=database; self.log_path=configure_diagnostics(database.path); self.worker=None; self.setWindowTitle('MediaRename | Organizador de series y novelas')
        pix=QPixmap(64,64); pix.fill(Qt.transparent); painter=QPainter(pix); painter.setRenderHint(QPainter.Antialiasing)
        painter.setBrush(QColor('#536DFE')); painter.setPen(Qt.NoPen); painter.drawRoundedRect(2,2,60,60,15,15)
        painter.setPen(QColor('white')); painter.setFont(QFont('Segoe UI',27,QFont.Bold)); painter.drawText(pix.rect(),Qt.AlignCenter,'M'); painter.end(); self.app_icon=QIcon(pix); self.setWindowIcon(self.app_icon)
        self.resize(1080,700); self.setMinimumSize(680,520); self._build(); self.input_edit.setText(database.get_setting('last_input_directory')); self.dest_edit.setText(database.get_setting('destination_directory')); self._style(); self._setup_tray()
    def _build(self):
        root=QVBoxLayout(); root.setContentsMargins(18,16,18,16); root.setSpacing(10)
        head=QHBoxLayout(); brand=QVBoxLayout(); title=QLabel('MediaRename'); title.setObjectName('title'); sub=QLabel('Ordena tus series y novelas sin complicaciones.'); sub.setObjectName('subtitle'); brand.addWidget(title); brand.addWidget(sub); head.addLayout(brand); head.addStretch()
        self.review_btn=QPushButton('Revisar pendientes'); self.review_btn.setEnabled(False); self.review_btn.clicked.connect(self._open_review)
        learning=QPushButton('Aprendizaje'); learning.clicked.connect(self._open_learned_patterns)
        prefs=QPushButton('Preferencias'); prefs.clicked.connect(self._prefs); guide=QPushButton('Guía rápida'); guide.clicked.connect(self._guide); log_btn=QPushButton('Registro técnico'); log_btn.setToolTip('Abre el registro detallado de reconocimiento, revisión y errores.'); log_btn.clicked.connect(self._open_log)
        self.refresh_btn=QPushButton('Actualizar datos'); self.refresh_btn.setToolTip('Recarga pendientes, aprendizaje y estado de archivos desde SQLite y disco.'); self.refresh_btn.clicked.connect(self._refresh_data)
        for button in (self.review_btn, learning, self.refresh_btn, log_btn, prefs, guide): self._install_button_feedback(button)
        head.addWidget(self.review_btn); head.addWidget(learning); head.addWidget(self.refresh_btn); head.addWidget(log_btn); head.addWidget(prefs); head.addWidget(guide); root.addLayout(head)
        paths=QGroupBox('1. Elige las carpetas'); pl=QVBoxLayout(paths); self.input_edit=QLineEdit(); self.input_edit.setPlaceholderText('Carpeta donde están tus vídeos')
        self.dest_edit=QLineEdit(); self.dest_edit.setPlaceholderText('Opcional: déjalo vacío para guardar en la misma carpeta')
        pl.addLayout(self._pathrow('Mis vídeos',self.input_edit,self._input)); pl.addLayout(self._pathrow('Guardar en',self.dest_edit,self._destination))
        hint=QLabel('Si no eliges un destino, se organizará dentro de la carpeta de origen.'); hint.setObjectName('hint'); pl.addWidget(hint); root.addWidget(paths)
        actions=QHBoxLayout(); self.go=QPushButton('Organizar mi biblioteca'); self.go.setObjectName('primary'); self.go.setMinimumHeight(48); self.go.clicked.connect(self._start)
        self.cancel=QPushButton('Cancelar'); self.cancel.setEnabled(False); self.cancel.clicked.connect(self._cancel); actions.addWidget(self.go,1); actions.addWidget(self.cancel); root.addLayout(actions)
        self.status=ShimmerLabel('Selecciona la carpeta y pulsa “Organizar mi biblioteca”.'); self.status.setObjectName('status'); self.status.setMinimumHeight(28); self.status.setToolTip('El reflejo luminoso acompaña la tarea en curso.'); root.addWidget(self.status)
        self.progress=WaveProgressBar(); self.progress.setValue(0); self.progress.setVisible(False); root.addWidget(self.progress)
        group=QGroupBox('Actividad reciente'); gl=QVBoxLayout(group); self.table=QTableWidget(0,4); self.table.setHorizontalHeaderLabels(['Archivo','Colección detectada','Temporada / capítulo','Resultado'])
        for col in (0,1): self.table.horizontalHeader().setSectionResizeMode(col,QHeaderView.Stretch)
        for col in (2,3): self.table.horizontalHeader().setSectionResizeMode(col,QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setMinimumSectionSize(115); self.table.setHorizontalScrollMode(QAbstractItemView.ScrollPerPixel); self.table.setSelectionBehavior(QAbstractItemView.SelectRows); self.table.setEditTriggers(QAbstractItemView.NoEditTriggers); self.table.setAlternatingRowColors(True); self.table.verticalHeader().setVisible(False); self.table.setMinimumHeight(135); gl.addWidget(self.table); root.addWidget(group,1)
        foot=QLabel(f'MediaRename v{__version__} · Protección activa: no sobrescribe archivos. Los vídeos no identificados como serie o novela permanecen intactos.'); foot.setObjectName('footer'); root.addWidget(foot)
        central=QWidget(); central.setLayout(root); self.setCentralWidget(central)
    def _refresh_data(self):
        """Consulta de nuevo SQLite y el disco; no reutiliza listas de UI anteriores."""
        try:
            source_root = self.input_edit.text().strip() or None
            pending = self.database.list_pending_reviews()
            self.review_btn.setEnabled(bool(pending))
            rows = self.database.get_latest_scan_candidates(limit=500)
            self.table.setRowCount(min(500, len(rows)))
            for index, row in enumerate(rows[:500]):
                title = row.get('title_candidate') or 'Sin identificar'
                season, episode = row.get('season_number'), row.get('episode_number')
                meta = (f'T{season} · Cap. {episode}' if season is not None and episode is not None
                        else f'Cap. {episode}' if episode is not None else '—')
                status = 'Revisar' if row.get('pending_review') or row.get('identification_status') == 'review' else 'Procesado'
                for column, value in enumerate((row.get('original_name') or Path(row['current_path']).name, title, meta, status)):
                    cell = QTableWidgetItem(str(value))
                    cell.setToolTip(row.get('current_path', ''))
                    self.table.setItem(index, column, cell)
            logging.getLogger('mediarename.ui').info('Actualización manual de interfaz: pendientes=%s resultados=%s', len(pending), len(rows))
            self.status.setText(f'Mostrando hasta 500 resultados recientes; {len(pending):,} pendientes de revisión.')
        except Exception as exc:
            logging.exception('Falló la actualización manual de la interfaz')
            QMessageBox.warning(self, 'No se pudieron actualizar los datos', f'{exc}\\n\\nConsulta el registro técnico.')

    def _open_log(self):
        logging.getLogger('mediarename.ui').info('El usuario abrió el registro técnico desde la interfaz.')
        try:
            self.log_path.touch(exist_ok=True)
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.log_path)))
        except Exception:
            logging.exception('No se pudo abrir el registro técnico')
            QMessageBox.information(self, 'Registro técnico', f'El registro está guardado en:\\n{self.log_path}')
    def _pathrow(self,label,edit,callback):
        row=QHBoxLayout(); caption=QLabel(label); caption.setMinimumWidth(78); caption.setMaximumWidth(100); caption.setSizePolicy(QSizePolicy.Preferred,QSizePolicy.Preferred); btn=QPushButton('Elegir carpeta'); btn.clicked.connect(callback); row.addWidget(caption); row.addWidget(edit,1); row.addWidget(btn); return row
    def _setup_tray(self):
        self.tray = QSystemTrayIcon(self.app_icon, self)
        self.tray.setToolTip('MediaRename está listo')
        menu = QMenu()
        restore = QAction('Abrir MediaRename', self)
        restore.triggered.connect(self._restore_window)
        exit_action = QAction('Salir', self)
        exit_action.triggered.connect(self.close)
        menu.addAction(restore)
        menu.addSeparator()
        menu.addAction(exit_action)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(lambda reason: self._restore_window() if reason == QSystemTrayIcon.Trigger else None)
        self.tray.messageClicked.connect(self._restore_window)
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.tray.show()

    def _restore_window(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def _notify_if_minimized(self, title, message, icon=QSystemTrayIcon.Information):
        if self.isMinimized() and self.tray and self.tray.isVisible():
            self.tray.showMessage(title, message, icon, 6000)
            return True
        return False

    def _on_progress(self, value, message):
        self.status.setText(message)
        self.progress.setValue(value)
        self.tray.setToolTip(message[:120])

    def _input(self):
        path=QFileDialog.getExistingDirectory(self,'Selecciona dónde están tus vídeos',self.input_edit.text())
        if path:self.input_edit.setText(path); self._save()
    def _destination(self):
        path=QFileDialog.getExistingDirectory(self,'Selecciona dónde guardar las carpetas',self.dest_edit.text() or self.input_edit.text())
        if path:self.dest_edit.setText(path); self._save()
    def _save(self):
        self.database.save_setting('last_input_directory',self.input_edit.text().strip()); self.database.save_setting('destination_directory',self.dest_edit.text().strip())
    def _start(self):
        source=self.input_edit.text().strip(); destination=self.dest_edit.text().strip() or source
        if not source or not Path(source).is_dir(): QMessageBox.information(self,'Selecciona tus vídeos','Elige una carpeta válida donde estén tus vídeos.'); return
        if not Path(destination).is_dir(): QMessageBox.information(self,'Destino no disponible','La carpeta de destino debe existir.'); return
        self._save(); self.table.setRowCount(0); self.go.setEnabled(False); self.cancel.setEnabled(True); self.progress.setVisible(True); self.progress.setValue(0); self.progress.setBusy(True); self.status.setActive(True)
        self.status.setText('Analizando y organizando automáticamente…')
        try:
            self.worker=OrganizeWorker(self.database,source,destination)
            self.worker.progress.connect(self._on_progress)
            self.worker.completed.connect(self._completed); self.worker.failed.connect(self._failed)
            self.worker.cancelled.connect(self._cancelled); self.worker.finished.connect(self._finished)
            self.worker.start()
        except Exception as exc:
            logging.exception('No se pudo iniciar el proceso de organización')
            self._restore()
            QMessageBox.critical(self, 'No se pudo iniciar', f'{exc}\\n\\nConsulta el registro de MediaRename.')
    def _completed(self,r):
        try:
            self._completed_impl(r)
        except Exception as exc:
            logging.exception('Error al mostrar el resultado de organización')
            self._restore()
            QMessageBox.critical(
                self, 'Error al mostrar el resultado',
                f'Los movimientos ya realizados no se revierten automáticamente.\\n\\n'
                f'Error: {exc}\\n\\n'
                'Consulta el registro de MediaRename para ver los detalles.'
            )

    def _completed_impl(self,r):
        self._restore(); self.status.setText(f"Terminado: {r['moved']:,} archivos organizados; {r.get('skipped_already_organized', 0):,} ya estaban organizados, de {r['videos']:,} encontrados.")
        rows=self.database.get_organizer_candidates(r['job'], limit=500); self.table.setRowCount(min(500,len(rows))); self.review_btn.setEnabled(bool(r['pending']))
        for i,x in enumerate(rows[:500]):
            title=x.get('title_candidate') or 'Sin identificar'; season=x.get('season_number'); episode=x.get('episode_number')
            meta=(f'T{season} · Cap. {episode}' if season is not None and episode is not None else f'Cap. {episode}' if episode is not None else '—')
            status='Revisar' if x.get('pending_review') or x.get('status')=='review' else 'Procesado'
            for c,v in enumerate((x.get('original_name') or Path(x['current_path']).name,title,meta,status)):
                cell=QTableWidgetItem(str(v)); cell.setToolTip(x.get('current_path','')); self.table.setItem(i,c,cell)
        issues=len(r['failures'])+len(r['warnings'])+r['pending']
        summary=f"Vídeos encontrados: {r['videos']:,}\nOrganizados: {r['moved']:,}\nYa organizados, omitidos sin cambios: {r.get('skipped_already_organized', 0):,}\nPara revisar: {r['pending']:,}\nErrores de movimiento: {len(r['failures']):,}\nAvisos de lectura: {len(r['warnings']):,}"
        if self._notify_if_minimized('MediaRename terminó', f"{r['moved']} organizados, {r.get('skipped_already_organized', 0)} ya estaban organizados y {r['pending']} pendientes de revisión.", QSystemTrayIcon.Warning if issues else QSystemTrayIcon.Information):
            self.status.setText(f"Terminado: {r['moved']:,} archivos organizados.")
            return
        if issues:
            notice=QMessageBox(self); notice.setIcon(QMessageBox.Warning)
            notice.setWindowTitle('Proceso terminado con avisos')
            notice.setText(summary+'\n\nHay elementos que necesitan atención.')
            details=(r['failures'][:30]+r['warnings'][:30])
            if details: notice.setDetailedText('\n'.join(details))
            notice.setInformativeText('¿Quieres abrir ahora la revisión de archivos dudosos?')
            notice.setStandardButtons(QMessageBox.Yes|QMessageBox.No); notice.setDefaultButton(QMessageBox.Yes)
            if notice.exec_()==QMessageBox.Yes and r['pending']:
                ReviewDialog(self.database,self).exec_()
        else: QMessageBox.information(self,'Organización completada',summary)
        MissingDialog(r['missing'],self.database,r['job'],self).exec_()
    def _failed(self,msg):
        self._restore(); self.status.setText('No se pudo completar el proceso.')
        if not self._notify_if_minimized('Error de MediaRename', 'La organización no pudo completarse. Consulta el registro.', QSystemTrayIcon.Critical):
            QMessageBox.critical(self,'Error durante la organización','Se produjo un error:\n\n'+msg)
    def _cancelled(self):
        self._restore(); self.status.setText('Proceso cancelado de forma segura.')
        if not self._notify_if_minimized('MediaRename: proceso cancelado', 'Se detuvo el trabajo. Los archivos ya movidos permanecen organizados.'):
            QMessageBox.information(self,'Cancelado','Se detuvo el trabajo. Los archivos ya movidos permanecen organizados y no se revierten automáticamente.')
    def _cancel(self):
        if self.worker:self.worker.cancel(); self.cancel.setEnabled(False); self.status.setText('Cancelando de forma segura…')
    def _restore(self):
        self.go.setEnabled(True); self.cancel.setEnabled(False); self.status.setActive(False); self.progress.setBusy(False); self.progress.setValue(100); self.progress.setVisible(False)
        if self.tray: self.tray.setToolTip('MediaRename está listo')
    def _finished(self): self.worker=None
    def _open_review(self):
        pending_before = len(self.database.list_pending_reviews())
        ReviewDialog(self.database,self).exec_()
        self._refresh_data()
        pending_after = len(self.database.list_pending_reviews())
        if pending_after < pending_before and self.input_edit.text().strip():
            answer = QMessageBox.question(
                self, 'Aplicar el aprendizaje',
                'Las correcciones y reglas de aprendizaje se guardaron. '
                '¿Quieres volver a analizar la carpeta para aplicar las identificaciones '
                'confirmadas y organizar los archivos que ahora ya son seguros?',
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
            )
            if answer == QMessageBox.Yes:
                self._start()
    def _prefs(self): PreferencesDialog(self.database,self).exec_()
    def _open_learned_patterns(self): LearnedPatternsDialog(self.database,self).exec_()
    def _guide(self):
        d=QDialog(self); d.setWindowTitle('Guía rápida'); d.resize(560,430); layout=QVBoxLayout(d); b=QTextBrowser()
        b.setHtml("<h2>Organiza en un solo paso</h2><ol><li>Selecciona la carpeta donde están tus vídeos.</li><li>Elige un destino distinto o déjalo vacío para usar la misma carpeta.</li><li>Pulsa <b>Organizar mi biblioteca</b>. MediaRename analiza nombres, identifica series y novelas, crea las carpetas y mueve los archivos reconocidos.</li><li>Al terminar, muestra los capítulos faltantes por serie, temporada o novela.</li></ol><h3>Archivos dudosos</h3><p>No se mueven ni se renombran. Permanecen en su ubicación original hasta que confirmes manualmente si son una serie o novela.</p><h3>Ejemplo</h3><p>Banshee / Banshee T1 / 01-Banshee T1.mkv</p><p>Los destinos ocupados nunca se sobrescriben. En Preferencias puedes cambiar los nombres y formatos; no necesitas hacerlo para empezar.</p>")
        layout.addWidget(b); close=QPushButton('Cerrar'); close.clicked.connect(d.accept); layout.addWidget(close); d.exec_()
    def _style(self):
        self.setStyleSheet('''QMainWindow,QWidget{background:#101827;color:#E8EEF8;font-family:Segoe UI;font-size:10pt} QLabel#title{font-size:27pt;font-weight:700;color:white} QLabel#subtitle,QLabel#footer,QLabel#hint{color:#A7B4C9} QLabel#status{color:#D5DFF0;padding:5px} QLabel#sectionTitle{font-size:16pt;font-weight:650} QGroupBox{border:1px solid #2C3B53;border-radius:12px;margin-top:12px;padding:14px;font-weight:600;color:#DCE6F5} QGroupBox::title{subcontrol-origin:margin;left:14px;padding:0 6px} QLineEdit{background:#172338;border:1px solid #344761;border-radius:8px;padding:10px;color:white} QPushButton{background:#24354D;border:1px solid #3A506E;border-radius:8px;padding:9px 14px;color:#EDF3FC} QPushButton:hover{background:#304765} QPushButton:disabled{color:#78869B;background:#1A2638} QPushButton#primary{background:#536DFE;border:0;color:white;font-size:12pt;font-weight:700} QPushButton#primary:hover{background:#6D82FF} QTableWidget{background:#142034;alternate-background-color:#192940;border:1px solid #2C3B53;gridline-color:#263750;border-radius:8px} QHeaderView::section{background:#20314A;color:#E1EAF7;padding:10px 8px;border:0;font-weight:600} QTextBrowser{background:#142034;border:1px solid #2C3B53;border-radius:8px;padding:10px}''')
    def closeEvent(self,event):
        if self.worker and self.worker.isRunning():
            self.worker.cancel()
            if not self.worker.wait(5000): QMessageBox.information(self,'Proceso en curso','Espera a que termine la cancelación.'); event.ignore(); return
        if hasattr(self, 'tray'): self.tray.hide()
        event.accept()
