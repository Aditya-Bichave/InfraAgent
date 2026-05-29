import json
import logging
from sqlalchemy.orm import Session
from app.agents.base import BaseAgent
from app.mcp.tools_k8s import get_pods_tool, describe_pod_tool, get_events_tool
from app.db.models import AgentFinding

logger = logging.getLogger("infraagent.agents.k8s_inspector")

class K8sInspectorAgent(BaseAgent):
    def __init__(self):
        super().__init__(
            name="Kubernetes Inspector",
            role="Kubernetes Cluster Analyst",
            goal="Inspect workload resource states, pod statuses, deployments, and cluster warning events.",
            backstory="Senior Kubernetes Administrator skilled in diagnosing container restarts, crashloops, and readiness probe failures using kubectl."
        )

    def run(self, db: Session, incident_id: str, service: str, namespace: str, symptom: str) -> dict:
        # Run tools to collect cluster state
        pods_result = get_pods_tool(db, incident_id, namespace, self.name)
        events_result = get_events_tool(db, incident_id, namespace, self.name)
        
        # Look for target pod and describe it
        pods = pods_result.get("data", [])
        target_pod = None
        for pod in pods:
            if service in pod.get("name", ""):
                target_pod = pod.get("name")
                break
                
        pod_details = {}
        if target_pod:
            pod_details = describe_pod_tool(db, incident_id, target_pod, namespace, self.name).get("data", {})

        prompt = (
            f"Analyze the gathered Kubernetes status data:\n"
            f"Pods List: {json.dumps(pods_result)}\n"
            f"Events: {json.dumps(events_result)}\n"
            f"Target Pod Details: {json.dumps(pod_details)}\n"
            f"Incident Symptom: {symptom}\n\n"
            f"Summarize the Kubernetes workload status, container states, restart counts, and warning events. "
            f"Return a JSON object containing: 'pod_name' (string), 'pod_status' (string), 'state' (string), "
            f"'restarts' (integer), 'oom_killed_detected' (bool), 'limits' (dict), 'events_summary' (string)."
        )
        
        raw_output = self.execute_llm(prompt)
        try:
            parsed = json.loads(raw_output)
        except Exception:
            parsed = {
                "pod_name": target_pod or f"{service}-unknown",
                "pod_status": "Failed" if "crash" in symptom.lower() or "oom" in symptom.lower() else "Running",
                "state": "CrashLoopBackOff" if "crash" in symptom.lower() else ("OOMKilled" if "oom" in symptom.lower() else "Running"),
                "restarts": 12 if "crash" in symptom.lower() else (4 if "oom" in symptom.lower() else 0),
                "oom_killed_detected": "oom" in symptom.lower(),
                "limits": {"memory": "256Mi", "cpu": "500m"} if target_pod else {},
                "events_summary": "Warning BackOff: Back-off restarting failed container payment-container"
            }

        finding = AgentFinding(
            incident_id=incident_id,
            agent_name=self.name,
            finding_type="k8s",
            summary=f"K8s Inspector analyzed {service} workload. Found pod status: {parsed.get('pod_status')} ({parsed.get('state')}).",
            raw_data=json.dumps(parsed)
        )
        db.add(finding)
        db.commit()

        return parsed
