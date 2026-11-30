"""Create a separate, explicitly synthetic surveillance screening dataset."""
import argparse
import csv
from hashlib import sha256
import io
import json
from pathlib import Path

from processing.company import read_company


def create(source: Path, destination: Path):
    snapshot = read_company(source)
    metadata = snapshot.get("companyData", {}).get("metadatos", [])
    if len(metadata) != 1 or metadata[0]["data"].get("synthetic") is not True:
        raise ValueError("El origen debe estar marcado como sintético")
    original = source.read_bytes()
    reader = csv.DictReader(io.StringIO(original.decode("utf-8"), newline=""))
    fields = reader.fieldnames
    rows = list(reader)
    existing = {row["id"] for row in rows}
    additions = [
        ("finanzas", "DEMO-SEG-FIN", {"periodo_mes": "2026-11", "estado_corte": "Vigente", "liquidez_disponible_cop": 120000000, "cuantia_maxima_proyecto_cop": 150000000}),
        ("ejecucion", "DEMO-SEG-CAP", {"periodo_mes": "2026-11", "estado_disponibilidad": "Disponible", "rol_competencia": "Vigilante de seguridad privada", "cantidad_personas": 8, "plazo_minimo_inicio_dias": 15, "horas_disponibles_mes": 160, "capacidad_simultanea_max": 2, "proyectos_activos": 0}),
        ("experiencia", "DEMO-SEG-EXP", {"codigo_unspsc": "92121504", "servicio_ejecutado": "Servicio ficticio de vigilancia en instalaciones de salud", "fecha_inicio": "2024-01-01", "fecha_fin": "2024-12-31", "estado_acta": "Ficticia para demostración"}),
    ]
    for section, identifier, data in additions:
        if identifier in existing:
            raise ValueError("El origen ya contiene la ampliación sintética")
        data["origen"] = "FICTICIO - solo demostración"
        rows.append({"tipo": "informacion", "id": identifier, "seccion": section,
                     "datos_json": json.dumps(data, ensure_ascii=False, sort_keys=True)})
    meta = next(row for row in rows if row["seccion"] == "metadatos")
    data = json.loads(meta["datos_json"])
    data["derivedFromCsvSha256"] = sha256(original).hexdigest()
    data["syntheticExtension"] = "vigilancia-demo-v1"
    meta["datos_json"] = json.dumps(data, ensure_ascii=False, sort_keys=True)
    with destination.open("x", encoding="utf-8", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    create(args.source, args.destination)
