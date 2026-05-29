import datetime
from sqlalchemy.orm import Session
from app.db.models import Incident, AgentFinding, RecommendedAction, AuditLog

class ReportGenerator:
    @staticmethod
    def generate_report(db: Session, incident_id: str) -> str:
        incident = db.query(Incident).filter(Incident.id == incident_id).first()
        if not incident:
            return f"# Incident {incident_id} not found."

        findings = db.query(AgentFinding).filter(AgentFinding.incident_id == incident_id).all()
        actions = db.query(RecommendedAction).filter(RecommendedAction.incident_id == incident_id).all()
        audit_logs = db.query(AuditLog).filter(AuditLog.incident_id == incident_id).all()

        # Build timeline
        timeline = []
        created_time = incident.created_at.strftime("%I:%M:%S %p") if incident.created_at else "06:46:50 AM"
        timeline.append(f"- **{created_time}**: Incident alert received for `{incident.service}` in namespace `{incident.namespace}`")

        evidence_list = []
        root_cause_text = "Unknown"
        confidence_pct = 0.0
        remediation_text = "Verify cluster networking and dependencies."

        # Parse findings
        for f in findings:
            time_str = f.created_at.strftime("%I:%M:%S %p") if f.created_at else created_time
            timeline.append(f"- **{time_str}**: {f.agent_name} completed analysis.")
            
            try:
                import json
                data = json.loads(f.raw_data)
            except Exception:
                data = {}

            if f.finding_type == "k8s":
                state = data.get("state", "Unknown")
                restarts = data.get("restarts", 0)
                evidence_list.append(f"Kubernetes Pod state: `{state}` (Restart count: {restarts})")
                if data.get("oom_killed_detected"):
                    evidence_list.append("Kubernetes Event log: Pod terminated due to OOMKilled.")
            elif f.finding_type == "metrics":
                trend = data.get("memory_trend", "")
                if trend:
                    evidence_list.append(f"Prometheus Telemetry: {trend}")
                if "error_rate" in data:
                    evidence_list.append(f"Prometheus HTTP Telemetry: {data['error_rate']}")
                if "latency_spikes" in data:
                    evidence_list.append(f"Prometheus Latency Telemetry: {data['latency_spikes']}")
            elif f.finding_type == "logs":
                err = data.get("critical_error", "")
                if err:
                    evidence_list.append(f"Application Log Forensics: Detected `{err}` in stream.")
            elif f.finding_type == "root_cause":
                root_cause_text = data.get("root_cause", "Unknown issue")
                confidence_pct = float(data.get("confidence", 0.8)) * 100
                remediation_text = data.get("recommended_action", "")

        # Recommended Actions
        actions_md = []
        requires_approval_flag = False
        for act in actions:
            status_badge = f"`[{act.approval_status}]`" if act.requires_approval else "`[Auto-Execute/Read-Only]`"
            actions_md.append(f"1. **{act.action_type.replace('_', ' ').title()}** {status_badge}\n   - **Command**: `{act.command}`\n   - **Reason**: {act.reason}\n   - **Risk Level**: `{act.risk_level.upper()}`")
            if act.requires_approval and act.approval_status == "pending":
                requires_approval_flag = True

        # Audit Logs of executed operations
        audit_md = []
        for audit in audit_logs:
            time_audit = audit.timestamp.strftime("%I:%M:%S %p") if audit.timestamp else created_time
            audit_md.append(f"- **{time_audit}** | **{audit.agent_name}** executed `{audit.tool_name}`: Risk: `{audit.risk_level}`, Status: **{audit.status.upper()}**")

        if not audit_md:
            audit_md.append("_No mutations executed yet._")

        # Compile full Markdown
        md = f"""# Incident Report: {incident.id}

## Summary
The incident response workflow triggered a diagnostic run for service **{incident.service}** in namespace **{incident.namespace}** on a symptom of **{incident.symptom}**.

## Timeline
{chr(10).join(timeline)}
- **{datetime.datetime.now().strftime("%I:%M:%S %p")}**: Root-cause analysis report finalized.

## Evidence
{chr(10).join(f"- {ev}" for ev in evidence_list) if evidence_list else "_No significant system deviations captured in evidence logs._"}

## Root Cause Analysis
- **Diagnosed Root Cause**: {root_cause_text}
- **Investigator Confidence Score**: `{confidence_pct:.1f}%`

## Recommended Action
{remediation_text}

## Action Center & HITL Gate
{chr(10).join(actions_md) if actions_md else "_No remediation actions generated._"}

## Human Approval Audit Trail
{chr(10).join(audit_md)}

## Status
- **Current Status**: `{incident.status.upper()}`
"""
        return md
