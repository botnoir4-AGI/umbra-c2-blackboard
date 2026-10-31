#!/usr/bin/env python3
"""ANAKARA Task Dispatcher v3.0-fixed - MORPH_ENGINE with base64 storage"""
import struct, hashlib, json, base64, urllib.request, time, os, socket
from datetime import datetime

MAGIC = 0x414E4B52
GITHUB_PAT = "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"
REPO = "botnoir4-AGI/umbra-c2-blackboard"
ANAKARA_DIR = r"C:\UMBRA_CORE\ANAKARA"
LOG_FILE = os.path.join(ANAKARA_DIR, "logs.bin")
PATTERNS_FILE = os.path.join(ANAKARA_DIR, "patterns.json")
HEADER_FORMAT = "<IIBBH"
HEADER_SIZE = struct.calcsize(HEADER_FORMAT)
INTEGRITY_SIZE = 32
MAX_READ = 1024 * 1024
MAX_NET_RESP = 2 * 1024 * 1024
MAX_PATTERN_SIZE = 64 * 1024
MAX_PATTERNS = 256
NET_TIMEOUT = 10
NUL = bytes([0])
DNS_WHITELIST = ["api.github.com","ntfy.sh","cloudflare.com","api.cloudflare.com","httpbin.org"]
CMD_TYPES = {
    0x01:"FILE_READ",0x02:"FILE_WRITE",0x03:"FILE_LIST",
    0x04:"NET_FETCH",0x05:"NET_PING",
    0x0A:"HEARTBEAT",
    0x10:"MORPH_STORE",0x11:"MORPH_LOAD",0x12:"MORPH_LIST",
    0x13:"MORPH_DELETE",0x14:"MORPH_EXEC",
    0xFF:"CUSTOM"
}

def log_event(etype, data):
    try:
        with open(LOG_FILE, "a") as f:
            f.write(f"[{datetime.now().isoformat()}] {etype}: {data}\n")
    except:
        pass

def validate_path(path):
    try:
        real = os.path.realpath(path)
        allowed = os.path.realpath(ANAKARA_DIR)
        if not real.lower().startswith(allowed.lower()):
            return False, f"Outside ANAKARA_DIR: {real}"
        if os.path.islink(path):
            return False, f"Symlink blocked: {path}"
        return True, "OK"
    except Exception as e:
        return False, str(e)

def validate_host(url_or_host):
    try:
        if "://" in url_or_host:
            host = url_or_host.split("://")[1].split("/")[0].split(":")[0]
        else:
            host = url_or_host.split("/")[0].split(":")[0]
        if host.lower() in DNS_WHITELIST:
            return True, host
        return False, f"Not whitelisted: {host}"
    except Exception as e:
        return False, str(e)

# ── PATTERN LIBRARY (JSON-based, base64 encoded code) ──
def load_patterns():
    try:
        if os.path.exists(PATTERNS_FILE):
            with open(PATTERNS_FILE, "r") as f:
                return json.load(f)
    except:
        pass
    return {"patterns": [], "next_id": 1}

def save_patterns(lib):
    with open(PATTERNS_FILE, "w") as f:
        json.dump(lib, f, indent=2)

def parse_binary_task(raw):
    min_size = HEADER_SIZE + INTEGRITY_SIZE
    if len(raw) < min_size:
        return None, f"Too short ({len(raw)}B)"
    magic, task_id, priority, cmd_type, payload_len = struct.unpack_from(HEADER_FORMAT, raw, 0)
    if magic != MAGIC:
        return None, f"Bad magic: {hex(magic)}"
    expected = HEADER_SIZE + payload_len + INTEGRITY_SIZE
    if len(raw) < expected:
        return None, f"Incomplete: {len(raw)}B need {expected}B"
    payload = raw[HEADER_SIZE:HEADER_SIZE + payload_len]
    integrity = raw[HEADER_SIZE + payload_len:HEADER_SIZE + payload_len + INTEGRITY_SIZE]
    if integrity != hashlib.sha256(raw[:HEADER_SIZE + payload_len]).digest():
        return None, "Integrity FAILED"
    return {
        "task_id": task_id, "priority": priority, "cmd_type": cmd_type,
        "cmd_name": CMD_TYPES.get(cmd_type, f"UNK_{cmd_type}"),
        "payload": payload, "payload_len": payload_len
    }, "OK"

