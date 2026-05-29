import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.db.database import Base, get_db
from app.db.models import Incident, RecommendedAction
from app.main import app

# File-based testing database setup to resolve SQLite in-memory multi-connection issues
SQLALCHEMY_DATABASE_URL = "sqlite:///test_temp.db"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

@pytest.fixture(name="client_db")
def fixture_client_db():
    import os
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)
        if os.path.exists("test_temp.db"):
            try:
                os.remove("test_temp.db")
            except Exception:
                pass

@pytest.fixture(name="client")
def fixture_client(client_db):
    def override_get_db():
        try:
            yield client_db
        finally:
            pass
    app.dependency_overrides[get_db] = override_get_db
    yield TestClient(app)
    app.dependency_overrides.clear()

def test_api_diagnose_endpoints(client, client_db):
    # 1. Start diagnosis
    payload = {
        "service": "payment-service",
        "namespace": "production",
        "symptom": "CrashLoopBackOff detected",
        "severity": "critical"
    }
    response = client.post("/api/diagnose", json=payload)
    assert response.status_code == 200
    res_data = response.json()
    assert "incident_id" in res_data
    assert res_data["status"] == "diagnosis_started"
    
    incident_id = res_data["incident_id"]
    
    # Wait for background tasks to execute. Since TestClient runs background tasks
    # synchronously, the diagnosis should already be complete!
    
    # 2. Get diagnosis result
    res_get = client.get(f"/api/diagnose/{incident_id}")
    assert res_get.status_code == 200
    result = res_get.json()
    assert result["status"] == "action_required"
    assert "DATABASE_URL" in result["root_cause"]
    assert len(result["recommended_actions"]) > 0
    
    action_id = result["recommended_actions"][0]["action_id"]
    
    # 3. Approve action
    res_approve = client.post(
        f"/api/diagnose/{incident_id}/approve",
        json={"action_id": action_id, "approved": True}
    )
    assert res_approve.status_code == 200
    app_res = res_approve.json()
    assert app_res["action_status"] == "executed"
    assert app_res["incident_status"] == "resolved"
    
    # 4. Fetch list
    res_list = client.get("/api/incidents")
    assert res_list.status_code == 200
    assert len(res_list.json()) == 1
    
    # 5. Fetch audit
    res_audit = client.get("/api/audit")
    assert res_audit.status_code == 200
    assert len(res_audit.json()) > 0
