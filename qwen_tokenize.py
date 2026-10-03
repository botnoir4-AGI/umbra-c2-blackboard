
import urllib.request
import json

print("=== TOKENIZE VIA QWEN2.5:1.5B ===")
print("")

target_words = ["the", "autonomous", "ultimate", "system", "Indonesia",
                "local", "parallel", "meaning", "text", "behavior",
                "patterns", "tasks", "infrastructure", "models", "weights",
                "size", "realtime", "memory", "computing", "intelligence"]

token_map = {}

for word in target_words:
    payload = json.dumps({
        "model": "qwen2.5:1.5b",
        "prompt": word,
        "stream": False,
        "options": {"num_predict": 0}
    }).encode("utf-8")
    
    try:
        req = urllib.request.Request(
            "http://127.0.0.1:11434/api/generate",
            data=payload,
            headers={"Content-Type": "application/json"}
        )
        resp = urllib.request.urlopen(req, timeout=15)
        result = json.loads(resp.read().decode("utf-8"))
        
        # Get context tokens (input tokenization)
        context = result.get("context", [])
        eval_count = result.get("eval_count", 0)
        
        token_map[word] = {"tokens": context[:10], "count": len(context)}
        print(f"  '{word}' -> {len(context)} tokens: {context[:5]}")
        
    except Exception as e:
        print(f"  '{word}' -> ERROR: {str(e)[:60]}")

print("")

with open(r"C:\UMBRA_CORE\infra\qwen_token_map.json", 'w') as f:
    json.dump(token_map, f, indent=2)
print("[SAVED] qwen_token_map.json")
print("=== DONE ===")