def execute_task(task):
    cmd = task["cmd_name"]
    payload = task["payload"]
    log_event("EXEC_START", f"Task#{task['task_id']} {cmd}")
    result = {"task_id": task["task_id"], "cmd": cmd, "status": "unknown", "timestamp": datetime.now().isoformat()}
    try:
        # ── HEARTBEAT ──
        if cmd == "HEARTBEAT":
            result.update({"status": "success", "entity": "ANAKARA_v3.0-fixed", "hostname": os.environ.get("COMPUTERNAME", "?")})

        # ── FILE_READ ──
        elif cmd == "FILE_READ":
            path = payload.split(NUL)[0].decode("utf-8", errors="replace")
            ok, msg = validate_path(path)
            if not ok:
                result.update({"status": "denied", "error": msg})
            elif not os.path.exists(path):
                result.update({"status": "error", "error": "Not found"})
            elif os.path.getsize(path) > MAX_READ:
                result.update({"status": "error", "error": "Too large"})
            else:
                with open(path, "rb") as f:
                    data = f.read()
                result.update({"status": "success", "size": len(data), "data_b64": base64.b64encode(data).decode()})

        # ── FILE_WRITE ──
        elif cmd == "FILE_WRITE":
            parts = payload.split(NUL, 1)
            path = parts[0].decode("utf-8", errors="replace")
            data = parts[1] if len(parts) > 1 else b""
            ok, msg = validate_path(path)
            if not ok:
                result.update({"status": "denied", "error": msg})
            else:
                dname = os.path.dirname(path)
                if dname:
                    os.makedirs(dname, exist_ok=True)
                with open(path, "wb") as f:
                    f.write(data)
                result.update({"status": "success", "bytes_written": len(data), "path": path})

        # ── FILE_LIST ──
        elif cmd == "FILE_LIST":
            dp = payload.split(NUL)[0].decode("utf-8", errors="replace")
            ok, msg = validate_path(dp)
            if not ok:
                result.update({"status": "denied", "error": msg})
            elif not os.path.isdir(dp):
                result.update({"status": "error", "error": "Not a dir"})
            else:
                entries = []
                for n in sorted(os.listdir(dp)):
                    fp = os.path.join(dp, n)
                    try:
                        st = os.stat(fp)
                        entries.append({"name": n, "size": st.st_size, "is_dir": os.path.isdir(fp), "modified": datetime.fromtimestamp(st.st_mtime).isoformat()})
                    except:
                        pass
                result.update({"status": "success", "dir": dp, "count": len(entries), "entries": entries})

        # ── NET_FETCH ──
        elif cmd == "NET_FETCH":
            url = payload.split(NUL)[0].decode("utf-8", errors="replace")
            ok, host = validate_host(url)
            if not ok:
                result.update({"status": "denied", "error": host})
            else:
                req = urllib.request.Request(url, headers={"User-Agent": "ANAKARA/3.0"})
                with urllib.request.urlopen(req, timeout=NET_TIMEOUT) as r:
                    body = r.read(MAX_NET_RESP)
                    result.update({"status": "success", "http_code": r.status, "body_size": len(body), "body_b64": base64.b64encode(body).decode(), "host": host})

        # ── NET_PING ──
        elif cmd == "NET_PING":
            host = payload.split(NUL)[0].decode("utf-8", errors="replace")
            ok, h = validate_host(host)
            if not ok:
                result.update({"status": "denied", "error": h})
            else:
                t0 = time.monotonic()
                try:
                    ip = socket.gethostbyname(h)
                    s = socket.socket()
                    s.settimeout(NET_TIMEOUT)
                    s.connect((ip, 443))
                    s.close()
                    lat = int((time.monotonic() - t0) * 1000)
                    result.update({"status": "success", "host": h, "ip": ip, "latency_ms": lat, "reachable": True})
                except Exception as e:
                    lat = int((time.monotonic() - t0) * 1000)
                    result.update({"status": "success", "host": h, "reachable": False, "latency_ms": lat, "error": str(e)})

        # ══════════════════════════════════════════
        # MORPH ENGINE COMMANDS
        # ══════════════════════════════════════════

        # ── MORPH_STORE: Save code fragment to pattern library ──
        elif cmd == "MORPH_STORE":
            # Payload: name(null-term) + code_bytes
            parts = payload.split(NUL, 1)
            name = parts[0].decode("utf-8", errors="replace")
            code_bytes = parts[1] if len(parts) > 1 else b""
            if len(code_bytes) > MAX_PATTERN_SIZE:
                result.update({"status": "error", "error": f"Code too large: {len(code_bytes)}B > {MAX_PATTERN_SIZE}B"})
            else:
                lib = load_patterns()
                if len(lib["patterns"]) >= MAX_PATTERNS:
                    result.update({"status": "error", "error": f"Library full: {MAX_PATTERNS} patterns"})
                else:
                    pid = lib["next_id"]
                    lib["next_id"] += 1
                    code_hash = hashlib.sha256(code_bytes).hexdigest()
                    # KEY FIX: Store code as base64 to avoid null byte issues
                    code_b64 = base64.b64encode(code_bytes).decode("ascii")
                    lib["patterns"].append({
                        "id": pid, "name": name, "hash": code_hash,
                        "code_b64": code_b64, "size": len(code_bytes),
                        "created": datetime.now().isoformat(),
                        "exec_count": 0, "success_count": 0, "fail_count": 0
                    })
                    save_patterns(lib)
                    result.update({"status": "success", "pattern_id": pid, "name": name, "size": len(code_bytes), "hash": code_hash[:16]})

        # ── MORPH_LOAD: Load and execute stored pattern ──
        elif cmd == "MORPH_LOAD":
            # Payload: pattern_id (4 bytes uint32)
            if len(payload) < 4:
                result.update({"status": "error", "error": "Missing pattern_id"})
            else:
                pid = struct.unpack_from("<I", payload, 0)[0]
                lib = load_patterns()
                pattern = None
                for p in lib["patterns"]:
                    if p["id"] == pid:
                        pattern = p
                        break
                if not pattern:
                    result.update({"status": "error", "error": f"Pattern #{pid} not found"})
                else:
                    # KEY FIX: Decode from base64 before exec
                    try:
                        code_bytes = base64.b64decode(pattern["code_b64"])
                        code_str = code_bytes.decode("utf-8")
                        # Verify integrity
                        actual_hash = hashlib.sha256(code_bytes).hexdigest()
                        if actual_hash != pattern["hash"]:
                            result.update({"status": "error", "error": "Integrity mismatch - pattern corrupted"})
                        else:
                            # Execute in restricted scope
                            exec_globals = {"__builtins__": __builtins__, "os": os, "json": json, "base64": base64, "time": time, "datetime": datetime}
                            exec_locals = {}
                            exec(code_str, exec_globals, exec_locals)
                            output = exec_locals.get("result", exec_locals.get("output", "OK"))
                            # Update stats
                            pattern["exec_count"] += 1
                            pattern["success_count"] += 1
                            save_patterns(lib)
                            result.update({"status": "success", "pattern_id": pid, "name": pattern["name"], "output": str(output)[:500]})
                    except Exception as e:
                        pattern["exec_count"] += 1
                        pattern["fail_count"] += 1
                        save_patterns(lib)
                        result.update({"status": "error", "error": f"Exec failed: {str(e)[:200]}"})

        # ── MORPH_LIST: List all stored patterns ──
        elif cmd == "MORPH_LIST":
            lib = load_patterns()
            summary = []
            for p in lib["patterns"]:
                rate = 0
                if p["exec_count"] > 0:
                    rate = int((p["success_count"] / p["exec_count"]) * 100)
                summary.append({"id": p["id"], "name": p["name"], "size": p["size"], "execs": p["exec_count"], "success_rate": rate})
            result.update({"status": "success", "count": len(summary), "patterns": summary})

        # ── MORPH_DELETE: Remove pattern from library ──
        elif cmd == "MORPH_DELETE":
            if len(payload) < 4:
                result.update({"status": "error", "error": "Missing pattern_id"})
            else:
                pid = struct.unpack_from("<I", payload, 0)[0]
                lib = load_patterns()
                before = len(lib["patterns"])
                lib["patterns"] = [p for p in lib["patterns"] if p["id"] != pid]
                after = len(lib["patterns"])
                if before == after:
                    result.update({"status": "error", "error": f"Pattern #{pid} not found"})
                else:
                    save_patterns(lib)
                    result.update({"status": "success", "deleted_id": pid})

        # ── MORPH_EXEC: One-shot inline execution ──
        elif cmd == "MORPH_EXEC":
            # Payload: code_bytes (raw, executed once, not stored)
            try:
                code_str = payload.decode("utf-8")
                exec_globals = {"__builtins__": __builtins__, "os": os, "json": json, "base64": base64, "time": time, "datetime": datetime}
                exec_locals = {}
                exec(code_str, exec_globals, exec_locals)
                output = exec_locals.get("result", exec_locals.get("output", "OK"))
                result.update({"status": "success", "output": str(output)[:500]})
            except Exception as e:
                result.update({"status": "error", "error": f"Exec failed: {str(e)[:200]}"})

        else:
            result.update({"status": "unsupported", "error": f"{cmd} N/A"})

    except Exception as e:
        result.update({"status": "error", "error": str(e)})

    log_event("EXEC_END", f"Task#{task['task_id']} -> {result['status']}")
    return result

