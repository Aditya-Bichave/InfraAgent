import logging
from sqlalchemy.orm import Session
from app.services.prometheus_client import PrometheusClient
from app.utils.audit import log_tool_call

logger = logging.getLogger("infraagent.mcp.prometheus")
prom_client = PrometheusClient()

def query_prometheus_tool(db: Session, incident_id: str, query: str, time_window: str = "5m", agent_name: str = "Metrics Agent") -> dict:
    try:
        metrics = prom_client.query(query, time_window)
        log_tool_call(db, incident_id, agent_name, "query_prometheus", {"query": query, "time_window": time_window}, metrics, "read-only", "success")
        return {"status": "success", "data": metrics}
    except Exception as e:
        log_tool_call(db, incident_id, agent_name, "query_prometheus", {"query": query, "time_window": time_window}, str(e), "read-only", "failed")
        return {"status": "failed", "error": str(e)}
