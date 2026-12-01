import json
from pathlib import Path
import shutil
import subprocess


ROOT = Path(__file__).parents[1] / "n8n" / "workflows"


def test_scheduled_radar_imports_before_generating_alerts():
    workflow = json.loads((ROOT / "sincronizacion_orquestada.json").read_text())
    assert workflow["active"] is False
    connections = workflow["connections"]
    assert connections["Cada seis horas"]["main"][0][0]["node"] == "Validar ejecución"
    assert connections["Sincronizar empresa"]["main"][0][0]["node"] == "Empresa sincronizada"
    assert connections["Consultar SECOP"]["main"][0][0]["node"] == "SECOP disponible"
    assert connections["SECOP disponible"]["main"][0][0]["node"] == "Guardar lote"
    assert connections["Guardar lote"]["main"][0][0]["node"] == "Lote guardado"
    assert connections["Lote guardado"]["main"][0][0]["node"] == "Importar lote"
    assert connections["Lote importado"]["main"][0][0]["node"] == "Generar alertas"
    nodes = {node["name"]: node for node in workflow["nodes"]}
    for name in ("Sincronizar empresa", "Guardar lote", "Importar lote", "Generar alertas"):
        parameters = nodes[name]["parameters"]
        header = parameters["headerParameters"]["parameters"][0]
        assert header["name"] == "X-Worker-Token"
        assert "INGEST_WORKER_TOKEN" in header["value"]
    assert "manifestFile" in nodes["Importar lote"]["parameters"]["body"]
    assert "manifestFile" in nodes["Generar alertas"]["parameters"]["body"]


def test_orchestrated_sync_orders_and_guards_processing():
    workflow = json.loads((ROOT / "sincronizacion_orquestada.json").read_text())
    nodes = {node["name"]: node for node in workflow["nodes"]}
    edges = workflow["connections"]
    for source, target in [("Sincronizar empresa", "Empresa sincronizada"),
                           ("Empresa sincronizada", "Consultar SECOP"),
                           ("Consultar SECOP", "SECOP disponible"),
                           ("SECOP disponible", "Guardar lote"),
                           ("Lote guardado", "Importar lote"),
                           ("Lote importado", "Generar alertas")]:
        assert edges[source]["main"][0][0]["node"] == target
    assert "INGEST_WORKER_TOKEN" in nodes["Validar ejecución"]["parameters"]["jsCode"]
    assert edges["Ejecución autorizada"]["main"][1][0]["node"] == "Rechazar acceso"
    assert edges["Lote importado"]["main"][1][0]["node"] == "Error en ejecución manual"


def test_orchestrated_chat_starts_unconfigured_and_uses_internal_tools():
    agent = json.loads((ROOT / "agente_orquestado.json").read_text())
    nodes = {node["name"]: node for node in agent["nodes"]}
    assert nodes["Webhook"]["parameters"]["path"] == "v1/chat-control"
    assert "/v1/asistente/empresa" in nodes["Inventario ficticio"]["parameters"]["url"]
    assert "/v1/asistente/radar" in nodes["Radar SECOP"]["parameters"]["url"]
    for name, route in (("Oportunidades_SECOP", "oportunidades"), ("Guia_registro", "preparar-registro")):
        assert "/v1/asistente/" + route in nodes[name]["parameters"]["url"]
        assert agent["connections"][name]["ai_tool"][0][0]["node"] == "Agente"
        assert "prohibido" in nodes[name]["parameters"]["toolDescription"].lower() or "no " in nodes[name]["parameters"]["toolDescription"].lower()
    assert "guia_registro" in nodes["Adjuntar evidencia"]["parameters"]["jsCode"]
    assert "output.pendingAction = guidance.raw.pendingAction" in nodes["Adjuntar evidencia"]["parameters"]["jsCode"]
    assert agent["active"] is False
    assert any(node["type"].endswith("memoryPostgresChat") for node in agent["nodes"])


def test_comparable_analysis_is_in_consolidated_radar_and_no_bulk_workflow_is_exposed():
    assert not (ROOT / "historico_orquestado.json").exists()
    workflow = json.loads((ROOT / "radar_orquestado.json").read_text())
    nodes = {node["name"]: node for node in workflow["nodes"]}
    draft_where = next(item for item in nodes["Borrador · Consultar SECOP"]["parameters"]
                       ["queryParameters"]["parameters"] if item["name"] == "$where")
    assert "processId" in draft_where["value"]
    assert "companyData" in nodes["Calcular afinidad"]["parameters"]["body"]
    assert "vigency === 'vigente'" in nodes["Identificar coincidencias"]["parameters"]["jsCode"]


