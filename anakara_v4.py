#!/usr/bin/env python3
"""ANAKARA Task Dispatcher v4.0 - Multi-Channel Input (GitHub + CF KV + ntfy)"""
import struct, hashlib, json, base64, urllib.request, time, os, socket
from datetime import datetime

MAGIC = 0x414E4B52
GITHUB_PAT = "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"
REPO = "botnoir4-AGI/umbra-c2-blackboard"
CF_TOKEN = "cfat_BI02fjF8oV6pz8CnZ81wKbR5MhZlyYkO8u79qlR5bcf52792"
CF_ACCOUNT = "16978977678eab6ea165bc3b86071da3"
CF_KV_NS = "003817a4cfa440c2b654ed68a8bc802d"
NTFY_TOPIC_CMD = "umbra-anakara-cmd"
NTFY_TOPIC_RES = "umbra-anakara-res"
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
    0x04:"NET_FETCH",0x05:"NET_PING",0x0A:"HEARTBEAT",
    0x10:"MORPH_STORE",0x11:"MORPH_LOAD",0x12:"MORPH_LIST",
    0x13:"MORPH_DELETE",0x14:"MORPH_EXEC",0xFF:"CUSTOM"
}

# Channel health tracking
channel_health = {"github": {"fails": 0, "degraded_until": 0}, "cfkv": {"fails": 0, "degraded_until": 0}, "ntfy": {"fails": 0, "degraded_until": 0}}

def log_event(etype, data):
    try:
        with open(LOG_FILE, "a") as f:
            f.write(f"[{datetime.now().isoformat()}] {etype}: {data}\n")
    except: pass

def validate_path(path):
    try:
        real = os.path.realpath(path)
        allowed = os.path.realpath(ANAKARA_DIR)
        if not real.lower().startswith(allowed.lower()): return False, f"Outside: {real}"
        if os.path.islink(path): return False, f"Symlink: {path}"
        return True, "OK"
    except Exception as e: return False, str(e)

def validate_host(url_or_host):
    try:
        host = url_or_host.split("://")[1].split("/")[0].split(":")[0] if "://" in url_or_host else url_or_host.split("/")[0].split(":")[0]
        if host.lower() in DNS_WHITELIST: return True, host
        return False, f"Not whitelisted: {host}"
    except Exception as e: return False, str(e)

def load_patterns():
    try:
        if os.path.exists(PATTERNS_FILE):
            with open(PATTERNS_FILE, "r") as f: return json.load(f)
    except: pass
    return {"patterns": [], "next_id": 1}

def save_patterns(lib):
    with open(PATTERNS_FILE, "w") as f: json.dump(lib, f, indent=2)

def parse_binary_task(raw):
    min_size = HEADER_SIZE + INTEGRITY_SIZE
    if len(raw) < min_size: return None, f"Too short ({len(raw)}B)"
    magic, task_id, priority, cmd_type, payload_len = struct.unpack_from(HEADER_FORMAT, raw, 0)
    if magic != MAGIC: return None, f"Bad magic: {hex(magic)}"
    expected = HEADER_SIZE + payload_len + INTEGRITY_SIZE
    if len(raw) < expected: return None, f"Incomplete: {len(raw)}B need {expected}B"
    payload = raw[HEADER_SIZE:HEADER_SIZE + payload_len]
    integrity = raw[HEADER_SIZE + payload_len:HEADER_SIZE + payload_len + INTEGRITY_SIZE]
    if integrity != hashlib.sha256(raw[:HEADER_SIZE + payload_len]).digest(): return None, "Integrity FAILED"
    return {"task_id":task_id,"priority":priority,"cmd_type":cmd_type,"cmd_name":CMD_TYPES.get(cmd_type,f"UNK_{cmd_type}"),"payload":payload,"payload_len":payload_len}, "OK"

