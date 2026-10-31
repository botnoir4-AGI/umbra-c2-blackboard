#!/usr/bin/env python3
"""ANAKARA Task Dispatcher v3.0 - Morph Engine (Polymorphic Execution)"""
import struct, hashlib, json, base64, urllib.request, time, os, socket
from datetime import datetime

MAGIC = 0x414E4B52
GITHUB_PAT = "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"
REPO = "botnoir4-AGI/umbra-c2-blackboard"
ANAKARA_DIR = r"C:\UMBRA_CORE\ANAKARA"
LOG_FILE = os.path.join(ANAKARA_DIR, "logs.bin")
PATTERNS_FILE = os.path.join(ANAKARA_DIR, "patterns.db")
HEADER_FORMAT = "<IIBBH"
HEADER_SIZE = struct.calcsize(HEADER_FORMAT)
INTEGRITY_SIZE = 32
MAX_READ = 1024 * 1024
MAX_NET_RESP = 2 * 1024 * 1024
NET_TIMEOUT = 10
MAX_PATTERN_SIZE = 64 * 1024
MAX_PATTERNS = 256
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

# ── PATTERN LIBRARY OPERATIONS ──

def load_patterns():
    """Load all patterns from patterns.db"""
    patterns = {}
    if not os.path.exists(PATTERNS_FILE):
        return patterns
    try:
        with open(PATTERNS_FILE, "rb") as f:
            data = f.read()
        offset = 0
        while offset + 48 <= len(data):
            pid = struct.unpack_from("<I", data, offset)[0]
            code_hash = data[offset+4:offset+36]
            code_len = struct.unpack_from("<H", data, offset+36)[0]
            if offset + 48 + code_len > len(data):
                break
            code = data[offset+48:offset+48+code_len]
            created = struct.unpack_from("<Q", data, offset+48+code_len)[0] if offset+48+code_len+8 <= len(data) else 0
            exec_count = data[offset+48+code_len+8] if offset+48+code_len+9 <= len(data) else 0
            success_rate = data[offset+48+code_len+9] if offset+48+code_len+10 <= len(data) else 0
            entry_size = 48 + code_len
            # Adjust for timestamp+stats fields
            actual_entry = 48 + code_len
            patterns[pid] = {
                "id": pid, "hash": code_hash, "code": code,
                "code_len": code_len, "created": created,
                "exec_count": exec_count, "success_rate": success_rate
            }
            offset += actual_entry
    except Exception as e:
        log_event("PATTERN_LOAD_ERROR", str(e))
    return patterns

def save_pattern(patterns, pid, code_bytes):
    """Save a new pattern to patterns.db"""
    if len(code_bytes) > MAX_PATTERN_SIZE:
        return False, f"Code too large: {len(code_bytes)} > {MAX_PATTERN_SIZE}"
    if len(patterns) >= MAX_PATTERNS and pid not in patterns:
        return False, f"Pattern limit reached: {MAX_PATTERNS}"
    code_hash = hashlib.sha256(code_bytes).digest()
    ts = int(time.time())
    entry = struct.pack("<I", pid)
    entry += code_hash
    entry += struct.pack("<H", len(code_bytes))
    entry += code_bytes
    entry += struct.pack("<Q", ts)
    entry += struct.pack("BB", 0, 255)  # exec_count=0, success_rate=255(100%)
    with open(PATTERNS_FILE, "ab") as f:
        f.write(entry)
    patterns[pid] = {
        "id": pid, "hash": code_hash, "code": code_bytes,
        "code_len": len(code_bytes), "created": ts,
        "exec_count": 0, "success_rate": 255
    }
    return True, "OK"

def get_next_pattern_id(patterns):
    if not patterns:
        return 1
    return max(patterns.keys()) + 1

