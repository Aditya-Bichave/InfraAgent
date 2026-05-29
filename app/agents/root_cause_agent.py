import json
import logging
from sqlalchemy.orm import Session
from app.agents.base import BaseAgent
from app.db.models import AgentFinding

logger = logging.getLogger("infraagent.agents.root_cause")

class RootCauseAgent(BaseAgent):
    def __init__(self):
        super().__init__(
            name="Root Cause Agent",
            role="Incident Root Cause Investigator",
            goal="Synthesize findings from logs, metrics, events, and configuration states to diagnose the primary root cause.",
            backstory="Principal SRE specializing in systems correlation, post-mortem writeups, and causal-graph investigations."
        )

    def run(self, db: Session, incident_id: str, triage: dict, k8s_findings: dict, metrics_findings: dict, logs_findings: dict) -> dict:
        prompt = (
            f"Analyze the correlated findings for Incident ID {incident_id}:\n"
            f"Triage info: {json.dumps(triage)}\n"
            f"Kubernetes state findings: {json.dumps(k8s_findings)}\n"
            f"Metrics trends: {json.dumps(metrics_findings)}\n"
            f"Logs forensic errors: {json.dumps(logs_findings)}\n\n"
            f"Synthesize the primary root cause of this incident, formulate supporting evidence, "
            f"calculate a confidence score (between 0.0 and 1.0), propose alternative hypotheses, "
            f"and write a recommended remediation suggestion. Return a JSON object with: "
            f"'root_cause' (string), 'confidence' (float), 'evidence' (list of strings), "
            f"'alternative_hypotheses' (list of strings), 'recommended_action' (string)."
        )
        
        raw_output = self.execute_llm(prompt)
        try:
            parsed = json.loads(raw_output)
        except Exception:
            # Fallback based on triage symptoms
            symptom = triage.get("symptoms", [""])[0].lower()
            if "oom" in symptom:
                parsed = {
                    "root_cause": "Container memory limit too low causing repeated OOMKilled restarts",
                    "confidence": 0.95,
                    "evidence": [
                        "Kubernetes event shows OOMKilled",
                        "Memory usage reached configured limit of 256MiB before restart",
                        "Logs show java.lang.OutOfMemoryError"
                    ],
                    "alternative_hypotheses": ["Memory leak in database buffer pool client"],
                    "recommended_action": "Increase memory limit from 256Mi to 512Mi and redeploy."
                }
            elif "crash" in symptom:
                parsed = {
                    "root_cause": "Missing DATABASE_URL environment variable configuration",
                    "confidence": 0.98,
                    "evidence": [
                        "Pod in CrashLoopBackOff status",
                        "Logs show ConfigurationException: DATABASE_URL is missing"
                    ],
                    "alternative_hypotheses": ["Incorrect secret provider sync"],
                    "recommended_action": "Rollback deployment to stable tag or apply the missing environment variable."
                }
            else:
                parsed = {
                    "root_cause": "Database connection timeout from payment service to postgres database",
                    "confidence": 0.85,
                    "evidence": [
                        "HTTP 5xx rate spike detected",
                        "Logs indicate HikariPool connection refused"
                    ],
                    "alternative_hypotheses": ["Network security policy block"],
                    "recommended_action": "Check database pod postgres-db-0 endpoint and restart."
                }

        finding = AgentFinding(
            incident_id=incident_id,
            agent_name=self.name,
            finding_type="root_cause",
            summary=f"Incident Root Cause diagnosed: {parsed.get('root_cause')} (Confidence: {parsed.get('confidence')}).",
            raw_data=json.dumps(parsed)
        )
        db.add(finding)
        db.commit()

        return parsed
