// Global App State
let currentIncidentId = null;
let pollInterval = null;
let charts = {};

// DOM Elements
const incidentList = document.getElementById('incidentList');
const noSelectionState = document.getElementById('noSelectionState');
const dashboardContent = document.getElementById('dashboardContent');
const newIncidentBtn = document.getElementById('newIncidentBtn');
const diagModal = document.getElementById('diagModal');
const closeModalBtn = document.getElementById('closeModalBtn');
const diagForm = document.getElementById('diagForm');

// Header Elements
const headerIncidentId = document.getElementById('headerIncidentId');
const headerSeverity = document.getElementById('headerSeverity');
const headerService = document.getElementById('headerService');
const headerNamespace = document.getElementById('headerNamespace');
const headerCreated = document.getElementById('headerCreated');
const headerStatus = document.getElementById('headerStatus');
const statusPulse = document.getElementById('statusPulse');

// Diagnosis findings
const rcTitle = document.getElementById('rcTitle');
const rcConfidenceFill = document.getElementById('rcConfidenceFill');
const rcConfidenceValue = document.getElementById('rcConfidenceValue');
const rcEvidenceList = document.getElementById('rcEvidenceList');
const logConsoleOutput = document.getElementById('logConsoleOutput');
const remediationActions = document.getElementById('remediationActions');
const auditList = document.getElementById('auditList');

// Initialize Dashboard
document.addEventListener('DOMContentLoaded', () => {
    fetchIncidents();
    setInterval(fetchIncidents, 5000); // Poll list every 5s
    setInterval(fetchAuditLogs, 8000); // Poll audit logs every 8s

    // Modal Triggers
    newIncidentBtn.addEventListener('click', () => diagModal.classList.remove('d-none'));
    closeModalBtn.addEventListener('click', () => diagModal.classList.add('d-none'));
    
    // Form Submission
    diagForm.addEventListener('submit', handleNewIncident);
});

// Fetch Incident list
async function fetchIncidents() {
    try {
        const response = await fetch('/api/incidents');
        if (!response.ok) return;
        const incidents = await response.json();
        renderIncidentList(incidents);
    } catch (e) {
        console.error("Error fetching incidents:", e);
    }
}

// Render Incident List in Sidebar
function renderIncidentList(incidents) {
    if (!incidents || incidents.length === 0) {
        incidentList.innerHTML = '<li class="empty-list-msg">No incidents loaded</li>';
        return;
    }

    let html = '';
    incidents.forEach(inc => {
        const activeClass = inc.id === currentIncidentId ? 'active' : '';
        const severityClass = `badge-${inc.severity.toLowerCase()}`;
        html += `
            <li class="incident-item ${activeClass}" onclick="selectIncident('${inc.id}')">
                <div class="incident-item-header">
                    <span class="incident-item-id">${inc.id}</span>
                    <span class="incident-item-badge ${severityClass}">${inc.severity}</span>
                </div>
                <div class="incident-item-service">${inc.service}</div>
                <div class="incident-item-symptom">${inc.symptom}</div>
            </li>
        `;
    });
    incidentList.innerHTML = html;
}

// Select Incident to display
function selectIncident(incidentId) {
    currentIncidentId = incidentId;
    
    // Clear existing poller
    if (pollInterval) clearInterval(pollInterval);
    
    // Update sidebar styling
    const items = incidentList.querySelectorAll('.incident-item');
    items.forEach(item => {
        const idText = item.querySelector('.incident-item-id').textContent;
        if (idText === incidentId) {
            item.classList.add('active');
        } else {
            item.classList.remove('active');
        }
    });

    noSelectionState.classList.add('d-none');
    dashboardContent.classList.remove('d-none');

    // Fetch Details & start Polling
    fetchIncidentDetails();
    pollInterval = setInterval(fetchIncidentDetails, 2500); // fast polling for details
    fetchAuditLogs();
}

