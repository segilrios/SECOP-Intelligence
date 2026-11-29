from processing.relevance import rank_opportunities


def test_related_terms_can_match_without_identical_words():
    inventory = [{"description": "Luminaria led"}]
    opportunities = [{"processId": "a", "title": "Suministro de bombillos", "raw": {}},
                     {"processId": "b", "title": "Vehículos pesados", "raw": {}}]
    result = rank_opportunities(opportunities, inventory)
    assert result["items"][0]["processId"] == "a"
    assert result["items"][0]["score"] > 0
    assert "concepto:iluminacion" in result["items"][0]["sharedTerms"]
    assert result["items"][0]["status"] == "desconocido"


def test_no_inventory_keeps_affinity_unknown():
    result = rank_opportunities([{"processId": "a", "title": "Cable", "raw": {}}], [])
    assert result["items"][0]["score"] is None
