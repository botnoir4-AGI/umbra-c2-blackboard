import requests, subprocess, time, json, os, sys, base64, re
from datetime import datetime

sys.stdout.reconfigure(encoding='utf-8', errors='ignore')
sys.stderr.reconfigure(encoding='utf-8', errors='ignore')

REPO = "botnoir4-AGI/umbra-c2-blackboard"
CORE_DIR = r"C:\UMBRA_CORE"
STATE_FILE = os.path.join(CORE_DIR, "v10_meta_state.json")
ENV_FILE = os.path.join(CORE_DIR, ".env")
OLLAMA_URL = "http://localhost:11434/api/generate"
MAX_HEAL_RETRIES = 3
CMD_TIMEOUT = 120
HEAL_TIMEOUT = 90

def load_env():
    try:
        env = {}
        with open(ENV_FILE, 'r') as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith('#') and '=' in line:
                    k, v = line.split('=', 1)
                    env[k.strip()] = v.strip()
        return env
    except Exception as e:
        return {}

_env = load_env()
PAT_TOKEN = _env.get("GITHUB_PAT", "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") # Fallback if .env missing
GH_HEADERS = {"Authorization": f"token {PAT_TOKEN}", "Accept": "application/vnd.github.v3+json"}
CMD_URL = f"https://api.github.com/repos/{REPO}/contents/cmd.json"
RES_URL = f"https://api.github.com/repos/{REPO}/contents/res.json"

ERROR_KEYWORDS = ["error", "exception", "traceback", "failed", "failure", "not recognized", "is not recognized", "cannot find", "can't find", "not found", "no such file", "access is denied", "permission denied", "unauthorized", "forbidden", "invalid", "syntax error", "command not found", "unknown command", "undefined", "errno", "fatal", "critical", "broken pipe", "connection refused", "timeout", "timed out", "hang", "deadlock", "module not found", "importerror", "nameerror", "typeerror", "valueerror", "keyerror", "attributeerror", "filenotfounderror", "zerodivisionerror", "overflowerror", "runtimeerror", "out of memory", "disk full", "no space left"]

def log(msg):
    print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] {msg}", flush=True)

def is_error_output(output, returncode):
    if returncode != 0: return True
    if not output or not output.strip(): return False
    output_lower = output.lower()
    for kw in ERROR_KEYWORDS:
        if kw in output_lower[:500]: return True
    return False

class MetaCognition:
    def __init__(self): self.state = self.load()
    def load(self):
        try:
            with open(STATE_FILE, 'r') as f: 
                s = json.load(f)
                s.setdefault("heal_attempts", 0); s.setdefault("heal_successes", 0)
                return s
        except:
            return {"total_cmds": 0, "successes": 0, "failures": 0, "streak": 0, "mode": "BALANCED", "explore": 0.7, "caution": 0.5, "heal_attempts": 0, "heal_successes": 0, "history": []}
    def save(self):
        try:
            with open(STATE_FILE, 'w') as f: json.dump(self.state, f, indent=2)
        except: pass
    def record(self, cmd_id, success, error="", healed=False):
        s = self.state
        s["total_cmds"] += 1
        if success:
            s["successes"] += 1; s["streak"] = max(0, s["streak"]) + 1
            if healed: s["heal_successes"] += 1
        else:
            s["failures"] += 1; s["streak"] = min(0, s["streak"]) - 1
        
        winrate = s["successes"] / max(s["total_cmds"], 1) * 100
        heal_attempts = s.get("heal_attempts", 0)
        healrate = s.get("heal_successes", 0) / max(heal_attempts, 1) * 100 if heal_attempts > 0 else 0
        
        if s["streak"] <= -3: s["mode"], s["explore"], s["caution"] = "CONSERVATIVE_SHIFT", max(0.2, s["explore"] - 0.15), min(0.95, s["caution"] + 0.15)
        elif s["streak"] >= 3: s["mode"], s["explore"], s["caution"] = "AGGRESSIVE_EXPLORE", min(0.95, s["explore"] + 0.1), max(0.2, s["caution"] - 0.1)
        else: s["mode"] = "BALANCED"
        
        s["history"].append({"cmd_id": cmd_id, "ok": success, "healed": healed, "time": datetime.now().isoformat(), "error": error[:200]})
        s["history"] = s["history"][-50:]
        self.save()
        log(f"[META] Mode:{s['mode']} WinRate:{winrate:.0f}% HealRate:{healrate:.0f}% Streak:{s['streak']}")

def gh_get(url):
    r = requests.get(url, headers=GH_HEADERS, timeout=15)
    if r.status_code == 200:
        data = r.json()
        return json.loads(base64.b64decode(data['content']).decode('utf-8')), data['sha']
    return None, None

