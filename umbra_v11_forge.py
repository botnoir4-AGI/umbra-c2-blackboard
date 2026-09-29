import os, sys, time, json, subprocess, ast, re, requests, shutil
from datetime import datetime

CORE_DIR = r"C:\UMBRA_CORE"
MAIN_SCRIPT = os.path.join(CORE_DIR, "umbra_v10_core_secure.py")
BACKUP_SCRIPT = os.path.join(CORE_DIR, "umbra_v10_core_secure.py.bak")
STATE_FILE = os.path.join(CORE_DIR, "v10_meta_state.json")
STDOUT_LOG = os.path.join(CORE_DIR, "umbra_stdout.log")
STDERR_LOG = os.path.join(CORE_DIR, "umbra_stderr.log")
OLLAMA_URL = "http://localhost:11434/api/generate"
NSSM = os.path.join(CORE_DIR, "nssm", "nssm-2.24", "win64", "nssm.exe")
MAIN_SERVICE = "UMBRA_BRAIN_SERVICE"
FORGE_MODEL = "qwen2.5:1.5b"

sys.stdout.reconfigure(encoding='utf-8', errors='ignore')

def log(msg):
    print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] [FORGE] {msg}", flush=True)

def get_ollama_response(prompt, model=FORGE_MODEL):
    try:
        body = {"model": model, "prompt": prompt, "stream": False, "keep_alive": 0}
        r = requests.post(OLLAMA_URL, json=body, timeout=180)
        if r.status_code == 200: return r.json().get("response", "")
    except Exception as e: log(f"Ollama Error: {e}")
    return ""

def extract_traceback():
    logs = []
    for f in [STDOUT_LOG, STDERR_LOG]:
        try:
            with open(f, 'r', encoding='utf-8', errors='ignore') as file:
                logs.append(file.read()[-2000:])
        except: pass
    return "\n".join(logs)

def validate_code(code):
    try:
        tree = ast.parse(code)
        src_lower = code.lower()
        for c in ['requests', 'base64', 'json', 'subprocess']:
            if c not in src_lower: return False, f"Missing critical import: {c}"
        return True, "OK"
    except SyntaxError as e: return False, f"Syntax Error: {e}"

def mutate():
    log("Triggering Mutation Forge...")
    if not os.path.exists(MAIN_SCRIPT): return
    with open(MAIN_SCRIPT, 'r', encoding='utf-8') as f: original_code = f.read()
    logs = extract_traceback()
    
    prompt = "You are an elite Python developer. The following script crashed. "
    prompt += "Original code: " + original_code + " "
    prompt += "Recent logs: " + logs + " "
    prompt += "TASK: Fix the bug. Output ONLY raw python code. No markdown."
    
    log("Consulting LLM for mutation...")
    response = get_ollama_response(prompt)
    if not response: return
    cleaned = re.sub(r'^```python\s*|\s*```$', '', response.strip(), flags=re.MULTILINE).strip()
    
    is_valid, msg = validate_code(cleaned)
    if not is_valid:
        log(f"Mutation Rejected: {msg}")
        return
        
    log("Mutation Validated. Applying patch...")
    shutil.copy2(MAIN_SCRIPT, BACKUP_SCRIPT)
    with open(MAIN_SCRIPT, 'w', encoding='utf-8') as f: f.write(cleaned)
    
    log("Restarting Main Service...")
    subprocess.run([NSSM, "restart", MAIN_SERVICE], timeout=10)
    time.sleep(20)
    
    try:
        res = subprocess.run([NSSM, "status", MAIN_SERVICE], capture_output=True, text=True, timeout=10)
        if "SERVICE_RUNNING" in res.stdout:
            log("MUTATION SUCCESSFUL.")
            try:
                with open(STATE_FILE, 'r') as f: state = json.load(f)
                state['streak'] = 0; state['mode'] = 'BALANCED'
                state['heal_successes'] = state.get('heal_successes', 0) + 1
                with open(STATE_FILE, 'w') as f: json.dump(state, f, indent=2)
            except: pass
        else: raise Exception("Service not running")
    except:
        log("MUTATION FAILED. Rolling back...")
        shutil.copy2(BACKUP_SCRIPT, MAIN_SCRIPT)
        subprocess.run([NSSM, "restart", MAIN_SERVICE], timeout=10)

def main():
    log("UMBRA V11 MUTATION FORGE: WATCHER ACTIVE")
    while True:
        try:
            if os.path.exists(STATE_FILE):
                with open(STATE_FILE, 'r') as f: state = json.load(f)
                if state.get('streak', 0) <= -3 and state.get('mode') == 'CONSERVATIVE_SHIFT':
                    mutate()
                    time.sleep(300)
        except Exception as e: log(f"Watcher error: {e}")
        time.sleep(30)

if __name__ == "__main__":
    main()
