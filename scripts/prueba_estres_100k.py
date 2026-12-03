"""Prueba manual de estrés de 100 000 archivos sintéticos (solo metadatos).
Ejecutar: python scripts/prueba_estres_100k.py
Crea temporales, mide el escáner y los elimina al finalizar.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from mediarename.core.scanner import VideoScanner

COUNT = 100_000
with TemporaryDirectory(prefix='mediarename_stress_100k_') as temp:
    root = Path(temp)
    for index in range(COUNT):
        (root / f'Serie_S01E{index + 1:06d}.mkv').touch()
    start = perf_counter()
    result = VideoScanner().scan(str(root))
    elapsed = perf_counter() - start
    print(f'Archivos creados: {COUNT:,}')
    print(f'Elementos examinados: {result.examined:,}')
    print(f'Vídeos detectados: {len(result.videos):,}')
    print(f'Avisos: {len(result.warnings):,}')
    print(f'Tiempo de exploración: {elapsed:.2f} s')
    if result.examined != COUNT or len(result.videos) != COUNT or result.warnings:
        raise SystemExit('FALLO: el resultado no coincide con los archivos generados.')
    print('RESULTADO: PRUEBA DE ESCANEO APROBADA')
