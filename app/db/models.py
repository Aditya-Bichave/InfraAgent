from sqlalchemy import Column, String, Integer, DateTime, Boolean, ForeignKey, Text
from sqlalchemy.sql import func
from app.db.database import Base

class Incident(Base):
    __tablename__ = "incidents"

    id = Column(String, primary_key=True, index=True)
    service = Column(String, nullable=False)
    namespace = Column(String, nullable=False)
    severity = Column(String, nullable=False)
    symptom = Column(String, nullable=False)
    status = Column(String, default="diagnosing")  # diagnosing, action_required, resolved, failed
    final_report = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

class AgentFinding(Base):
    __tablename__ = "agent_findings"

    id = Column(Integer, primary_key=True, autoincrement=True)
    incident_id = Column(String, ForeignKey("incidents.id", ondelete="CASCADE"), index=True)
    agent_name = Column(String, nullable=False)
    finding_type = Column(String, nullable=False)  # logs, metrics, k8s, triage, root_cause
    summary = Column(Text, nullable=False)
    raw_data = Column(Text, nullable=True)  # JSON-formatted text
    created_at = Column(DateTime(timezone=True), server_default=func.now())

class RecommendedAction(Base):
    __tablename__ = "recommended_actions"

    id = Column(String, primary_key=True, index=True)  # act-001, etc.
    incident_id = Column(String, ForeignKey("incidents.id", ondelete="CASCADE"), index=True)
    action_type = Column(String, nullable=False)  # rollback_deployment, restart_pod, scale_deployment, check_endpoints
    command = Column(String, nullable=False)  # exact command to execute
    reason = Column(Text, nullable=False)
    risk_level = Column(String, nullable=False)  # low, medium, high
    requires_approval = Column(Boolean, default=False)
    approval_status = Column(String, default="pending")  # pending, approved, rejected, N/A
    executed_at = Column(DateTime(timezone=True), nullable=True)

class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    incident_id = Column(String, ForeignKey("incidents.id", ondelete="CASCADE"), index=True)
    agent_name = Column(String, nullable=False)
    tool_name = Column(String, nullable=False)
    input = Column(Text, nullable=True)  # JSON input
    output = Column(Text, nullable=True)  # JSON or text output
    risk_level = Column(String, nullable=False)
    status = Column(String, nullable=False)  # success, denied, failed
    timestamp = Column(DateTime(timezone=True), server_default=func.now())