// Fetch details for the selected Incident
async function fetchIncidentDetails() {
    if (!currentIncidentId) return;

    try {
        const response = await fetch(`/api/diagnose/${currentIncidentId}`);
        if (!response.ok) {
            clearInterval(pollInterval);
            return;
        }
        const data = await response.json();
        
        // Update header info
        headerIncidentId.textContent = data.incident_id;
        headerStatus.textContent = data.status.toUpperCase();
        
        // Severity class toggle
        headerSeverity.className = 'incident-badge';
        if (data.recommended_actions && data.recommended_actions.length > 0) {
            // we can look up incident fields by reloading incidents if needed, but keep static for header or add to API
        }
        
        // Find matching incident object for header service name
        const incListResp = await fetch('/api/incidents');
        if (incListResp.ok) {
            const list = await incListResp.json();
            const inc = list.find(i => i.id === data.incident_id);
            if (inc) {
                headerService.textContent = inc.service;
                headerNamespace.textContent = inc.namespace;
                headerSeverity.textContent = inc.severity.toUpperCase();
                headerSeverity.classList.add(`badge-${inc.severity.toLowerCase()}`);
                
                const createdDate = new Date(inc.created_at);
                headerCreated.textContent = createdDate.toLocaleTimeString() + " " + createdDate.toLocaleDateString();
            }
        }

        // Set status class for pulse animation
        statusPulse.className = 'pulse-light';
        statusPulse.classList.add(`status-light-${data.status}`);

        // If status is not diagnosing, we can slow down polling
        if (data.status !== 'diagnosing') {
            clearInterval(pollInterval);
            pollInterval = setInterval(fetchIncidentDetails, 10000); // slow down to 10s
        }

        // Render Root Cause & Confidence
        if (data.root_cause) {
            rcTitle.textContent = data.root_cause;
            const pct = Math.round((data.confidence || 0.8) * 100);
            rcConfidenceFill.style.width = `${pct}%`;
            rcConfidenceValue.textContent = `${pct}%`;
        } else {
            rcTitle.textContent = "Agents are running diagnostics checks...";
            rcConfidenceFill.style.width = `0%`;
            rcConfidenceValue.textContent = `0%`;
        }

        // Render Evidence List
        if (data.evidence && data.evidence.length > 0) {
            rcEvidenceList.innerHTML = data.evidence.map(ev => `<li>${ev}</li>`).join('');
        } else {
            rcEvidenceList.innerHTML = '<li>Analyzing Kubernetes telemetry events...</li><li>Scanning pod liveness logs...</li>';
        }

        // Render Log Console
        if (data.logs) {
            logConsoleOutput.textContent = data.logs;
            // Scroll to bottom
            logConsoleOutput.scrollTop = logConsoleOutput.scrollHeight;
        } else {
            logConsoleOutput.textContent = 'Streaming logs...';
        }

        // Render Telemetry Charts
        renderCharts(data);

        // Render Remediation Actions
        renderRemediationActions(data.recommended_actions);

    } catch (e) {
        console.error("Error fetching incident details:", e);
    }
}

// Render Actions in Action Center
function renderRemediationActions(actions) {
    if (!actions || actions.length === 0) {
        remediationActions.innerHTML = '<div class="empty-state-actions">Synthesizing remediation actions...</div>';
        return;
    }

    let html = '';
    actions.forEach(act => {
        const isPending = act.approval_status === 'pending';
        const isExecuted = act.approval_status === 'executed';
        const isApproved = act.approval_status === 'approved';
        const isRejected = act.approval_status === 'rejected';

        let controlHtml = '';
        if (act.requires_approval) {
            if (isPending) {
                controlHtml = `
                    <div class="action-controls">
                        <button class="btn btn-secondary" onclick="approveAction('${act.action_id}', false)">
                            <i class="fa-solid fa-times-circle"></i> Reject
                        </button>
                        <button class="btn btn-primary" onclick="approveAction('${act.action_id}', true)">
                            <i class="fa-solid fa-check-circle"></i> Approve Mutation
                        </button>
                    </div>
                `;
            } else {
                let statusColor = 'var(--text-muted)';
                let icon = 'fa-circle-question';
                if (isExecuted) { statusColor = 'var(--green)'; icon = 'fa-check-double'; }
                if (isApproved) { statusColor = 'var(--blue)'; icon = 'fa-circle-check'; }
                if (isRejected) { statusColor = 'var(--red)'; icon = 'fa-circle-xmark'; }
                
                controlHtml = `
                    <div class="action-controls">
                        <span class="action-status-label" style="color: ${statusColor}">
                            <i class="fa-solid ${icon}"></i> Status: ${act.approval_status.toUpperCase()}
                        </span>
                    </div>
                `;
            }
        } else {
            controlHtml = `
                <div class="action-controls">
                    <span class="action-status-label" style="color: var(--green)">
                        <i class="fa-solid fa-bolt"></i> Auto-Executed
                    </span>
                </div>
            `;
        }

        html += `
            <div class="action-card border-glow-purple">
                <div class="action-card-header">
                    <span class="action-type">${act.action_type.replace('_', ' ').toUpperCase()}</span>
                    <span class="action-risk-badge risk-${act.risk_level}">${act.risk_level} Risk</span>
                </div>
                <div class="action-reason">${act.reason}</div>
                <div class="action-cmd">$ ${act.command}</div>
                ${controlHtml}
            </div>
        `;
    });
    remediationActions.innerHTML = html;
}

