"""Generate the n8n workflow JSON files. Run: python n8n/build_workflow.py

Node types and versions were read from the n8n 2.46.6 container on 2026-11-26
(FormTrigger 2.6, Form 2.5, HttpRequest 4.5, Merge 3.2, If 2.4, Set 3.5, ErrorTrigger 1).
The Gemini API key is NOT in these files: nodes reference the n8n credential "Gemini API key".
"""
import json
from pathlib import Path

HERE = Path(__file__).parent
CRED = {"httpHeaderAuth": {"id": "geminiHeaderKey1", "name": "Gemini API key"}}
ENGINE = "={{ $env.TMS_ENGINE_URL }}"
RUN = "$('Create run (engine)').item.json"
POP = "$('Populate template (engine)').item.json"
GEMINI_URL = "=https://generativelanguage.googleapis.com/v1beta/models/{{ " + RUN + ".model }}:generateContent"
RETRY = {"retryOnFail": True, "maxTries": 3, "waitBetweenTries": 5000}


def node(name, ntype, version, pos, params, **extra):
    return {"id": name.lower().replace(" ", "-").replace("(", "").replace(")", "").replace(":", ""),
            "name": name, "type": ntype, "typeVersion": version, "position": pos, "parameters": params, **extra}


def gemini(name, pos, body_expr, notes):
    return node(name, "n8n-nodes-base.httpRequest", 4.5, pos, {
        "method": "POST", "url": GEMINI_URL,
        "authentication": "genericCredentialType", "genericAuthType": "httpHeaderAuth",
        "sendBody": True, "specifyBody": "json", "jsonBody": "={{ JSON.stringify(" + body_expr + ") }}",
        "options": {"timeout": 180000},
    }, credentials=CRED, notes=notes, notesInFlow=True, onError="continueErrorOutput", **RETRY)


def fallback(name, pos, part, body_expr):
    """Error branch of a Gemini node: the engine retries across every model with backoff and returns the raw
    Gemini response, so the next node receives the same shape as from a direct call."""
    return node(name, "n8n-nodes-base.httpRequest", 4.5, pos, {
        "method": "POST", "url": ENGINE + "/runs/{{ " + RUN + ".run_id }}/gemini/" + part,
        "sendBody": True, "specifyBody": "json", "jsonBody": "={{ JSON.stringify(" + body_expr + ") }}",
        "options": {"timeout": 900000},
    }, notes="Fallback: engine retries all models", notesInFlow=True)


def engine_post(name, pos, path_expr, body_expr, notes):
    return node(name, "n8n-nodes-base.httpRequest", 4.5, pos, {
        "method": "POST", "url": ENGINE.replace("}}", "}}") + path_expr,
        "sendBody": True, "specifyBody": "json", "jsonBody": "={{ JSON.stringify(" + body_expr + ") }}",
        "options": {"timeout": 120000},
    }, notes=notes, notesInFlow=True)


def completion(name, pos, title, message):
    return node(name, "n8n-nodes-base.form", 2.5, pos, {
        "operation": "completion", "respondWith": "returnBinary", "inputDataFieldName": "workbook",
        "completionTitle": title, "completionMessage": message,
    })


summary = ("={{ 'Score ' + (" + POP + ".metrics.overall_score * 100).toFixed(1) + '% (' + " + POP + ".metrics.band + '). '"
           " + 'Quotes verified ' + " + POP + ".metrics.quotes_verified + ', numbers ' + " + POP + ".metrics.numbers_verified + '. '"
           " + 'Failed checks: High ' + " + POP + ".metrics.checks.fail_by_severity.High + ', Medium ' + " + POP + ".metrics.checks.fail_by_severity.Medium"
           " + ', Low ' + " + POP + ".metrics.checks.fail_by_severity.Low + '. See the Exceptions & Sources sheet. Run ' + " + POP + ".run_id }}")

