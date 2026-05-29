import argparse
import requests
import json
import sys

API_URL = "http://127.0.0.1:8000/api"

SCENARIOS = {
    "1": {
        "service": "payment-service",
        "namespace": "production",
        "symptom": "CrashLoopBackOff detected (missing env variable DATABASE_URL)",
        "severity": "critical"
    },
    "2": {
        "service": "payment-service",
        "namespace": "production",
        "symptom": "Container OOMKilled (heap memory threshold exceeded)",
        "severity": "critical"
    },
    "3": {
        "service": "payment-service",
        "namespace": "production",
        "symptom": "High HTTP 500 error rate (database pool connection timeout)",
        "severity": "critical"
    },
    "4": {
        "service": "payment-service",
        "namespace": "production",
        "symptom": "Failed deployment rollout (readiness probe failed)",
        "severity": "high"
    },
    "5": {
        "service": "payment-service",
        "namespace": "production",
        "symptom": "High Latency spikes (downstream inventory-service slow)",
        "severity": "medium"
    }
}

def list_scenarios():
    print("\nAvailable SRE Failure Injection Scenarios:")
    print("="*60)
    for k, v in SCENARIOS.items():
        print(f"[{k}] Service: {v['service']} | Symptom: {v['symptom']} | Severity: {v['severity'].upper()}")
    print("="*60)

def inject(scenario_id):
    if scenario_id not in SCENARIOS:
        print(f"[!] Invalid scenario id: {scenario_id}")
        return
        
    payload = SCENARIOS[scenario_id]
    print(f"[*] Simulating incident injection for: {payload['symptom']}...")
    
    try:
        r = requests.post(f"{API_URL}/diagnose", json=payload, timeout=5)
        if r.status_code == 200:
            res = r.json()
            print(f"[+] Incident successfully injected!")
            print(f"[+] Incident ID: {res['incident_id']}")
            print(f"[+] Status:      {res['status'].upper()}")
            print(f"\n[!] View SRE Dashboard: http://127.0.0.1:8000/")
            print(f"[!] View CLI:            python infraagent.py list")
        else:
            print(f"[!] Injection failed: {r.text}")
    except requests.exceptions.ConnectionError:
        print("[!] Connection Error: Is the FastAPI server running? (Run: uvicorn app.main:app --reload)")

def main():
    parser = argparse.ArgumentParser(description="InfraAgent SRE Incident Injection Script")
    parser.add_argument("--scenario", help="Scenario ID to inject (1-5)")
    parser.add_argument("--list", action="store_true", help="List available scenarios")
    
    args = parser.parse_args()
    
    if args.list:
        list_scenarios()
        sys.exit(0)
        
    if not args.scenario:
        list_scenarios()
        choice = input("\nEnter scenario number to inject: ").strip()
        inject(choice)
    else:
        inject(args.scenario)

if __name__ == "__main__":
    main()
