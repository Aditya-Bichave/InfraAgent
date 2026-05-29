import json
import logging
import requests
from app.config import settings

logger = logging.getLogger("infraagent.agents.base")

class BaseAgent:
    def __init__(self, name: str, role: str, goal: str, backstory: str):
        self.name = name
        self.role = role
        self.goal = goal
        self.backstory = backstory
        self.provider = settings.LLM_PROVIDER.lower()

    def execute_llm(self, prompt: str, system_prompt: str = None) -> str:
        if self.provider == "mock":
            return self._mock_reasoning(prompt)
            
        system = system_prompt or f"You are {self.name}, {self.role}. Goal: {self.goal}. Backstory: {self.backstory}"
        
        if self.provider == "openai":
            if not settings.OPENAI_API_KEY:
                logger.warning("OpenAI API key missing. Falling back to rule-based mock engine.")
                return self._mock_reasoning(prompt)
            try:
                headers = {
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {settings.OPENAI_API_KEY}"
                }
                payload = {
                    "model": "gpt-4o-mini",
                    "messages": [
                        {"role": "system", "content": system},
                        {"role": "user", "content": prompt}
                    ],
                    "temperature": 0.2
                }
                r = requests.post("https://api.openai.com/v1/chat/completypes", json=payload, headers=headers, timeout=15)
                if r.status_code == 200:
                    return r.json()["choices"][0]["message"]["content"]
                else:
                    logger.error(f"OpenAI API failed ({r.status_code}): {r.text}")
                    return self._mock_reasoning(prompt)
            except Exception as e:
                logger.error(f"OpenAI execution error: {e}")
                return self._mock_reasoning(prompt)
                
        elif self.provider == "gemini":
            if not settings.GEMINI_API_KEY:
                logger.warning("Gemini API key missing. Falling back to rule-based mock engine.")
                return self._mock_reasoning(prompt)
            try:
                # Use standard Gemini Developer API endpoint
                headers = {
                    "Content-Type": "application/json"
                }
                url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={settings.GEMINI_API_KEY}"
                payload = {
                    "contents": [{
                        "parts": [
                            {"text": f"System prompt: {system}\n\nUser prompt: {prompt}"}
                        ]
                    }],
                    "generationConfig": {
                        "temperature": 0.2
                    }
                }
                r = requests.post(url, json=payload, headers=headers, timeout=15)
                if r.status_code == 200:
                    res_json = r.json()
                    return res_json["candidates"][0]["content"]["parts"][0]["text"]
                else:
                    logger.error(f"Gemini API failed ({r.status_code}): {r.text}")
                    return self._mock_reasoning(prompt)
            except Exception as e:
                logger.error(f"Gemini execution error: {e}")
                return self._mock_reasoning(prompt)
                
        return self._mock_reasoning(prompt)

    def _mock_reasoning(self, prompt: str) -> str:
        # Check scenario keywords in prompt to return realistic diagnostic reasoning
        prompt_lower = prompt.lower()
        
        # Scenario detection
        if "crashloop" in prompt_lower or "database_url" in prompt_lower or "missing env" in prompt_lower or "configurationexception" in prompt_lower:
            return self._generate_crashloop_mock()
        elif "oom" in prompt_lower or "memory" in prompt_lower:
            return self._generate_oom_mock()
        elif "500" in prompt_lower or "db" in prompt_lower or "database connection" in prompt_lower:
            return self._generate_500_mock()
        elif "rollout" in prompt_lower or "broken image" in prompt_lower or "deployment" in prompt_lower:
            return self._generate_rollout_mock()
        elif "latency" in prompt_lower or "slow" in prompt_lower or "timeout" in prompt_lower:
            return self._generate_latency_mock()
            
        # Default fallback diagnostic text
        return json.dumps({
            "agent": self.name,
            "analysis": "Generic incident triage complete. Found nominal workload metrics but minor events are being investigated.",
            "status": "success",
            "findings": "Workload is running, no critical restarts, logs indicate normal heartbeat requests."
        })

    def _generate_oom_mock(self) -> str:
        if self.name == "Triage Agent":
            return json.dumps({
                "symptoms": ["OutOfMemoryError", "Container OOMKilled", "Memory Spike"],
                "plan": ["Fetch payment-service pods", "Describe payment-service pod events", "Query Prometheus for memory usage", "Scan payment-service logs for memory errors"],
                "target_service": "payment-service",
                "severity": "critical"
            })
        elif self.name == "Kubernetes Inspector":
            return json.dumps({
                "pod_name": "payment-service-7bb8c8c5c7-abcde",
                "pod_status": "Failed",
                "state": "OOMKilled",
                "restarts": 4,
                "oom_killed_detected": True,
                "limits": {"memory": "256Mi", "cpu": "500m"},
                "events_summary": "Warning event: Container payment-container was terminated due to OutOfMemory."
            })
        elif self.name == "Metrics Agent":
            return json.dumps({
                "memory_trend": "Memory consumption increased steadily from 120MiB to 256MiB limit within 15 minutes before crashing.",
                "max_usage_bytes": 256801280,
                "percentage_limit": 100.3,
                "cpu_usage": "Normal (average 0.15 cores)"
            })
        elif self.name == "Log Forensics Analyst":
            return json.dumps({
                "oom_indicators": True,
                "critical_error": "java.lang.OutOfMemoryError: Java heap space",
                "findings_summary": "Application hit OutOfMemoryError during heap allocation, followed immediately by container exit (SIGKILL)."
            })
        elif self.name == "Root Cause Agent":
            return json.dumps({
                "root_cause": "Container memory limit too low causing repeated OOMKilled restarts",
                "confidence": 0.95,
                "evidence": [
                    "Kubernetes pod status shows OOMKilled (Exit Code 137)",
                    "Prometheus metrics prove memory usage reached 100% limit of 256MiB",
                    "Logs show java.lang.OutOfMemoryError immediately preceding termination"
                ],
                "alternative_hypotheses": ["Memory leak in batch report generation scheduler"],
                "remediation_suggestion": "Increase payment-service memory limit from 256Mi to 512Mi in production deployment."
            })
        elif self.name == "Remediation Agent":
            return json.dumps({
                "actions": [
                    {
                        "action_type": "scale_deployment",
                        "risk_level": "medium",
                        "requires_approval": True,
                        "command": "kubectl scale deployment payment-service --replicas=3 -n production",
                        "reason": "Ensure high availability and disperse load to other running instances."
                    },
                    {
                        "action_type": "restart_pod",
                        "risk_level": "medium",
                        "requires_approval": True,
                        "command": "kubectl delete pod payment-service-7bb8c8c5c7-abcde -n production",
                        "reason": "Temporarily clear memory state and let replica set spawn a clean pod."
                    }
                ]
            })
        return "{}"

    def _generate_crashloop_mock(self) -> str:
        if self.name == "Triage Agent":
            return json.dumps({
                "symptoms": ["CrashLoopBackOff", "Application Crash", "Exit Code 1"],
                "plan": ["Query pod listing", "Describe pod events", "Fetch application initialization logs"],
                "target_service": "payment-service",
                "severity": "critical"
            })
        elif self.name == "Kubernetes Inspector":
            return json.dumps({
                "pod_name": "payment-service-7bb8c8c5c7-abcde",
                "pod_status": "Failed",
                "state": "CrashLoopBackOff",
                "restarts": 12,
                "oom_killed_detected": False,
                "limits": {"memory": "256Mi", "cpu": "500m"},
                "events_summary": "Warning BackOff: Back-off restarting failed container payment-container."
            })
        elif self.name == "Metrics Agent":
            return json.dumps({
                "memory_trend": "Nominal flat memory line (~12MiB) due to container failing instantly at boot.",
                "max_usage_bytes": 12582912,
                "percentage_limit": 4.9,
                "cpu_usage": "Minimal (0.01 cores)"
            })
        elif self.name == "Log Forensics Analyst":
            return json.dumps({
                "oom_indicators": False,
                "critical_error": "ConfigurationException: Required environment variable DATABASE_URL is missing!",
                "findings_summary": "Logs show application startup failure due to a missing DATABASE_URL environment variable."
            })
        elif self.name == "Root Cause Agent":
            return json.dumps({
                "root_cause": "Missing DATABASE_URL configuration causing application boot crash",
                "confidence": 0.98,
                "evidence": [
                    "Pod is in CrashLoopBackOff with 12 restarts",
                    "Logs report ConfigurationException: Required environment variable DATABASE_URL is missing!",
                    "Pod resource limits are healthy (memory usage is negligible)"
                ],
                "alternative_hypotheses": ["ConfigMap mapping failed to deploy"],
                "remediation_suggestion": "Verify and patch DATABASE_URL environment variable reference in the deployment manifest."
            })
        elif self.name == "Remediation Agent":
            return json.dumps({
                "actions": [
                    {
                        "action_type": "rollback_deployment",
                        "risk_level": "high",
                        "requires_approval": True,
                        "command": "kubectl rollout undo deployment/payment-service -n production",
                        "reason": "Revert recent broken configuration release to the previous stable state."
                    }
                ]
            })
        return "{}"

    def _generate_500_mock(self) -> str:
        if self.name == "Triage Agent":
            return json.dumps({
                "symptoms": ["High HTTP 500 error rate", "Database offline"],
                "plan": ["Scan logs for database timeouts", "Check database pod status", "Query Prometheus 5xx rate"],
                "target_service": "payment-service",
                "severity": "critical"
            })
        elif self.name == "Kubernetes Inspector":
            return json.dumps({
                "pod_name": "payment-service-7bb8c8c5c7-abcde",
                "pod_status": "Running",
                "state": "Running",
                "restarts": 0,
                "oom_killed_detected": False,
                "limits": {"memory": "256Mi", "cpu": "500m"},
                "events_summary": "No warning events on payment pods. All pods running."
            })
        elif self.name == "Metrics Agent":
            return json.dumps({
                "memory_trend": "Normal, flat memory (~98MiB).",
                "max_usage_bytes": 102760448,
                "percentage_limit": 38.3,
                "cpu_usage": "Average 0.2 cores",
                "error_rate": "HTTP 5xx rate spiked to 42.5 req/sec"
            })
        elif self.name == "Log Forensics Analyst":
            return json.dumps({
                "oom_indicators": False,
                "critical_error": "ConnectionError: failed to connect to postgres-db-0.production.svc.cluster.local:5432",
                "findings_summary": "Logs show Hikari database connection pool connection timeouts due to postgres server connection refusal."
            })
        elif self.name == "Root Cause Agent":
            return json.dumps({
                "root_cause": "Payment Service unable to reach PostgreSQL database",
                "confidence": 0.89,
                "evidence": [
                    "HTTP 5xx error rate spiked to 42.5 req/sec",
                    "Logs display connection timeouts to postgres-db-0:5432",
                    "Payment pods are healthy, ruling out local CPU/memory issues"
                ],
                "alternative_hypotheses": ["Postgres DB service account token expired", "Incorrect DB credentials"],
                "remediation_suggestion": "Check database pod 'postgres-db-0' status and restore connection."
            })
        elif self.name == "Remediation Agent":
            return json.dumps({
                "actions": [
                    {
                        "action_type": "restart_pod",
                        "risk_level": "medium",
                        "requires_approval": True,
                        "command": "kubectl delete pod postgres-db-0 -n production",
                        "reason": "Restart database pod to clear network locks or stuck transaction locks."
                    }
                ]
            })
        return "{}"

    def _generate_rollout_mock(self) -> str:
        if self.name == "Triage Agent":
            return json.dumps({
                "symptoms": ["Failed deployment rollout", "Stuck rollout"],
                "plan": ["Check deployment rollout status", "Query pod readiness probe events"],
                "target_service": "payment-service",
                "severity": "high"
            })
        elif self.name == "Kubernetes Inspector":
            return json.dumps({
                "pod_name": "payment-service-7bb8c8c5c7-abcde",
                "pod_status": "Unhealthy",
                "state": "Running",
                "restarts": 0,
                "oom_killed_detected": False,
                "limits": {"memory": "256Mi", "cpu": "500m"},
                "events_summary": "Warning Unhealthy: Readiness probe failed. Get http://10.244.1.45:8080/healthz: connection refused"
            })
        elif self.name == "Metrics Agent":
            return json.dumps({
                "memory_trend": "Zero traffic reaching new pods, minimal usage.",
                "max_usage_bytes": 10240000,
                "percentage_limit": 3.8,
                "cpu_usage": "Negligible"
            })
        elif self.name == "Log Forensics Analyst":
            return json.dumps({
                "oom_indicators": False,
                "critical_error": "Readiness probe failed on path /healthz",
                "findings_summary": "New pod container is failing healthcheck probe due to missing /healthz endpoint implementation in v2.1.0."
            })
        elif self.name == "Root Cause Agent":
            return json.dumps({
                "root_cause": "Rollout stuck because new version fails readiness probe",
                "confidence": 0.92,
                "evidence": [
                    "Deployment ready replicas = 2 (expected 3)",
                    "Readiness probe failed: connection refused",
                    "Logs indicate backend HTTP server fails to bind /healthz route on latest image"
                ],
                "alternative_hypotheses": ["Incorrect container port mapping"],
                "remediation_suggestion": "Rollback rollout revision to the previous stable release."
            })
        elif self.name == "Remediation Agent":
            return json.dumps({
                "actions": [
                    {
                        "action_type": "rollback_deployment",
                        "risk_level": "high",
                        "requires_approval": True,
                        "command": "kubectl rollout undo deployment/payment-service -n production",
                        "reason": "Undo recent broken deployment v2.1.0 and restore service traffic to stable release."
                    }
                ]
            })
        return "{}"

    def _generate_latency_mock(self) -> str:
        if self.name == "Triage Agent":
            return json.dumps({
                "symptoms": ["High Latency", "Timeout Exception"],
                "plan": ["Inspect logs for read timeouts", "Query latency quantiles from Prometheus"],
                "target_service": "payment-service",
                "severity": "medium"
            })
        elif self.name == "Kubernetes Inspector":
            return json.dumps({
                "pod_name": "payment-service-7bb8c8c5c7-abcde",
                "pod_status": "Running",
                "state": "Running",
                "restarts": 0,
                "oom_killed_detected": False,
                "limits": {"memory": "256Mi", "cpu": "500m"},
                "events_summary": "All payment pods running and healthy."
            })
        elif self.name == "Metrics Agent":
            return json.dumps({
                "memory_trend": "Normal, flat memory (~105MiB).",
                "max_usage_bytes": 110100480,
                "percentage_limit": 41.0,
                "cpu_usage": "0.15 cores",
                "latency_spikes": "p95 request latency spiked to 2.45 seconds"
            })
        elif self.name == "Log Forensics Analyst":
            return json.dumps({
                "oom_indicators": False,
                "critical_error": "TimeoutException: Read timeout from inventory-service.",
                "findings_summary": "Logs show calls to downstream inventory-service are timing out after 2500ms under load."
            })
        elif self.name == "Root Cause Agent":
            return json.dumps({
                "root_cause": "High latency in downstream inventory-service dependency",
                "confidence": 0.85,
                "evidence": [
                    "Prometheus shows p95 latency spike of 2.45s",
                    "Logs report repeated Read timeout from inventory-service",
                    "Kubernetes resources are not exhausted, pods are healthy"
                ],
                "alternative_hypotheses": ["Network packet loss between namespaces"],
                "remediation_suggestion": "Check downstream inventory-service scale and scaling constraints."
            })
        elif self.name == "Remediation Agent":
            return json.dumps({
                "actions": [
                    {
                        "action_type": "scale_deployment",
                        "risk_level": "medium",
                        "requires_approval": True,
                        "command": "kubectl scale deployment inventory-service --replicas=4 -n production",
                        "reason": "Scale inventory-service to distribute requests and reduce processing backlog."
                    }
                ]
            })
        return "{}"
