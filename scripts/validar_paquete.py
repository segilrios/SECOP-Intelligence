"""Valida integridad estructural del paquete de planificación; no prueba el sistema."""
from pathlib import Path
import json
import re

root = Path(__file__).resolve().parents[1]
required = ['README.md','SPEC.md','PLAN.md','TASKS.md','AGENTS.md','DECISIONS.md','PROMPT_INICIAL.md','contexto/LINEAMIENTOS_ACADEMICOS.md','contexto/referencias/Pipeline_SECOP_Interactivo.ipynb','contexto/MATRIZ_CUMPLIMIENTO.md','database/schema_draft.sql','tests/ACEPTACION.md','app/.env.example']
for name in required:
    assert (root / name).is_file(), name
for p in list((root/'schemas').glob('*.json')) + list((root/'config').glob('*.json')) + list((root/'contexto/referencias').glob('*.ipynb')):
    json.loads(p.read_text(encoding='utf-8'))
spec=(root/'SPEC.md').read_text()
assert set(re.findall(r'\| (AC\d{2}) \|',spec)) == {f'AC{i:02}' for i in range(1,33)}
tasks = re.findall(r'\[[ xX~]\] (T\d{2})', (root/'TASKS.md').read_text())
assert len(tasks) == 23 and set(tasks) == {f'T{i:02}' for i in range(23)}
assert len(list((root/'prompts').glob('system_prompt_*.md')))==6
assert len(list((root/'skills').glob('*/SKILL.md')))>=2
print('OK: estructura, JSON, 32 criterios, 23 tareas, 6 prompts y skills. No valida ejecución del producto.')