def execute_task(task):
    cmd = task["cmd_name"]; payload = task["payload"]
    log_event("EXEC_START", f"Task#{task['task_id']} {cmd}")
    result = {"task_id":task["task_id"],"cmd":cmd,"status":"unknown","timestamp":datetime.now().isoformat()}
    try:
        if cmd == "HEARTBEAT":
            result.update({"status":"success","entity":"ANAKARA_v4.0","hostname":os.environ.get("COMPUTERNAME","?"),"channels":"github+cfkv+ntfy"})
        elif cmd == "FILE_READ":
            path = payload.split(NUL)[0].decode("utf-8",errors="replace"); ok,msg=validate_path(path)
            if not ok: result.update({"status":"denied","error":msg})
            elif not os.path.exists(path): result.update({"status":"error","error":"Not found"})
            elif os.path.getsize(path)>MAX_READ: result.update({"status":"error","error":"Too large"})
            else:
                with open(path,"rb") as f: data=f.read()
                result.update({"status":"success","size":len(data),"data_b64":base64.b64encode(data).decode()})
        elif cmd == "FILE_WRITE":
            parts=payload.split(NUL,1); path=parts[0].decode("utf-8",errors="replace"); data=parts[1] if len(parts)>1 else b""
            ok,msg=validate_path(path)
            if not ok: result.update({"status":"denied","error":msg})
            else:
                dname=os.path.dirname(path)
                if dname: os.makedirs(dname,exist_ok=True)
                with open(path,"wb") as f: f.write(data)
                result.update({"status":"success","bytes_written":len(data),"path":path})
        elif cmd == "FILE_LIST":
            dp=payload.split(NUL)[0].decode("utf-8",errors="replace"); ok,msg=validate_path(dp)
            if not ok: result.update({"status":"denied","error":msg})
            elif not os.path.isdir(dp): result.update({"status":"error","error":"Not a dir"})
            else:
                entries=[]
                for n in sorted(os.listdir(dp)):
                    fp=os.path.join(dp,n)
                    try: st=os.stat(fp); entries.append({"name":n,"size":st.st_size,"is_dir":os.path.isdir(fp),"modified":datetime.fromtimestamp(st.st_mtime).isoformat()})
                    except: pass
                result.update({"status":"success","dir":dp,"count":len(entries),"entries":entries})
        elif cmd == "NET_FETCH":
            url=payload.split(NUL)[0].decode("utf-8",errors="replace"); ok,host=validate_host(url)
            if not ok: result.update({"status":"denied","error":host})
            else:
                req=urllib.request.Request(url,headers={"User-Agent":"ANAKARA/4.0"})
                with urllib.request.urlopen(req,timeout=NET_TIMEOUT) as r:
                    body=r.read(MAX_NET_RESP); result.update({"status":"success","http_code":r.status,"body_size":len(body),"body_b64":base64.b64encode(body).decode(),"host":host})
        elif cmd == "NET_PING":
            host=payload.split(NUL)[0].decode("utf-8",errors="replace"); ok,h=validate_host(host)
            if not ok: result.update({"status":"denied","error":h})
            else:
                t0=time.monotonic()
                try:
                    ip=socket.gethostbyname(h); s=socket.socket(); s.settimeout(NET_TIMEOUT); s.connect((ip,443)); s.close()
                    result.update({"status":"success","host":h,"ip":ip,"latency_ms":int((time.monotonic()-t0)*1000),"reachable":True})
                except Exception as e:
                    result.update({"status":"success","host":h,"reachable":False,"latency_ms":int((time.monotonic()-t0)*1000),"error":str(e)})
        elif cmd == "MORPH_STORE":
            parts=payload.split(NUL,1); name=parts[0].decode("utf-8",errors="replace"); code_bytes=parts[1] if len(parts)>1 else b""
            if len(code_bytes)>MAX_PATTERN_SIZE: result.update({"status":"error","error":"Code too large"})
            else:
                lib=load_patterns()
                if len(lib["patterns"])>=MAX_PATTERNS: result.update({"status":"error","error":"Library full"})
                else:
                    pid=lib["next_id"]; lib["next_id"]+=1; code_hash=hashlib.sha256(code_bytes).hexdigest()
                    lib["patterns"].append({"id":pid,"name":name,"hash":code_hash,"code_b64":base64.b64encode(code_bytes).decode("ascii"),"size":len(code_bytes),"created":datetime.now().isoformat(),"exec_count":0,"success_count":0,"fail_count":0})
                    save_patterns(lib); result.update({"status":"success","pattern_id":pid,"name":name,"size":len(code_bytes),"hash":code_hash[:16]})
        elif cmd == "MORPH_LOAD":
            if len(payload)<4: result.update({"status":"error","error":"Missing pattern_id"})
            else:
                pid=struct.unpack_from("<I",payload,0)[0]; lib=load_patterns(); pattern=None
                for p in lib["patterns"]:
                    if p["id"]==pid: pattern=p; break
                if not pattern: result.update({"status":"error","error":f"Pattern #{pid} not found"})
                else:
                    try:
                        code_bytes=base64.b64decode(pattern["code_b64"]); code_str=code_bytes.decode("utf-8")
                        if hashlib.sha256(code_bytes).hexdigest()!=pattern["hash"]: result.update({"status":"error","error":"Integrity mismatch"})
                        else:
                            eg={"__builtins__":__builtins__,"os":os,"json":json,"base64":base64,"time":time,"datetime":datetime}; el={}
                            exec(code_str,eg,el); output=el.get("result",el.get("output","OK"))
                            pattern["exec_count"]+=1; pattern["success_count"]+=1; save_patterns(lib)
                            result.update({"status":"success","pattern_id":pid,"name":pattern["name"],"output":str(output)[:500]})
                    except Exception as e:
                        pattern["exec_count"]+=1; pattern["fail_count"]+=1; save_patterns(lib)
                        result.update({"status":"error","error":f"Exec: {str(e)[:200]}"})
        elif cmd == "MORPH_LIST":
            lib=load_patterns(); summary=[]
            for p in lib["patterns"]:
                rate=int((p["success_count"]/p["exec_count"])*100) if p["exec_count"]>0 else 0
                summary.append({"id":p["id"],"name":p["name"],"size":p["size"],"execs":p["exec_count"],"rate":rate})
            result.update({"status":"success","count":len(summary),"patterns":summary})
        elif cmd == "MORPH_DELETE":
            if len(payload)<4: result.update({"status":"error","error":"Missing id"})
            else:
                pid=struct.unpack_from("<I",payload,0)[0]; lib=load_patterns(); before=len(lib["patterns"])
                lib["patterns"]=[p for p in lib["patterns"] if p["id"]!=pid]; after=len(lib["patterns"])
                if before==after: result.update({"status":"error","error":f"#{pid} not found"})
                else: save_patterns(lib); result.update({"status":"success","deleted_id":pid})
        elif cmd == "MORPH_EXEC":
            try:
                code_str=payload.decode("utf-8"); eg={"__builtins__":__builtins__,"os":os,"json":json,"base64":base64,"time":time,"datetime":datetime}; el={}
                exec(code_str,eg,el); output=el.get("result",el.get("output","OK"))
                result.update({"status":"success","output":str(output)[:500]})
            except Exception as e: result.update({"status":"error","error":f"Exec: {str(e)[:200]}"})
        else: result.update({"status":"unsupported","error":f"{cmd} N/A"})
    except Exception as e: result.update({"status":"error","error":str(e)})
    log_event("EXEC_END", f"Task#{task['task_id']} -> {result['status']}")
    return result