// Approve/Reject Action Handler
async function approveAction(actionId, approved) {
    if (!currentIncidentId) return;
    try {
        const response = await fetch(`/api/diagnose/${currentIncidentId}/approve`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ action_id: actionId, approved })
        });
        if (response.ok) {
            fetchIncidentDetails();
            fetchAuditLogs();
        }
    } catch (e) {
        console.error("Error approving action:", e);
    }
}

// Fetch Audit Logs
async function fetchAuditLogs() {
    try {
        const response = await fetch('/api/audit');
        if (!response.ok) return;
        const logs = await response.json();
        renderAuditLogs(logs);
    } catch (e) {
        console.error("Error fetching audit logs:", e);
    }
}

// Render Audit Logs list
function renderAuditLogs(logs) {
    if (!logs || logs.length === 0) {
        auditList.innerHTML = '<li>No audit entries logged.</li>';
        return;
    }
    
    // Filter audit logs for the current incident ID if selected
    const filteredLogs = currentIncidentId ? logs.filter(l => l.incident_id === currentIncidentId) : logs;
    
    if (filteredLogs.length === 0) {
        auditList.innerHTML = '<li>No audit entries for this incident yet.</li>';
        return;
    }

    let html = '';
    filteredLogs.slice(0, 8).forEach(log => {
        const created = new Date(log.timestamp).toLocaleTimeString();
        const statusColorClass = log.status === 'success' ? 'text-success' : 'text-danger';
        html += `
            <li>
                <span class="audit-time">${created}</span> | 
                <span class="audit-agent">${log.agent_name}</span> completed 
                <span class="audit-action">${log.tool_name}</span>: 
                <strong class="${statusColorClass}">${log.status.toUpperCase()}</strong>
            </li>
        `;
    });
    auditList.innerHTML = html;
}

