import logging
from sqlalchemy.orm import Session
from app.services.kubernetes_client import KubernetesClient
from app.mcp.safety import ToolSafetyValidator, SecurityException
from app.utils.audit import log_tool_call

logger = logging.getLogger("infraagent.mcp.k8s")
k8s_client = KubernetesClient()

def get_pods_tool(db: Session, incident_id: str, namespace: str, agent_name: str = "K8s Agent") -> dict:
    try:
        ToolSafetyValidator.validate_namespace(namespace)
        pods = k8s_client.get_pods(namespace)
        log_tool_call(db, incident_id, agent_name, "get_pods", {"namespace": namespace}, pods, "read-only", "success")
        return {"status": "success", "data": pods}
    except Exception as e:
        log_tool_call(db, incident_id, agent_name, "get_pods", {"namespace": namespace}, str(e), "read-only", "failed")
        return {"status": "failed", "error": str(e)}

def describe_pod_tool(db: Session, incident_id: str, pod_name: str, namespace: str, agent_name: str = "K8s Agent") -> dict:
    try:
        ToolSafetyValidator.validate_namespace(namespace)
        pod_details = k8s_client.describe_pod(pod_name, namespace)
        log_tool_call(db, incident_id, agent_name, "describe_pod", {"pod_name": pod_name, "namespace": namespace}, pod_details, "read-only", "success")
        return {"status": "success", "data": pod_details}
    except Exception as e:
        log_tool_call(db, incident_id, agent_name, "describe_pod", {"pod_name": pod_name, "namespace": namespace}, str(e), "read-only", "failed")
        return {"status": "failed", "error": str(e)}

def get_events_tool(db: Session, incident_id: str, namespace: str, agent_name: str = "K8s Agent") -> dict:
    try:
        ToolSafetyValidator.validate_namespace(namespace)
        events = k8s_client.get_events(namespace)
        log_tool_call(db, incident_id, agent_name, "get_events", {"namespace": namespace}, events, "read-only", "success")
        return {"status": "success", "data": events}
    except Exception as e:
        log_tool_call(db, incident_id, agent_name, "get_events", {"namespace": namespace}, str(e), "read-only", "failed")
        return {"status": "failed", "error": str(e)}

def get_deployment_status_tool(db: Session, incident_id: str, deployment_name: str, namespace: str, agent_name: str = "K8s Agent") -> dict:
    try:
        ToolSafetyValidator.validate_namespace(namespace)
        status = k8s_client.get_deployment_status(deployment_name, namespace)
        log_tool_call(db, incident_id, agent_name, "get_deployment", {"deployment_name": deployment_name, "namespace": namespace}, status, "read-only", "success")
        return {"status": "success", "data": status}
    except Exception as e:
        log_tool_call(db, incident_id, agent_name, "get_deployment", {"deployment_name": deployment_name, "namespace": namespace}, str(e), "read-only", "failed")
        return {"status": "failed", "error": str(e)}

def restart_pod_tool(db: Session, incident_id: str, pod_name: str, namespace: str, agent_name: str = "Remediation Agent") -> dict:
    try:
        ToolSafetyValidator.validate_namespace(namespace)
        
        # Human-in-the-Loop check
        if not ToolSafetyValidator.check_mutation_approval(db, incident_id, "restart_pod", pod_name):
            err_msg = f"Mutation Action Blocked: restart_pod for {pod_name} is pending human approval."
            log_tool_call(db, incident_id, agent_name, "restart_pod", {"pod_name": pod_name, "namespace": namespace}, err_msg, "medium", "denied")
            return {"status": "blocked", "error": err_msg}
            
        result = k8s_client.restart_pod(pod_name, namespace)
        log_tool_call(db, incident_id, agent_name, "restart_pod", {"pod_name": pod_name, "namespace": namespace}, result, "medium", "success")
        return result
    except Exception as e:
        log_tool_call(db, incident_id, agent_name, "restart_pod", {"pod_name": pod_name, "namespace": namespace}, str(e), "medium", "failed")
        return {"status": "failed", "error": str(e)}

def rollback_deployment_tool(db: Session, incident_id: str, deployment_name: str, namespace: str, agent_name: str = "Remediation Agent") -> dict:
    try:
        ToolSafetyValidator.validate_namespace(namespace)
        
        # Human-in-the-Loop check
        if not ToolSafetyValidator.check_mutation_approval(db, incident_id, "rollback_deployment", deployment_name):
            err_msg = f"Mutation Action Blocked: rollback_deployment for {deployment_name} is pending human approval."
            log_tool_call(db, incident_id, agent_name, "rollback_deployment", {"deployment_name": deployment_name, "namespace": namespace}, err_msg, "high", "denied")
            return {"status": "blocked", "error": err_msg}
            
        result = k8s_client.rollback_deployment(deployment_name, namespace)
        log_tool_call(db, incident_id, agent_name, "rollback_deployment", {"deployment_name": deployment_name, "namespace": namespace}, result, "high", "success")
        return result
    except Exception as e:
        log_tool_call(db, incident_id, agent_name, "rollback_deployment", {"deployment_name": deployment_name, "namespace": namespace}, str(e), "high", "failed")
        return {"status": "failed", "error": str(e)}

def scale_deployment_tool(db: Session, incident_id: str, deployment_name: str, namespace: str, replicas: int, agent_name: str = "Remediation Agent") -> dict:
    try:
        ToolSafetyValidator.validate_namespace(namespace)
        
        # Human-in-the-Loop check
        if not ToolSafetyValidator.check_mutation_approval(db, incident_id, "scale_deployment", deployment_name):
            err_msg = f"Mutation Action Blocked: scale_deployment for {deployment_name} is pending human approval."
            log_tool_call(db, incident_id, agent_name, "scale_deployment", {"deployment_name": deployment_name, "namespace": namespace, "replicas": replicas}, err_msg, "medium", "denied")
            return {"status": "blocked", "error": err_msg}
            
        result = k8s_client.scale_deployment(deployment_name, namespace, replicas)
        log_tool_call(db, incident_id, agent_name, "scale_deployment", {"deployment_name": deployment_name, "namespace": namespace, "replicas": replicas}, result, "medium", "success")
        return result
    except Exception as e:
        log_tool_call(db, incident_id, agent_name, "scale_deployment", {"deployment_name": deployment_name, "namespace": namespace, "replicas": replicas}, str(e), "medium", "failed")
        return {"status": "failed", "error": str(e)}