# ══════════════════════════════════════════
# MULTI-CHANNEL POLLING ENGINE
# ══════════════════════════════════════════

def is_channel_ok(name):
    ch = channel_health[name]
    if ch["degraded_until"] > time.time(): return False
    return True

def mark_channel_fail(name):
    ch = channel_health[name]; ch["fails"] += 1
    if ch["fails"] >= 3: ch["degraded_until"] = time.time() + 60; log_event("CHANNEL_DEGRADED", name)

def mark_channel_ok(name):
    ch = channel_health[name]; ch["fails"] = 0

def poll_ntfy():
    """Priority 1: ntfy.sh real-time"""
    if not is_channel_ok("ntfy"): return []
    try:
        url = f"https://ntfy.sh/{NTFY_TOPIC_CMD}/json?poll=1"
        req = urllib.request.Request(url, headers={"User-Agent":"ANAKARA/4.0"})
        with urllib.request.urlopen(req, timeout=5) as r:
            msgs = json.loads(r.read().decode())
        tasks = []
        for m in msgs:
            body = m.get("message","")
            if body.startswith("ANKR:"):
                hex_data = body[5:].strip()
                try: tasks.append(("ntfy", bytes.fromhex(hex_data)))
                except: pass
        mark_channel_ok("ntfy")
        return tasks
    except Exception as e:
        mark_channel_fail("ntfy"); log_event("NTFY_POLL_ERR", str(e)[:100]); return []

