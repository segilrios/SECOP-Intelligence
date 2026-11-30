"""Read and validate a versioned company CSV without modifying the source."""
import csv
import hashlib
import io
import json
import os
import stat
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path


class CompanyError(ValueError):
    pass


class MappingError(CompanyError):
    pass


class SourceChangedError(CompanyError):
    pass


def read_source_bytes(path: Path) -> bytes:
    if path.parent.is_symlink():
        raise CompanyError("La carpeta empresarial no puede ser un enlace simbólico")
    try:
        descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
        with os.fdopen(descriptor, "rb") as handle:
            before = os.fstat(handle.fileno())
            if not stat.S_ISREG(before.st_mode):
                raise CompanyError("El CSV empresarial debe ser un archivo regular")
            data = handle.read()
            after = os.fstat(handle.fileno())
    except OSError:
        raise CompanyError("No se encuentra un CSV empresarial válido") from None
    if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
        raise SourceChangedError("El CSV cambió durante la lectura")
    return data


def _rows(reader):
    try:
        yield from reader
    except csv.Error:
        raise CompanyError("El CSV contiene comillas o separadores inválidos") from None


def _number(value, field, line, *, allow_negative=False, decimal_places=4):
    try:
        number = Decimal(value)
    except (InvalidOperation, TypeError):
        raise CompanyError(f"Línea {line}: {field} debe ser un número decimal") from None
    if not number.is_finite() or (number < 0 and not allow_negative):
        raise CompanyError(f"Línea {line}: {field} no es válido")
    bound = Decimal("1e16") if decimal_places == 4 else Decimal("1e18")
    if number.copy_abs() >= bound:
        raise CompanyError(f"Línea {line}: {field} supera el rango admitido")
    try:
        rounded = number.quantize(Decimal(1).scaleb(-decimal_places))
    except InvalidOperation:
        raise CompanyError(f"Línea {line}: {field} tiene demasiados decimales") from None
    if rounded != number:
        raise CompanyError(f"Línea {line}: {field} tiene demasiados decimales")
    return number


def _normalize_mapping(text, mapping):
    """Convert explicitly mapped source columns to the built-in canonical schema."""
    if not isinstance(mapping, dict):
        raise MappingError("El mapeo debe ser un objeto JSON")
    delimiter = mapping.get("delimiter", ",")
    if delimiter not in {",", ";", "|", "\t"}:
        raise MappingError("Delimitador de CSV no admitido")
    if mapping.get("encoding", "utf-8-sig") not in {"utf-8", "utf-8-sig"}:
        raise MappingError("La codificación del mapeo debe ser UTF-8")
    row_type = mapping.get("row_type_column")
    inventory_kind = mapping.get("inventory_type")
    inventory_map = mapping.get("inventory_mapping")
    cash_map = mapping.get("cash_mapping")
    cash_kinds = mapping.get("cash_type_mapping", {"real": "real", "proyectado": "proyectado", "saldo_inicial": "saldo_inicial"})
    inventory_fields = {"sku": "id", "description": "descripcion", "unit": "unidad",
                        "qty_available": "cantidad", "unit_cost_cop": "costo_unitario_cop", "as_of": "fecha"}
    cash_fields = {"event_id": "id", "description": "descripcion", "event_date": "fecha", "amount_signed_cop": "monto_cop"}
    if (not isinstance(row_type, str) or not row_type or not isinstance(inventory_kind, str) or not inventory_kind
            or not isinstance(inventory_map, dict) or not isinstance(cash_map, dict) or not isinstance(cash_kinds, dict)
            or any(not isinstance(key, str) or not key or not isinstance(value, str) for key, value in cash_kinds.items())
            or set(cash_kinds.values()) - {"real", "proyectado", "saldo_inicial"}
            or len(set(cash_kinds.values())) != len(cash_kinds) or inventory_kind in cash_kinds
            or any(not isinstance(inventory_map.get(key), str) or not inventory_map[key] for key in inventory_fields)
            or any(not isinstance(cash_map.get(key), str) or not cash_map[key] for key in cash_fields)):
        raise MappingError("El mapeo de columnas o tipos está incompleto o es ambiguo")
    for source_map, fields in ((inventory_map, inventory_fields), (cash_map, cash_fields)):
        columns = [source_map[key] for key in fields]
        if len(columns) != len(set(columns)) or row_type in columns:
            raise MappingError("El mapeo reutiliza columnas de forma ambigua")
    source = csv.DictReader(io.StringIO(text, newline=""), delimiter=delimiter, strict=True)
    try:
        source_fields = source.fieldnames
    except csv.Error:
        raise CompanyError("El encabezado del CSV es inválido") from None
    if not source_fields or len(source_fields) != len(set(source_fields)) or row_type not in source_fields:
        raise CompanyError("Las columnas del CSV son ambiguas o no contienen el tipo de fila")
    output = io.StringIO(newline="")
    fieldnames = ["tipo", "id", "descripcion", "unidad", "cantidad", "costo_unitario_cop", "fecha", "monto_cop"]
    writer = csv.DictWriter(output, fieldnames=fieldnames)
    writer.writeheader()
    for line, row in enumerate(_rows(source), 2):
        if None in row or any(value is None for value in row.values()):
            raise CompanyError(f"Línea {line}: número de columnas incorrecto")
        kind = (row.get(row_type) or "").strip()
        if kind == inventory_kind:
            target_kind, source_map, fields = "inventario", inventory_map, inventory_fields
        elif kind in cash_kinds:
            target_kind, source_map, fields = cash_kinds[kind], cash_map, cash_fields
        else:
            raise CompanyError(f"Línea {line}: tipo de fila desconocido")
        if any(source_map[key] not in source.fieldnames for key in fields):
            raise CompanyError(f"Línea {line}: faltan columnas para el tipo de fila")
        canonical = {"tipo": target_kind}
        canonical.update({target: row[source_map[key]] for key, target in fields.items()})
        writer.writerow(canonical)
    return output.getvalue()


