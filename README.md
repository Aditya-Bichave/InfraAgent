# InfraAgent — Multi-Agent AI DevOps Diagnostic System

InfraAgent is an AI-powered SRE and DevOps diagnostic assistant designed to analyze, explain, and remediate infrastructure incidents in Kubernetes environments. 

The system utilizes specialized AI agents working within a structured state machine workflow to automate read-only telemetry queries and logs forensics, while enforcing Human-in-the-Loop (HITL) authorization gates for Kubernetes cluster mutations.

## Core Capabilities

- **State Machine Workflow:** Built on LangGraph to orchestrate triage, resource inspection, logs forensics, Prometheus queries, root-cause synthesis, and remediation.
- **Model Context Protocol (MCP):** Safe, sandboxed tool bindings that expose read-only and write actions to LLM agents.
- **Dual-Mode Architecture:** Can execute against mock cluster telemetry data (default, out-of-the-box demo) or actual Kubernetes environments by simply toggling environment flags.
- **Human-in-the-Loop (HITL) Gateways:** Enforces explicit manual confirmation for critical mutations (restarts, undo rollouts, scaling) before execution.
- **Detailed SRE Reporting:** Generates clean, automated Markdown incident reports containing timelines, root-cause analyses, confidence indexes, and audit logs.
- **Premium Web Dashboard:** Features a glassmorphic dashboard showcasing real-time incident states, metric trends, application logs, and approval modules.

---

## Getting Started

### 1. Installation & Environment Setup

InfraAgent is designed to run on Python 3.10+. Setup the project local virtual environment using the fast `uv` package manager:

```bash
# Clone the repository and enter the directory
cd InfraAgent

# Create and sync virtual environment
uv venv
uv pip install -r requirements.txt
```

### 2. Running the FastAPI Server

To launch the backend API and host the premium Web Dashboard:

```bash
.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```
Once started, the system will initialize a local SQLite database (`infraagent.db`) and expose:
- **FastAPI API Spec:** `http://127.0.0.1:8000/docs`
- **Dashboard UI:** `http://127.0.0.1:8000/`

---

## System Workflows & Usage

### Web Dashboard
Open `http://127.0.0.1:8000/` in your browser. You can click on the buttons at the bottom to trigger demo scenarios, monitor metrics charts and logs in real-time, and approve/reject recommended mutations.

### SRE Failure Injection Script
To simulate infrastructure failures from the command line, run the script:

```bash
.venv\Scripts\python.exe demo/failure_injection.py
```
This triggers a choice of 5 failure scenarios:
1. **CrashLoopBackOff:** Missing DATABASE_URL environment configuration.
2. **OOMKilled:** Heap memory threshold exceeded on container.
3. **High HTTP 500:** Connection timeout to postgres-db.
4. **Failed Rollout:** New deployment version fails readiness probes.
5. **High Latency:** Downstream inventory service timeouts.

### Command Line Interface (CLI)
You can also run diagnostics and approve remediation directly through the terminal:

```bash
# Trigger diagnosis on a service
.venv\Scripts\python.exe infraagent.py diagnose --service payment-service --symptom "CrashLoopBackOff"

# List all incidents recorded
.venv\Scripts\python.exe infraagent.py list

# View audit trails of executed commands
.venv\Scripts\python.exe infraagent.py audit
```

---

## Project Structure

```
infraagent/
├── app/
│   ├── main.py                     # FastAPI application entrypoint
│   ├── config.py                   # Environment & settings configurations
│   ├── api/
│   │   ├── routes_diagnosis.py     # Endpoint for diagnostics & listing
│   │   └── routes_approval.py      # Endpoints for action approvals & execution
│   ├── agents/
│   │   ├── base.py                 # Core agent base with LLM mock & clients
│   │   ├── triage_agent.py         # Formulates plan & scopes symptoms
│   │   ├── k8s_inspector_agent.py  # Gathers pod event data
│   │   ├── metrics_agent.py        # Gathers Prometheus metric data
│   │   ├── log_analysis_agent.py   # Diagnoses stack traces & logs
│   │   ├── root_cause_agent.py     # Synthesizes root causes & confidence
│   │   └── remediation_agent.py    # Formulates remediation plans
│   ├── graph/
│   │   ├── state.py                # LangGraph state interface
│   │   └── workflow.py             # Sequential graph state machine runner
│   ├── mcp/
│   │   ├── server.py               # Exposes tool registers
│   │   ├── tools_k8s.py            # Kubernetes tool logic with HITL guards
│   │   ├── tools_prometheus.py     # Prometheus tool queries
│   │   └── safety.py               # Shell safety & namespace checks
│   ├── services/
│   │   ├── kubernetes_client.py    # Dual mode (Mock/Live) K8s SDK client
│   │   ├── prometheus_client.py    # Dual mode (Mock/Live) PromQL fetcher
│   │   ├── log_client.py           # Dual mode (Mock/Live) log retriever
│   │   └── report_generator.py     # Compiles Markdown incident post-mortems
│   └── db/
│       ├── database.py             # SQLAlchemy configuration
│       └── models.py               # Database schemas (SQLite)
├── demo/
│   ├── k8s-manifests/              # Kubernetes YAML files for demo microservices
│   └── failure_injection.py        # Test execution scenario injector script
├── web/                            # Premium dark-mode SRE UI dashboard
│   ├── index.html
│   ├── style.css
│   └── app.js
├── tests/                          # Automated Pytest suite
│   ├── test_agents.py
│   ├── test_workflow.py
│   └── test_api.py
├── infraagent.py                   # SRE Interactive CLI tool
├── requirements.txt                # Package dependencies
└── architecture.md                 # System diagrams and topology
```

---

## Technical Architecture & Safety

Details on agent reasoning, database relationships, and safety boundaries are documented in the [architecture.md](file:///c:/Aditya/Projects/Python/InfraAgent/architecture.md) file.
