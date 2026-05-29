import uuid
import logging
from fastapi import APIRouter, Depends, BackgroundTasks, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import List, Optional
from app.db.database import get_db
from app.db.models import Incident, RecommendedAction, AgentFinding, AuditLog
from app.graph.workflow import DiagnosticWorkflowRunner
from app.services.report_generator import ReportGenerator

logger = logging.getLogger("infraagent.api.diagnosis")
router = APIRouter()

class IncidentCreateRequest(BaseModel):
    service: str
    namespace: str
    symptom: str
    severity: str

class DiagnosisStartResponse(BaseModel):
    incident_id: str
    status: str

class ActionItem(BaseModel):
    action_id: str
    action_type: str
    command: str
    reason: str
    risk_level: str
    requires_approval: bool
    approval_status: str

class FindingItem(BaseModel):
    agent_name: str
    finding_type: str
    summary: str
    raw_data: str

class DiagnosisResultResponse(BaseModel):
    incident_id: str
    status: str
    root_cause: Optional[str] = None
    confidence: Optional[float] = None
    recommended_actions: List[ActionItem] = []
    evidence: List[str] = []
    logs: Optional[str] = None
    findings: List[FindingItem] = []

def run_async_diagnosis(incident_id: str, db_session: Session):
    try:
        DiagnosticWorkflowRunner.execute(db_session, incident_id)
        logger.info(f"Diagnosis completed successfully for incident {incident_id}")
    except Exception as e:
        logger.error(f"Async diagnosis failed for incident {incident_id}: {e}")
        # Update incident status to failed
        incident = db_session.query(Incident).filter(Incident.id == incident_id).first()
        if incident:
            incident.status = "failed"
            db_session.commit()

@router.post("/diagnose", response_model=DiagnosisStartResponse)
def start_diagnosis(req: IncidentCreateRequest, background_tasks: BackgroundTasks, db: Session = Depends(get_db)):
    incident_id = f"inc-{uuid.uuid4().hex[:6]}"
    
    # Create incident in database
    incident = Incident(
        id=incident_id,
        service=req.service,
        namespace=req.namespace,
        symptom=req.symptom,
        severity=req.severity,
        status="diagnosing"
    )
    db.add(incident)
    db.commit()
    
    # Run diagnosis workflow in background
    background_tasks.add_task(run_async_diagnosis, incident_id, db)
    
    return DiagnosisStartResponse(incident_id=incident_id, status="diagnosis_started")

@router.get("/diagnose/{incident_id}", response_model=DiagnosisResultResponse)
def get_diagnosis_result(incident_id: str, db: Session = Depends(get_db)):
    incident = db.query(Incident).filter(Incident.id == incident_id).first()
    if not incident:
        raise HTTPException(status_code=404, detail="Incident not found.")
        
    # Get all agent findings
    findings = db.query(AgentFinding).filter(AgentFinding.incident_id == incident_id).all()
    
    root_cause_text = None
    confidence = None
    evidence_list = []
    logs_content = ""
    
    finding_items = []
    for f in findings:
        finding_items.append(FindingItem(
            agent_name=f.agent_name,
            finding_type=f.finding_type,
            summary=f.summary,
            raw_data=f.raw_data or ""
        ))
        
        try:
            import json
            parsed_data = json.loads(f.raw_data) if f.raw_data else {}
        except Exception:
            parsed_data = {}
            
        if f.finding_type == "root_cause":
            root_cause_text = parsed_data.get("root_cause")
            confidence = parsed_data.get("confidence")
            evidence_list = parsed_data.get("evidence", [])
        elif f.finding_type == "logs":
            # We can retrieve logs by fetching it using the MCP log client or raw logs metadata
            # In our client, we retrieve logs and save metadata.
            # Let's see: we want to display the logs inside the console.
            # We can get logs from the logs agent finding if we saved them, or run the log client dynamically.
            # In app/agents/log_analysis_agent.py, we call fetch_logs and save findings metadata.
            # Let's verify: does LogAnalysisAgent save raw logs in raw_data?
            # It runs fetch_logs and gets logs, but saves summary to the DB.
            # Wait, let's fetch the logs from the log client dynamically if requested, or save logs in findings.
            # Let's query log client directly so logs are always fresh or available!
            pass

    # Let's get logs from log_client dynamically so the UI shows the real log logs
    from app.services.log_client import LogClient
    log_client = LogClient()
    logs_content = log_client.fetch_logs(f"{incident.service}-7bb8c8c5c7-abcde", incident.namespace, 100, incident.symptom)

    # Get recommended actions
    actions = db.query(RecommendedAction).filter(RecommendedAction.incident_id == incident_id).all()
    action_items = [
        ActionItem(
            action_id=a.id,
            action_type=a.action_type,
            command=a.command,
            reason=a.reason,
            risk_level=a.risk_level,
            requires_approval=a.requires_approval,
            approval_status=a.approval_status
        ) for a in actions
    ]
    
    return DiagnosisResultResponse(
        incident_id=incident_id,
        status=incident.status,
        root_cause=root_cause_text,
        confidence=confidence,
        recommended_actions=action_items,
        evidence=evidence_list,
        logs=logs_content,
        findings=finding_items
    )

@router.get("/diagnose/{incident_id}/report")
def get_incident_report(incident_id: str, db: Session = Depends(get_db)):
    incident = db.query(Incident).filter(Incident.id == incident_id).first()
    if not incident:
        raise HTTPException(status_code=404, detail="Incident not found.")
        
    if not incident.final_report:
        # Generate report on the fly if not exists
        report_md = ReportGenerator.generate_report(db, incident_id)
        incident.final_report = report_md
        db.commit()
    else:
        report_md = incident.final_report
        
    return {"incident_id": incident_id, "report": report_md}

@router.get("/incidents")
def list_incidents(db: Session = Depends(get_db)):
    incidents = db.query(Incident).order_by(Incident.created_at.desc()).all()
    return incidents

@router.get("/audit")
def get_audit_trail(db: Session = Depends(get_db)):
    logs = db.query(AuditLog).order_by(AuditLog.timestamp.desc()).all()
    return logs
