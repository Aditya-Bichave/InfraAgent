import argparse
import sys
import time
import requests
import json

BASE_URL = "http://127.0.0.1:8000/api"

def print_banner():
    banner = """
========================================================================
   __  ___ ___                  ___                  __  
  /  |/  //   |  ____ _ ___    /   | ____ _ ___     / /_ 
 / /|_/ // /| | / __ `// _ \  / /| |/ __ `// _ \   / __/ 
/ /  / // ___ |/ /_/ //  __/ / ___ / /_/ //  __/  / /_   
/_/  /_//_/  |_|\__, / \___/ /_/  |_|\__, / \___/   \__/   
               /____/               /____/                 
   AI-Powered DevOps Diagnostic System (K8s & Prometheus)
========================================================================
"""
    print(banner)

def diagnose(args):
    print(f"[*] Submitting diagnostic task for service: {args.service} ({args.namespace})...")
    payload = {
        "service": args.service,
        "namespace": args.namespace,
        "symptom": args.symptom,
        "severity": args.severity
    }
    
    try:
        r = requests.post(f"{BASE_URL}/diagnose", json=payload, timeout=5)
        if r.status_code != 200:
            print(f"[!] Server returned error code {r.status_code}: {r.text}")
            return
            
        res = r.json()
        incident_id = res["incident_id"]
        print(f"[+] Diagnostic task created: {incident_id}")
        
        # Poll status
        print("[*] Waiting for multi-agent diagnostic team to investigate...", end="", flush=True)
        while True:
            time.sleep(1.5)
            print(".", end="", flush=True)
            
            status_r = requests.get(f"{BASE_URL}/diagnose/{incident_id}")
            if status_r.status_code != 200:
                print(f"\n[!] Failed to poll status: {status_r.text}")
                return
                
            status_res = status_r.json()
            if status_res["status"] != "diagnosing":
                print("\n")
                break
                
        # Print results
        print("="*60)
        print(f"INCIDENT: {incident_id}")
        print(f"STATUS: {status_res['status'].upper()}")
        print(f"LIKELY ROOT CAUSE: {status_res['root_cause']}")
        print(f"CONFIDENCE SCORE: {status_res['confidence'] * 100:.1f}%")
        print("="*60)
        
        actions = status_res.get("recommended_actions", [])
        if not actions:
            print("[*] No actions recommended.")
            return
            
        print("\nRECOMMENDED ACTIONS:")
        for idx, act in enumerate(actions, 1):
            req_str = "REQUIRED" if act["requires_approval"] else "AUTO-EXECUTED/READ-ONLY"
            print(f"{idx}. {act['action_type'].upper()} ({req_str})")
            print(f"   Command: {act['command']}")
            print(f"   Reason:  {act['reason']}")
            print(f"   Risk:    {act['risk_level'].upper()}")
            print()
            
        # Interactive Approval loop
        for act in actions:
            if act["requires_approval"] and act["approval_status"] == "pending":
                confirm = input(f"Approve Action '{act['command']}'? [y/N]: ").strip().lower()
                if confirm == 'y':
                    print(f"[*] Submitting approval for {act['action_id']}...")
                    approve_r = requests.post(
                        f"{BASE_URL}/diagnose/{incident_id}/approve",
                        json={"action_id": act["action_id"], "approved": True}
                    )
                    if approve_r.status_code == 200:
                        app_res = approve_r.json()
                        print(f"[+] Action Execution Status: {app_res['action_status'].upper()}")
                    else:
                        print(f"[!] Approval submission failed: {approve_r.text}")
                else:
                    print(f"[-] Action {act['action_id']} rejected by user.")
                    requests.post(
                        f"{BASE_URL}/diagnose/{incident_id}/approve",
                        json={"action_id": act["action_id"], "approved": False}
                    )
                    
        # Fetch report summary
        report_r = requests.get(f"{BASE_URL}/diagnose/{incident_id}/report")
        if report_r.status_code == 200:
            print("\n" + "="*60)
            print("REPORT SUMMARY SUMMARY:")
            print("="*60)
            # Print first 25 lines of report
            lines = report_r.json()["report"].split("\n")
            for line in lines[:30]:
                print(line)
            if len(lines) > 30:
                print("... [Run 'python infraagent.py report --id <incident_id>' to see full report]")
                
    except requests.exceptions.ConnectionError:
        print("\n[!] Connection Error: Is the FastAPI server running? Run: uvicorn app.main:app --reload")

def list_incidents(args):
    try:
        r = requests.get(f"{BASE_URL}/incidents")
        if r.status_code != 200:
            print(f"[!] Error: {r.text}")
            return
            
        incidents = r.json()
        if not incidents:
            print("[*] No incidents registered.")
            return
            
        print_banner()
        print(f"{'INCIDENT ID':<15} | {'SERVICE':<18} | {'SEVERITY':<10} | {'STATUS':<15} | {'CREATED AT':<20}")
        print("-" * 86)
        for inc in incidents:
            created = inc["created_at"][:19].replace("T", " ")
            print(f"{inc['id']:<15} | {inc['service']:<18} | {inc['severity']:<10} | {inc['status']:<15} | {created:<20}")
    except requests.exceptions.ConnectionError:
        print("[!] Connection Error: Is the FastAPI server running?")

def show_report(args):
    try:
        r = requests.get(f"{BASE_URL}/diagnose/{args.id}/report")
        if r.status_code != 200:
            print(f"[!] Error: {r.text}")
            return
            
        report = r.json()
        print(report["report"])
    except requests.exceptions.ConnectionError:
        print("[!] Connection Error: Is the FastAPI server running?")

def show_audit(args):
    try:
        r = requests.get(f"{BASE_URL}/audit")
        if r.status_code != 200:
            print(f"[!] Error: {r.text}")
            return
            
        logs = r.json()
        if not logs:
            print("[*] Audit trail is empty.")
            return
            
        print_banner()
        print(f"{'TIMESTAMP':<19} | {'AGENT':<22} | {'TOOL':<18} | {'RISK':<10} | {'STATUS':<10}")
        print("-" * 86)
        for log in logs:
            time_str = log["timestamp"][:19].replace("T", " ")
            print(f"{time_str:<19} | {log['agent_name']:<22} | {log['tool_name']:<18} | {log['risk_level']:<10} | {log['status'].upper():<10}")
    except requests.exceptions.ConnectionError:
        print("[!] Connection Error: Is the FastAPI server running?")

def main():
    parser = argparse.ArgumentParser(description="InfraAgent CLI DevOps Assistant")
    subparsers = parser.add_subparsers(dest="command", help="Command to run")
    
    # Diagnose subparser
    diag_p = subparsers.add_parser("diagnose", help="Trigger a diagnosis run")
    diag_p.add_argument("--service", default="payment-service", help="Name of service")
    diag_p.add_argument("--namespace", default="production", help="Namespace")
    diag_p.add_argument("--symptom", default="CrashLoopBackOff detected", help="Observed symptom")
    diag_p.add_argument("--severity", default="critical", help="Incident severity")
    
    # List subparser
    subparsers.add_parser("list", help="List all incidents")
    
    # Report subparser
    rep_p = subparsers.add_parser("report", help="Fetch incident markdown report")
    rep_p.add_argument("--id", required=True, help="Incident ID")
    
    # Audit subparser
    subparsers.add_parser("audit", help="Fetch audit logs")
    
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        sys.exit(0)
        
    if args.command == "diagnose":
        diagnose(args)
    elif args.command == "list":
        list_incidents(args)
    elif args.command == "report":
        show_report(args)
    elif args.command == "audit":
        show_audit(args)

if __name__ == "__main__":
    main()
