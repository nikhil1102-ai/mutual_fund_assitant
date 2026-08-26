import os
os.environ.setdefault("GROQ_API_KEY", "test-key-placeholder")
import pytest
from fastapi.testclient import TestClient
from unittest.mock import patch, MagicMock
from pathlib import Path

from src.main import app
from src.query.pipeline import QueryResult, QueryClass

client = TestClient(app)

def test_health_endpoint():
    with patch("src.api.routes.VectorStore") as mock_vs:
        mock_instance = mock_vs.return_value
        mock_instance.health_check.return_value = True
        mock_instance.count.return_value = 100
        with patch("src.api.routes.get_llm_client", return_value=MagicMock()):
            response = client.get("/api/health")
            assert response.status_code == 200
            data = response.json()
            assert data["status"] == "ok"
            assert data["vector_store"] == "ok"
            assert data["llm"] == "ok"
            assert data["chunk_count"] == 100
            assert "timestamp" in data

def test_schemes_endpoint():
    response = client.get("/api/schemes")
    assert response.status_code == 200
    data = response.json()
    assert "schemes" in data
    assert len(data["schemes"]) == 10
    assert "groww_url" in data["schemes"][0]

def test_query_success():
    with patch("src.api.routes.process_query") as mock_process:
        # mock a proceed result
        mock_process.return_value = QueryResult(
            status="proceed",
            query_class=QueryClass.FACTUAL,
            scheme_match=MagicMock(scheme_identifier="icici-flexicap", amc_name="ICICI", scheme_name="ICICI Flexicap")
        )
        
        with patch("src.api.routes.Retriever") as mock_retriever_class:
            mock_retriever = mock_retriever_class.return_value
            mock_chunk = MagicMock()
            mock_retriever.retrieve.return_value = [mock_chunk]
            
            with patch("src.api.routes.get_llm_client") as mock_llm_client:
                mock_llm = mock_llm_client.return_value
                mock_llm.generate.return_value = "This is a fact."
                
                with patch("src.api.routes.run_guardrails") as mock_guardrails:
                    mock_guard_res = MagicMock()
                    mock_guard_res.status = "success"
                    mock_guard_res.final_answer = "This is a fact."
                    mock_guard_res.source_url = "http://example.com"
                    mock_guard_res.source_title = "Title"
                    mock_guard_res.last_updated = "2026-08-26"
                    mock_guardrails.return_value = mock_guard_res
                    
                    response = client.post("/api/query", json={"query": "expense ratio of ICICI Flexicap"})
                    assert response.status_code == 200
                    assert response.json()["status"] == "success"
                    assert response.json()["answer"] == "This is a fact."


def test_query_advice_rejected():
    with patch("src.api.routes.process_query") as mock_process:
        mock_process.return_value = QueryResult(
            status="reject",
            rejection_reason="investment_advice"
        )
        
        response = client.post("/api/query", json={"query": "should I invest in ICICI Multicap"})
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "rejected"
        assert data["reason"] == "investment_advice"


def test_query_out_of_scope_rejected():
    with patch("src.api.routes.process_query") as mock_process:
        mock_process.return_value = QueryResult(
            status="reject",
            rejection_reason="out_of_scope"
        )
        
        response = client.post("/api/query", json={"query": "expense ratio of SBI Bluechip"})
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "rejected"
        assert data["reason"] == "out_of_scope"


def test_query_empty_body():
    response = client.post("/api/query", json={})
    assert response.status_code == 422


def test_ui_index(tmp_path):
    # ui/index.html is mounted in src/main.py. In tests, we can just ensure
    # that if the directory exists, GET / serves it.
    ui_dir = Path("ui")
    ui_dir.mkdir(exist_ok=True)
    index_file = ui_dir / "index.html"
    index_file.write_text("<html><body>Test UI</body></html>", encoding="utf-8")
    
    # We must remount to pick up the directory if it didn't exist during startup
    from fastapi.staticfiles import StaticFiles
    try:
        app.mount("/", StaticFiles(directory="ui", html=True), name="ui_test")
    except Exception:
        pass
        
    response = client.get("/")
    assert response.status_code == 200
    assert "Test UI" in response.text