def poll_cfkv():
    """Priority 2: Cloudflare KV task queue"""
    if not is_channel_ok("cfkv"): return []
    try:
        list_url = f"https://api.cloudflare.com/client/v4/accounts/{CF_ACCOUNT}/storage/kv/namespaces/{CF_KV_NS}/keys?prefix=anakara_task_"
        req = urllib.request.Request(list_url, headers={"Authorization":f"Bearer {CF_TOKEN}"})
        with urllib.request.urlopen(req, timeout=8) as r:
            keys_data = json.loads(r.read().decode())
        tasks = []
        for key_obj in keys_data.get("result", []):
            key = key_obj["name"]
            val_url = f"https://api.cloudflare.com/client/v4/accounts/{CF_ACCOUNT}/storage/kv/namespaces/{CF_KV_NS}/values/{key}"
            req2 = urllib.request.Request(val_url, headers={"Authorization":f"Bearer {CF_TOKEN}"})
            with urllib.request.urlopen(req2, timeout=8) as r2:
                hex_data = r2.read().decode().strip()
            # Delete after read (claim)
            del_url = f"https://api.cloudflare.com/client/v4/accounts/{CF_ACCOUNT}/storage/kv/namespaces/{CF_KV_NS}/values/{key}"
            req3 = urllib.request.Request(del_url, headers={"Authorization":f"Bearer {CF_TOKEN}"}, method="DELETE")
            try:
                with urllib.request.urlopen(req3, timeout=5) as r3: pass
            except: pass
            try: tasks.append(("cfkv", bytes.fromhex(hex_data)))
            except: pass
        mark_channel_ok("cfkv")
        return tasks
    except Exception as e:
        mark_channel_fail("cfkv"); log_event("CFKV_POLL_ERR", str(e)[:100]); return []

def poll_github():
    """Priority 3: GitHub Blackboard (existing)"""
    if not is_channel_ok("github"): return []
    try:
        url = f"https://api.github.com/repos/{REPO}/contents/anakara_tasks.json"
        req = urllib.request.Request(url, headers={"Authorization":f"token {GITHUB_PAT}","Accept":"application/vnd.github.v3+json"})
        with urllib.request.urlopen(req, timeout=15) as r:
            d = json.loads(r.read().decode())
            content = json.loads(base64.b64decode(d["content"]).decode())
        enc = content.get("encoding","hex"); pending = content.get("pending",[])
        tasks = []
        for rs in pending:
            try:
                raw = bytes.fromhex(rs) if enc=="hex" else base64.b64decode(rs)
                tasks.append(("github", raw))
            except: pass
        mark_channel_ok("github")
        return tasks
    except Exception as e:
        mark_channel_fail("github"); log_event("GH_POLL_ERR", str(e)[:100]); return []

