"""Convert the supplied contractor workbook into the versioned company CSV format."""
import csv
from datetime import date, datetime
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import sys
import tempfile

from openpyxl import load_workbook

SHEETS = {
    "perfil": "id_empresa",
    "inventario": "id_recurso",
    "finanzas": "id_finanzas",
    "ejecucion": "id_recurso_humano",
    "experiencia": "id_experiencia",
    "registro_propuestas": "id_registro",
    "secop_procesos_bandeja": "id_del_proceso",
    "secop_contratos_referencia": "id_contrato",
}
FIELDS = ["tipo", "id", "descripcion", "unidad", "cantidad", "costo_unitario_cop", "fecha", "monto_cop", "seccion", "datos_json"]


def serialize(value):
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    return value


def convert(source: Path, destination: Path, *, synthetic: bool = False):
    source_bytes = source.read_bytes()
    workbook = load_workbook(io.BytesIO(source_bytes), read_only=True, data_only=True)
    if set(workbook.sheetnames) != set(SHEETS):
        raise ValueError("Las hojas del libro no coinciden con el esquema admitido")
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=FIELDS, lineterminator="\n")
    writer.writeheader()
    metadata = {"sourceFile": source.name, "sourceSha256": sha256(source_bytes).hexdigest(),
                "synthetic": synthetic, "formatVersion": 1, "sheetNames": workbook.sheetnames}
    writer.writerow({"tipo": "informacion", "id": "origen", "seccion": "metadatos", "datos_json": json.dumps(metadata, ensure_ascii=False, sort_keys=True)})
    counts = {}
    available_count = 0
    for sheet_name, key in SHEETS.items():
        rows = iter(workbook[sheet_name].iter_rows(values_only=True))
        headers = next(rows, None)
        if not headers or key not in headers or len(set(headers)) != len(headers):
            raise ValueError(f"Encabezados inválidos en {sheet_name}")
        counts[sheet_name] = 0
        ids = set()
        for number, values in enumerate(rows, 2):
            if all(v is None for v in values):
                continue
            record = {str(name): serialize(value) for name, value in zip(headers, values)}
            identifier = str(record.get(key) or "").strip()
            if not identifier or identifier in ids:
                raise ValueError(f"Identificador vacío o duplicado en {sheet_name}, fila {number}")
            ids.add(identifier)
            writer.writerow({"tipo": "informacion", "id": identifier, "seccion": sheet_name,
                             "datos_json": json.dumps(record, ensure_ascii=False, sort_keys=True, allow_nan=False)})
            counts[sheet_name] += 1
            if sheet_name == "inventario" and record.get("disponibilidad_estado") == "Disponible":
                writer.writerow({"tipo": "inventario", "id": identifier, "descripcion": record["nombre_recurso"],
                                 "unidad": record["unidad"], "cantidad": record["cantidad_disponible"],
                                 "costo_unitario_cop": record["costo_unitario_cop"]})
                available_count += 1
    workbook.close()
    if source.read_bytes() != source_bytes:
        raise ValueError("El libro cambió durante la conversión")
    if destination.exists():
        raise FileExistsError(f"El archivo de salida ya existe: {destination}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(prefix=".empresa-", dir=destination.parent)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="") as file:
            file.write(output.getvalue())
            file.flush()
            os.fsync(file.fileno())
        os.link(temporary, destination)
    finally:
        os.unlink(temporary)
    return counts, available_count


if __name__ == "__main__":
    if len(sys.argv) not in (3, 4) or (len(sys.argv) == 4 and sys.argv[3] != "--sintetico"):
        raise SystemExit("Uso: python scripts/convertir_empresa_xlsx.py ORIGEN.xlsx DESTINO.csv [--sintetico]")
    counts, available = convert(Path(sys.argv[1]), Path(sys.argv[2]), synthetic=len(sys.argv) == 4)
    print("Filas por hoja:", counts, "Recursos disponibles:", available)
