import json
import uuid
import logging
from sqlalchemy.orm import Session
from app.agents.base import BaseAgent
from app.db.models import RecommendedAction

logger = logging.getLogger("infraagent.agents.remediation")

class RemediationAgent(BaseAgent):
    def __init__(self):
        super().__init__(
            name="Remediation Agent",
            role="Remediation Safety Reviewer",
            goal="Formulate detailed step-by-step remediation plans, classify risk tiers, and set approval gates.",
            backstory="DevOps Reliability Lead specializing in disaster recovery, cluster rollbacks, and risk assessment audits."
        )

    def run(self, db: Session, incident_id: str, service: str, namespace: str, root_cause: dict) -> list[dict]:
        prompt = (
            f"Formulate a remediation plan for this diagnosed incident:\n"
            f"Service: {service}\n"
            f"Namespace: {namespace}\n"
            f"Diagnosed Root Cause: {json.dumps(root_cause)}\n\n"
            f"Generate a list of actionable steps. Classify each step by risk level (low, medium, high), "
            f"exact shell commands (e.g., kubectl rollout undo, kubectl delete pod, kubectl scale), "
            f"reasons for taking the action, and whether it requires explicit human approval. "
            f"Return a JSON object containing: "
            f"'actions': a list of objects with fields: 'action_type' (string, e.g. rollback_deployment, restart_pod, check_endpoints), "
            f"'risk_level' (string: low, medium, high), 'requires_approval' (bool), 'command' (string), "
            f"'reason' (string)."
        )
        
        raw_output = self.execute_llm(prompt)
        try:
            parsed = json.loads(raw_output)
            actions_list = parsed.get("actions", [])
        except Exception:
            # Fallback action planning based on root cause
            rc_desc = root_cause.get("root_cause", "").lower()
            if "oom" in rc_desc:
                actions_list = [
                    {
                        "action_type": "scale_deployment",
                        "risk_level": "medium",
                        "requires_approval": True,
                        "command": f"kubectl scale deployment {service} --replicas=3 -n {namespace}",
                        "reason": "Scale deployment to split incoming requests and lower per-pod memory load."
                    },
                    {
                        "action_type": "restart_pod",
                        "risk_level": "medium",
                        "requires_approval": True,
                        "command": f"kubectl delete pod {service}-7bb8c8c5c7-abcde -n {namespace}",
                        "reason": "Restart the crashed pod to release leaked heap allocations."
                    }
                ]
            elif "database_url" in rc_desc or "missing env" in rc_desc or "config" in rc_desc:
                actions_list = [
                    {
                        "action_type": "rollback_deployment",
                        "risk_level": "high",
                        "requires_approval": True,
                        "command": f"kubectl rollout undo deployment/{service} -n {namespace}",
                        "reason": "Undo recent deployment that omitted the DATABASE_URL environment configuration."
                    }
                ]
            else:
                actions_list = [
                    {
                        "action_type": "restart_pod",
                        "risk_level": "medium",
                        "requires_approval": True,
                        "command": f"kubectl delete pod postgres-db-0 -n {namespace}",
                        "reason": "Restart target postgres database container to clear connection locks."
                    }
                ]

        # Save actions in database
        results = []
        for i, act in enumerate(actions_list):
            action_id = f"act-{uuid.uuid4().hex[:6]}"
            
            # Map values
            risk_level = act.get("risk_level", "medium")
            requires_approval = act.get("requires_approval", True)
            
            # Low risk tasks that don't mutate or are read-only checks don't need approval
            if risk_level == "low":
                requires_approval = False
                
            db_action = RecommendedAction(
                id=action_id,
                incident_id=incident_id,
                action_type=act.get("action_type", "restart_pod"),
                command=act.get("command", ""),
                reason=act.get("reason", ""),
                risk_level=risk_level,
                requires_approval=requires_approval,
                approval_status="pending" if requires_approval else "N/A"
            )
            db.add(db_action)
            results.append({
                "action_id": action_id,
                "action_type": db_action.action_type,
                "command": db_action.command,
                "reason": db_action.reason,
                "risk_level": db_action.risk_level,
                "requires_approval": db_action.requires_approval,
                "approval_status": db_action.approval_status
            })
            
        db.commit()
        return results
