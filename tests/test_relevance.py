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


def test_generic_procurement_words_do_not_create_a_match():
    result = rank_opportunities(
        [{"processId": "other", "title": "Suministro de alimentos para la entidad", "raw": {}}],
        [{"description": "Suministro de computadoras para empresa"}],
    )
    assert result["items"][0]["score"] == 0
    assert result["items"][0]["sharedTerms"] == []


def test_company_data_ranking_combines_unspsc_region_budget_and_prioritizes_vigente():
    inventory = [{"description": "Portatil corporativo Core i7"}]
    company_data = {
        "perfil": [{"data": {
            "codigos_unspsc": "43211500",
            "servicios_principales": "Suministro de equipos de computo y soporte",
            "departamentos_admitidos": "Caldas;Risaralda",
        }}],
        "finanzas": [{"data": {"periodo_mes": "2026-10", "cuantia_maxima_proyecto_cop": "200000000"}}],
        "experiencia": [{"data": {"codigo_unspsc": "81112300", "servicio_ejecutado": "Mantenimiento hardware"}}],
    }
    opportunities = [
        {"processId": "p-expired", "title": "Compra de portatiles", "vigency": "plazo_vencido",
         "budgetCop": "50000000", "raw": {"codigo_principal_de_categoria": "V1.43211500", "departamento_entidad": "Caldas"}},
        {"processId": "p-vigente", "title": "Compra de portatiles", "vigency": "vigente",
         "budgetCop": "50000000", "raw": {"codigo_principal_de_categoria": "V1.43211500", "departamento_entidad": "Caldas"}},
        {"processId": "p-region-only", "title": "Almuerzos escolares", "vigency": "vigente",
         "budgetCop": "50000000", "raw": {"codigo_principal_de_categoria": "V1.90101600", "departamento_entidad": "Caldas"}},
    ]
    result = rank_opportunities(opportunities, inventory, company_data=company_data)
    assert result["items"][0]["processId"] == "p-vigente"
    assert result["items"][0]["unspscMatch"] == "exact"
    assert result["items"][0]["regionMatch"] is True
    assert result["items"][0]["budgetWithinLimit"] is True
    assert result["items"][0]["affinityPoints"] >= 65
    assert result["items"][0]["fitLabel"] == "Alta"
    assert result["items"][0]["matchReasons"]
    # Region alone must not create a false match for unrelated sectors.
    region_only = next(item for item in result["items"] if item["processId"] == "p-region-only")
    assert region_only["score"] == 0
    assert region_only["fitLabel"] == "Sin coincidencia"