// Render charts using Chart.js
function renderCharts(data) {
    // Check if charts are already initialized
    const memCtx = document.getElementById('memoryChart');
    const resCtx = document.getElementById('resourceChart');
    
    if (!memCtx || !resCtx) return;

    // Destroy existing charts to prevent rendering overlapping canvases
    if (charts.memory) charts.memory.destroy();
    if (charts.resource) charts.resource.destroy();

    const labelTime = [];
    const now = Date.now();
    for (let i = 15; i >= 0; i--) {
        labelTime.push(new Date(now - i * 60000).toLocaleTimeString([], {minute: '2-digit', second:'2-digit'}));
    }

    let memData = [];
    let resData = [];
    let resLabel = 'CPU Core Usage';
    let memLabel = 'Memory Usage (MiB)';

    // Seed mock data depending on diagnosed scenario
    const rootCause = (data.root_cause || '').toLowerCase();
    
    if (rootCause.includes('oom') || (data.logs && data.logs.includes('OutOfMemoryError'))) {
        // Scenario 2: OOMKilled - Climbs up to the limit
        memData = [120, 130, 142, 160, 175, 190, 210, 230, 245, 252, 256, 12, 15, 18, 22, 25];
        resData = [0.12, 0.14, 0.15, 0.16, 0.22, 0.35, 0.41, 0.45, 0.44, 0.45, 0.45, 0.01, 0.02, 0.05, 0.06, 0.08];
    } else if (rootCause.includes('database_url') || (data.logs && data.logs.includes('DATABASE_URL is missing'))) {
        // Scenario 1: CrashLoopBackOff - Flatlines at very low numbers
        memData = [0, 0, 12, 0, 12, 0, 12, 0, 12, 0, 12, 0, 12, 0, 12, 0];
        resData = [0.01, 0.01, 0.05, 0.01, 0.05, 0.01, 0.05, 0.01, 0.05, 0.01, 0.05, 0.01, 0.05, 0.01, 0.05, 0.01];
        resLabel = 'CPU Spike at Boot';
    } else if (rootCause.includes('reach postgresql') || rootCause.includes('connection error') || (data.logs && data.logs.includes('ConnectionError'))) {
        // Scenario 3: Database 500 error spike
        memData = [98, 98, 98, 98, 99, 98, 99, 98, 98, 98, 98, 98, 98, 99, 98, 98];
        resData = [0, 0, 1, 0, 3, 2, 45, 42.5, 43.1, 42.8, 42.5, 42.4, 0.1, 0, 0, 0];
        resLabel = 'HTTP 5xx Error Rate (req/sec)';
    } else if (rootCause.includes('latency') || rootCause.includes('timeout')) {
        // Scenario 5: High Latency
        memData = [102, 103, 104, 105, 106, 104, 105, 105, 106, 105, 104, 105, 104, 105, 105, 105];
        resData = [0.25, 0.28, 0.35, 0.42, 1.85, 2.45, 2.44, 2.46, 2.45, 2.43, 0.28, 0.25, 0.24, 0.25, 0.24, 0.25];
        resLabel = 'p95 Request Latency (seconds)';
    } else {
        // Default nominal metric chart
        memData = [64, 65, 64, 65, 66, 64, 65, 64, 64, 65, 64, 65, 66, 65, 64, 65];
        resData = [0.11, 0.12, 0.12, 0.13, 0.11, 0.12, 0.14, 0.15, 0.12, 0.11, 0.12, 0.13, 0.14, 0.12, 0.11, 0.12];
    }

    // Chart.js Configuration
    const chartOptions = {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { display: false } },
        scales: {
            x: { grid: { color: 'rgba(255,255,255,0.03)' }, ticks: { color: '#64748b', font: { size: 9 } } },
            y: { grid: { color: 'rgba(255,255,255,0.03)' }, ticks: { color: '#64748b', font: { size: 9 } } }
        }
    };

    charts.memory = new Chart(memCtx, {
        type: 'line',
        data: {
            labels: labelTime,
            datasets: [{
                label: memLabel,
                data: memData,
                borderColor: '#3b82f6',
                backgroundColor: 'rgba(59, 130, 246, 0.05)',
                borderWidth: 2,
                fill: true,
                tension: 0.3,
                pointRadius: 0
            }]
        },
        options: chartOptions
    });

    charts.resource = new Chart(resCtx, {
        type: 'line',
        data: {
            labels: labelTime,
            datasets: [{
                label: resLabel,
                data: resData,
                borderColor: '#8b5cf6',
                backgroundColor: 'rgba(139, 92, 246, 0.05)',
                borderWidth: 2,
                fill: true,
                tension: 0.3,
                pointRadius: 0
            }]
        },
        options: chartOptions
    });
}

// Handle Form Submission for New Incident Trigger
async function handleNewIncident(e) {
    e.preventDefault();

    const service = document.getElementById('formService').value;
    const namespace = document.getElementById('formNamespace').value;
    const symptom = document.getElementById('formSymptom').value;
    const severity = document.getElementById('formSeverity').value;

    diagModal.classList.add('d-none');

    try {
        const response = await fetch('/api/diagnose', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ service, namespace, symptom, severity })
        });
        if (!response.ok) return;
        const data = await response.json();
        
        // Reset form inputs
        diagForm.reset();
        
        // Auto-select the newly created incident
        setTimeout(() => {
            fetchIncidents();
            selectIncident(data.incident_id);
        }, 800);
    } catch (e) {
        console.error("Error creating diagnostic run:", e);
    }
}

// Quick Scenario Trigger links
async function quickTrigger(service, namespace, symptom, severity) {
    try {
        const response = await fetch('/api/diagnose', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ service, namespace, symptom, severity })
        });
        if (!response.ok) return;
        const data = await response.json();
        
        setTimeout(() => {
            fetchIncidents();
            selectIncident(data.incident_id);
        }, 800);
    } catch (e) {
        console.error("Error triggering quick diagnostic run:", e);
    }
}
