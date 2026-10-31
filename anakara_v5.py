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
ANTI_PATTERNS_FILE = os.path.join(ANAKARA_DIR, "anti_patterns.json")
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
    0x13:"MORPH_DELETE",0x14:"MORPH_EXEC",0x20:"EVOLUTION_RUN",0x21:"EVOLUTION_STATUS",0xFF:"CUSTOM"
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


def load_anti_patterns():
    try:
        if os.path.exists(ANTI_PATTERNS_FILE):
            with open(ANTI_PATTERNS_FILE,"r") as f: return json.load(f)
    except: pass
    return {"entries":[]}

def save_anti_patterns(reg):
    with open(ANTI_PATTERNS_FILE,"w") as f: json.dump(reg,f,indent=2)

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


def run_evolution():
    lib=load_patterns(); anti=load_anti_patterns(); now=datetime.now()
    stats={"purged_toxic":0,"purged_low_rate":0,"purged_stale":0,"promoted":0,"emergency":0,"before":len(lib["patterns"])}
    surviving=[]
    for p in lib["patterns"]:
        ec=p.get("exec_count",0); sc=p.get("success_count",0); fc=p.get("fail_count",0)
        rate=int((sc/ec)*100) if ec>0 else 0
        le=p.get("last_executed",p.get("created",now.isoformat()))
        if fc>=3 and sc==0: anti["entries"].append({"name":p["name"],"hash":p["hash"],"reason":"toxic","at":now.isoformat()}); stats["purged_toxic"]+=1; continue
        if ec>=10 and rate<30: anti["entries"].append({"name":p["name"],"hash":p["hash"],"reason":"low_rate","at":now.isoformat()}); stats["purged_low_rate"]+=1; continue
        try: di=(now-datetime.fromisoformat(le)).days
        except: di=0
        if di>7 and ec<3: stats["purged_stale"]+=1; continue
        if ec>=5 and rate>=90: p["trusted"]=True; stats["promoted"]+=1
        surviving.append(p)
    if len(surviving)>=MAX_PATTERNS*0.8:
        surviving.sort(key=lambda x:(x.get("success_count",0)/(x.get("exec_count",1)or 1)))
        ov=len(surviving)-int(MAX_PATTERNS*0.7); stats["emergency"]=ov; surviving=surviving[ov:]
    if len(anti["entries"])>100: anti["entries"]=anti["entries"][-100:]
    lib["patterns"]=surviving; save_patterns(lib); save_anti_patterns(anti)
    stats["after"]=len(surviving); stats["anti"]=len(anti["entries"])
    log_event("EVOLUTION",json.dumps(stats)); return stats

def execute_task(task):
    cmd = task["cmd_name"]; payload = task["payload"]
    log_event("EXEC_START", f"Task#{task['task_id']} {cmd}")
    result = {"task_id":task["task_id"],"cmd":cmd,"status":"unknown","timestamp":datetime.now().isoformat()}
    try:
        if cmd == "HEARTBEAT":
            result.update({"status":"success","entity":"ANAKARA_v5.0","hostname":os.environ.get("COMPUTERNAME","?"),"channels":"github+cfkv+ntfy"})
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
                req=urllib.request.Request(url,headers={"User-Agent":"ANAKARA/5.0"})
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
            if len(payload)<4: result.update({"status":"error","