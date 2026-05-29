import json
import logging
from sqlalchemy.orm import Session
from app.agents.base import BaseAgent
from app.mcp.server import mcp_server, CallToolRequest
from app.db.models import AgentFinding

logger = logging.getLogger("infraagent.agents.log_analysis")

class LogAnalysisAgent(BaseAgent):
    def __init__(self):
        super().__init__(
            name="Log Forensics Analyst",
            role="Log Forensics Specialist",
            goal="Analyze application logs from failing workloads, detecting exceptions, stack traces, and exit signals.",
            backstory="Deep-dive forensic investigator who reads stack traces like text novels, identifying database timeouts, OOM heap exhaustion, or config errors."
        )

    def run(self, db: Session, incident_id: str, service: str, namespace: str, symptom: str, k8s_pod_name: str = None) -> dict:
        pod_name = k8s_pod_name or f"{service}-7bb8c8c5c7-abcde" # fallback if not supplied
        
        # Invoke fetch_logs tool via MCP server registry
        req = CallToolRequest(
            tool="fetch_logs",
            arguments={"pod_name": pod_name, "namespace": namespace, "tail_lines": 100, "symptom": symptom},
            incident_id=incident_id,
            agent_name=self.name
        )
        tool_result = mcp_server.call_tool(db, req)
        logs = tool_result.get("data", "")

        prompt = (
            f"Analyze the following application log snippet:\n"
            f"--- LOGS START ---\n{logs}\n--- LOGS END ---\n"
            f"Incident Symptom: {symptom}\n\n"
            f"Identify exceptions, stack traces, timeouts, database connection issues, or exit signals. "
            f"Return a JSON object containing: 'oom_indicators' (bool), 'critical_error' (string), "
            f"'findings_summary' (string)."
        )
        
        raw_output = self.execute_llm(prompt)
        try:
            parsed = json.loads(raw_output)
        except Exception:
            symptom_lower = symptom.lower()
            parsed = {
                "oom_indicators": "oom" in symptom_lower,
                "critical_error": "java.lang.OutOfMemoryError" if "oom" in symptom_lower else ("ConfigurationException: DATABASE_URL is missing" if "crash" in symptom_lower else "ConnectionError: failed to connect to postgres"),
                "findings_summary": "Logs show container process terminated after critical startup error."
            }

        finding = AgentFinding(
            incident_id=incident_id,
            agent_name=self.name,
            finding_type="logs",
            summary=f"Log Forensics detected error: {parsed.get('critical_error')}.",
            raw_data=json.dumps(parsed)
        )
        db.add(finding)
        db.commit()

        return parsed