def read_company(path: Path, mapping: dict | None = None) -> dict:
    """Read a fixed schema or an explicitly supplied mapping, preserving source bytes."""
    original = read_source_bytes(path)
    try:
        text = original.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise CompanyError("El CSV debe estar codificado en UTF-8") from None
    mapping_description = mapping if mapping is not None else {"schema": "columnas-v1"}
    try:
        mapping_serialized = json.dumps(mapping_description, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    except (TypeError, ValueError):
        raise CompanyError("El mapeo de columnas no es válido") from None
    mapping_hash = hashlib.sha256(mapping_serialized.encode("utf-8")).hexdigest()
    if mapping is not None:
        text = _normalize_mapping(text, mapping)
    reader = csv.DictReader(io.StringIO(text, newline=""), strict=True)
    required = {"tipo", "id", "descripcion", "unidad", "cantidad", "costo_unitario_cop", "fecha", "monto_cop"}
    try:
        fieldnames = reader.fieldnames
    except csv.Error:
        raise CompanyError("El encabezado del CSV es inválido") from None
    if not fieldnames or not required.issubset(fieldnames):
        raise CompanyError("Las columnas no coinciden con el mapeo de ejemplo; revise el CSV real")
    if len(set(fieldnames)) != len(fieldnames):
        raise CompanyError("El CSV contiene columnas duplicadas")
    inventory, cash = [], []
    company_data = {}
    information_ids = set()
    inventory_ids, cash_ids = set(), set()
    opening_count = 0
    for line, row in enumerate(_rows(reader), 2):
        if None in row or any(value is None for value in row.values()):
            raise CompanyError(f"Línea {line}: número de columnas incorrecto")
        kind = (row.get("tipo") or "").strip()
        identifier = (row.get("id") or "").strip()
        if kind == "informacion":
            section = (row.get("seccion") or "").strip()
            if section not in {"metadatos", "perfil", "inventario", "finanzas", "ejecucion", "experiencia", "registro_propuestas", "secop_procesos_bandeja", "secop_contratos_referencia"}:
                raise CompanyError(f"Línea {line}: sección empresarial desconocida")
            if not identifier or (section, identifier) in information_ids:
                raise CompanyError(f"Línea {line}: identificador de sección vacío o duplicado")
            try:
                record = json.loads(row.get("datos_json") or "")
            except (ValueError, TypeError):
                raise CompanyError(f"Línea {line}: datos empresariales inválidos") from None
            if not isinstance(record, dict):
                raise CompanyError(f"Línea {line}: datos empresariales inválidos")
            information_ids.add((section, identifier))
            company_data.setdefault(section, []).append({"id": identifier, "data": record})
            continue
        if kind == "inventario":
            identifiers = inventory_ids
        elif kind in {"real", "proyectado", "saldo_inicial"}:
            identifiers = cash_ids
        else:
            raise CompanyError(f"Línea {line}: tipo de fila desconocido")
        if not identifier or identifier in identifiers:
            raise CompanyError(f"Línea {line}: identificador vacío o duplicado")
        identifiers.add(identifier)
        raw_date = row.get("fecha") or ""
        if kind == "inventario" and not raw_date:
            event_date = None
        else:
            try:
                event_date = date.fromisoformat(raw_date).isoformat()
            except ValueError:
                raise CompanyError(f"Línea {line}: fecha inválida, use AAAA-MM-DD") from None
        description = (row.get("descripcion") or "").strip()
        if not description:
            raise CompanyError(f"Línea {line}: falta descripción")
        if kind == "inventario":
            unit = (row.get("unidad") or "").strip()
            if not unit:
                raise CompanyError(f"Línea {line}: falta unidad")
            inventory.append({"sku": identifier, "description": description, "unit": unit,
                "quantity": str(_number(row.get("cantidad"), "cantidad", line)),
                "unitCostCop": str(_number(row.get("costo_unitario_cop"), "costo unitario", line)),
                "asOf": event_date})
        elif kind in {"real", "proyectado", "saldo_inicial"}:
            opening_count += kind == "saldo_inicial"
            if opening_count > 1:
                raise CompanyError("Hay más de un saldo inicial")
            cash.append({"id": identifier, "description": description, "date": event_date,
                "amountCop": str(_number(row.get("monto_cop"), "monto", line, allow_negative=True, decimal_places=2)),
                "kind": kind})
    if not inventory and not cash:
        raise CompanyError("El CSV no contiene registros")
    balance = None
    if opening_count:
        opening = next(event for event in cash if event["kind"] == "saldo_inicial")
        if any(event["date"] < opening["date"] for event in cash):
            raise CompanyError("Hay movimientos anteriores al saldo inicial")
        balance = sum((Decimal(event["amountCop"]) for event in cash
                       if event["kind"] == "real" and event["date"] >= opening["date"]),
                      Decimal(opening["amountCop"]))
    return {"sha256": hashlib.sha256(original).hexdigest(), "inventory": inventory,
            "cashEvents": cash, "cashBalanceCop": str(balance) if balance is not None else None,
            "companyData": company_data,
            "mapping": "configurado" if mapping is not None else "columnas-v1", "mappingHash": mapping_hash, "limitations": ["El esquema requiere importes en COP y fechas AAAA-MM-DD", "La fecha del inventario es desconocida cuando no aparece en la fuente"]}
