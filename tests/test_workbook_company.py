import json
from pathlib import Path

import pytest
from openpyxl import Workbook

from processing.company import read_company
from scripts.convertir_empresa_xlsx import SHEETS, convert


def workbook(path):
    book = Workbook()
    book.remove(book.active)
    for name, key in SHEETS.items():
        sheet = book.create_sheet(name)
        if name == 'perfil':
            sheet.append([key, 'es_ficticio'])
            sheet.append(['EMP-1', True])
        elif name == 'inventario':
            sheet.append([key, 'nombre_recurso', 'unidad', 'cantidad_disponible', 'costo_unitario_cop', 'disponibilidad_estado'])
            sheet.append(['REC-1', 'Equipo', 'unidad', 3, 20, 'Disponible'])
            sheet.append(['REC-2', 'Equipo reservado', 'unidad', 2, 50, 'Reservado'])
        elif name == 'finanzas':
            sheet.append([key, 'periodo_mes', 'liquidez_disponible_cop'])
            sheet.append(['FIN-1', '2026-11', 500])
        else:
            sheet.append([key])
    book.save(path)


def test_workbook_preserves_records_without_inventing_balance_or_date(tmp_path):
    source = tmp_path / 'empresa.xlsx'
    target = tmp_path / 'empresa.csv'
    workbook(source)
    original = source.read_bytes()
    counts, available = convert(source, target, synthetic=True)
    snapshot = read_company(target)
    assert source.read_bytes() == original
    assert counts['inventario'] == 2 and available == 1
    assert snapshot['inventory'][0]['asOf'] is None
    assert snapshot['cashBalanceCop'] is None
    assert snapshot['companyData']['finanzas'][0]['data']['liquidez_disponible_cop'] == 500
    assert snapshot['companyData']['inventario'][1]['data']['disponibilidad_estado'] == 'Reservado'
    metadata = snapshot['companyData']['metadatos'][0]['data']
    assert metadata['synthetic'] and metadata['sheetNames'] == list(SHEETS)
    with pytest.raises(FileExistsError):
        convert(source, target)