nodes = [
    node("Upload memo and financials", "n8n-nodes-base.formTrigger", 2.6, [0, 300], {
        "formTitle": "AHL deal screening",
        "formDescription": "Upload the investment memo and the financial statements (PDF). The workflow extracts the data, checks it against the audited figures and returns the completed TMS screening template.",
        "formFields": {"values": [
            {"fieldLabel": "Investment memo (PDF)", "fieldName": "memo", "fieldType": "file", "multipleFiles": False, "acceptFileTypes": ".pdf", "requiredField": True},
            {"fieldLabel": "Financial statements and budget (PDF)", "fieldName": "financials", "fieldType": "file", "multipleFiles": False, "acceptFileTypes": ".pdf", "requiredField": True},
        ]},
        "options": {"path": "ahl-screening", "buttonLabel": "Screen this deal"},
    }, webhookId="5c1f6a52-9e1d-4c4e-a7f0-a41b7c7e2b10"),
    node("Create run (engine)", "n8n-nodes-base.httpRequest", 4.5, [240, 300], {
        "method": "POST", "url": ENGINE + "/runs", "sendBody": True, "contentType": "multipart-form-data",
        "bodyParameters": {"parameters": [
            {"parameterType": "formBinaryData", "name": "memo", "inputDataFieldName": "memo"},
            {"parameterType": "formBinaryData", "name": "financials", "inputDataFieldName": "financials"},
        ]},
        "options": {"timeout": 60000},
    }, notes="Hashes the PDFs, reads page text, builds the two Gemini requests", notesInFlow=True),
    gemini("Gemini: extract facts", [500, 160], RUN + ".requests.facts", "Facts and claims, each with page + quote"),
    gemini("Gemini: extract financials", [500, 440], RUN + ".requests.financials", "P&L, balance sheet, cash flow, memo table"),
    fallback("Engine fallback: facts", [620, 20], "facts", RUN + ".requests.facts"),
    fallback("Engine fallback: financials", [620, 580], "financials", RUN + ".requests.financials"),
    node("Tag facts", "n8n-nodes-base.set", 3.5, [740, 180], {"mode": "raw", "jsonOutput": "={{ { facts: $json } }}", "options": {}}),
    node("Tag financials", "n8n-nodes-base.set", 3.5, [740, 420], {"mode": "raw", "jsonOutput": "={{ { financials: $json } }}", "options": {}}),
    node("Merge extraction", "n8n-nodes-base.merge", 3.2, [960, 300], {"mode": "combine", "combineBy": "combineByPosition", "options": {}}),
    engine_post("Verify (engine)", [1180, 300], "/runs/{{ " + RUN + ".run_id }}/extraction",
                "{ facts: $json.facts, financials: $json.financials, model: " + RUN + ".model }",
                "Citation checks, tie-outs, claim checks, rule-based scores"),
    gemini("Gemini: draft judgement scores", [1400, 300], "$('Verify (engine)').item.json.judgement_request", "Draft scores for judgement rows, with evidence"),
    fallback("Engine fallback: judgement", [1500, 480], "judgement", "$('Verify (engine)').item.json.judgement_request"),
    engine_post("Populate template (engine)", [1620, 300], "/runs/{{ " + RUN + ".run_id }}/judgement",
                "{ response: $json, model: $json.modelVersion || " + RUN + ".model }", "Writes AHL's template + Exceptions sheet; logs the run"),
    node("Download workbook", "n8n-nodes-base.httpRequest", 4.5, [1840, 300], {
        "method": "GET", "url": ENGINE + "{{ $json.download }}",
        "options": {"response": {"response": {"responseFormat": "file", "outputPropertyName": "workbook"}}},
    }),
    node("Ready or needs review?", "n8n-nodes-base.if", 2.4, [2060, 300], {
        "conditions": {"options": {"caseSensitive": True, "typeValidation": "strict", "version": 2},
                       "conditions": [{"id": "status-ready", "leftValue": "={{ " + POP + ".status }}", "rightValue": "READY",
                                       "operator": {"type": "string", "operation": "equals"}}],
                       "combinator": "and"},
        "options": {},
    }),
    completion("Show result: ready", [2300, 180], "Screening complete", summary),
    completion("Show result: needs review", [2300, 420], "Screening complete - analyst review needed", summary),
]


def link(a, b, out=0, inp=0):
    return a, b, out, inp


links = [
    link("Upload memo and financials", "Create run (engine)"),
    link("Create run (engine)", "Gemini: extract facts"),
    link("Create run (engine)", "Gemini: extract financials"),
    link("Gemini: extract facts", "Tag facts"),
    link("Gemini: extract facts", "Engine fallback: facts", 1),
    link("Engine fallback: facts", "Tag facts"),
    link("Gemini: extract financials", "Tag financials"),
    link("Gemini: extract financials", "Engine fallback: financials", 1),
    link("Engine fallback: financials", "Tag financials"),
    link("Tag facts", "Merge extraction", 0, 0),
    link("Tag financials", "Merge extraction", 0, 1),
    link("Merge extraction", "Verify (engine)"),
    link("Verify (engine)", "Gemini: draft judgement scores"),
    link("Gemini: draft judgement scores", "Populate template (engine)"),
    link("Gemini: draft judgement scores", "Engine fallback: judgement", 1),
    link("Engine fallback: judgement", "Populate template (engine)"),
    link("Populate template (engine)", "Download workbook"),
    link("Download workbook", "Ready or needs review?"),
    link("Ready or needs review?", "Show result: ready", 0),
    link("Ready or needs review?", "Show result: needs review", 1),
]
connections: dict = {}
for a, b, out, inp in links:
    outs = connections.setdefault(a, {"main": []})["main"]
    while len(outs) <= out:
        outs.append([])
    outs[out].append({"node": b, "type": "main", "index": inp})

main = {
    "id": "ahlTmsScreening1", "name": "AHL TMS screening", "active": False,
    "nodes": nodes, "connections": connections,
    "settings": {"executionOrder": "v1", "errorWorkflow": "ahlTmsErrorFlow1", "saveDataSuccessExecution": "all", "saveDataErrorExecution": "all"},
    "pinData": {}, "tags": [],
}

err_nodes = [
    node("On workflow error", "n8n-nodes-base.errorTrigger", 1, [0, 300], {}),
    node("Log failure (engine)", "n8n-nodes-base.httpRequest", 4.5, [260, 300], {
        "method": "POST", "url": ENGINE + "/runs/n8n-exec-{{ $json.execution.id }}/fail",
        "sendBody": True, "specifyBody": "json",
        "jsonBody": "={{ JSON.stringify({ stage: $json.execution.lastNodeExecuted, error: ($json.execution.error || {}).message || 'unknown' }) }}",
        "options": {},
    }, notes="Writes the failure to logs/runs.jsonl so it shows in `engine.cli runs`", notesInFlow=True),
]
errors = {
    "id": "ahlTmsErrorFlow1", "name": "AHL TMS screening - error handler", "active": False,
    "nodes": err_nodes,
    "connections": {"On workflow error": {"main": [[{"node": "Log failure (engine)", "type": "main", "index": 0}]]}},
    "settings": {"executionOrder": "v1"}, "pinData": {}, "tags": [],
}

(HERE / "AHL_TMS_Screening.workflow.json").write_text(json.dumps(main, indent=2), encoding="utf-8")
(HERE / "AHL_TMS_Screening_Error_Handler.workflow.json").write_text(json.dumps(errors, indent=2), encoding="utf-8")
print("workflows written:", len(nodes), "nodes +", len(err_nodes), "error-handler nodes")
