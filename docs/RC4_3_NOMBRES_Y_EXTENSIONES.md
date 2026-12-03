# MediaRename RC4.3: conservar nombres válidos y corregir extensiones dobles

## Cambios

- El organizador conserva el nombre original de los episodios de series que ya tienen título, temporada y episodio identificables mediante patrones explícitos. Solo cambia la ubicación, salvo que detecte una extensión de vídeo intermedia falsa.
- Se reconoce el formato canónico `03-Título T1` como una serie con temporada y episodio, para que no termine innecesariamente en revisión.
- La extensión real es siempre la última del nombre. Ejemplo: `La Casa de Papel S01E03.TS.avi` se identifica como episodio 3 de la temporada 1 y se organiza como `La Casa de Papel S01E03.avi`.
- Se conserva `.avi` porque es la extensión final; se elimina `.TS` porque aparece antes de la extensión real.
- Se incorporó `matched_pattern` a la consulta de candidatos del organizador para aplicar esta decisión de forma explícita.

## Seguridad

No se inspecciona el contenido del vídeo ni se calcula hash. La organización sigue usando la simulación, la validación de colisiones y el movimiento seguro existentes.

## Validación

`PYTHONPATH=. pytest -q tests --ignore=tests/test_stress.py`

Resultado: 59 pruebas aprobadas.

La prueba de estrés de 100 000 archivos no se ejecutó en esta validación. Tampoco se certificó la interfaz gráfica en Windows en este entorno.
