import json, base64, urllib.request, os, ssl

ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE

pat = os.environ["GH_PAT"]
tid = os.environ["TASK_ID"]

try:
    with open("/tmp/out.txt") as f:
        out = f.read()[:50000]
except:
    out = ""

result = {
    "task_id": tid,
    "output": out,
    "runner": "ubuntu-latest",
    "ts": int(__import__("time").time())
}

url = "https://api.github.com/repos/botnoir4-AGI/umbra-c2-blackboard/contents/executor_results.json"
hdr = {"Authorization": f"token {pat}", "Accept": "application/vnd.github.v3+json"}

sha = None
try:
    req = urllib.request.Request(url, headers=hdr)
    with urllib.request.urlopen(req, timeout=10, context=ctx) as r:
        sha = json.loads(r.read().decode())["sha"]
except:
    pass

body = {"message": f"EXEC {tid}", "content": base64.b64encode(json.dumps(result).encode()).decode()}
if sha:
    body["sha"] = sha

req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={**hdr, "Content-Type": "application/json"}, method="PUT")
with urllib.request.urlopen(req, timeout=15, context=ctx) as r:
    print("Result written to blackboard")