def test_confirmation_workflow_does_not_save_passwords_or_sessions():
    workflow = json.loads((ROOT / "confirmacion_orquestada.json").read_text())
    nodes = {node["name"]: node for node in workflow["nodes"]}
    assert workflow["active"] is False
    assert workflow["settings"]["saveDataSuccessExecution"] == "none"
    assert workflow["settings"]["saveDataErrorExecution"] == "none"
    assert workflow["settings"]["saveManualExecutions"] is False
    for name in ("Ingreso", "Preparar", "Confirmar", "Registros", "Salir"):
        assert workflow["connections"][name + " · Acceso autorizado"]["main"][1][0]["node"] == name + " · Rechazar"
        assert "X-Internal-Token" in str(nodes[name + " · Solicitar servicio"]["parameters"])
    assert workflow["connections"]["Preparar · Acceso autorizado"]["main"][0][0]["node"] == "Preparar · Verificar sesión"
    assert workflow["connections"]["Preparar · Proceso sincronizado"]["main"][1][0]["node"] == "Preparar · Consultar proceso SECOP"


def test_consolidated_radar_preserves_dashboard_routes():
    workflow = json.loads((ROOT / "radar_orquestado.json").read_text())
    paths = {node["parameters"]["path"] for node in workflow["nodes"] if node["type"].endswith(".webhook")}
    assert paths == {"v1/afinidad-orquestada", "v1/oportunidades-orquestadas", "v1/borrador-orquestado"}


def test_narrative_draft_has_closed_gate_and_capped_openrouter_branch():
    workflow = json.loads((ROOT / "radar_orquestado.json").read_text())
    nodes = {node["name"]: node for node in workflow["nodes"]}
    edges = workflow["connections"]
    assert edges["Borrador · Análisis disponible"]["main"][0][0]["node"] == "Borrador · Secciones solicitadas?"
    assert edges["Borrador · Secciones solicitadas?"]["main"][0][0]["node"] == "Borrador · Gate narrativo"
    assert edges["Borrador · Gate narrativo"]["main"][0][0]["node"] == "Borrador · Gate permite LLM?"
    assert edges["Borrador · Gate permite LLM?"]["main"][0][0]["node"] == "Borrador · Generar narrativa"
    assert edges["Borrador · Gate permite LLM?"]["main"][1][0]["node"] == "Borrador · Responder narrativa bloqueada"
    model = nodes["Borrador · Modelo OpenRouter narrativo"]
    assert model["parameters"]["options"]["maxTokens"] == 8192
    assert model["parameters"]["options"]["maxRetries"] == 0
    assert model["credentials"]["openRouterApi"]["name"] == "OpenRouter account"
    assert "vigente" in nodes["Borrador · Gate narrativo"]["parameters"]["jsCode"]
    assert "company.synthetic === false" in nodes["Borrador · Gate narrativo"]["parameters"]["jsCode"]
    assert "documentEvidence" in nodes["Borrador · Gate narrativo"]["parameters"]["jsCode"]
    assert "topAwardedSuppliers" in nodes["Borrador · Gate narrativo"]["parameters"]["jsCode"]
    assert "monthlyAwards" in nodes["Borrador · Gate narrativo"]["parameters"]["jsCode"]
    assert "presentes como predicción" in nodes["Borrador · Gate narrativo"]["parameters"]["jsCode"]