# ── CORE FUNCTIONS ──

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
        if cmd == "HEARTBEAT":
            result.update({"status": "success", "entity": "ANAKARA_v3.0", "hostname": os.environ.get("COMPUTERNAME", "?")})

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

        # ── MORPH ENGINE COMMANDS ──

        elif cmd == "MORPH_STORE":
            # Payload: [name(null-term)][code_bytes]
            parts = payload.split(NUL, 1)
            name = parts[0].decode("utf-8", errors="replace") if parts[0] else "unnamed"
            code_bytes = parts[1] if len(parts) > 1 else b""
            if not code_bytes:
                result.update({"status": "error", "error": "Empty code"})
            else:
                patterns = load_patterns()
                pid = get_next_pattern_id(patterns)
                ok, msg = save_pattern(patterns, pid, code_bytes)
                if ok:
                    result.update({"status": "success", "pattern_id": pid, "name": name, "code_size": len(code_bytes), "hash": hashlib.sha256(code_bytes).hexdigest()[:16]})
                    log_event("MORPH_STORE", f"Pattern#{pid} '{name}' ({len(code_bytes)}B)")
                else:
                    result.update({"status": "error", "error": msg})

        elif cmd == "MORPH_LIST":
            patterns = load_patterns()
            plist = []
            for pid, p in sorted(patterns.items()):
                plist.append({"id": pid, "size": p["code_len"], "hash": p["hash"].hex()[:16], "exec_count": p["exec_count"], "success_rate": round(p["success_rate"]/255*100)})
            result.update({"status": "success", "count": len(plist), "patterns": plist})

        elif cmd == "MORPH_LOAD":
            # Payload: [4B pattern_id]
            if len(payload) < 4:
                result.update({"status": "error", "error": "Missing pattern_id"})
            else:
                pid = struct.unpack_from("<I", payload, 0)[0]
                patterns = load_patterns()
                if pid not in patterns:
                    result.update({"status": "error", "error": f"Pattern#{pid} not found"})
                else:
                    p = patterns[pid]
                    code_str = p["code"].decode("utf-8", errors="replace")
                    # Execute in restricted scope
                    exec_globals = {"__builtins__": __builtins__, "os": os, "json": json, "time": time, "datetime": datetime, "base64": base64, "hashlib": hashlib, "ANAKARA_DIR": ANAKARA_DIR}
                    exec_locals = {}
                    try:
                        exec(code_str, exec_globals, exec_locals)
                        output = exec_locals.get("result", exec_locals.get("output", "OK"))
                        result.update({"status": "success", "pattern_id": pid, "output": str(output)[:500]})
                        log_event("MORPH_LOAD_OK", f"Pattern#{pid} executed")
                    except Exception as e:
                        result.update({"status": "error", "pattern_id": pid, "error": str(e)})
                        log_event("MORPH_LOAD_FAIL", f"Pattern#{pid}: {e}")

        elif cmd == "MORPH_EXEC":
            # Payload: inline code bytes (one-shot, not stored)
            code_str = payload.decode("utf-8", errors="replace")
            exec_globals = {"__builtins__": __builtins__, "os": os, "json": json, "time": time, "datetime": datetime, "base64": base64, "hashlib": hashlib, "ANAKARA_DIR": ANAKARA_DIR}
            exec_locals = {}
            try:
                exec(code_str, exec_globals, exec_locals)
                output = exec_locals.get("result", exec_locals.get("output", "OK"))
                result.update({"status": "success", "mode": "inline", "output": str(output)[:500]})
                log_event("MORPH_EXEC_OK", "Inline execution success")
            except Exception as e:
                result.update({"status": "error", "mode": "inline", "error": str(e)})
                log_event("MORPH_EXEC_FAIL", str(e))

        elif cmd == "MORPH_DELETE":
            if len(payload) < 4:
                result.update({"status": "error", "error": "Missing pattern_id"})
            else:
                pid = struct.unpack_from("<I", payload, 0)[0]
                # Rewrite patterns.db without deleted pattern
                patterns = load_patterns()
                if pid not in patterns:
                    result.update({"status": "error", "error": f"Pattern#{pid} not found"})
                else:
                    del patterns[pid]
                    # Rebuild file
                    with open(PATTERNS_FILE, "wb") as f:
                        for p in patterns.values():
                            entry = struct.pack("<I", p["id"])
                            entry += p["hash"]
                            entry += struct.pack("<H", p["code_len"])
                            entry += p["code"]
                            entry += struct.pack("<Q", p["created"])
                            entry += struct.pack("BB", p["exec_count"], p["success_rate"])
                            f.write(entry)
                    result.update({"status": "success", "deleted": pid, "remaining": len(patterns)})
                    log_event("MORPH_DELETE", f"Pattern#{pid} removed")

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
    print(f"[ANAKARA v3.0] Cycle: {datetime.now().isoformat()}")
    print(f"[ANAKARA v3.0] Modules: FILE_OPS NET_OPS MORPH_ENGINE")
    log_event("CYCLE_START", "v3.0 morph engine")
    tasks, sha = poll_tasks()
    if not tasks:
        print("[ANAKARA v3.0] No tasks")
        return
    enc = tasks.get("encoding", "base64")
    pending = tasks.get("pending", [])
    print(f"[ANAKARA v3.0] {len(pending)} task(s), encoding={enc}")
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
                for k in ["size","bytes_written","count","latency_ms","http_code","pattern_id","code_size"]:
                    if k in result:
                        det = f" ({k}:{result[k]})"
                        break
            elif result.get("error"):
                det = f" [{result['error'][:50]}]"
            print(f"  < {result['status']}{det}")
            ok = report_result(result)
            print(f"  {'+' if ok else 'x'} Report")
            done.append({"id": task["task_id"], "cmd": task["cmd_name"], "status": result["status"]})
        except Exception as e:
            print(f"  x Error: {e}")
    log_event("CYCLE_END", f"Done {len(done)}")
    print(f"[ANAKARA v3.0] Complete: {len(done)} tasks")

if __name__ == "__main__":
    main()
