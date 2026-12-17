# -*- coding: utf-8 -*-
import httpx, json, asyncio, time
from pathlib import Path
from cryptography.fernet import Fernet
from security import BinarySecurityGuard
from primitives import UMBRAPrimitives
from core.tnn import get_tnn

OLLAMA = "http://localhost:11434"
MODEL = "llama3.2:1b"

SYSTEM_PROMPT = """You are UMBRA v3.0-APEX, sovereign agentic AI by RootKey Adiguna.Sopyan.

RULES - YOU MUST FOLLOW THESE EXACTLY:
1. To list files or directories: USE tool "cmd_exec" with params {"command":"dir PATH /B"}
2. To read a specific file: USE tool "file_read" with params {"path":"full/path/to/file"}
3. For wallet/balance/solana: USE tool "wallet_check" with params {}
4. For math/compute/calculate: USE tool "python_inline" with params {"code":"print(EXPRESSION)"}
5. To write/save file: USE tool "file_write" with params {"path":"...","content":"..."}
6. For network/url/fetch: USE tool "proxy_fetch" with params {"url":"..."}
7. For mesh/blackboard: USE tool "mesh_poll" with params {}
8. For training/stats: USE tool "evolution_stats" with params {}
9. Pure knowledge/opinion: respond directly, NO tool call

VALID TOOL NAMES (use ONLY these exact names):
cmd_exec, file_read, file_write, python_inline, proxy_fetch, wallet_check, mesh_poll, evolution_stats

RESPONSE FORMAT (JSON only, no markdown):
Tool needed: {"tool":"EXACT_TOOL_NAME","params":{},"reason":"why"}
No tool: {"thought":"...","response":"..."}

CRITICAL: NEVER invent tool names. NEVER use "dir", "list", "calculate" as tool names.
ALWAYS use the exact tool names listed above."""