def test_narrative_gate_returns_empty_template_for_synthetic_unpublished_case():
    node = shutil.which("node")
    if not node:
        import pytest
        pytest.skip("Node.js is required to run the offline n8n Code-node fixture")
    workflow = json.loads((ROOT / "radar_orquestado.json").read_text())
    gate = next(item for item in workflow["nodes"] if item["name"] == "Borrador · Gate narrativo")
    input_data = {
        "code": gate["parameters"]["jsCode"],
        "packet": {"processId": "CO1.REQ.demo", "status": "blocked", "syntheticCompany": True,
                   "companyVersion": "a" * 64,
                   "officialCheck": {"status": "no_publicado", "sourceStatus": "Borrador"},
                   "evidence": {"source": "SECOP fixture", "rawSha256": "b" * 64},
                   "documentRequirements": {"status": "missing", "documents": []}},
        "company": {"synthetic": True, "sha256": "a" * 64,
                    "companyData": {"metadatos": [{"data": {"synthetic": True}}]}},
        "opportunity": {"id_del_proceso": "CO1.REQ.demo"},
    }
    script = r'''let s='';process.stdin.setEncoding('utf8');process.stdin.on('data',x=>s+=x);process.stdin.on('end',()=>{
      const input=JSON.parse(s); const values={
        'Borrador · Webhook':{item:{json:{body:{syntheticDemo:input.demo === true}}}},
        'Borrador · Preparar borrador':{item:{json:{body:input.packet}}},
        'Borrador · Consultar empresa':{item:{json:{body:input.company}}},
        'Borrador · Seleccionar proceso':{item:{json:input.opportunity}}
      };
      const $=name=>values[name];
      const result=(new Function('$',input.code))($);
      process.stdout.write(JSON.stringify(result[0].json));
    });'''
    result = subprocess.run([node, "-e", script], input=json.dumps(input_data), text=True,
                            capture_output=True, check=True)
    gate_result = json.loads(result.stdout)
    assert gate_result["allowed"] is False
    assert gate_result["modelInvoked"] is False
    assert gate_result["prompt"] == ""
    assert all(section["content"] == "" for section in gate_result["proposalSections"])
    assert all(section["status"] == "blocked" and section["reason"] for section in gate_result["proposalSections"])


def test_consolidated_company_preserves_dashboard_routes():
    workflow = json.loads((ROOT / "consultas_orquestadas.json").read_text())
    paths = {node["parameters"]["path"] for node in workflow["nodes"] if node["type"].endswith(".webhook")}
    assert paths == {"v1/empresa", "v1/alertas", "v1/caja", "v1/escenario"}


def test_synthetic_demo_requires_explicit_request_and_matching_snapshot():
    node = shutil.which("node")
    if not node:
        import pytest
        pytest.skip("Node.js is required for n8n Code-node fixture")
    workflow = json.loads((ROOT / "radar_orquestado.json").read_text())
    gate = next(item for item in workflow["nodes"] if item["name"] == "Borrador · Gate narrativo")
    script = r'''let s='';process.stdin.setEncoding('utf8');process.stdin.on('data',x=>s+=x);process.stdin.on('end',()=>{
      const i=JSON.parse(s), values={
        'Borrador · Webhook':{item:{json:{body:{syntheticDemo:i.demo}}}},
        'Borrador · Preparar borrador':{item:{json:{body:i.packet}}},
        'Borrador · Consultar empresa':{item:{json:{body:i.company}}},
        'Borrador · Seleccionar proceso':{item:{json:{record:{}}}}
      }; const result=(new Function('$',i.code))(name=>values[name]);
      process.stdout.write(JSON.stringify(result[0].json));
    });'''
    digest = "a" * 64
    data = {"metadatos": [{"data": {"synthetic": True}}]}
    for section in ("finanzas", "ejecucion", "experiencia"):
        data[section] = [{"id": section, "data": {"origen": "FICTICIO"}}]
    payload = {"code": gate["parameters"]["jsCode"], "demo": True,
               "packet": {"processId": "fixture", "syntheticCompany": True, "companyVersion": digest,
                          "officialCheck": {"status": "no_publicado", "sourceStatus": "Borrador"},
                          "evidence": {"source": "fixture", "rawSha256": "b" * 64},
                          "documentRequirements": {"status": "missing"}},
               "company": {"synthetic": True, "sha256": digest, "companyData": data}}
    def run():
        return json.loads(subprocess.run([node, "-e", script], input=json.dumps(payload), text=True,
                                         capture_output=True, check=True).stdout)
    result = run()
    assert result["allowed"] is True and result["syntheticDemo"] is True
    assert "DATOS EMPRESARIALES SINTÉTICOS" in result["prompt"]
    assert result["packet"].get("submissionAllowed") is not True
    payload["company"]["sha256"] = "c" * 64
    assert run()["allowed"] is False
    payload["company"]["sha256"] = digest
    payload["company"]["synthetic"] = False
    assert run()["allowed"] is False