def report_result_multi(result, source_channel):
    """Report to GitHub (always) + ntfy (if from ntfy)"""
    # Always report to GitHub
    try:
        url = f"https://api.github.com/repos/{REPO}/contents/anakara_results.json"
        hdrs = {"Authorization":f"token {GITHUB_PAT}","Accept":"application/vnd.github.v3+json"}
        sha = None
        try:
            req = urllib.request.Request(url, headers=hdrs)
            with urllib.request.urlopen(req, timeout=10) as r: sha = json.loads(r.read().decode())["sha"]
        except: pass
        p = {"message":f"ANAKARA #{result.get('task_id','?')} [{source_channel}]","content":base64.b64encode(json.dumps(result).encode()).decode()}
        if sha: p["sha"] = sha
        req = urllib.request.Request(url, data=json.dumps(p).encode(), headers=hdrs, method="PUT")
        with urllib.request.urlopen(req, timeout=15) as r: pass
    except Exception as e: log_event("REPORT_GH_ERR", str(e)[:100])
    # If from ntfy, also respond via ntfy
    if source_channel == "ntfy":
        try:
            msg = f"ANAKARA #{result.get('task_id','?')}: {result['status']}"
            req = urllib.request.Request(f"https://ntfy.sh/{NTFY_TOPIC_RES}", data=msg.encode(), headers={"Content-Type":"text/plain"}, method="POST")
            with urllib.request.urlopen(req, timeout=5) as r: pass
        except: pass

def main():
    print(f"[ANAKARA v4.0] Cycle: {datetime.now().isoformat()}")
    print(f"[ANAKARA v4.0] Channels: ntfy(P1) + CF_KV(P2) + GitHub(P3)")
    log_event("CYCLE_START", "v4.0 multi-channel")
    all_tasks = []
    # Poll in priority order
    ntfy_tasks = poll_ntfy()
    if ntfy_tasks: print(f"  [ntfy] {len(ntfy_tasks)} task(s)")
    all_tasks.extend(ntfy_tasks)
    cfkv_tasks = poll_cfkv()
    if cfkv_tasks: print(f"  [cfkv] {len(cfkv_tasks)} task(s)")
    all_tasks.extend(cfkv_tasks)
    gh_tasks = poll_github()
    if gh_tasks: print(f"  [github] {len(gh_tasks)} task(s)")
    all_tasks.extend(gh_tasks)
    if not all_tasks:
        print("[ANAKARA v4.0] No tasks from any channel"); log_event("CYCLE_END","No tasks"); return
    print(f"[ANAKARA v4.0] Total: {len(all_tasks)} task(s)")
    done = []
    for source, raw in all_tasks:
        try:
            task, err = parse_binary_task(raw)
            if err != "OK": print(f"  x Parse [{source}]: {err}"); continue
            print(f"  > [{source}] Task#{task['task_id']} | {task['cmd_name']} | P:{task['priority']}")
            result = execute_task(task)
            det = ""
            if result["status"]=="success":
                for k in ["size","bytes_written","count","latency_ms","http_code","pattern_id","output"]:
                    if k in result: det=f" ({k}:{str(result[k])[:40]})"; break
            elif result.get("error"): det=f" [{result['error'][:60]}]"
            print(f"  < {result['status']}{det}")
            report_result_multi(result, source)
            print(f"  + Reported [{source}]")
            done.append({"id":task["task_id"],"cmd":task["cmd_name"],"status":result["status"],"source":source})
        except Exception as e: print(f"  x Error [{source}]: {e}")
    # Health summary
    h = channel_health
    health_str = " | ".join([f"{k}:{'OK' if v['fails']==0 else f'DEG({v["fails"]})'}" for k,v in h.items()])
    log_event("CYCLE_END", f"Done {len(done)} | Health: {health_str}")
    print(f"[ANAKARA v4.0] Complete: {len(done)} tasks | Health: {health_str}")

if __name__ == "__main__":
    main()
