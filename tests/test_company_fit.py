from processing.company_fit import _SECURITY_ROLE, assess_company_fit


def test_company_assessment_uses_finance_capacity_and_exact_experience_without_claiming_eligibility():
    snapshot = {
        "synthetic": True,
        "cashBalanceCop": None,
        "companyData": {
            "perfil": [{"data": {"codigos_unspsc": "92121504, 81111800"}}],
            "finanzas": [
                {"data": {"periodo_mes": "2026-11", "estado_corte": "Vigente",
                          "liquidez_disponible_cop": "50000000", "cuantia_maxima_proyecto_cop": "90000000"}},
                {"data": {"periodo_mes": "2026-11", "estado_corte": "Vigente",
                          "liquidez_disponible_cop": "90000000", "cuantia_maxima_proyecto_cop": "120000000"}},
            ],
            "ejecucion": [
                {"data": {"periodo_mes": "2026-11", "estado_disponibilidad": "Disponible",
                          "cantidad_personas": 4, "rol_competencia": "Guarda de seguridad",
                          "plazo_minimo_inicio_dias": 10}},
                {"data": {"periodo_mes": "2026-11", "estado_disponibilidad": "No disponible",
                          "cantidad_personas": 3, "rol_competencia": "Supervisión"}},
            ],
            "experiencia": [
                {"data": {"codigo_unspsc": "92121504", "servicio_ejecutado": "Vigilancia",
                          "fecha_inicio": "2024-01-01", "fecha_fin": "2024-12-31", "estado_acta": "Pendiente"}},
                {"data": {"codigo_unspsc": "43222600", "servicio_ejecutado": "Redes"}},
            ],
        },
    }
    opportunity = {"budgetCop": "76488939", "raw": {"codigo_principal_de_categoria": "V1.92121504"}}

    result = assess_company_fit(opportunity, snapshot)
    finance = result["dimensions"]["finances"]
    capacity = result["dimensions"]["operationalCapacity"]
    experience = result["dimensions"]["experience"]

    assert result["status"] == "demo_only"
    assert result["probability"] is None
    assert finance["recordsWithLiquidityAtLeastBudget"] == 1
    assert finance["recordsWithProjectLimitAtLeastBudget"] == 2
    assert finance["cashBalanceIsKnown"] is False
    assert capacity["declaredPeopleAcrossRows"] == 4
    assert capacity["rolesWithSecurityTerms"] == ["Guarda de seguridad"]
    assert experience["profileDeclaresExactUnspsc"] is True
    assert experience["declaredRecordsWithExactUnspsc"] == 1
    assert "no equivale" in result["warning"]


def test_company_assessment_marks_missing_exact_unspsc_as_a_gap():
    result = assess_company_fit({"budgetCop": "100", "raw": {"codigo_principal_de_categoria": "V1.92121504"}},
                                {"synthetic": False, "companyData": {"experiencia": [], "finanzas": [], "ejecucion": []}})
    assert result["dimensions"]["experience"]["declaredRecordsWithExactUnspsc"] == 0
    assert any("UNSPSC exacto" in item for item in result["missingEvidence"])


def test_cybersecurity_roles_are_not_counted_as_physical_vigilance_capacity():
    result = assess_company_fit(
        {"budgetCop": "100", "raw": {"codigo_principal_de_categoria": "V1.92121504"}},
        {"synthetic": True, "companyData": {"finanzas": [], "experiencia": [],
         "ejecucion": [{"data": {"periodo_mes": "2026-11", "estado_disponibilidad": "Vigente",
                                  "cantidad_personas": 5,
                                  "rol_competencia": "Ingeniero de Seguridad Informatica y Firewall"}},
                       {"data": {"periodo_mes": "2026-11", "estado_disponibilidad": "Vigente",
                                  "cantidad_personas": 2,
                                  "rol_competencia": "Especialista en ciberseguridad"}}]}})
    capacity = result["dimensions"]["operationalCapacity"]
    assert capacity["rolesWithSecurityTerms"] == []
    assert any("No se declaran roles de vigilancia/seguridad" in item for item in result["missingEvidence"])


def test_physical_vigilance_role_matcher_covers_expected_roles():
    assert all(_SECURITY_ROLE.search(role) for role in (
        "Vigilante", "Guarda de seguridad", "Escolta privada", "Seguridad física"))
    assert not any(_SECURITY_ROLE.search(role) for role in (
        "Seguridad informática", "Ingeniero de Seguridad Informatica y Firewall",
        "Especialista en ciberseguridad"))
