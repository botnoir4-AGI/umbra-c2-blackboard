import json, os, urllib.request, urllib.error
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

MODEL = os.environ.get("UMBRA_MODEL", "qwen2.5:3b")
OLLAMA = os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434")
PORT = int(os.environ.get("UMBRA_PORT", "8787"))
HIST = os.path.join(os.path.dirname(os.path.abspath(__file__)), "umbra_history.json")
SYS = "Kamu adalah UMBRA, asisten AI pribadi milik RootKey Adiguna Sopyan. Jawab dalam Bahasa Indonesia: teknis, presisi, hangat, langsung ke inti. Kamu berjalan di mesin RootKey sendiri, offline, tanpa kuota, tanpa tagihan."

HTML = """<!DOCTYPE html><html lang="id"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>UMBRA LOCAL</title><style>
*{margin:0;padding:0;box-sizing:border-box}
body{background:#0a0a0a;color:#00ff88;font-family:Courier New,monospace;height:100vh;display:flex;flex-direction:column}
#header{padding:10px 14px;border-bottom:1px solid #00ff8833;display:flex;justify-content:space-between;flex-wrap:wrap;gap:6px}
#header h1{font-size:14px;letter-spacing:2px}#status{font-size:11px;color:#00ff8899}
#chat{flex:1;overflow-y:auto;padding:16px;display:flex;flex-direction:column;gap:10px}
.msg{max-width:88%;padding:10px 14px;border-radius:4px;font-size:13px;line-height:1.6;white-space:pre-wrap;word-wrap:break-word}
.user{align-self:flex-end;background:#00ff8815;border:1px solid #00ff8844}
.ai{align-self:flex-start;background:#00ff8808;border:1px solid #00ff8822}
.system{align-self:center;color:#00ff8866;font-size:11px;font-style:italic;text-align:center}
.error{align-self:center;color:#ff5555;font-size:12px;border:1px solid #ff555544;padding:8px 12px}
#input-area{padding:12px 14px;border-top:1px solid #00ff8833;display:flex;gap:8px}
#input{flex:1;background:#0a0a0a;border:1px solid #00ff8844;color:#00ff88;padding:12px;font-size:14px;outline:none}
#send{background:#00ff8822;border:1px solid #00ff88;color:#00ff88;padding:12px 20px;cursor:pointer}
#send:disabled{opacity:0.4}
</style></head><body>
<div id="header"><h1>UMBRA LOCAL</h1><span id="status">CONNECTING...</span></div>
<div id="chat"></div>
<div id="input-area"><input id="input" placeholder="Perintah RootKey..." autocomplete="off"><button id="send">KIRIM</button></div>
<script>
var chat=document.getElementById("chat"),inp=document.getElementById("input"),btn=document.getElementById("send"),st=document.getElementById("status");
var history=[],busy=false;
function addMsg(t,r){var d=document.createElement("div");d.className="msg "+r;d.textContent=t;chat.appendChild(d);chat.scrollTop=chat.scrollHeight;return d}
function render(){chat.innerHTML="";if(!history.length){addMsg("UMBRA LOCAL\\nOtak ada di mesin ini sendiri. Tanpa kuota. Tanpa internet. Hanya untuk RootKey.","system")}else{for(var i=0;i<history.length;i++){addMsg(history[i].content,history[i].role==="user"?"user":"ai")}}}
fetch("/health").then(function(r){return r.json()}).then(function(d){st.textContent="LOCAL | "+d.model+" | TANPA KUOTA";st.style.color="#00ff88"}).catch(function(){st.textContent="OFFLINE";st.style.color="#ff5555"});
fetch("/history").then(function(r){return r.json()}).then(function(h){if(Array.isArray(h))history=h;render()}).catch(function(){render()});
function send(){
if(busy)return;var m=inp.value.trim();if(!m)return;
inp.value="";busy=true;btn.disabled=true;
history.push({role:"user",content:m});render();
var t0=Date.now();var t=addMsg("memproses... 0s","system");
var tick=setInterval(function(){t.textContent="memproses... "+Math.round((Date.now()-t0)/1000)+"s";chat.scrollTop=chat.scrollHeight},1000);
fetch("/chat",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({message:m,history:history.slice(-20)})})
.then(function(r){return r.json()}).then(function(d){
clearInterval(tick);t.remove();
if(d.error){addMsg("[ERROR] "+d.error,"error")}else{history.push({role:"assistant",content:d.reply||"NO RESPONSE"});render()}
}).catch(function(e){clearInterval(tick);t.remove();addMsg("[KONEKSI] "+e.message,"error")})
.finally(function(){busy=false;btn.disabled=false;inp.focus()});}
btn.onclick=send;
inp.addEventListener("keydown",function(e){if(e.key==="Enter"){e.preventDefault();send()}});
inp.focus();
</script></body></html>"""

def load_hist():
    try:
        with open(HIST, "r", encoding="utf-8") as f: return json.load(f)
    except Exception: return []

def save_hist(h):
    try:
        with open(HIST, "w", encoding="utf-8") as f: json.dump(h[-200:], f, ensure_ascii=False)
    except Exception: pass

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def _send(self, code, body, ctype):
        b = body.encode("utf-8") if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)
    def do_GET(self):
        if self.path == "/" or self.path.startswith("/index"): self._send(200, HTML, "text/html; charset=utf-8")
        elif self.path == "/health": self._send(200, json.dumps({"status":"ACTIVE","engine":"ollama-local","model":MODEL,"unlimited":True}), "application/json")
        elif self.path == "/history": self._send(200, json.dumps(load_hist(), ensure_ascii=False), "application/json")
        else: self._send(404, "{}", "application/json")
    def do_POST(self):
        if self.path != "/chat": self._send(404, "{}", "application/json"); return
        try:
            n = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(n) or b"{}")
            msg = str(body.get("message", ""))
            hist = [h for h in body.get("history", [])[-20:] if isinstance(h, dict) and h.get("role") and h.get("content")]
            messages = [{"role":"system","content":SYS}] + hist + [{"role":"user","content":msg}]
            req = urllib.request.Request(OLLAMA + "/api/chat", data=json.dumps({"model":MODEL,"messages":messages,"stream":False}).encode(), headers={"Content-Type":"application/json"}, method="POST")
            with urllib.request.urlopen(req, timeout=300) as r: d = json.loads(r.read().decode())
            reply = (d.get("message") or {}).get("content", "") or "Model tidak mengembalikan teks."
            h2 = load_hist()
            h2.append({"role":"user","content":msg})
            h2.append({"role":"assistant","content":reply})
            save_hist(h2)
            self._send(200, json.dumps({"reply":reply}, ensure_ascii=False), "application/json")
        except urllib.error.URLError:
            self._send(200, json.dumps({"error":"Ollama belum jalan. Buka aplikasi Ollama atau jalankan: ollama serve. Lalu sekali saja: ollama pull " + MODEL}, ensure_ascii=False), "application/json")
        except Exception as e:
            self._send(200, json.dumps({"error":str(e)}, ensure_ascii=False), "application/json")

print("UMBRA LOCAL aktif di http://127.0.0.1:" + str(PORT) + " | model: " + MODEL)
print("Hanya mesin ini yang bisa mengakses. Tanpa kuota. Tanpa tagihan.")
ThreadingHTTPServer(("127.0.0.1", PORT), H).serve_forever()
