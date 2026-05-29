import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.db.database import Base
from app.db.models import Incident
from app.agents.triage_agent import TriageAgent
from app.agents.k8s_inspector_agent import K8sInspectorAgent
from app.agents.metrics_agent import MetricsAgent
from app.agents.log_analysis_agent import LogAnalysisAgent
from app.agents.root_cause_agent import RootCauseAgent
from app.agents.remediation_agent import RemediationAgent

@pytest.fixture(name="db_session")
def fixture_db_session():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    session = Session()
    try:
        yield session
    finally:
        session.close()

def test_triage_agent(db_session):
    agent = TriageAgent()
    res = agent.run(
        db=db_session,
        incident_id="inc-test-triage",
        service="payment-service",
        namespace="production",
        symptom="CrashLoopBackOff detected",
        severity="critical"
    )
    
    assert res is not None
    assert "payment-service" in res["target_service"]
    assert "critical" in res["severity"]
    assert len(res["symptoms"]) > 0

def test_k8s_inspector_agent(db_session):
    agent = K8sInspectorAgent()
    res = agent.run(
        db=db_session,
        incident_id="inc-test-k8s",
        service="payment-service",
        namespace="production",
        symptom="CrashLoopBackOff detected"
    )
    
    assert res is not None
    assert "pod_name" in res
    assert "pod_status" in res
    assert res["restarts"] > 0

def test_metrics_agent(db_session):
    agent = MetricsAgent()
    res = agent.run(
        db=db_session,
        incident_id="inc-test-metrics",
        service="payment-service",
        namespace="production",
        symptom="Container OOMKilled"
    )
    
    assert res is not None
    assert "memory_trend" in res
    assert res["max_usage_bytes"] > 0
    assert res["percentage_limit"] > 99

def test_log_analysis_agent(db_session):
    agent = LogAnalysisAgent()
    res = agent.run(
        db=db_session,
        incident_id="inc-test-logs",
        service="payment-service",
        namespace="production",
        symptom="Container OOMKilled",
        k8s_pod_name="payment-service-abcd-123"
    )
    
    assert res is not None
    assert "oom_indicators" in res
    assert res["oom_indicators"] is True
    assert "OutOfMemoryError" in res["critical_error"]

def test_root_cause_agent(db_session):
    agent = RootCauseAgent()
    triage = {"symptoms": ["OutOfMemoryError"]}
    k8s = {"pod_name": "payment-service-abcd-123", "pod_status": "Failed", "state": "OOMKilled", "restarts": 4}
    metrics = {"memory_trend": "Memory limit hit", "max_usage_bytes": 256000000, "percentage_limit": 100}
    logs = {"oom_indicators": True, "critical_error": "OutOfMemoryError"}
    
    res = agent.run(
        db=db_session,
        incident_id="inc-test-rc",
        triage=triage,
        k8s_findings=k8s,
        metrics_findings=metrics,
        logs_findings=logs
    )
    
    assert res is not None
    assert "root_cause" in res
    assert res["confidence"] > 0.5
    assert len(res["evidence"]) > 0

def test_remediation_agent(db_session):
    agent = RemediationAgent()
    rc = {"root_cause": "OutOfMemoryError"}
    res = agent.run(
        db=db_session,
        incident_id="inc-test-remediation",
        service="payment-service",
        namespace="production",
        root_cause=rc
    )
    
    assert len(res) > 0
    assert res[0]["requires_approval"] is True
    assert "kubectl" in res[0]["command"]
