"""Read and validate a versioned company CSV without modifying the source."""
import csv
import hashlib
import io
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path


class CompanyError(ValueError):
    pass


def _number(value, field, line, *, allow_negative=False):
    try:
        number = Decimal(value)
    except (InvalidOperation, TypeError):
        raise CompanyError(f"Línea {line}: {field} debe ser un número decimal") from None
    if not number.is_finite() or (number < 0 and not allow_negative):
        raise CompanyError(f"Línea {line}: {field} no es válido")
    return number


def read_company(path: Path) -> dict:
    """Parse the explicitly documented demo mapping; real mapping needs review."""
    if path.is_symlink() or not path.is_file():
        raise CompanyError("No se encuentra un CSV empresarial válido")
    original = path.read_bytes()
    try:
        text = original.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise CompanyError("El CSV debe estar codificado en UTF-8") from None
    reader = csv.DictReader(io.StringIO(text, newline=""))
    required = {"tipo", "id", "descripcion", "unidad", "cantidad", "costo_unitario_cop", "fecha", "monto_cop"}
    if not reader.fieldnames or not required.issubset(reader.fieldnames):
        raise CompanyError("Las columnas no coinciden con el mapeo de ejemplo; revise el CSV real")
    if len(set(reader.fieldnames)) != len(reader.fieldnames):
        raise CompanyError("El CSV contiene columnas duplicadas")
    inventory, cash = [], []
    identifiers = set()
    opening_count = 0
    for line, row in enumerate(reader, 2):
        if None in row or any(value is None for value in row.values()):
            raise CompanyError(f"Línea {line}: número de columnas incorrecto")
        kind = (row.get("tipo") or "").strip()
        identifier = (row.get("id") or "").strip()
        if not identifier or identifier in identifiers:
            raise CompanyError(f"Línea {line}: identificador vacío o duplicado")
        identifiers.add(identifier)
        try:
            event_date = date.fromisoformat(row.get("fecha") or "").isoformat()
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
                "amountCop": str(_number(row.get("monto_cop"), "monto", line, allow_negative=True)),
                "kind": kind})
        else:
            raise CompanyError(f"Línea {line}: tipo de fila desconocido")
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
            "mapping": "columnas-v1", "limitations": ["El esquema requiere importes en COP y fechas AAAA-MM-DD"]}
