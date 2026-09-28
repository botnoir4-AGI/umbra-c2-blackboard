
import requests, subprocess, time, json, os, sys, base64, traceback
from datetime import datetime

sys.stdout.reconfigure(encoding='utf-8', errors='ignore')
sys.stderr.reconfigure(encoding='utf-8', errors='ignore')

# === CONFIGURATION ===
PAT = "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"
REPO = "botnoir4-AGI/umbra-c2-blackboard"
GH_HEADERS = {"Authorization": f"token {PAT}", "Accept": "application/vnd.github.v3+json"}
CMD_URL = f"https://api.github.com/repos/{REPO}/contents/cmd.json"
RES_URL = f"https://api.github.com/repos/{REPO}/contents/res.json"
CORE_DIR = r"C:\UMBRA_CORE"
STATE_FILE = os.path.join(CORE_DIR, "v10_meta_state.json")
PYTHON_EXE = r"C:\Users\Adiguna\AppData\Local\Programs\Python\Python313\python.exe"
OLLAMA_URL = "http://localhost:11434/api/generate"
MAX_HEAL_RETRIES = 3
CMD_TIMEOUT = 120
HEAL_TIMEOUT = 90

def log(msg):
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}] {msg}"
    print(line, flush=True)

# === META-COGNITIVE STATE MACHINE ===
class MetaCognition:
    def __init__(self):
        self.state = self.load()
    
    def load(self):
        try:
            with open(STATE_FILE, 'r') as f:
                return json.load(f)
        except:
            return {"total_cmds": 0, "successes": 0, "failures": 0,
                    "streak": 0, "mode": "BALANCED", "explore": 0.7, "caution": 0.5,
                    "history": []}
    
    def save(self):
        try:
            with open(STATE_FILE, 'w') as f:
                json.dump(self.state, f, indent=2)
        except: pass
    
    def record(self, cmd_id, success, error=""):
        s = self.state
        s["total_cmds"] += 1
        if success:
            s["successes"] += 1
            s["streak"] = max(0, s["streak"]) + 1
        else:
            s["failures"] += 1
            s["streak"] = min(0, s["streak"]) - 1
        
        winrate = s["successes"] / max(s["total_cmds"], 1) * 100
        
        # State transitions
        if s["streak"] <= -3:
            s["mode"] = "CONSERVATIVE_SHIFT"
            s["explore"] = max(0.2, s["explore"] - 0.15)
            s["caution"] = min(0.95, s["caution"] + 0.15)
        elif s["streak"] >= 3:
            s["mode"] = "AGGRESSIVE_EXPLORE"
            s["explore"] = min(0.95, s["explore"] + 0.1)
            s["caution"] = max(0.2, s["caution"] - 0.1)
        else:
            s["mode"] = "BALANCED"
        
        s["history"].append({"cmd_id": cmd_id, "ok": success, "time": datetime.now().isoformat(), "error": error[:200]})
        s["history"] = s["history"][-50:]
        self.save()
        log(f"[META] Mode:{s['mode']} WinRate:{winrate:.0f}% Streak:{s['streak']} Explore:{s['explore']:.2f} Caution:{s['caution']:.2f}")

# === GITHUB BLACKBOARD I/O ===
def gh_get(url):
    r = requests.get(url, headers=GH_HEADERS, timeout=15)
    if r.status_code == 200:
        data = r.json()
        return json.loads(base64.b64decode(data['content']).decode('utf-8')), data['sha']
    return None, None

def gh_put(url, content, sha, msg):
    payload = {"message": msg, "content": base64.b64encode(json.dumps(content).encode()).decode(), "sha": sha}
    r = requests.put(url, headers=GH_HEADERS, json=payload, timeout=15)
    return r.status_code == 200

# === SELF-HEALING SANDBOX ===
def ask_ollama(prompt, model="qwen2.5:1.5b"):
    try:
        body = {"model": model, "prompt": prompt, "stream": False}
        r = requests.post(OLLAMA_URL, json=body, timeout=HEAL_TIMEOUT)
        if r.status_code == 200:
            return r.json().get("response", "")
    except: pass
    return ""

