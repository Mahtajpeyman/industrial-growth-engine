"""Isolated native n8n runtime test. Requires n8n executable on PATH.
Creates temporary credentials, SQLite databases and loopback-only services.
Never connects to a CRM, email platform, or real account.
"""
import json
import os
import secrets
import socket
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path
from src import growth_engine as g

ROOT = Path(__file__).resolve().parents[2]

def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]

def call(url, payload=None, token=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    req = urllib.request.Request(url, data=json.dumps(payload).encode() if payload is not None else None, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            status, body = resp.status, resp.read()
    except urllib.error.HTTPError as err:
        status, body = err.code, err.read()
    try:
        return status, json.loads(body)
    except ValueError:
        return status, body.decode(errors="replace")

def wait_ready(url, process):
    for _ in range(90):
        if process.poll() is not None:
            raise RuntimeError("Service exited before readiness")
        try:
            if call(url)[0] == 200:
                return
        except OSError:
            pass
        time.sleep(1)
    raise RuntimeError("Service startup timeout")

def main():
    binary = os.environ.get("N8N_BIN", "n8n")
    token = secrets.token_urlsafe(32)
    engine_port, n8n_port = free_port(), free_port()
    engine = f"http://127.0.0.1:{engine_port}"
    n8n = f"http://127.0.0.1:{n8n_port}"
    with tempfile.TemporaryDirectory(prefix="growth-e2e-") as directory:
        tmp = Path(directory)
        env = dict(os.environ, N8N_USER_FOLDER=str(tmp), N8N_PORT=str(n8n_port),
                   N8N_LISTEN_ADDRESS="127.0.0.1", N8N_HOST="localhost",
                   N8N_DIAGNOSTICS_ENABLED="false", N8N_VERSION_NOTIFICATIONS_ENABLED="false",
                   N8N_TEMPLATES_ENABLED="false", N8N_ENCRYPTION_KEY=secrets.token_hex(32),
                   N8N_SECURE_COOKIE="false", GTM_TOKEN=token,
                   N8N_RUNNERS_ENABLED="false", N8N_PERSONALIZATION_ENABLED="false")
        workflow = json.loads((ROOT / "integrations" / "n8n" / "n8n_intake.json").read_text())
        workflow["id"] = "GrowthIntake0001"
        credential = {"id":"GrowthHeader0001", "name":"Ephemeral test authorization",
                      "type":"httpHeaderAuth", "data":{"name":"Authorization", "value":"Bearer "+token}}
        for node in workflow["nodes"]:
            if node["type"] in ("n8n-nodes-base.webhook","n8n-nodes-base.httpRequest"):
                node["credentials"] = {"httpHeaderAuth":{"id":credential["id"], "name":credential["name"]}}
            if node["type"] == "n8n-nodes-base.httpRequest":
                node["parameters"]["url"] = engine + "/webhook/accounts"
        (tmp/"workflow.json").write_text(json.dumps(workflow))
        (tmp/"credential.json").write_text(json.dumps([credential]))
        print("n8n version:", subprocess.check_output([binary,"--version"],env=env,text=True).strip(),flush=True)
        for args in (["import:credentials","--input="+str(tmp/"credential.json")],
                     ["import:workflow","--input="+str(tmp/"workflow.json")],
                     ["publish:workflow","--id="+workflow["id"]]):
            subprocess.run([binary,*args],env=env,check=True,timeout=180)
        processes=[]
        try:
            with (tmp/"engine.log").open("w") as elog, (tmp/"n8n.log").open("w") as nlog:
                p=subprocess.Popen(["python3",str(ROOT/"src"/"growth_engine.py"),"serve","--db",str(tmp/"engine.db"),"--port",str(engine_port)],env=env,stdout=elog,stderr=subprocess.STDOUT); processes.append(p)
                n=subprocess.Popen([binary,"start"],env=env,stdout=nlog,stderr=subprocess.STDOUT); processes.append(n)
                wait_ready(n8n+"/healthz",n)
                rows=g.source_accounts()
                first={"event_id":"e2e-001","account":rows[0]}
                webhook=n8n+"/webhook/industrial-growth-intake"
                for _ in range(30):
                    status,_=call(webhook,first)
                    if status!=404:
                        break
                    time.sleep(1)
                assert status in (401,403),status
                print("PASS unauthenticated webhook rejected:",status,flush=True)
                status,created=call(webhook,first,token)
                assert status==201 and created["result"]=="created" and created["tier"]=="A" and created["score"]==[100,100],(status,created)
                print("PASS authenticated n8n -> Python -> SQLite:",created["result"],created["score"],flush=True)
                status,replay=call(webhook,first,token)
                assert status==200 and replay["result"]=="replay",(status,replay)
                print("PASS exact event replay suppressed",flush=True)
                updated={"event_id":"e2e-update","account":{**rows[0],"evidence":"Synthetic revised evidence."}}
                status,result=call(webhook,updated,token)
                assert status==200 and result["result"]=="updated",(status,result)
                print("PASS account upsert without duplicate",flush=True)
                status,_=call(webhook,{"event_id":"e2e-001","account":rows[1]},token)
                assert status==400,status
                print("PASS same-event conflicting payload rejected:",status,flush=True)
                status,_=call(webhook,{"event_id":"e2e-real","account":{**rows[0],"domain":"example.com"}},token)
                assert status==400,status
                print("PASS non-fictional domain rejected:",status,flush=True)
                started=time.monotonic()
                for i,row in enumerate(rows[1:],start=2):
                    status,result=call(webhook,{"event_id":f"batch-{i:03d}","account":row},token)
                    assert status==201 and result["result"]=="created",(i,status,result)
                    lo,hi,coverage,tier=g.score(row["signals"])
                    assert result["score"]==[lo,hi] and result["coverage"]==coverage and result["tier"]==tier,(i,result)
                print(f"PASS 99 additional accounts through actual webhook ({time.monotonic()-started:.2f}s local, not production throughput)",flush=True)
                status,metrics=call(engine+"/api/metrics",token=token)
                assert status==200 and metrics["accounts"]==100 and metrics["tiers"]=={"A":40,"B":40,"C":20} and metrics["live_crm_writes"]==0 and metrics["live_emails_sent"]==0,metrics
                print("PASS final state: 100 unique accounts / A40 B40 C20 / 0 live writes / 0 sends",flush=True)
        except Exception:
            print("n8n runtime tail:",(tmp/"n8n.log").read_text()[-5000:].replace(token,"[REDACTED]"))
            raise
        finally:
            for process in reversed(processes):
                process.terminate()
            for process in processes:
                try: process.wait(timeout=15)
                except subprocess.TimeoutExpired: process.kill(); process.wait()

if __name__=="__main__":
    main()
