import logging
import datetime
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel
from app.db.database import get_db
from app.db.models import Incident, RecommendedAction
from app.mcp.server import mcp_server, CallToolRequest
from app.services.report_generator import ReportGenerator

logger = logging.getLogger("infraagent.api.approval")
router = APIRouter()

class ApprovalRequest(BaseModel):
    action_id: str
    approved: bool

@router.post("/diagnose/{incident_id}/approve")
def approve_remediation_action(incident_id: str, req: ApprovalRequest, db: Session = Depends(get_db)):
    incident = db.query(Incident).filter(Incident.id == incident_id).first()
    if not incident:
        raise HTTPException(status_code=404, detail="Incident not found.")

    action = db.query(RecommendedAction).filter(
        RecommendedAction.id == req.action_id,
        RecommendedAction.incident_id == incident_id
    ).first()
    
    if not action:
        raise HTTPException(status_code=404, detail="Remediation action not found.")

    if not action.requires_approval:
        return {"status": "ignored", "message": "This action does not require approval."}

    if req.approved:
        action.approval_status = "approved"
        db.commit()
        
        # Execute the approved tool!
        logger.info(f"Action {req.action_id} approved. Executing mutation tool...")
        
        # Formulate arguments from the parsed command parameters
        # In a real environment, we'd parse this. For the mock/demo, we can extract:
        # e.g., command is "kubectl delete pod payment-service-... -n production"
        # We parse the target resource name.
        arguments = {
            "namespace": incident.namespace
        }
        if action.action_type == "restart_pod":
            # Extract pod name from command
            # "kubectl delete pod payment-service-7bb8c8c5c7-abcde -n production" -> payment-service-7bb8c8c5c7-abcde
            parts = action.command.split()
            pod_name = "payment-service-7bb8c8c5c7-abcde"
            if len(parts) > 3:
                pod_name = parts[3]
            arguments["pod_name"] = pod_name
        elif action.action_type == "rollback_deployment":
            # "kubectl rollout undo deployment/payment-service -n production" -> payment-service
            parts = action.command.split()
            deploy_name = incident.service
            if len(parts) > 3 and "/" in parts[3]:
                deploy_name = parts[3].split("/")[1]
            arguments["deployment_name"] = deploy_name
        elif action.action_type == "scale_deployment":
            # "kubectl scale deployment payment-service --replicas=3 -n production"
            parts = action.command.split()
            deploy_name = incident.service
            replicas = 3
            for part in parts:
                if "--replicas=" in part:
                    try:
                        replicas = int(part.split("=")[1])
                    except ValueError:
                        pass
            arguments["deployment_name"] = deploy_name
            arguments["replicas"] = replicas

        tool_req = CallToolRequest(
            tool=action.action_type,
            arguments=arguments,
            incident_id=incident_id,
            agent_name="Remediation Agent"
        )
        
        # Execute
        res = mcp_server.call_tool(db, tool_req)
        
        if res.get("status") in ["success", "completed"]:
            action.executed_at = datetime.datetime.now(datetime.timezone.utc)
            action.approval_status = "executed"
            logger.info(f"Action {req.action_id} successfully executed.")
        else:
            action.approval_status = "failed"
            logger.error(f"Action {req.action_id} execution failed: {res.get('error')}")
            
        db.commit()
    else:
        action.approval_status = "rejected"
        db.commit()
        logger.info(f"Action {req.action_id} was rejected by human.")

    # Check if there are any remaining pending actions for this incident
    pending_actions = db.query(RecommendedAction).filter(
        RecommendedAction.incident_id == incident_id,
        RecommendedAction.requires_approval == True,
        RecommendedAction.approval_status == "pending"
    ).all()
    
    if not pending_actions:
        incident.status = "resolved"
        
    # Regenerate Markdown Report to reflect new action statuses and audit log entries
    report_md = ReportGenerator.generate_report(db, incident_id)
    incident.final_report = report_md
    db.commit()

    return {
        "status": "success",
        "action_status": action.approval_status,
        "incident_status": incident.status,
        "report": report_md
    }