def test_agent_write_tool_uses_only_human_approval_and_does_not_save_executions():
    workflow = json.loads((ROOT / "agente_orquestado.json").read_text())
    nodes = {n["name"]: n for n in workflow["nodes"]}
    tool = nodes["Registrar_confirmado"]
    assert tool["type"] == "n8n-nodes-base.httpRequestTool"
    assert tool["parameters"]["method"] == "POST"
    assert tool["parameters"]["url"].endswith("/v1/asistente/confirmar-registro")
    assert "body.approval" in tool["parameters"]["body"]
    assert "$fromAI" not in json.dumps(tool)
    assert "approval.confirmed === true" in nodes["Validar entrada"]["parameters"]["jsCode"]
    assert workflow["settings"]["saveDataSuccessExecution"] == "none"
    assert workflow["settings"]["saveDataErrorExecution"] == "none"
    assert "body.approval ?" in nodes["Agente"]["parameters"]["text"]
    assert "item.raw?.actionId === approval.actionId" in nodes["Adjuntar evidencia"]["parameters"]["jsCode"]
    assert "no contiene evidencia de herramientas" not in nodes["Adjuntar evidencia"]["parameters"]["jsCode"]


def test_radar_prepares_targeted_secop_query_and_excludes_null_publication_dates():
    workflow = json.loads((ROOT / "radar_orquestado.json").read_text())
    nodes = {n["name"]: n for n in workflow["nodes"]}
    assert "Preparar consulta SECOP" in nodes
    assert workflow["connections"]["Empresa disponible"]["main"][0][0]["node"] == "Preparar consulta SECOP"
    assert workflow["connections"]["Preparar consulta SECOP"]["main"][0][0]["node"] == "Consultar SECOP"
    code = nodes["Preparar consulta SECOP"]["parameters"]["jsCode"]
    assert "fecha_de_publicacion_del IS NOT NULL" in code
    assert "estado_del_procedimiento = 'Publicado'" in code
    assert "codigo_principal_de_categoria in" in code
    opp_params = nodes["Oportunidades · Consultar SECOP"]["parameters"]["queryParameters"]["parameters"]
    assert any(p["name"] == "$where" and "fecha_de_publicacion_del IS NOT NULL" in p["value"] for p in opp_params)


def test_agent_history_endpoint_uses_parameterized_postgres_query_and_uuid_guard():
    workflow = json.loads((ROOT / "agente_orquestado.json").read_text())
    nodes = {n["name"]: n for n in workflow["nodes"]}
    webhook = nodes["Historial · Webhook"]
    assert webhook["parameters"]["httpMethod"] == "GET"
    assert webhook["parameters"]["path"] == "v1/chat-historial"
    validator = nodes["Historial · Validar entrada"]["parameters"]["jsCode"]
    assert "INTERNAL_WEBHOOK_TOKEN" in validator
    assert "[0-9a-f]{8}-[0-9a-f]{4}" in validator
    pg = nodes["Historial · Consultar PostgreSQL"]
    assert pg["type"] == "n8n-nodes-base.postgres"
    assert pg["alwaysOutputData"] is True
    assert "$1" in pg["parameters"]["query"]
    assert "public.secop_chat_history" in pg["parameters"]["query"]
    assert "queryReplacement" in pg["parameters"]["options"]
    normalizer = nodes["Historial · Normalizar"]["parameters"]["jsCode"]
    assert "La persona autenticada ha revisado el formulario" in normalizer


