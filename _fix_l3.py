from pathlib import Path
import json

p = Path(r"C:\UMBRA_CORE\SISF\l3_engine.py")
lines = p.read_text(encoding="utf-8").split("\n")

new_lines = []
skip = False
replaced = False

for i, line in enumerate(lines):
    if "def gh_put(" in line and not replaced:
        new_lines.append('def gh_put(fpath, gh_path, msg):')
        new_lines.append('    try:')
        new_lines.append('        content = Path(fpath).read_bytes()')
        new_lines.append('        url = "https://api.github.com/repos/" + REPO + "/contents/" + gh_path')
        new_lines.append('        hdrs = {"Authorization":"token "+PAT,"User-Agent":"NSHE-L3","Accept":"application/vnd.github.v3+json"}')
        new_lines.append('        for attempt in range(3):')
        new_lines.append('            pd = {"message": msg, "content": base64.b64encode(content).decode()}')
        new_lines.append('            try:')
        new_lines.append('                rq = urllib.request.Request(url, headers=hdrs)')
        new_lines.append('                with urllib.request.urlopen(rq, timeout=10) as r:')
        new_lines.append('                    pd["sha"] = json.loads(r.read().decode())["sha"]')
        new_lines.append('            except Exception: pass')
        new_lines.append('            try:')
        new_lines.append('                rq = urllib.request.Request(url, data=json.dumps(pd).encode(), headers={**hdrs,"Content-Type":"application/json"}, method="PUT")')
        new_lines.append('                with urllib.request.urlopen(rq, timeout=15) as r: return True')
        new_lines.append('            except Exception as e:')
        new_lines.append('                if "409" in str(e) and attempt < 2:')
        new_lines.append('                    import time; time.sleep(1); continue')
        new_lines.append('                print("[L3] GH fail:", e)')
        new_lines.append('                return False')
        new_lines.append('        return False')
        new_lines.append('    except Exception as e:')
        new_lines.append('        print("[L3] GH fail:", e)')
        new_lines.append('        return False')
        skip = True
        replaced = True
        continue
    if skip:
        stripped = line.strip()
        if stripped.startswith("def ") and "gh_put" not in stripped:
            skip = False
            new_lines.append(line)
        continue
    new_lines.append(line)

code = "\n".join(new_lines)
p.write_text(code, encoding="utf-8")
print("[FIX] gh_put replaced:", replaced)
try:
    compile(code, "l3_engine.py", "exec")
    print("[FIX] Syntax OK")
except SyntaxError as e:
    print("[FIX] ERROR L" + str(e.lineno) + ": " + str(e.msg))