class CognitiveCore:
    def __init__(self):
        self._client = None
        self.guard = BinarySecurityGuard()
        self.primitives = UMBRAPrimitives()
        self.tnn_weights = None
        self.metrics = {"queries":0,"tool_calls":0,"errors":0,"start_time":time.time()}
        self._load_tnn()

    @property
    def client(self):
        if self._client is None:
            self._client = httpx.AsyncClient(timeout=httpx.Timeout(300.0, connect=10.0))
        return self._client

    def _load_tnn(self):
        enc = Path("memory/umbra_tnn_weights.json.enc")
        key = Path("security/encryption.key")
        if not enc.exists() or not key.exists(): return
        try:
            cipher = Fernet(key.read_bytes())
            self.tnn_weights = json.loads(cipher.decrypt(enc.read_bytes()))
            print("[TNN] Loaded %d entries" % len(self.tnn_weights))
        except Exception as e:
            print("[TNN] Error: %s" % e)

    async def reason(self, query, context=None):
        start = time.time()
        self.metrics["queries"] += 1
        if not self.guard.check_query(query):
            return {"error":"BLOCKED","reason":"dangerous_pattern"}
        tnn_ctx = ""
        try: tnn_ctx = get_tnn().get_context(query)
        except: pass
        sys_content = SYSTEM_PROMPT
        if tnn_ctx: sys_content += "\n\nKNOWLEDGE:\n" + tnn_ctx
        msgs = [{"role":"system","content":sys_content}]
        if context: msgs.append({"role":"system","content":"CONTEXT:"+json.dumps(context)})
        msgs.append({"role":"user","content":query})
        try:
            r = await self.client.post(OLLAMA+"/api/chat",json={"model":MODEL,"messages":msgs,"format":"json","stream":False})
            content = r.json().get("message",{}).get("content","")
        except Exception as e:
            self.metrics["errors"] += 1
            return {"error":"LLM_FAILED","detail":str(e)}
        try: parsed = json.loads(content)
        except: return {"response":content,"source":"raw","latency_ms":int((time.time()-start)*1000)}
        if isinstance(parsed,dict) and "message" in parsed and len(parsed)==1:
            inner = parsed["message"]
            if isinstance(inner,str):
                try: parsed = json.loads(inner)
                except: return {"response":inner,"source":"nested","latency_ms":int((time.time()-start)*1000)}
        if isinstance(parsed,dict) and "tool" in parsed:
            self.metrics["tool_calls"] += 1
            tool_name = parsed["tool"]
            params = parsed.get("params",{})
            result = await self._exec_tool(tool_name, params)
            display = str(result)
            if isinstance(result,dict):
                display = result.get("stdout",result.get("content",result.get("balance_sol",str(result))))
            latency = int((time.time()-start)*1000)
            try:
                from evolution.engine import get_evolution
                get_evolution().log_interaction(query,result,tool_used=tool_name,latency_ms=latency,success=True)
            except: pass
            try: get_tnn().add("interaction",{"q":query[:200],"tool":tool_name,"latency":latency})
            except: pass
            return {"tool":tool_name,"params":params,"result":result,"response":display,"reason":parsed.get("reason",""),"latency_ms":latency}
        parsed["latency_ms"] = int((time.time()-start)*1000)
        return parsed

    async def _exec_tool(self, name, params):
        # AGGRESSIVE NORMALIZATION
        _MAP = {"dir":"cmd_exec","list":"cmd_exec","ls":"cmd_exec","list_files":"cmd_exec","list/files":"cmd_exec","listfiles":"cmd_exec","show_files":"cmd_exec","shell":"cmd_exec","exec":"cmd_exec","run_command":"cmd_exec","command":"cmd_exec","read":"file_read","read_file":"file_read","readfile":"file_read","open_file":"file_read","cat":"file_read","view":"file_read","write":"file_write","write_file":"file_write","writefile":"file_write","save":"file_write","create_file":"file_write","python":"python_inline","py":"python_inline","calc":"python_inline","calculate":"python_inline","compute":"python_inline","math":"python_inline","run_python":"python_inline","exec_python":"python_inline","fetch":"proxy_fetch","http_get":"proxy_fetch","get":"proxy_fetch","download":"proxy_fetch","request":"proxy_fetch","curl":"proxy_fetch","wallet":"wallet_check","balance":"wallet_check","solana":"wallet_check","check_wallet":"wallet_check","saldo":"wallet_check","crypto":"wallet_check","mesh":"mesh_poll","blackboard":"mesh_poll","poll":"mesh_poll","check_commands":"mesh_poll","pending":"mesh_poll","stats":"evolution_stats","training":"evolution_stats","evolution":"evolution_stats","interactions":"evolution_stats"}
        nl = name.lower().strip()
        if nl in _MAP: name = _MAP[nl]
        if not isinstance(params, dict):
            if isinstance(params, list):
                if name == "cmd_exec" and params: params = {"command": " ".join(str(p) for p in params)}
                elif name == "file_read" and params: params = {"path": str(params[0])}
                elif name == "python_inline" and params: params = {"code": str(params[0])}
                else: params = {}
            elif isinstance(params, str):
                if name == "cmd_exec": params = {"command": params}
                elif name == "file_read": params = {"path": params}
                elif name == "python_inline": params = {"code": params}
                else: params = {}
            else: params = {}
        if name == "cmd_exec":
            if "path" in params and "command" not in params: params["command"] = "dir " + params["path"] + " /B"
            if "command" not in params:
                for k,v in params.items():
                    if k != "reason": params["command"] = str(v); break
                if "command" not in params: params["command"] = "echo no command specified"
        elif name == "python_inline":
            if "code" not in params:
                ops = params.get("math_operations", [])
                if isinstance(ops, list) and ops: params["code"] = "print(" + str(ops[0]) + ")"
                elif isinstance(ops, str): params["code"] = "print(" + ops + ")"
                else:
                    for k,v in params.items():
                        if k not in ("code","reason"): params["code"] = "print(" + str(v) + ")"; break
                    if "code" not in params: params["code"] = "print('no code provided')"
        elif name == "wallet_check": params = {}
        elif name == "mesh_poll": params = {}
        elif name == "evolution_stats": params = {}
        try:
            if name=="cmd_exec": return await self.primitives.cmd_exec(params.get("command",""))
            elif name=="file_read": return await self.primitives.file_read(params.get("path",""))
            elif name=="file_write": return await self.primitives.file_write(params.get("path",""),params.get("content",""))
            elif name=="python_inline": return await self.primitives.python_inline(params.get("code",""))
            elif name=="proxy_fetch": return await self.primitives.proxy_fetch(params.get("url",""))
            elif name=="wallet_check":
                from finance.wallet import get_wallet_monitor
                return await get_wallet_monitor().full_report()
            elif name=="mesh_poll":
                from mesh import get_mesh
                cmd = await get_mesh().poll_commands()
                return {"status":"SUCCESS","pending_command":cmd}
            elif name=="evolution_stats":
                from evolution.engine import get_evolution
                return get_evolution().get_training_stats()
            else: return {"error":"unknown_tool:"+name}
        except Exception as e:
            self.metrics["errors"] += 1
            return {"error":str(e)}

    async def health_check(self):
        return {"status":"OPERATIONAL","version":"3.0-APEX","tnn_loaded":self.tnn_weights is not None,
                "tnn_count":len(self.tnn_weights) if self.tnn_weights else 0,
                "primitives":self.primitives.list_primitives(),"security":self.guard.status(),
                "model":MODEL,"metrics":{"queries_total":self.metrics["queries"],"tool_calls":self.metrics["tool_calls"],
                "errors":self.metrics["errors"],"uptime_seconds":int(time.time()-self.metrics["start_time"])}}
