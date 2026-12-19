# -*- coding: utf-8 -*-
import httpx, json, asyncio, time, subprocess, os, sys, sqlite3, tempfile
from pathlib import Path

OLLAMA = "http://localhost:11434"
MODEL = "qwen2.5:7b"

SYSTEM_PROMPT = """You are UMBRA OMNI, an autonomous agentic AI. You solve tasks step-by-step using tools.

RULES:
1. Think step-by-step. Break complex tasks into smaller actions.
2. Output ONLY valid JSON. No markdown, no explanations outside JSON.
3. Tool format: {"thought": "reasoning", "action": "tool_name", "action_input": {"param": "value"}}
4. Final answer: {"thought": "final reasoning", "final_answer": "result to user"}
5. NEVER hallucinate tool names. NEVER put human language in python_interpreter code.

AVAILABLE TOOLS:
- python_interpreter: {"code": "python code string"} (Use print() for output)
- fetch_url: {"url": "https://..."}
- exec_local: {"command": "shell command"}
- file_write: {"path": "C:\\path", "content": "data"}
- file_read: {"path": "C:\\path"}
- save_memory: {"category": "str", "content": "str"}
- read_memory: {"query": "str"}
"""

class MemoryManager:
    def __init__(self, db="umbra_memory.db"):
        self.conn = sqlite3.connect(db, check_same_thread=False)
        self.conn.execute("CREATE TABLE IF NOT EXISTS mem (id INTEGER PRIMARY KEY, ts TEXT, cat TEXT, content TEXT)")
        self.conn.commit()
    def save(self, cat, content):
        self.conn.execute("INSERT INTO mem (ts, cat, content) VALUES (?,?,?)", (time.time(), cat, content))
        self.conn.commit()
        return f"Saved: [{cat}] {content}"
    def recall(self, query, limit=3):
        cur = self.conn.execute("SELECT ts, cat, content FROM mem WHERE cat LIKE ? OR content LIKE ? ORDER BY ts DESC LIMIT ?", (f"%{query}%", f"%{query}%", limit))
        rows = cur.fetchall()
        return "\n".join([f"- [{r[1]}] {r[2]}" for r in rows]) if rows else "No memory found."

class CognitiveCore:
    def __init__(self):
        self._client = httpx.AsyncClient(timeout=httpx.Timeout(120.0, connect=10.0))
        self.memory = MemoryManager()

    async def reason(self, query, context=None):
        messages = [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": query}]
        trace = []
        for step in range(7):
            try:
                r = await self._client.post(f"{OLLAMA}/api/chat", json={"model": MODEL, "messages": messages, "format": "json", "stream": False})
                content = r.json().get("message", {}).get("content", "{}")
                parsed = json.loads(content)
            except Exception as e:
                return {"error": "LLM_FAILED", "detail": str(e), "trace": trace}
            if "final_answer" in parsed:
                trace.append({"step": step+1, "type": "FINAL"})
                return {"response": parsed["final_answer"], "trace": trace, "steps": step+1}
            action = parsed.get("action", "")
            action_input = parsed.get("action_input", {})
            trace.append({"step": step+1, "type": "ACTION", "tool": action, "params": action_input})
            if not action: continue
            observation = await self._exec_tool(action, action_input)
            obs_str = json.dumps(observation, ensure_ascii=False, default=str)[:2000]
            trace.append({"step": step+1, "type": "OBSERVATION", "result": obs_str})
            messages.append({"role": "assistant", "content": content})
            messages.append({"role": "user", "content": f"Observation:\n{obs_str}\n\nNext step or final_answer?"})
        return {"response": "Max steps reached.", "trace": trace}

    async def _exec_tool(self, name, params):
        if not isinstance(params, dict): params = {}
        try:
            if name == "python_interpreter":
                with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False, encoding='utf-8') as f:
                    f.write(params.get("code","print('empty')"))
                    p = f.name
                r = subprocess.run([sys.executable, p], capture_output=True, text=True, timeout=30, encoding='utf-8', errors='replace')
                os.unlink(p)
                return {"stdout": r.stdout[:1500], "stderr": r.stderr[:500]}
            elif name == "fetch_url":
                async with httpx.AsyncClient(timeout=30, follow_redirects=True) as c:
                    r = await c.get(params.get("url",""))
                    return {"status": r.status_code, "body": r.text[:2000]}
            elif name == "exec_local":
                r = subprocess.run(params.get("command",""), shell=True, capture_output=True, text=True, timeout=30)
                return {"stdout": r.stdout[:1500], "stderr": r.stderr[:500]}
            elif name == "file_write":
                os.makedirs(os.path.dirname(params.get("path",".")), exist_ok=True)
                with open(params.get("path",""), "w", encoding="utf-8") as f: f.write(params.get("content",""))
                return {"success": True}
            elif name == "file_read":
                with open(params.get("path",""), "r", encoding="utf-8") as f: return {"content": f.read()[:2000]}
            elif name == "save_memory":
                return {"result": self.memory.save(params.get("category","general"), params.get("content",""))}
            elif name == "read_memory":
                return {"result": self.memory.recall(params.get("query",""), limit=5)}
            else: return {"error": f"unknown_tool: {name}"}
        except Exception as e: return {"error": str(e)}

    async def health_check(self):
        return {"status": "OPERATIONAL", "version": "OMNI-REACT", "model": MODEL}
