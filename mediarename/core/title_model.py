"""Adaptador opcional del índice TF-IDF exportado por MediaRename Colab.

La ausencia de modelo/dependencias nunca impide iniciar ni usar el organizador.
El resultado es únicamente una sugerencia para revisión manual.
"""
from __future__ import annotations
from pathlib import Path
import re
import zipfile
import shutil


class OptionalTitleModel:
    def __init__(self, model_dir: str | Path | None = None):
        self.model_dir = Path(model_dir) if model_dir else Path(__file__).resolve().parents[2] / 'modelo'
        self.model_dir.mkdir(parents=True, exist_ok=True)
        self.enabled = False
        self.error = None
        self._extract_colab_bundle()
        self.vectorizer = self.matrix = self.training = self.collections = None
        required = [self.model_dir / 'mediarename_vectorizer.joblib',
                    self.model_dir / 'mediarename_title_index.npz',
                    self.model_dir / 'mediarename_training_index.parquet',
                    self.model_dir / 'mediarename_collections.csv']
        if not all(p.is_file() for p in required):
            return
        try:
            import joblib
            import pandas as pd
            from scipy.sparse import load_npz
            self.vectorizer = joblib.load(required[0])
            self.matrix = load_npz(required[1]).tocsr()
            self.training = pd.read_parquet(required[2])
            self.collections = pd.read_csv(required[3]).fillna('')
            if len(self.training) != self.matrix.shape[0]:
                raise ValueError('El índice y el archivo de entrenamiento no tienen el mismo número de filas.')
            self.enabled = True
        except Exception as exc:  # fallback determinista
            self.error = str(exc)
            self.enabled = False

    def _extract_colab_bundle(self):
        """Acepta que el usuario copie el ZIP de Colab tal cual en /modelo."""
        archive = self.model_dir / 'mediarename_hybrid_training_bundle.zip'
        if not archive.is_file():
            return
        try:
            with zipfile.ZipFile(archive) as bundle:
                for info in bundle.infolist():
                    if info.is_dir():
                        continue
                    # Solo archivos de salida del notebook, sin rutas internas.
                    name = Path(info.filename).name
                    if not name.startswith('mediarename_') or name in {'.', '..'}:
                        continue
                    target = self.model_dir / name
                    if target.parent.resolve() != self.model_dir.resolve():
                        continue
                    if info.file_size > 2_000_000_000:
                        continue
                    # Copiar un ZIP nuevo actualiza también los artefactos previos.
                    with bundle.open(info) as source, target.open('wb') as destination:
                        shutil.copyfileobj(source, destination)
        except Exception as exc:
            self.error = f'No se pudo preparar el paquete Colab: {exc}'

    @staticmethod
    def _query(value: str) -> str:
        text = re.sub(r'(?i)\b(?:S\d{1,2}\s*E\d{1,4}|T\d{1,2}\s*E\d{1,4}|\d{1,2}\s*[xX]\s*\d{1,4}|(?:temporada|season)\s*\d{1,2}|(?:cap[ií]tulo|cap|episodio|episode|ep)\s*\d{1,4})\b', ' ', value)
        text = re.sub(r'(?i)\b(?:2160p|1080p|720p|480p|full[ ._-]?hd|hd|web[- .]?dl|webrip|bluray|x264|x265|hevc)\b', ' ', text)
        return re.sub(r'[._\-]+', ' ', text).strip()

    def suggest(self, filename: str):
        if not self.enabled:
            return None
        query = self._query(filename)
        if len(query) < 2:
            return None
        try:
            vector = self.vectorizer.transform([query])
            scores = (vector @ self.matrix.T).toarray().ravel()
            if not len(scores):
                return None
            # Máximo por identidad: múltiples aliases/variantes no deben
            # inflar artificialmente una misma producción.
            ranked = {}
            for idx in scores.argsort()[::-1][:40]:
                row = self.training.iloc[int(idx)]
                key = str(row.get('identity_key', ''))
                if key and (key not in ranked or scores[idx] > ranked[key][0]):
                    ranked[key] = (float(scores[idx]), row)
            best = sorted(ranked.items(), key=lambda item: item[1][0], reverse=True)
            if not best:
                return None
            identity, (score, row) = best[0]
            metadata = self.collections[self.collections['identity_key'].astype(str) == identity]
            if metadata.empty:
                return None
            record = metadata.iloc[0]
            title = str(record.get('title', '')).strip()
            kind = str(record.get('collection_type', row.get('collection_type', 'unknown'))).strip()
            if not title or kind not in {'series', 'novel'}:
                return None
            margin = score - (best[1][1][0] if len(best) > 1 else 0.0)
            return {'title': title, 'collection_type': kind, 'score': score, 'margin': margin,
                    'identity_key': identity}
        except Exception as exc:
            self.error = str(exc)
            self.enabled = False
            return None
