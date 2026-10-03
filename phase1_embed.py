
import torch
import urllib.request
import json
import time

print("=== PHASE 1: PRE-COMPUTE EMBEDDINGS ===")

training_pairs = [
    ("Artificial General Intelligence is", "the"),
    ("The future of computing is", "autonomous"),
    ("UMBRA stands for", "ultimate"),
    ("RootKey controls the", "system"),
    ("Bandung is a city in", "Indonesia"),
    ("The NUC runs on", "Windows"),
    ("GitHub Blackboard enables", "communication"),
    ("Edge AI means intelligence", "local"),
    ("Transformer architecture enables", "parallel"),
    ("Embedding models understand", "meaning"),
    ("Decoder heads generate", "text"),
    ("Fine tuning adapts", "behavior"),
    ("Neural networks learn", "patterns"),
    ("Python scripts automate", "tasks"),
    ("Security audit protects", "infrastructure"),
    ("Ollama serves local", "models"),
    ("GGUF format stores", "weights"),
    ("Quantization reduces model", "size"),
    ("Latency matters for", "realtime"),
    ("Autonomy requires persistent", "memory"),
] * 5

embeddings = []
targets = []

for i, (prompt, target_word) in enumerate(training_pairs):
    payload = json.dumps({"model": "bge-m3", "prompt": prompt}).encode("utf-8")
    req = urllib.request.Request(
        "http://127.0.0.1:11434/api/embeddings",
        data=payload,
        headers={"Content-Type": "application/json"}
    )
    resp = urllib.request.urlopen(req, timeout=30)
    result = json.loads(resp.read().decode("utf-8"))
    emb = result["embedding"]
    embeddings.append(emb)
    target_idx = hash(target_word) % 5000
    targets.append(target_idx)
    
    if (i + 1) % 20 == 0:
        print(f"  Embedded {i+1}/{len(training_pairs)} samples...")
    time.sleep(0.1)  # Small delay to prevent API overload

# Save to disk
emb_tensor = torch.tensor(embeddings, dtype=torch.float32)
tgt_tensor = torch.tensor(targets, dtype=torch.long)
torch.save({"embeddings": emb_tensor, "targets": tgt_tensor}, r"C:\UMBRA_CORE\infra\train_data.pt")

print(f"")
print(f"[DONE] Saved {len(embeddings)} embeddings to train_data.pt")
print(f"  Embeddings shape: {emb_tensor.shape}")
print(f"  Targets shape: {tgt_tensor.shape}")
print(f"  File size: {emb_tensor.element_size() * emb_tensor.nelement() / 1e6:.1f} MB")
