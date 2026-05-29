import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.db.database import Base
from app.db.models import Incident, AgentFinding, RecommendedAction
from app.graph.workflow import DiagnosticWorkflowRunner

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

def test_full_workflow_runner(db_session):
    incident_id = "inc-workflow-test"
    
    # 1. Create incident in DB
    incident = Incident(
        id=incident_id,
        service="payment-service",
        namespace="production",
        symptom="Container OOMKilled",
        severity="critical",
        status="diagnosing"
    )
    db_session.add(incident)
    db_session.commit()

    # 2. Run sequential state machine execution
    state = DiagnosticWorkflowRunner.execute(db_session, incident_id)

    # 3. Assert state changes
    assert state["incident_id"] == incident_id
    assert state["requires_approval"] is True
    assert len(state["recommended_actions"]) > 0
    assert "Incident Report" in state["final_report"]

    # 4. Check DB changes
    db_incident = db_session.query(Incident).filter(Incident.id == incident_id).first()
    assert db_incident.status == "action_required"
    assert db_incident.final_report is not None

    findings = db_session.query(AgentFinding).filter(AgentFinding.incident_id == incident_id).all()
    assert len(findings) > 0

    actions = db_session.query(RecommendedAction).filter(RecommendedAction.incident_id == incident_id).all()
    assert len(actions) > 0
    assert actions[0].requires_approval is True