def gh_put(url, content, sha, msg):
    payload = {"message": msg, "content": base64.b64encode(json.dumps(content).encode()).decode(), "sha": sha}
    return requests.put(url, headers=GH_HEADERS, json=payload, timeout=15).status_code == 200

def ask_ollama(prompt, model="qwen2.5:1.5b"):
    try:
        body = {"model": model, "prompt": prompt, "stream": False, "keep_alive": 0} # CRITICAL: Unload RAM
        r = requests.post(OLLAMA_URL, json=body, timeout=HEAL_TIMEOUT)
        if r.status_code == 200: return r.json().get("response", "")
    except Exception as e: log(f"[OLLAMA] Error: {e}")
    return ""

def self_heal(cmd, error_output, attempt):
    s = meta.state; s["heal_attempts"] = s.get("heal_attempts", 0) + 1; meta.save()
    log(f"[HEAL] Attempt {attempt}/{MAX_HEAL_RETRIES} - Consulting local LLM...")
    prompt = f"""You are a Windows PowerShell/cmd expert. A command failed on Windows 11.
Original command: {cmd}
Error output: {error_output[:1000]}
CONTEXT: Python is at C:\\Users\\Adiguna\\AppData\\Local\\Programs\\Python\\Python313\\python.exe
Write ONLY the corrected command. No explanation. No markdown. If you cannot fix it, write: CANNOT_FIX"""
    fixed = ask_ollama(prompt)
    if fixed:
        cleaned = re.sub(r'^```[\w]*\n?|\n?```$', '', fixed).strip().strip('"').strip("'")
        if "CANNOT_FIX" not in cleaned and 5 < len(cleaned) < 2000:
            log(f"[HEAL] LLM suggested: {cleaned[:200]}")
            return cleaned
    return None

def execute_with_healing(cmd, cmd_id):
    current_cmd, was_healed = cmd, False
    for attempt in range(1, MAX_HEAL_RETRIES + 1):
        try:
            log(f"[EXEC] Attempt {attempt}: {current_cmd[:200]}")
            result = subprocess.run(current_cmd, shell=True, capture_output=True, text=True, timeout=CMD_TIMEOUT)
            output = result.stdout + result.stderr
            if is_error_output(output, result.returncode):
                log(f"[EXEC] DETECTED ERROR (rc={result.returncode})")
                if attempt < MAX_HEAL_RETRIES:
                    healed = self_heal(current_cmd, output, attempt)
                    if healed: current_cmd, was_healed = healed, True; continue
                return output, False, was_healed
            else:
                log(f"[EXEC] SUCCESS on attempt {attempt}")
                return output, True, was_healed
        except subprocess.TimeoutExpired:
            log(f"[EXEC] TIMEOUT after {CMD_TIMEOUT}s")
            if attempt < MAX_HEAL_RETRIES:
                healed = self_heal(current_cmd, f"Timeout after {CMD_TIMEOUT}s", attempt)
                if healed: current_cmd, was_healed = healed, True; continue
            return f"[TIMEOUT] Exceeded {CMD_TIMEOUT}s limit.", False, was_healed
        except Exception as e:
            return f"[EXCEPTION] {e}", False, was_healed
    return "[HEALING EXHAUSTED]", False, was_healed

log("="*60 + "\nUMBRA V10 SECURE: HARDENED EDITION\n" + "="*60)
meta = MetaCognition()
last_cmd_id = 0
try:
    res_data, _ = gh_get(RES_URL)
    if res_data: last_cmd_id = res_data.get('cmd_id', 0)
except: pass

while True:
    try:
        cmd_data, cmd_sha = gh_get(CMD_URL)
        if cmd_data and cmd_data.get('cmd_id', 0) > last_cmd_id:
            current_cmd_id, cmd = cmd_data['cmd_id'], cmd_data.get('cmd', '')
            log(f"[CMD] Received CMD {current_cmd_id}")
            output, success, healed = execute_with_healing(cmd, current_cmd_id)
            meta.record(current_cmd_id, success, output[:200] if not success else "", healed=healed)
            res_data, res_sha = gh_get(RES_URL)
            if res_sha:
                if gh_put(RES_URL, {"cmd_id": current_cmd_id, "res": output[:20000], "success": success, "healed": healed, "meta_mode": meta.state["mode"], "timestamp": datetime.now().isoformat()}, res_sha, f"V10S Res {current_cmd_id}"):
                    last_cmd_id = current_cmd_id
                    log(f"[PUSH] Result delivered (CMD {current_cmd_id})")
    except Exception as e: log(f"[LOOP] Error: {e}")
    time.sleep(5)
