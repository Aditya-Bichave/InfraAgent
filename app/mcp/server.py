import logging
from typing import Dict, Any, List
from pydantic import BaseModel
from sqlalchemy.orm import Session
from app.mcp import tools_k8s, tools_prometheus
from app.services.log_client import LogClient

logger = logging.getLogger("infraagent.mcp.server")
log_client = LogClient()

# MCP tool specifications
MCP_TOOLS = [
    {
        "name": "get_pods",
        "description": "Retrieve status, state, restarts, and info for all pods in a namespace.",
        "input_schema": {
            "type": "object",
            "properties": {
                "namespace": {"type": "string", "description": "The Kubernetes namespace to query."}
            },
            "required": ["namespace"]
        },
        "risk_level": "read-only",
        "requires_approval": False
    },
    {
        "name": "describe_pod",
        "description": "Fetch detailed configuration, limits, statuses, and events for a specific pod.",
        "input_schema": {
            "type": "object",
            "properties": {
                "pod_name": {"type": "string", "description": "Name of the pod."},
                "namespace": {"type": "string", "description": "Namespace of the pod."}
            },
            "required": ["pod_name", "namespace"]
        },
        "risk_level": "read-only",
        "requires_approval": False
    },
    {
        "name": "get_events",
        "description": "Fetch recent events in a namespace to find OOM, restarts, or crash signals.",
        "input_schema": {
            "type": "object",
            "properties": {
                "namespace": {"type": "string", "description": "The Kubernetes namespace to query."}
            },
            "required": ["namespace"]
        },
        "risk_level": "read-only",
        "requires_approval": False
    },
    {
        "name": "get_deployment_status",
        "description": "Fetch deployment replica details, ready/unavailable replicas, and strategies.",
        "input_schema": {
            "type": "object",
            "properties": {
                "deployment_name": {"type": "string", "description": "Name of the deployment."},
                "namespace": {"type": "string", "description": "Namespace of the deployment."}
            },
            "required": ["deployment_name", "namespace"]
        },
        "risk_level": "read-only",
        "requires_approval": False
    },
    {
        "name": "query_prometheus",
        "description": "Query Prometheus database using PromQL to get CPU, memory, request error, or latency metrics.",
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "The PromQL query string."},
                "time_window": {"type": "string", "description": "Time window to aggregate metrics, e.g., 5m, 15m, 1h. Defaults to 5m."}
            },
            "required": ["query"]
        },
        "risk_level": "read-only",
        "requires_approval": False
    },
    {
        "name": "fetch_logs",
        "description": "Retrieve logs from a specific pod. Highly useful for stack trace or error analysis.",
        "input_schema": {
            "type": "object",
            "properties": {
                "pod_name": {"type": "string", "description": "Name of the pod."},
                "namespace": {"type": "string", "description": "Namespace of the pod."},
                "tail_lines": {"type": "integer", "description": "Number of lines to tail. Defaults to 100."},
                "symptom": {"type": "string", "description": "The symptom of the incident to filter logs, if any."}
            },
            "required": ["pod_name", "namespace"]
        },
        "risk_level": "read-only",
        "requires_approval": False
    },
    {
        "name": "restart_pod",
        "description": "Delete a pod to trigger a restart by its replica set. Requires human approval.",
        "input_schema": {
            "type": "object",
            "properties": {
                "pod_name": {"type": "string", "description": "Name of the pod."},
                "namespace": {"type": "string", "description": "Namespace of the pod."}
            },
            "required": ["pod_name", "namespace"]
        },
        "risk_level": "medium",
        "requires_approval": True
    },
    {
        "name": "rollback_deployment",
        "description": "Rollback a deployment to its previous stable revision. Requires human approval.",
        "input_schema": {
            "type": "object",
            "properties": {
                "deployment_name": {"type": "string", "description": "Name of the deployment."},
                "namespace": {"type": "string", "description": "Namespace of the deployment."}
            },
            "required": ["deployment_name", "namespace"]
        },
        "risk_level": "high",
        "requires_approval": True
    },
    {
        "name": "scale_deployment",
        "description": "Scale a deployment replica count up or down. Requires human approval.",
        "input_schema": {
            "type": "object",
            "properties": {
                "deployment_name": {"type": "string", "description": "Name of the deployment."},
                "namespace": {"type": "string", "description": "Namespace of the deployment."},
                "replicas": {"type": "integer", "description": "Target number of replicas."}
            },
            "required": ["deployment_name", "namespace", "replicas"]
        },
        "risk_level": "medium",
        "requires_approval": True
    }
]

class CallToolRequest(BaseModel):
    tool: str
    arguments: Dict[str, Any]
    incident_id: str
    agent_name: str = "Agent"

class MCPServer:
    def list_tools(self) -> List[dict]:
        return MCP_TOOLS

    def call_tool(self, db: Session, req: CallToolRequest) -> dict:
        tool_name = req.tool
        args = req.arguments
        incident_id = req.incident_id
        agent_name = req.agent_name

        if tool_name == "get_pods":
            return tools_k8s.get_pods_tool(db, incident_id, args.get("namespace"), agent_name)
        elif tool_name == "describe_pod":
            return tools_k8s.describe_pod_tool(db, incident_id, args.get("pod_name"), args.get("namespace"), agent_name)
        elif tool_name == "get_events":
            return tools_k8s.get_events_tool(db, incident_id, args.get("namespace"), agent_name)
        elif tool_name == "get_deployment_status":
            return tools_k8s.get_deployment_status_tool(db, incident_id, args.get("deployment_name"), args.get("namespace"), agent_name)
        elif tool_name == "query_prometheus":
            return tools_prometheus.query_prometheus_tool(db, incident_id, args.get("query"), args.get("time_window", "5m"), agent_name)
        elif tool_name == "fetch_logs":
            try:
                # Log fetch is read-only, log detail and return
                pod = args.get("pod_name")
                ns = args.get("namespace")
                tail = args.get("tail_lines", 100)
                symptom = args.get("symptom", "")
                logs = log_client.fetch_logs(pod, ns, tail, symptom)
                # Audit log
                from app.utils.audit import log_tool_call
                log_tool_call(db, incident_id, agent_name, "fetch_logs", args, {"lines": len(logs.splitlines())}, "read-only", "success")
                return {"status": "success", "data": logs}
            except Exception as e:
                return {"status": "failed", "error": str(e)}
        elif tool_name == "restart_pod":
            return tools_k8s.restart_pod_tool(db, incident_id, args.get("pod_name"), args.get("namespace"), agent_name)
        elif tool_name == "rollback_deployment":
            return tools_k8s.rollback_deployment_tool(db, incident_id, args.get("deployment_name"), args.get("namespace"), agent_name)
        elif tool_name == "scale_deployment":
            return tools_k8s.scale_deployment_tool(db, incident_id, args.get("deployment_name"), args.get("namespace"), args.get("replicas"), agent_name)
        else:
            return {"status": "failed", "error": f"Tool '{tool_name}' not found."}

mcp_server = MCPServer()
