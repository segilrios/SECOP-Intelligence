"""Explainable, non-probabilistic lexical matching with a small domain vocabulary."""
from collections import Counter
from math import log, sqrt
import re
import unicodedata


CONCEPTS = {
    "bombillo": "iluminacion", "bombillos": "iluminacion", "luminaria": "iluminacion",
    "luminarias": "iluminacion", "lampara": "iluminacion", "lamparas": "iluminacion",
    "led": "iluminacion", "iluminacion": "iluminacion",
    "interruptor": "proteccion-electrica", "breaker": "proteccion-electrica",
    "disyuntor": "proteccion-electrica",
    "cable": "cableado", "cables": "cableado", "conductor": "cableado", "cableado": "cableado",
}


def _tokens(text):
    normalized = unicodedata.normalize("NFKD", text or "")
    normalized = "".join(char for char in normalized if not unicodedata.combining(char)).lower()
    words = re.findall(r"[a-z0-9]{3,}", normalized)
    return words + ["concepto:" + CONCEPTS[word] for word in words if word in CONCEPTS]


def rank_opportunities(opportunities, inventory):
    """Rank a bounded list against inventory descriptions, retaining original records."""
    if len(opportunities) > 100 or len(inventory) > 10000:
        raise ValueError("La colección supera los límites de análisis")
    company_text = " ".join(str(item.get("description") or "") for item in inventory)
    company_tokens = _tokens(company_text)
    rows = []
    documents = [company_tokens]
    for opportunity in opportunities:
        raw = opportunity.get("raw") or {}
        text = str(opportunity.get("title") or "") + " " + str(raw.get("descripci_n_del_procedimiento") or "")
        tokens = _tokens(text)
        documents.append(tokens)
        rows.append((opportunity, tokens))
    document_count = len(documents)
    frequencies = Counter(word for tokens in documents for word in set(tokens))
    def vector(tokens):
        counts = Counter(tokens)
        return {word: count * (log((1 + document_count) / (1 + frequencies[word])) + 1)
                for word, count in counts.items()}
    company_vector = vector(company_tokens)
    company_norm = sqrt(sum(value * value for value in company_vector.values()))
    ranked = []
    for opportunity, tokens in rows:
        candidate = vector(tokens)
        norm = sqrt(sum(value * value for value in candidate.values()))
        shared = sorted(company_vector.keys() & candidate.keys())
        score = (sum(company_vector[word] * candidate[word] for word in shared) / (company_norm * norm)
                 if company_norm and norm else None)
        ranked.append({"processId": opportunity.get("processId"), "title": opportunity.get("title"),
                       "entity": opportunity.get("entity"), "budgetCop": opportunity.get("budgetCop"),
                       "sourceUrl": opportunity.get("sourceUrl"),
                       "sourceStatus": opportunity.get("sourceStatus"), "status": opportunity.get("status", "desconocido"),
                       "officialPhase": opportunity.get("officialPhase"), "deadlineAt": opportunity.get("deadlineAt"),
                       "vigency": opportunity.get("vigency", "indeterminada"),
                       "score": round(score, 4) if score is not None else None,
                       "sharedTerms": shared[:30], "raw": opportunity.get("raw", {})})
    ranked.sort(key=lambda item: (item["score"] is None, -(item["score"] or 0), item["processId"] or ""))
    return {"items": ranked, "method": "TF-IDF léxico con vocabulario manual limitado, versión 1",
            "warning": "Afinidad orientativa, no probabilidad ni habilitación. La elegibilidad requiere estado y pliegos oficiales vigentes."}
