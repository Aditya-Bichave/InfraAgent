import logging
import time
import random
from app.config import settings

logger = logging.getLogger("infraagent.prometheus_client")

class PrometheusClient:
    def __init__(self):
        self.mock_mode = settings.MOCK_INFRA
        self.prometheus_url = os_url = settings.DATABASE_URL # or default prometheus URL
        # Real Prometheus would use requests to http://prometheus-server.monitoring.svc.cluster.local/api/v1/query
        self.endpoint = "http://prometheus-k8s.monitoring.svc.cluster.local:9090/api/v1"

    def query(self, query: str, time_window: str = "5m") -> dict:
        if self.mock_mode:
            return self._get_mock_metrics(query)
        
        try:
            import requests
            url = f"{self.endpoint}/query"
            # Query over a range or single point depending on requirements.
            # Usually vector queries at current timestamp:
            response = requests.get(url, params={"query": query}, timeout=5)
            if response.status_code == 200:
                return response.json()
            else:
                logger.error(f"Prometheus HTTP error {response.status_code}: {response.text}")
                return {"status": "error", "error": f"HTTP status {response.status_code}"}
        except Exception as e:
            logger.error(f"Error querying Prometheus: {e}. Falling back to Mock.")
            return self._get_mock_metrics(query)

    def _get_mock_metrics(self, query: str) -> dict:
        # Match Prometheus query signatures and generate realistic responses
        query_lower = query.lower()
        now = time.time()
        
        result_type = "vector"
        metric_data = []

        if "memory" in query_lower:
            # Memory usage: return 245MB for payment service, limit is 256MB (95% usage!)
            metric_data = [{
                "metric": {
                    "container": "payment-container",
                    "pod": "payment-service-7bb8c8c5c7-abcde",
                    "namespace": "production",
                    "__name__": "container_memory_usage_bytes"
                },
                "value": [now, "256801280"]  # ~245MiB
            }, {
                "metric": {
                    "container": "frontend-container",
                    "pod": "frontend-service-6789fd4f2b-abcde",
                    "namespace": "production",
                    "__name__": "container_memory_usage_bytes"
                },
                "value": [now, "67108864"]   # ~64MiB
            }]
        elif "cpu" in query_lower:
            # CPU usage in seconds
            metric_data = [{
                "metric": {
                    "container": "payment-container",
                    "pod": "payment-service-7bb8c8c5c7-abcde",
                    "namespace": "production",
                    "__name__": "container_cpu_usage_seconds_total"
                },
                "value": [now, "0.45"] # ~45% CPU core
            }, {
                "metric": {
                    "container": "frontend-container",
                    "pod": "frontend-service-6789fd4f2b-abcde",
                    "namespace": "production",
                    "__name__": "container_cpu_usage_seconds_total"
                },
                "value": [now, "0.12"] # ~12% CPU core
            }]
        elif "restarts" in query_lower or "status_restarts" in query_lower:
            # Restart count metric
            metric_data = [{
                "metric": {
                    "container": "payment-container",
                    "pod": "payment-service-7bb8c8c5c7-abcde",
                    "namespace": "production",
                    "__name__": "kube_pod_container_status_restarts_total"
                },
                "value": [now, "12"]
            }]
        elif "status=~\"5..\"" in query_lower or "5xx" in query_lower or "status_code" in query_lower:
            # HTTP 5xx error rate
            metric_data = [{
                "metric": {
                    "service": "payment-service",
                    "namespace": "production",
                    "method": "POST",
                    "path": "/pay",
                    "status": "500"
                },
                "value": [now, "42.5"]  # 42.5 errors per second
            }]
        elif "latency" in query_lower or "duration_seconds" in query_lower:
            # HTTP latency (histogram quantile 95)
            metric_data = [{
                "metric": {
                    "service": "payment-service",
                    "namespace": "production",
                    "__name__": "http_request_duration_seconds"
                },
                "value": [now, "2.45"]  # 2.45 seconds p95 latency
            }]
        else:
            # Fallback generic query result
            metric_data = [{
                "metric": {
                    "query": query[:20]
                },
                "value": [now, str(random.randint(10, 100))]
            }]

        return {
            "status": "success",
            "data": {
                "resultType": result_type,
                "result": metric_data
            }
        }
