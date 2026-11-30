"""Conservative mapping of confirmed SECOP dataset fields to database rows."""
from datetime import datetime
from decimal import Decimal, InvalidOperation
from zoneinfo import ZoneInfo


BOGOTA = ZoneInfo("America/Bogota")


def _date(value):
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=BOGOTA)


def _money(value):
    if value in (None, ""):
        return None
    try:
        number = Decimal(str(value))
    except InvalidOperation:
        return None
    if not number.is_finite() or number < 0 or number > Decimal("999999999999999999.99"):
        return None
    return number


def _url(value):
    if isinstance(value, dict):
        value = value.get("url")
    return value if isinstance(value, str) else None


def normalize_process(raw):
    process_id = raw.get("id_del_proceso")
    if not isinstance(process_id, str) or not process_id.strip():
        raise ValueError("El proceso no contiene un identificador válido")
    category = raw.get("codigo_principal_de_categoria")
    return {"process_id": process_id, "portfolio_id": raw.get("id_del_portafolio"),
            "reference": raw.get("referencia_del_proceso"), "entity_id": raw.get("nit_entidad"),
            "entity_name": raw.get("entidad"), "region": raw.get("departamento_entidad"),
            "city": raw.get("ciudad_entidad"), "title": raw.get("nombre_del_procedimiento"),
            "description": raw.get("descripci_n_del_procedimiento"),
            "modality": raw.get("modalidad_de_contratacion"), "contract_type": raw.get("tipo_de_contrato"),
            "unspsc": [str(category)] if category else [], "budget_cop": _money(raw.get("precio_base")),
            "phase": raw.get("fase"), "status": raw.get("estado_del_procedimiento"),
            "published_at": _date(raw.get("fecha_de_publicacion_del")),
            "updated_at": _date(raw.get("fecha_de_ultima_publicaci")),
            "deadline_at": _date(raw.get("fecha_de_recepcion_de")), "source_url": _url(raw.get("urlproceso"))}


def normalize_contract(raw):
    contract_id = raw.get("id_contrato")
    if not isinstance(contract_id, str) or not contract_id.strip():
        raise ValueError("El contrato no contiene un identificador válido")
    category = raw.get("codigo_de_categoria_principal")
    return {"contract_id": contract_id, "purchase_process_id": raw.get("proceso_de_compra"),
            "supplier_id": raw.get("documento_proveedor"), "supplier_name": raw.get("proveedor_adjudicado"),
            "entity_name": raw.get("nombre_entidad"), "description": raw.get("descripcion_del_proceso"),
            "amount_cop": _money(raw.get("valor_del_contrato")), "signed_at": _date(raw.get("fecha_de_firma")),
            "status": raw.get("estado_contrato"), "unspsc": [str(category)] if category else [],
            "source_url": _url(raw.get("urlproceso"))}
