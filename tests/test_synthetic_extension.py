import csv
import json

import pytest

from processing.company import read_company
from processing.company_fit import assess_company_fit
from scripts.ampliar_empresa_sintetica import create


def test_extension_is_separate_and_keeps_demo_boundary(tmp_path):
    source = tmp_path / "source.csv"
    with source.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=["tipo", "id", "descripcion", "unidad", "cantidad", "costo_unitario_cop", "fecha", "monto_cop", "seccion", "datos_json"])
        writer.writeheader()
        writer.writerow({"tipo": "informacion", "id": "origen", "seccion": "metadatos", "datos_json": json.dumps({"synthetic": True})})
        writer.writerow({"tipo": "inventario", "id": "I1", "descripcion": "Equipo", "unidad": "unidad", "cantidad": "1", "costo_unitario_cop": "1"})
    original = source.read_bytes()
    destination = tmp_path / "demo.csv"
    create(source, destination)
    assert source.read_bytes() == original
    snapshot = read_company(destination)
    snapshot["synthetic"] = True
    assessment = assess_company_fit({"budgetCop": "76488939", "raw": {"codigo_principal_de_categoria": "92121504"}}, snapshot)
    assert assessment["status"] == "demo_only"
    assert assessment["eligibility"] == "por_verificar"
    assert assessment["dimensions"]["experience"]["declaredRecordsWithExactUnspsc"] == 1
    assert assessment["dimensions"]["operationalCapacity"]["rolesWithSecurityTerms"]
    with pytest.raises(FileExistsError):
        create(source, destination)


def test_extension_rejects_non_synthetic_source(tmp_path):
    source = tmp_path / "source.csv"
    source.write_text('tipo,id,descripcion,unidad,cantidad,costo_unitario_cop,fecha,monto_cop,seccion,datos_json\ninformacion,origen,,,,,,,metadatos,"{""synthetic"": false}"\ninventario,I1,Equipo,unidad,1,1,,,,\n', encoding="utf-8")
    with pytest.raises(ValueError, match="sintético"):
        create(source, tmp_path / "out.csv")
