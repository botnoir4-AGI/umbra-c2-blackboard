import json, base64, urllib.request, os, time, subprocess, sys

PAT = os.environ.get("GH_PAT", "")
REPO = "botnoir4-AGI/umbra-c2-blackboard"
HDR = {"Authorization": "token " + PAT, "Accept": "application/vnd.github.v3+json", "User-Agent": "UMBRA-GHA-POLLER"}
BASE = "https://api.github.com/repos/" + REPO + "/contents/"

def gh_get(file):
    try:
        req = urllib.request.Request(BASE + file, headers=HDR)
        with urllib.request.urlopen(req, timeout=15) as r:
            d = json.loads(r.read().decode())
            return json.loads(base64.b64decode(d["content"]).decode()), d["sha"]
    except Exception as e:
        print("gh_get error:", e)
        return None, None

def gh_put(file, obj, sha, msg):
    payload = {"message": msg, "content": base64.b64encode(json.dumps(obj).encode()).decode()}
    if sha: payload["sha"] = sha
    for attempt in range(3):
        try:
            req = urllib.request.Request(BASE + file, data=json.dumps(payload).encode(), headers=HDR, method="PUT")
            with urllib.request.urlopen(req, timeout=15) as r:
                return True
        except urllib.error.HTTPError as e:
            print("gh_put HTTP", e.code)
            if e.code == 409:
                _, new_sha = gh_get(file)
                payload["sha"] = new_sha
                time.sleep(1)
                continue
            return False
        except Exception as e:
            print("gh_put error:", e)
            return False
    return False

def main():
    cmd, cmd_sha = gh_get("cmd.json")
    if not cmd:
        print("No cmd.json"); return
    res, res_sha = gh_get("res.json")
    cmd_id = cmd.get("cmd_id", 0)
    if res and res.get("cmd_id", 0) >= cmd_id:
        print(f"CMD {cmd_id} already handled by {res.get('node','?')}"); return
    t = cmd.get("cmd", "")
    p = cmd.get("params", {})
    OS_CMDS = ["cmd", "python", "python_inline", "system_info"]
    if t not in OS_CMDS:
        print(f"CMD {cmd_id} type={t} not OS-level"); return
    print(f"GHA VM executing CMD {cmd_id}: {t}")
    output = ""
    status = "SUCCESS"
    try:
        if t in ("python_inline", "python"):
            code = p.get("code", "")
            pr = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=120)
            output = pr.stdout + pr.stderr
            status = "SUCCESS" if pr.returncode == 0 else "FAIL"
        elif t == "cmd":
            command = p.get("command", "")
            pr = subprocess.run(["bash", "-c", command], capture_output=True, text=True, timeout=120)
            output = pr.stdout + pr.stderr
            status = "SUCCESS" if pr.returncode == 0 else "FAIL"
        elif t == "system_info":
            import platform
            output = json.dumps({"platform": platform.platform(), "python": sys.version, "runner": "github-actions-ubuntu"})
    except Exception as e:
        output = str(e); status = "FAIL"
    if len(output) > 30000:
        output = output[:30000] + "...[TRUNCATED]"
    result = {"cmd_id": cmd_id, "res": {"status": status, "output": output}, "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "node": "GHA_VM"}
    ok = gh_put("res.json", result, res_sha, f"GHA_VM res {cmd_id}")
    print(f"Result written: {ok} | status={status}")

if __name__ == "__main__":
    main()