import logging
from app.config import settings

logger = logging.getLogger("infraagent.log_client")

class LogClient:
    def __init__(self, k8s_client=None):
        self.mock_mode = settings.MOCK_INFRA
        self.k8s_client = k8s_client

    def fetch_logs(self, pod_name: str, namespace: str, tail_lines: int = 100, symptom: str = "") -> str:
        if self.mock_mode:
            return self._get_mock_logs(pod_name, symptom)
        
        try:
            if not self.k8s_client:
                from app.services.kubernetes_client import KubernetesClient
                self.k8s_client = KubernetesClient()
            
            # Use real Kubernetes API client to read pod logs
            logs = self.k8s_client.core_v1.read_namespaced_pod_log(
                name=pod_name,
                namespace=namespace,
                tail_lines=tail_lines
            )
            return logs
        except Exception as e:
            logger.error(f"Error fetching logs from pod {pod_name} in {namespace}: {e}. Falling back to mock logs.")
            return self._get_mock_logs(pod_name, symptom)

    def _get_mock_logs(self, pod_name: str, symptom: str = "") -> str:
        symptom_lower = symptom.lower()
        
        if "payment" in pod_name:
            if "oom" in symptom_lower or "limit" in symptom_lower:
                return (
                    "2026-05-29T06:40:01.234Z [INFO] PaymentService Application started successfully.\n"
                    "2026-05-29T06:40:02.890Z [DEBUG] Pre-loading payment gateway configuration...\n"
                    "2026-05-29T06:40:05.112Z [INFO] Connected to Database host postgres-db-0.production.svc.cluster.local\n"
                    "2026-05-29T06:41:10.567Z [INFO] Processing payment request transaction_id=tx_99881\n"
                    "2026-05-29T06:42:15.892Z [INFO] Processing batch reports - starting garbage collection...\n"
                    "2026-05-29T06:42:30.901Z [WARNING] Heap memory usage is high: 92% (235MB of 256MB allocated)\n"
                    "2026-05-29T06:42:45.300Z [INFO] Processing payment request transaction_id=tx_99882\n"
                    "2026-05-29T06:43:00.010Z [FATAL] java.lang.OutOfMemoryError: Java heap space. Exiting...\n"
                    "2026-05-29T06:43:00.015Z [INFO] Thread Dump: main priority=5 id=1 state=RUNNABLE\n"
                    "Killed\n"
                )
            elif "crashloop" in symptom_lower or "variable" in symptom_lower or "config" in symptom_lower:
                return (
                    "2026-05-29T06:44:00.123Z [INFO] Initializing PaymentService Application...\n"
                    "2026-05-29T06:44:00.345Z [DEBUG] Loading Environment Variables...\n"
                    "2026-05-29T06:44:00.567Z [FATAL] ConfigurationException: Required environment variable DATABASE_URL is missing!\n"
                    "2026-05-29T06:44:00.568Z [FATAL] Stacktrace:\n"
                    "    at com.infraagent.payment.Config.load(Config.java:42)\n"
                    "    at com.infraagent.payment.Application.main(Application.java:15)\n"
                    "2026-05-29T06:44:00.789Z [INFO] Shutting down application context...\n"
                    "Process terminated with exit code 1\n"
                )
            elif "500" in symptom_lower or "database" in symptom_lower or "connection" in symptom_lower:
                return (
                    "2026-05-29T06:41:00.123Z [INFO] API Endpoint /pay invoked.\n"
                    "2026-05-29T06:41:02.124Z [WARNING] Database connection pool failed to acquire a connection in 2000ms.\n"
                    "2026-05-29T06:41:04.125Z [ERROR] ConnectionError: failed to connect to postgres-db-0.production.svc.cluster.local:5432\n"
                    "    at org.postgresql.Driver.connect(Driver.java:231)\n"
                    "    at HikariPool.getConnection(HikariPool.java:182)\n"
                    "2026-05-29T06:41:04.128Z [ERROR] InternalServerError: Database offline. Returning HTTP 500.\n"
                    "2026-05-29T06:41:05.500Z [INFO] API Endpoint /pay returning HTTP 500\n"
                )
            elif "latency" in symptom_lower or "slow" in symptom_lower:
                return (
                    "2026-05-29T06:42:00.001Z [INFO] API Endpoint /pay invoked.\n"
                    "2026-05-29T06:42:00.005Z [DEBUG] Initiating verification call to inventory-service...\n"
                    "2026-05-29T06:42:02.506Z [WARNING] Request to http://inventory-service.production.svc.cluster.local/inventory/check timed out after 2500ms!\n"
                    "2026-05-29T06:42:02.510Z [ERROR] TimeoutException: Read timeout from inventory-service.\n"
                    "2026-05-29T06:42:02.515Z [INFO] Retrying transaction check to inventory-service...\n"
                    "2026-05-29T06:42:05.016Z [ERROR] TimeoutException: Read timeout from inventory-service. Returning fallback status.\n"
                    "2026-05-29T06:42:05.020Z [INFO] API Endpoint /pay completed in 5020ms. Returning HTTP 200 (fallback degraded).\n"
                )
            else:
                return (
                    "2026-05-29T06:40:00.000Z [INFO] App initialized.\n"
                    "2026-05-29T06:40:02.000Z [INFO] Listening on port 8080...\n"
                    "2026-05-29T06:40:15.000Z [DEBUG] Healthcheck ping succeeded.\n"
                )
        return (
            "2026-05-29T06:30:00Z [INFO] Server started.\n"
            "2026-05-29T06:35:00Z [INFO] Metrics exported successfully.\n"
            "2026-05-29T06:40:00Z [INFO] Health status: OK.\n"
        )
