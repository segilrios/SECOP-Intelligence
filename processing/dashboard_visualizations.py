"""Build chart-ready views solely from structured evidence returned by n8n."""
import math
import re


def chart_from_evidence(prompt, evidence):
    """Return a bounded visualization of evidence rows, never model-created values."""
    if not isinstance(prompt, str) or not re.search(r"gr[aá]fic|visualiz|gr[aá]fica|diagrama|compar|distribuci[oó]n", prompt, re.I):
        return None
    if not (re.search(r"presupuesto|monto|valor", prompt, re.I)
            and re.search(r"oportunidad|proceso|licitaci[oó]n", prompt, re.I)):
        return None
    if not isinstance(evidence, list):
        return None
    for item in evidence[:20]:
        if not isinstance(item, dict):
            continue
        raw = item.get("raw")
        if not isinstance(raw, dict) or not item.get("source"):
            continue
        rows = raw.get("items")
        if not isinstance(rows, list):
            continue
        points = []
        for row in rows[:100]:
            if not isinstance(row, dict) or not row.get("processId"):
                continue
            value = row.get("budgetCop")
            try:
                number = float(value)
            except (TypeError, ValueError, OverflowError):
                continue
            if not math.isfinite(number) or number < 0:
                continue
            points.append({"Proceso": str(row["processId"])[:100], "Presupuesto COP": number})
        if points:
            return {"title": "Presupuesto de oportunidades consultadas", "rows": points[:20],
                    "source": str(item["source"]), "retrievedAt": str(item.get("retrievedAt") or "No informado")}
    return None
