import json
import logging
from sqlalchemy.orm import Session
from app.agents.base import BaseAgent
from app.db.models import AgentFinding

logger = logging.getLogger("infraagent.agents.triage")

class TriageAgent(BaseAgent):
    def __init__(self):
        super().__init__(
            name="Triage Agent",
            role="DevOps Incident Triage Specialist",
            goal="Analyze incoming incident tickets/alerts, identify affected workloads, and define a diagnostic plan.",
            backstory="Experienced SRE triage engineer who quickly scans logs, symptoms, and severities to draft incident investigation checklists."
        )

    def run(self, db: Session, incident_id: str, service: str, namespace: str, symptom: str, severity: str) -> dict:
        prompt = (
            f"Analyze the following incident:\n"
            f"Incident ID: {incident_id}\n"
            f"Service: {service}\n"
            f"Namespace: {namespace}\n"
            f"Symptom: {symptom}\n"
            f"Severity: {severity}\n\n"
            f"Draft a triage report and diagnostic checklist. Return a JSON object with: "
            f"'symptoms' (list of strings), 'plan' (list of strings), 'target_service' (string), 'severity' (string)."
        )
        
        raw_output = self.execute_llm(prompt)
        try:
            parsed = json.loads(raw_output)
        except Exception:
            # Fallback parsing
            parsed = {
                "symptoms": [symptom],
                "plan": [f"Check pod status for {service}", "Analyze logs", "Verify metric thresholds"],
                "target_service": service,
                "severity": severity
            }

        # Save finding to database
        finding = AgentFinding(
            incident_id=incident_id,
            agent_name=self.name,
            finding_type="triage",
            summary=f"Incident triaged for service {service} in namespace {namespace}. Severity: {severity}.",
            raw_data=json.dumps(parsed)
        )
        db.add(finding)
        db.commit()

        return parsed