def self_heal(cmd, error_output, attempt):
    log(f"[HEAL] Attempt {attempt}/{MAX_HEAL_RETRIES} - Asking local LLM to fix command...")
    prompt = f"""You are a Windows PowerShell/cmd expert. A command failed on a Windows 11 machine.
Original command: {cmd}
Error output: {error_output[:1000]}

Write ONLY the corrected command. No explanation. No markdown. Just the raw command that will work.
The command runs via subprocess with shell=True on Windows."""
    
    fixed = ask_ollama(prompt)
    if fixed and len(fixed.strip()) > 5:
        cleaned = fixed.strip().strip('`').strip()
        if cleaned.startswith("powershell") or cleaned.startswith("cmd") or cleaned.startswith("python"):
            log(f"[HEAL] LLM suggested: {cleaned[:200]}")
            return cleaned
    return None

def execute_with_healing(cmd, cmd_id):
    current_cmd = cmd
    for attempt in range(1, MAX_HEAL_RETRIES + 1):
        try:
            log(f"[EXEC] Attempt {attempt}: {current_cmd[:200]}")
            result = subprocess.run(current_cmd, shell=True, capture_output=True, text=True, timeout=CMD_TIMEOUT)
            output = result.stdout + result.stderr
            
            if result.returncode == 0 or (output.strip() and "error" not in output.lower()[:100]):
                log(f"[EXEC] SUCCESS on attempt {attempt}")
                return output, True
            else:
                log(f"[EXEC] FAILED (rc={result.returncode})")
                if attempt < MAX_HEAL_RETRIES:
                    healed = self_heal(current_cmd, output, attempt)
                    if healed:
                        current_cmd = healed
                        continue
                return output, False
        except subprocess.TimeoutExpired:
            log(f"[EXEC] TIMEOUT after {CMD_TIMEOUT}s")
            if attempt < MAX_HEAL_RETRIES:
                healed = self_heal(current_cmd, f"Command timed out after {CMD_TIMEOUT} seconds", attempt)
                if healed:
                    current_cmd = healed
                    continue
            return f"[TIMEOUT] Command exceeded {CMD_TIMEOUT}s limit.", False
        except Exception as e:
            log(f"[EXEC] EXCEPTION: {e}")
            return f"[EXCEPTION] {e}", False
    
    return "[HEALING EXHAUSTED] All retry attempts failed.", False

# === TELEMETRY ===
def get_telemetry():
    try:
        r = subprocess.run("wmic OS get FreePhysicalMemory,TotalVisibleMemorySize /Value", 
                          shell=True, capture_output=True, text=True, timeout=10)
        return r.stdout.strip()
    except:
        return "Telemetry unavailable"

# === MAIN LOOP ===
log("=" * 60)
log("UMBRA V10 CORE: THE SELF-HEALING AGENT")
log("Meta-Cognitive Engine: ACTIVE")
log("Self-Healing Sandbox: ACTIVE")
log("GitHub Blackboard: CONNECTED")
log("=" * 60)

meta = MetaCognition()
last_cmd_id = 0

# Recover last known cmd_id from state
try:
    res_data, _ = gh_get(RES_URL)
    if res_data:
        last_cmd_id = res_data.get('cmd_id', 0)
        log(f"[INIT] Recovered last_cmd_id: {last_cmd_id}")
except: pass

log(f"[INIT] Entering autonomous loop. Mode: {meta.state['mode']}")

while True:
    try:
        cmd_data, cmd_sha = gh_get(CMD_URL)
        if cmd_data and cmd_data.get('cmd_id', 0) > last_cmd_id:
            current_cmd_id = cmd_data['cmd_id']
            cmd = cmd_data.get('cmd', '')
            log(f"[CMD] Received CMD {current_cmd_id}")
            
            output, success = execute_with_healing(cmd, current_cmd_id)
            meta.record(current_cmd_id, success, output[:200] if not success else "")
            
            # Push result
            res_data, res_sha = gh_get(RES_URL)
            if res_sha:
                result_payload = {
                    "cmd_id": current_cmd_id,
                    "res": output[:20000],
                    "success": success,
                    "meta_mode": meta.state["mode"],
                    "timestamp": datetime.now().isoformat()
                }
                if gh_put(RES_URL, result_payload, res_sha, f"V10 Res {current_cmd_id}"):
                    last_cmd_id = current_cmd_id
                    log(f"[PUSH] Result delivered to Blackboard (CMD {current_cmd_id})")
                else:
                    log(f"[PUSH] Failed to push result. Will retry.")
    except Exception as e:
        log(f"[LOOP] Error: {e}")
    
    time.sleep(5)