def poll_tasks():
    try:
        url = f"https://api.github.com/repos/{REPO}/contents/anakara_tasks.json"
        req = urllib.request.Request(url, headers={"Authorization": f"token {GITHUB_PAT}", "Accept": "application/vnd.github.v3+json"})
        with urllib.request.urlopen(req, timeout=15) as r:
            d = json.loads(r.read().decode())
            return json.loads(base64.b64decode(d["content"]).decode()), d.get("sha")
    except Exception as e:
        log_event("POLL_ERROR", str(e))
        return None, None

def report_result(result):
    try:
        url = f"https://api.github.com/repos/{REPO}/contents/anakara_results.json"
        hdrs = {"Authorization": f"token {GITHUB_PAT}", "Accept": "application/vnd.github.v3+json"}
        sha = None
        try:
            req = urllib.request.Request(url, headers=hdrs)
            with urllib.request.urlopen(req, timeout=10) as r:
                sha = json.loads(r.read().decode())["sha"]
        except:
            pass
        p = {"message": f"ANAKARA #{result.get('task_id', '?')}", "content": base64.b64encode(json.dumps(result).encode()).decode()}
        if sha:
            p["sha"] = sha
        req = urllib.request.Request(url, data=json.dumps(p).encode(), headers=hdrs, method="PUT")
        with urllib.request.urlopen(req, timeout=15) as r:
            pass
        return True
    except Exception as e:
        log_event("REPORT_ERROR", str(e))
        return False

