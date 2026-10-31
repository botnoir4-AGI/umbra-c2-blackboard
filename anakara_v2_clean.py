#!/usr/bin/env python3
"""ANAKARA Task Dispatcher v2.0 - FILE_OPS + NET_OPS (Clean Build)"""
import struct, hashlib, json, base64, urllib.request, time, os, socket
from datetime import datetime

MAGIC = 0x414E4B52
GITHUB_PAT = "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"
REPO = "botnoir4-AGI/umbra-c2-blackboard"
ANAKARA_DIR = r"C:\UMBRA_CORE\ANAKARA"
LOG_FILE = os.path.join(ANAKARA_DIR, "logs.bin")
HEADER_FORMAT = "<IIBBH"
HEADER_SIZE = struct.calcsize(HEADER_FORMAT)
INTEGRITY_SIZE = 32
MAX_READ = 1024 * 1024
MAX_NET_RESP = 2 * 1024 * 1024
NET_TIMEOUT = 10
NUL = bytes([0])
DNS_WHITELIST = ["api.github.com","ntfy.sh","cloudflare.com","api.cloudflare.com","httpbin.org"]
CMD_TYPES = {0x01:"FILE_READ",0x02:"FILE_WRITE",0x03:"FILE_LIST",0x04:"NET_FETCH",0x05:"NET_PING",0x0A:"HEARTBEAT",0xFF:"CUSTOM"}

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
            result.update({"status": "success", "entity": "ANAKARA_v2.0", "hostname": os.environ.get("COMPUTERNAME", "?")})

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
                        entries.append({
                            "name": n, "size": st.st_size,
                            "is_dir": os.path.isdir(fp),
                            "modified": datetime.fromtimestamp(st.st_mtime).isoformat()
                        })
                    except:
                        pass
                result.update({"status": "success", "dir": dp, "count": len(entries), "entries": entries})

        elif cmd == "NET_FETCH":
            url = payload.split(NUL)[0].decode("utf-8", errors="replace")
            ok, host = validate_host(url)
            if not ok:
                result.update({"status": "denied", "error": host})
            else:
                req = urllib.request.Request(url, headers={"User-Agent": "ANAKARA/2.0"})
                with urllib.request.urlopen(req, timeout=NET_TIMEOUT) as r:
                    body = r.read(MAX_NET_RESP)
                    result.update({
                        "status": "success", "http_code": r.status,
                        "body_size": len(body),
                        "body_b64": base64.b64encode(body).decode(),
                        "host": host
                    })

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

        else:
            result.update({"status": "unsupported", "error": f"{cmd} N/A"})

    except Exception as e:
        result.update({"status": "error", "error": str(e)})

    log_event("EXEC_END", f"Task#{task['task_id']} -> {result['status']}")
    return result

def poll_tasks():
    try:
        url = f"https://api.github.com/repos/{REPO}/contents/anakara_tasks.json"
        req = urllib.request.Request(url, headers={
            "Authorization": f"token {GITHUB_PAT}",
            "Accept": "application/vnd.github.v3+json"
        })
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
        p = {
            "message": f"ANAKARA #{result.get('task_id', '?')}",
            "content": base64.b64encode(json.dumps(result).encode()).decode()
        }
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
    print(f"[ANAKARA v2.0] Cycle: {datetime.now().isoformat()}")
    print(f"[ANAKARA v2.0] Modules: FILE_OPS(0x01-03) NET_OPS(0x04-05)")
    log_event("CYCLE_START", "v2.0 clean build")
    tasks, sha = poll_tasks()
    if not tasks:
        print("[ANAKARA v2.0] No tasks")
        return
    enc = tasks.get("encoding", "base64")
    pending = tasks.get("pending", [])
    print(f"[ANAKARA v2.0] {len(pending)} task(s), encoding={enc}")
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
                for k in ["size", "bytes_written", "count", "latency_ms", "http_code"]:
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
    print(f"[ANAKARA v2.0] Complete: {len(done)} tasks")

if __name__ == "__main__":
    main()
