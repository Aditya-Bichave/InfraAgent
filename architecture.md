# InfraAgent Architecture & System Design

This document details the software architecture, agent topology, and safety mechanisms of **InfraAgent**, a multi-agent AI DevOps diagnostic system designed for Kubernetes and Prometheus monitoring.

## System Overview

```
          ┌────────────────────┐
          │  Alert / User CLI   │
          └─────────┬──────────┘
                    ↓
          ┌────────────────────┐
          │   Triage Agent      │
          └─────────┬──────────┘
                    ↓
     ┌──────────────┼──────────────┐
     ↓              ↓              ↓
┌───────────┐ ┌────────────┐ ┌─────────────┐
│ K8s Agent │ │ Metrics AI │ │ Logs Agent  │
└─────┬─────┘ └─────┬──────┘ └──────┬──────┘
      ↓             ↓               ↓
      └─────────────┼───────────────┘
                    ↓
          ┌────────────────────┐
          │ Root Cause Agent    │
          └─────────┬──────────┘
                    ↓
          ┌────────────────────┐
          │ Remediation Agent   │
          └─────────┬──────────┘
                    ↓
          ┌────────────────────┐
          │ Human Approval Gate │
          └─────────┬──────────┘
                    ↓
          ┌────────────────────┐
          │ MCP Tool Execution  │
          └─────────┬──────────┘
                    ↓
          ┌────────────────────┐
          │ Incident Report     │
          └────────────────────┘
```

The system separates concerns into a multi-agent coordination layer (orchestrated sequentially via a state-machine), an observability & cluster abstraction client layer, and a security tool gate enforcing Model Context Protocol (MCP) and Human-in-the-Loop validation.

---

## 1. Multi-Agent Reasoning Engine

Each SRE agent is simulated with a specialized role, system goal, and backstory. When an incident is injected:
1. **Triage Agent:** Analyzes raw symptoms, scopes target namespace/service limits, and designs a diagnostic task checklist.
2. **Kubernetes Inspector Agent:** Queries pods, deployment states, and events inside the scoped namespace using K8s tool bindings.
3. **Metrics Correlation Agent:** Executes PromQL queries (CPU, Memory, error rates, latencies) over a 15-minute timeline around the event timestamp.
4. **Log Forensics Agent:** Pulls the last 100 log lines from the container and extracts stack traces, exit codes, and application errors.
5. **Root Cause Analysis Agent:** Synthesizes observations from all agents, formulates supporting causal evidence, scores confidence, and outlines alternative hypotheses.
6. **Remediation Agent:** Generates recovery commands, classifies risk profiles (Low, Medium, High), and sets approval flags for mutation tasks.

---

## 2. MCP Safety & RBAC Gateways

To protect clusters, InfraAgent enforces strict boundaries around tool invocation:

- **Namespace Restriction:** Commands targeting namespaces outside `ALLOWED_NAMESPACES` are immediately blocked.
- **Command Injection Guard:** RegEx validator blocks shell operators (`;`, `&`, `|`, `` ` ``, `$()`, `>`, `<`) in parameters.
- **Permission Tiers:**
  - **Read-Only Tools:** (`get_pods`, `describe_pod`, `get_events`, `query_prometheus`, `fetch_logs`) execute automatically.
  - **Mutation Tools:** (`restart_pod`, `rollback_deployment`, `scale_deployment`) require user signature authorization.
- **Audit Logging:** Every tool call, whether allowed, rejected, or failed, commits a row to the SQLite database tracking timestamp, executor agent, risk tier, arguments, and outcome status.

---

## 3. Database Schema

A local SQLite database stores findings, status logs, and audit trails.

```
+------------------+       1:N       +------------------+
|    incidents     |---------------->|  agent_findings  |
+------------------+                 +------------------+
| id (PK)          |                 | id (PK)          |
| service          |                 | incident_id (FK) |
| namespace        |                 | agent_name       |
| severity         |                 | finding_type     |
| symptom          |                 | summary          |
| status           |                 | raw_data         |
| final_report     |                 +------------------+
| created_at       |
| updated_at       |       1:N       +---------------------+
+------------------+---------------->| recommended_actions |
        |                            +---------------------+
        |                            | id (PK)             |
        |                            | incident_id (FK)    |
        |                            | action_type         |
        |                            | command             |
        | 1:N                        | reason              |
        v                            | risk_level          |
+------------------+                 | requires_approval   |
|    audit_logs    |                 | approval_status     |
+------------------+                 | executed_at         |
| id (PK)          |                 +---------------------+
| incident_id (FK) |
| agent_name       |
| tool_name        |
| input            |
| output           |
| risk_level       |
| status           |
| timestamp        |
+------------------+
```