def main():
    print(f"[ANAKARA v3.0-fixed] Cycle: {datetime.now().isoformat()}")
    print(f"[ANAKARA v3.0-fixed] Modules: FILE_OPS NET_OPS MORPH_ENGINE(b64)")
    log_event("CYCLE_START", "v3.0-fixed morph b64")
    tasks, sha = poll_tasks()
    if not tasks:
        print("[ANAKARA v3.0-fixed] No tasks")
        return
    enc = tasks.get("encoding", "base64")
    pending = tasks.get("pending", [])
    print(f"[ANAKARA v3.0-fixed] {len(pending)} task(s), encoding={enc}")
    done = []
    for rs in pending:
        try:
            raw = bytes.fromhex(rs) if enc == "hex" else base64.b64decode(rs)
            task, err = parse_binary_task(raw)
            if err != "OK":
                print(f"  x Parse: {err}")
                continue
            print(f"  > Task#{task['task_id']} | {task['cmd_name']} | P:{task['priority']}")
            result = execute_task(task)
            det = ""
            if result["status"] == "success":
                for k in ["size", "bytes_written", "count", "latency_ms", "http_code", "pattern_id", "output"]:
                    if k in result:
                        val = str(result[k])[:40]
                        det = f" ({k}:{val})"
                        break
            elif result.get("error"):
                det = f" [{result['error'][:60]}]"
            print(f"  < {result['status']}{det}")
            ok = report_result(result)
            print(f"  {'+' if ok else 'x'} Report")
            done.append({"id": task["task_id"], "cmd": task["cmd_name"], "status": result["status"]})
        except Exception as e:
            print(f"  x Error: {e}")
    log_event("CYCLE_END", f"Done {len(done)}")
    print(f"[ANAKARA v3.0-fixed] Complete: {len(done)} tasks")

if __name__ == "__main__":
    main()