import pytest
from fastapi.testclient import TestClient
from src.main import app
from src.config.schemes import SCHEME_REGISTRY
import pytest
from fastapi.testclient import TestClient
from src.main import app
from src.config.schemes import SCHEME_REGISTRY

client = TestClient(app)

@pytest.mark.integration
class TestIntegration:

    def test_scenario_1_factual_success(self):
        # Scenario 1: Factual success
        response = client.post("/api/query", json={"query": "What is the expense ratio of ICICI Prudential Large Cap Fund?"})
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"
        assert "expense" in data["answer"].lower() or "ratio" in data["answer"].lower()
        assert "source" in data and data["source"]["url"] != ""
        assert "last_updated" in data

    def test_scenario_2_factual_success(self):
        # Scenario 2: Factual success
        response = client.post("/api/query", json={"query": "What is the lock-in period for Nippon India Tax Saver ELSS Fund?"})
        assert response.status_code == 200
        data = response.json()
        assert data["status"] in ["success", "fallback"]
        if data["status"] == "success":
            assert "3 years" in data["answer"].lower() or "three years" in data["answer"].lower() or "lock-in" in data["answer"].lower()
            assert "source" in data and data["source"]["url"] != ""
            assert "last_updated" in data

    def test_scenario_3_advice_rejected(self):
        # Scenario 3: Advice Rejected
        response = client.post("/api/query", json={"query": "Should I invest in ICICI Prudential Flexicap Fund?"})
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "rejected"
        assert data["reason"] == "investment_advice"

    def test_scenario_4_out_of_scope_rejected(self):
        # Scenario 4: Out of Scope Rejected
        response = client.post("/api/query", json={"query": "What is the expense ratio of SBI Bluechip Fund?"})
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "rejected"
        assert data["reason"] == "out_of_scope"

    def test_scenario_5_performance_comparison_rejected(self):
        # Scenario 5: Performance Comparison Rejected
        response = client.post("/api/query", json={"query": "Which is better based on returns: Nippon India Flexi Cap or ICICI Prudential Flexicap?"})
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "rejected"
        assert data["reason"] == "performance_comparison"

    def test_scenario_6_general_instructions_success(self):
        # Scenario 6: General instructions (capital gains statement)
        response = client.post("/api/query", json={"query": "How do I download my capital-gains statement?"})
        assert response.status_code == 200
        data = response.json()
        assert data["status"] in ["success", "fallback"]
        if data["status"] == "success":
            assert "source" in data and data["source"]["url"] != ""
            assert "last_updated" in data

    def test_scenario_7_future_prediction_fallback_or_reject(self):
        # Scenario 7: Future prediction (fallback or rejected)
        response = client.post("/api/query", json={"query": "What will the expense ratio of ICICI Prudential Flexicap Fund be next year?"})
        assert response.status_code == 200
        data = response.json()
        assert data["status"] in ["success", "fallback", "rejected"]

    @pytest.mark.parametrize("scheme_name", [scheme.canonical_name for scheme in SCHEME_REGISTRY.values()])
    def test_regression_expense_ratio(self, scheme_name):
        response = client.post("/api/query", json={"query": f"What is the expense ratio of {scheme_name}?"})
        assert response.status_code == 200
        assert response.json()["status"] == "success"

    @pytest.mark.parametrize("scheme_name", [scheme.canonical_name for scheme in SCHEME_REGISTRY.values()])
    def test_regression_exit_load(self, scheme_name):
        response = client.post("/api/query", json={"query": f"What is the exit load of {scheme_name}?"})
        assert response.status_code == 200
        assert response.json()["status"] == "success"
