import json, base64, urllib.request, os, ssl, sys, time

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

MAX_OUTPUT = 40000
if len(output) > MAX_OUTPUT:
    output = output[:MAX_OUTPUT] + "\n... [TRUNCATED]"

new_entry = {
    "task_id": tid,
    "output": output,
    "runner": "ubuntu-latest",
    "ts": int(time.time())
}

url = "https://api.github.com/repos/botnoir4-AGI/umbra-c2-blackboard/contents/executor_results.json"
hdr = {"Authorization": f"token {pat}", "Accept": "application/vnd.github.v3+json"}

MAX_ENTRIES = 50
MAX_RETRIES = 5

for attempt in range(MAX_RETRIES):
    # Read current file
    entries = []
    sha = None
    try:
        req = urllib.request.Request(url, headers=hdr)
        with urllib.request.urlopen(req, timeout=10, context=ctx) as r:
            raw = json.loads(r.read().decode())
            sha = raw["sha"]
            content = json.loads(base64.b64decode(raw["content"]).decode())
            if isinstance(content, list):
                entries = content
            elif isinstance(content, dict):
                entries = [content]  # Migrate old single-object format
    except urllib.error.HTTPError as e:
        if e.code == 404:
            pass  # File doesn't exist, start fresh
        else:
            print(f"WARN: Read failed HTTP {e.code} (attempt {attempt+1})")
            if attempt < MAX_RETRIES - 1:
                time.sleep(2 ** attempt)
                continue
            else:
                sys.exit(1)
    except Exception as e:
        print(f"WARN: Read error: {e} (attempt {attempt+1})")
        if attempt < MAX_RETRIES - 1:
            time.sleep(2 ** attempt)
            continue
        else:
            sys.exit(1)

    # Append new entry
    entries.append(new_entry)

    # Trim to MAX_ENTRIES (keep newest)
    if len(entries) > MAX_ENTRIES:
        entries = entries[-MAX_ENTRIES:]

    # Write back atomically
    content_b64 = base64.b64encode(json.dumps(entries).encode("utf-8")).decode("ascii")
    body = {"message": f"EXEC {tid}", "content": content_b64}
    if sha:
        body["sha"] = sha

    try:
        req = urllib.request.Request(url, data=json.dumps(body).encode(),
            headers={**hdr, "Content-Type": "application/json"}, method="PUT")
        with urllib.request.urlopen(req, timeout=15, context=ctx) as r:
            res = json.loads(r.read().decode())
        print(f"OK Appended | Entries: {len(entries)} | SHA: {res['content']['sha'][:12]} | Output: {len(output)}B")
        sys.exit(0)
    except urllib.error.HTTPError as e:
        if e.code == 409 and attempt < MAX_RETRIES - 1:
            print(f"WARN: SHA conflict (attempt {attempt+1}), retrying...")
            time.sleep(2 ** attempt)
            continue
        else:
            err_body = e.read(200).decode(errors="replace") if e.fp else ""
            print(f"FAIL Write HTTP {e.code}: {err_body[:150]}")
            sys.exit(1)
    except Exception as e:
        print(f"FAIL Write: {type(e).__name__}: {e}")
        if attempt < MAX_RETRIES - 1:
            time.sleep(2 ** attempt)
            continue
        else:
            sys.exit(1)

print("FAIL: Max retries exceeded")
sys.exit(1)
