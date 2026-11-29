import json
from pathlib import Path


ROOT = Path(__file__).parents[1] / "n8n" / "workflows"


def test_scheduled_radar_imports_before_generating_alerts():
    workflow = json.loads((ROOT / "sincronizar_radar.json").read_text())
    assert workflow["active"] is False
    connections = workflow["connections"]
    assert connections["Cada seis horas"]["main"][0][0]["node"] == "Guardar muestra"
    assert connections["Guardar muestra"]["main"][0][0]["node"] == "Importar muestra"
    assert connections["Importar muestra"]["main"][0][0]["node"] == "Actualizar radar"
    for node in workflow["nodes"][1:]:
        header = node["parameters"]["headerParameters"]["parameters"][0]
        assert header["name"] == "X-Worker-Token"
        assert "INGEST_WORKER_TOKEN" in header["value"]
    for node in workflow["nodes"][2:]:
        assert "manifestFile" in node["parameters"]["body"]
