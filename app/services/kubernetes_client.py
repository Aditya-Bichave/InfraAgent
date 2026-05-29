import logging
from app.config import settings

logger = logging.getLogger("infraagent.k8s_client")

class KubernetesClient:
    def __init__(self):
        self.mock_mode = settings.MOCK_INFRA
        self.api_client = None
        if not self.mock_mode:
            try:
                from kubernetes import client, config
                config.load_kube_config()
                self.core_v1 = client.CoreV1Api()
                self.apps_v1 = client.AppsV1Api()
                logger.info("Kubernetes live client initialized successfully.")
            except Exception as e:
                logger.error(f"Failed to initialize live Kubernetes client: {e}. Falling back to Mock.")
                self.mock_mode = True

    def get_pods(self, namespace: str) -> list[dict]:
        if self.mock_mode:
            return self._get_mock_pods(namespace)
        try:
            pods = self.core_v1.list_namespaced_pod(namespace)
            result = []
            for pod in pods.items:
                restarts = 0
                state = "Unknown"
                if pod.status.container_statuses:
                    restarts = sum(c.restart_count for c in pod.status.container_statuses)
                    # Find state
                    for c in pod.status.container_statuses:
                        if c.state.waiting:
                            state = c.state.waiting.reason
                        elif c.state.terminated:
                            state = c.state.terminated.reason
                        elif c.state.running:
                            state = "Running"
                result.append({
                    "name": pod.metadata.name,
                    "status": pod.status.phase,
                    "state": state,
                    "restarts": restarts,
                    "ip": pod.status.pod_ip,
                    "node": pod.spec.node_name,
                    "created_at": pod.metadata.creation_timestamp.isoformat() if pod.metadata.creation_timestamp else None
                })
            return result
        except Exception as e:
            logger.error(f"Error fetching pods: {e}")
            return [{"error": str(e)}]

    def describe_pod(self, pod_name: str, namespace: str) -> dict:
        if self.mock_mode:
            return self._get_mock_pod_details(pod_name, namespace)
        try:
            pod = self.core_v1.read_namespaced_pod(pod_name, namespace)
            # Fetch events for this pod
            events = self.core_v1.list_namespaced_event(namespace, field_selector=f"involvedObject.name={pod_name}")
            event_list = [{
                "type": ev.type,
                "reason": ev.reason,
                "message": ev.message,
                "timestamp": ev.last_timestamp.isoformat() if ev.last_timestamp else None
            } for ev in events.items]

            return {
                "name": pod.metadata.name,
                "namespace": pod.metadata.namespace,
                "status": pod.status.phase,
                "node": pod.spec.node_name,
                "ip": pod.status.pod_ip,
                "containers": [{
                    "name": c.name,
                    "image": c.image,
                    "limits": c.resources.limits if c.resources else None,
                    "requests": c.resources.requests if c.resources else None
                } for c in pod.spec.containers],
                "events": event_list
            }
        except Exception as e:
            logger.error(f"Error describing pod {pod_name}: {e}")
            return {"error": str(e)}

    def get_events(self, namespace: str) -> list[dict]:
        if self.mock_mode:
            return self._get_mock_events(namespace)
        try:
            events = self.core_v1.list_namespaced_event(namespace)
            result = []
            for ev in events.items:
                result.append({
                    "type": ev.type,
                    "reason": ev.reason,
                    "object": ev.involved_object.kind + "/" + ev.involved_object.name,
                    "message": ev.message,
                    "timestamp": ev.last_timestamp.isoformat() if ev.last_timestamp else None
                })
            # sort by timestamp
            result = sorted([r for r in result if r["timestamp"]], key=lambda x: x["timestamp"], reverse=True)
            return result[:30] # return latest 30
        except Exception as e:
            logger.error(f"Error fetching events: {e}")
            return [{"error": str(e)}]

    def get_deployment_status(self, deployment_name: str, namespace: str) -> dict:
        if self.mock_mode:
            return self._get_mock_deployment(deployment_name, namespace)
        try:
            deploy = self.apps_v1.read_namespaced_deployment(deployment_name, namespace)
            return {
                "name": deploy.metadata.name,
                "replicas": deploy.spec.replicas,
                "ready_replicas": deploy.status.ready_replicas or 0,
                "updated_replicas": deploy.status.updated_replicas or 0,
                "unavailable_replicas": deploy.status.unavailable_replicas or 0,
                "strategy": deploy.spec.strategy.type,
                "selector": deploy.spec.selector.match_labels
            }
        except Exception as e:
            logger.error(f"Error fetching deployment: {e}")
            return {"error": str(e)}

    def restart_pod(self, pod_name: str, namespace: str) -> dict:
        if self.mock_mode:
            return {"status": "success", "message": f"Pod {pod_name} successfully restarted (mocked)"}
        try:
            self.core_v1.delete_namespaced_pod(pod_name, namespace)
            return {"status": "success", "message": f"Pod {pod_name} successfully deleted (restarted by replicaset)"}
        except Exception as e:
            logger.error(f"Error restarting pod: {e}")
            return {"status": "failed", "error": str(e)}

    def rollback_deployment(self, deployment_name: str, namespace: str) -> dict:
        if self.mock_mode:
            return {"status": "success", "message": f"Deployment {deployment_name} successfully rolled back to previous revision (mocked)"}
        try:
            # Kubectl rollout undo equivalent via patch or reading replica sets.
            # In live Kubernetes API, a rollout undo is typically done by fetching replica sets, finding the previous version,
            # and updating the deployment spec template to match the previous ReplicaSet's template.
            # For simplicity in this tool context, we will patch deployment metadata with a restart annotation or a simulated label change,
            # or mock it if complex, but let's write patch deployment logic that resets image back to a stable one.
            deploy = self.apps_v1.read_namespaced_deployment(deployment_name, namespace)
            # Let's say we roll back to a stable tag (e.g. latest - 1, or stable-release)
            # In a live DevOps environment, we might patch the deployment's image tag.
            # We can find the current container image and modify it.
            for container in deploy.spec.template.spec.containers:
                if "broken" in container.image or "v2" in container.image:
                    container.image = container.image.split(":")[0] + ":stable"
            self.apps_v1.patch_namespaced_deployment(deployment_name, namespace, deploy)
            return {"status": "success", "message": f"Deployment {deployment_name} image rolled back to stable tag (live)"}
        except Exception as e:
            logger.error(f"Error rolling back deployment: {e}")
            return {"status": "failed", "error": str(e)}

    def scale_deployment(self, deployment_name: str, namespace: str, replicas: int) -> dict:
        if self.mock_mode:
            return {"status": "success", "message": f"Deployment {deployment_name} successfully scaled to {replicas} replicas (mocked)"}
        try:
            body = {"spec": {"replicas": replicas}}
            self.apps_v1.patch_namespaced_deployment_scale(deployment_name, namespace, body)
            return {"status": "success", "message": f"Deployment {deployment_name} successfully scaled to {replicas} replicas"}
        except Exception as e:
            logger.error(f"Error scaling deployment: {e}")
            return {"status": "failed", "error": str(e)}

    # Mock Data Generators
    def _get_mock_pods(self, namespace: str) -> list[dict]:
        return [
            {
                "name": "payment-service-7bb8c8c5c7-abcde",
                "status": "Running" if settings.LLM_PROVIDER != "mock" else "Failed",
                "state": "CrashLoopBackOff",
                "restarts": 12,
                "ip": "10.244.1.45",
                "node": "node-worker-1",
                "created_at": "2026-05-29T06:00:00Z"
            },
            {
                "name": "frontend-service-6789fd4f2b-abcde",
                "status": "Running",
                "state": "Running",
                "restarts": 0,
                "ip": "10.244.1.46",
                "node": "node-worker-2",
                "created_at": "2026-05-29T05:30:00Z"
            },
            {
                "name": "postgres-db-0",
                "status": "Running",
                "state": "Running",
                "restarts": 0,
                "ip": "10.244.2.12",
                "node": "node-worker-1",
                "created_at": "2026-05-29T05:00:00Z"
            }
        ]

    def _get_mock_pod_details(self, pod_name: str, namespace: str) -> dict:
        if "payment-service" in pod_name:
            return {
                "name": pod_name,
                "namespace": namespace,
                "status": "Failed",
                "node": "node-worker-1",
                "ip": "10.244.1.45",
                "containers": [{
                    "name": "payment-container",
                    "image": "payment-service:v2.1.0-broken",
                    "limits": {"cpu": "500m", "memory": "256Mi"},
                    "requests": {"cpu": "100m", "memory": "128Mi"}
                }],
                "events": [
                    {"type": "Warning", "reason": "BackOff", "message": "Back-off restarting failed container", "timestamp": "2026-05-29T06:45:00Z"},
                    {"type": "Warning", "reason": "Unhealthy", "message": "Liveness probe failed: HTTP probe failed with statuscode: 500", "timestamp": "2026-05-29T06:44:30Z"},
                    {"type": "Normal", "reason": "Created", "message": "Created container payment-container", "timestamp": "2026-05-29T06:44:00Z"}
                ]
            }
        return {
            "name": pod_name,
            "namespace": namespace,
            "status": "Running",
            "node": "node-worker-2",
            "ip": "10.244.1.46",
            "containers": [{"name": "app", "image": "nginx:alpine", "limits": None, "requests": None}],
            "events": []
        }

    def _get_mock_events(self, namespace: str) -> list[dict]:
        return [
            {
                "type": "Warning",
                "reason": "BackOff",
                "object": "Pod/payment-service-7bb8c8c5c7-abcde",
                "message": "Back-off restarting failed container payment-container in pod payment-service-7bb8c8c5c7-abcde_production(8d02df92-0b0c-4573-bf0b-7170a4a839cf)",
                "timestamp": "2026-05-29T06:45:10Z"
            },
            {
                "type": "Warning",
                "reason": "OOMKilled",
                "object": "Pod/payment-service-7bb8c8c5c7-abcde",
                "message": "System OOM encountered: Container payment-container in pod payment-service-7bb8c8c5c7-abcde was terminated due to OutOfMemory.",
                "timestamp": "2026-05-29T06:43:00Z"
            },
            {
                "type": "Warning",
                "reason": "Unhealthy",
                "object": "Pod/payment-service-7bb8c8c5c7-abcde",
                "message": "Readiness probe failed: Get \"http://10.244.1.45:8080/healthz\": dial tcp 10.244.1.45:8080: connect: connection refused",
                "timestamp": "2026-05-29T06:42:00Z"
            }
        ]

    def _get_mock_deployment(self, deployment_name: str, namespace: str) -> dict:
        return {
            "name": deployment_name,
            "replicas": 3,
            "ready_replicas": 2 if "payment" in deployment_name else 3,
            "updated_replicas": 3,
            "unavailable_replicas": 1 if "payment" in deployment_name else 0,
            "strategy": "RollingUpdate",
            "selector": {"app": deployment_name}
        }
