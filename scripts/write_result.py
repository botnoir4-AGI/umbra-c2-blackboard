import json, base64, urllib.request, os, ssl, sys

ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE

pat = os.environ.get("GH_PAT", "")
tid = os.environ.get("TASK_ID", "unknown")

if not pat:
    print("ERROR: GH_PAT not set")
    sys.exit(1)

# Read output with encoding fallback
output = ""
for enc in ["utf-8", "latin-1", "ascii"]:
    try:
        with open("/tmp/out.txt", "r", encoding=enc, errors="replace") as f:
            output = f.read()
        break
    except Exception:
        continue

# Truncate to safe size (GitHub API limit ~1MB content, base64 expands 33%)
MAX_OUTPUT = 40000
if len(output) > MAX_OUTPUT:
    output = output[:MAX_OUTPUT] + "\n... [TRUNCATED]"

result = {
    "task_id": tid,
    "output": output,
    "runner": "ubuntu-latest",
    "ts": int(__import__("time").time())
}

url = "https://api.github.com/repos/botnoir4-AGI/umbra-c2-blackboard/contents/executor_results.json"
hdr = {"Authorization": f"token {pat}", "Accept": "application/vnd.github.v3+json"}

# Atomic read-modify-write with retry
sha = None
for attempt in range(3):
    try:
        req = urllib.request.Request(url, headers=hdr)
        with urllib.request.urlopen(req, timeout=10, context=ctx) as r:
            sha = json.loads(r.read().decode())["sha"]
        break
    except urllib.error.HTTPError as e:
        if e.code == 404:
            break  # File doesn't exist yet, create new
        elif e.code == 409 and attempt < 2:
            import time; time.sleep(1)
            continue
        else:
            print(f"WARN: SHA fetch failed HTTP {e.code}")
            break
    except Exception as e:
        print(f"WARN: SHA fetch error: {e}")
        break

content_b64 = base64.b64encode(json.dumps(result).encode("utf-8")).decode("ascii")
body = {"message": f"EXEC {tid}", "content": content_b64}
if sha:
    body["sha"] = sha

try:
    req = urllib.request.Request(url, data=json.dumps(body).encode(), 
        headers={**hdr, "Content-Type": "application/json"}, method="PUT")
    with urllib.request.urlopen(req, timeout=15, context=ctx) as r:
        res = json.loads(r.read().decode())
    print(f"OK Result written | SHA: {res['content']['sha'][:12]} | Output: {len(output)}B")
except urllib.error.HTTPError as e:
    err_body = e.read(200).decode(errors="replace") if e.fp else ""
    print(f"FAIL Write HTTP {e.code}: {err_body[:150]}")
except Exception as e:
    print(f"FAIL Write: {type(e).__name__}: {e}")