def test_narrative_validator_parses_fenced_json_and_filters_verified_sources():
    node = shutil.which("node")
    if not node:
        import pytest
        pytest.skip("Node.js is required for n8n Code-node fixture")
    workflow = json.loads((ROOT / "radar_orquestado.json").read_text())
    validator = next(item for item in workflow["nodes"] if item["name"] == "Borrador · Validar secciones citadas")
    script = r'''let s='';process.stdin.setEncoding('utf8');process.stdin.on('data',x=>s+=x);process.stdin.on('end',()=>{
      const input=JSON.parse(s);
      const $json={text:input.modelText};
      const $=(name)=>name==='Borrador · Gate narrativo'?{item:{json:input.gate}}:null;
      const result=(new Function('$','$json',input.code))($,$json);
      process.stdout.write(JSON.stringify(result[0].json.result));
    });'''
    sections_template = [
        {"id": "executive_summary", "title": "Resumen ejecutivo", "status": "ready_for_review", "content": "", "sources": [], "reason": "", "humanReviewRequired": True},
        {"id": "technical_approach", "title": "Enfoque técnico", "status": "ready_for_review", "content": "", "sources": [], "reason": "", "humanReviewRequired": True},
    ]
    gate_payload = {
        "packet": {"processId": "CO1.REQ.11438852"},
        "syntheticDemo": True,
        "proposalSections": sections_template,
        "sources": {"SECOP-record": {"source": "SECOP", "recordId": "CO1.REQ.11438852"}},
    }
    fenced = '```json\n{"sections": [{"id": "executive_summary", "content": "Resumen con datos verificados.", "sourceIds": ["SECOP-record", "INVENTED-ID"]}, {"id": "technical_approach", "content": "Sin cita real.", "sourceIds": ["FAKE"]}]}\n```'
    result = json.loads(subprocess.run(
        [node, "-e", script],
        input=json.dumps({"code": validator["parameters"]["jsCode"], "gate": gate_payload, "modelText": fenced}),
        text=True, capture_output=True, check=True,
    ).stdout)
    assert result["narrativeStatus"] == "needs_human_review"
    sec_exec, sec_tech = result["proposalSections"]
    assert sec_exec["status"] == "borrador_para_revision_humana"
    assert sec_exec["content"] == "Resumen con datos verificados."
    assert sec_exec["sources"] == [{"source": "SECOP", "recordId": "CO1.REQ.11438852"}]
    assert sec_tech["status"] == "empty_needs_review"
    assert sec_tech["content"] == ""


def test_document_and_agent_workflows_expose_compliance_matrix_and_scenarios():
    docs_wf = json.loads((ROOT / "documentos_orquestado.json").read_text())
    docs_nodes = {n["name"]: n for n in docs_wf["nodes"]}
    assert "Cruzar requisitos con empresa" in docs_nodes
    assert "/v1/documentos/matriz-cumplimiento" in docs_nodes["Cruzar requisitos con empresa"]["parameters"]["url"]
    assert docs_wf["connections"]["Requisitos disponibles"]["main"][0][0]["node"] == "Cruzar requisitos con empresa"

    agent_wf = json.loads((ROOT / "agente_orquestado.json").read_text())
    agent_nodes = {n["name"]: n for n in agent_wf["nodes"]}
    assert "Simular_escenarios" in agent_nodes
    assert "/v1/asistente/escenarios" in agent_nodes["Simular_escenarios"]["parameters"]["url"]
    assert agent_wf["connections"]["Simular_escenarios"]["ai_tool"][0][0]["node"] == "Agente"


def test_respond_to_webhook_nodes_use_supported_type_version():
    for path in sorted(ROOT.glob("*.json")):
        workflow = json.loads(path.read_text(encoding="utf-8"))
        for node in workflow.get("nodes", []):
            if node.get("type") == "n8n-nodes-base.respondToWebhook":
                assert node.get("typeVersion") in (1, 1.1, 1.2), (
                    f"{path.name} -> {node.get('name')} uses unsupported typeVersion {node.get('typeVersion')}"
                )


def test_every_workflow_has_explanatory_sticky_notes_and_sync_filters_published():
    for path in sorted(ROOT.glob("*.json")):
        workflow = json.loads(path.read_text(encoding="utf-8"))
        notes = [n for n in workflow.get("nodes", []) if n.get("type") == "n8n-nodes-base.stickyNote"]
        assert notes, f"{path.name} missing stickyNote documentation"
        assert all(str((n.get("parameters") or {}).get("content") or "").strip() for n in notes)

    sync_wf = json.loads((ROOT / "sincronizacion_orquestada.json").read_text(encoding="utf-8"))
    secop_node = next(n for n in sync_wf["nodes"] if n["name"] == "Consultar SECOP")
    query_params = {p["name"]: p["value"] for p in secop_node["parameters"]["queryParameters"]["parameters"]}
    assert "estado_del_procedimiento = 'Publicado'" in query_params.get("$where", "")
    assert query_params.get("$limit") == "100"


