from typing import TypedDict, List, Dict, Any

class IncidentState(TypedDict):
    incident_id: str
    service: str
    namespace: str
    severity: str
    symptom: str  # Initial raw symptom

    triage: Dict[str, Any]
    k8s_findings: Dict[str, Any]
    metrics_findings: Dict[str, Any]
    logs_findings: Dict[str, Any]
    root_cause: Dict[str, Any]
    recommended_actions: List[Dict[str, Any]]
    
    requires_approval: bool
    final_report: str
