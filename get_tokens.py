
import urllib.request
import json

print("=== GETTING REAL TOKEN IDS VIA OLLAMA ===")
print("")

target_words = ["the", "autonomous", "ultimate", "system", "Indonesia", 
                "local", "parallel", "meaning", "text", "behavior",
                "patterns", "tasks", "infrastructure", "models", "weights",
                "size", "realtime", "memory", "computing", "intelligence"]

token_map = {}

for word in target_words:
    # Use Ollama's tokenize API (available in newer versions)
    # Fallback: use generate with echo to see tokenization
    payload = json.dumps({
        "model": "bge-m3",
        "prompt": word,
        "stream": False
    }).encode("utf-8")
    
    try:
        req = urllib.request.Request(
            "http://127.0.0.1:11434/api/generate",
            data=payload,
            headers={"Content-Type": "application/json"}
        )
        resp = urllib.request.urlopen(req, timeout=15)
        result = json.loads(resp.read().decode("utf-8"))
        
        # Get the response which contains how model tokenizes
        response_text = result.get("response", "")
        eval_count = result.get("eval_count", 0)
        
        token_map[word] = {"response": response_text[:50], "eval_count": eval_count}
        print(f"  '{word}' -> eval_count={eval_count}, response='{response_text[:30]}'")
        
    except Exception as e:
        print(f"  '{word}' -> ERROR: {str(e)[:50]}")

print("")

# Save mapping
with open(r"C:\UMBRA_CORE\infra\token_map.json", 'w') as f:
    json.dump(token_map, f, indent=2)
print("[SAVED] token_map.json")
print("")
print("=== DONE ===")
