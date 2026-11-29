import pytest
from processing.analytics import summarize_comparables


def test_statistics_use_only_exact_cohort_and_positive_values():
    records = [{"contractId": str(i), "modality": "A", "category": "01", "scope": "B",
                "signedAt": "2026-01-01", "amountCop": str(value)} for i, value in enumerate([10, 20, 30, 40, 0])]
    records[-1]["amountCop"] = 0
    records.append({"contractId": "other", "modality": "X", "category": "01", "scope": "B",
                    "signedAt": "2026-01-01", "amountCop": "100000"})
    result = summarize_comparables(records, modality="A", category="01", scope="B",
                                   start_date="2026-01-01", end_date="2026-12-31")
    assert result["n"] == 4
    assert result["recordIds"] == ["0", "1", "2", "3"]
    assert result["metrics"]["medianCop"] == "25.0"
    assert result["metrics"]["p25Cop"] == "17.50"
    assert result["excluded"]["nonpositiveAmount"] == 1
    assert result["excluded"]["differentCohortOrDate"] == 1


def test_duplicate_contracts_are_rejected():
    records = [{"contractId": "same"}, {"contractId": "same"}]
    with pytest.raises(ValueError, match="duplicado"):
        summarize_comparables(records, modality="A", category="01", scope="B",
                              start_date="2026-01-01", end_date="2026-12-31")
