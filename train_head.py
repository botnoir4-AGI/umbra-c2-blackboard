
import torch
import torch.nn as nn
import torch.optim as optim
import urllib.request
import json
import random

print("=== BGE-M3 DECODER HEAD TRAINING ===")
print("")

# Config
HIDDEN_DIM = 1024
VOCAB_SIZE = 5000  # Scaled up from POC (full 250K later if this works)
LEARNING_RATE = 0.001
EPOCHS = 50
BATCH_SIZE = 8

# Synthetic training data: prompt -> expected next token concept
# In real scenario, this would be RootKey's conversation history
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
] * 5  # Repeat for more training signal

print(f"[CONFIG] Vocab: {VOCAB_SIZE}, LR: {LEARNING_RATE}, Epochs: {EPOCHS}")
print(f"[DATA] {len(training_pairs)} training pairs")
print("")

# Build decoder head
head = nn.Linear(HIDDEN_DIM, VOCAB_SIZE)
optimizer = optim.Adam(head.parameters(), lr=LEARNING_RATE)
criterion = nn.CrossEntropyLoss()
total_params = sum(p.numel() for p in head.parameters())
print(f"[MODEL] Decoder head: {total_params:,} params ({total_params*4/1e6:.1f} MB)")
print("")

# Training loop
print("[TRAINING] Starting...")
for epoch in range(EPOCHS):
    total_loss = 0
    random.shuffle(training_pairs)
    
    for prompt, target_word in training_pairs:
        # Get embedding from BGE-M3
        payload = json.dumps({"model": "bge-m3", "prompt": prompt}).encode("utf-8")
        req = urllib.request.Request(
            "http://127.0.0.1:11434/api/embeddings",
            data=payload,
            headers={"Content-Type": "application/json"}
        )
        resp = urllib.request.urlopen(req, timeout=10)
        result = json.loads(resp.read().decode("utf-8"))
        emb = torch.tensor(result["embedding"], dtype=torch.float32).unsqueeze(0)
        
        # Create target (hash word to vocab index as placeholder)
        target_idx = hash(target_word) % VOCAB_SIZE
        target = torch.tensor([target_idx], dtype=torch.long)
        
        # Forward + backward
        logits = head(emb)
        loss = criterion(logits, target)
        optimizer.zero_grad()
        loss.backward()
        optimizer.step()
        total_loss += loss.item()
    
    avg_loss = total_loss / len(training_pairs)
    if (epoch + 1) % 10 == 0 or epoch == 0:
        print(f"  Epoch {epoch+1}/{EPOCHS} | Loss: {avg_loss:.4f}")

print("")
print("[TRAINING] Complete!")
print("")

# Test generation
print("[TEST] Generation test:")
test_prompts = ["AGI is", "The NUC", "UMBRA"]
for tp in test_prompts:
    payload = json.dumps({"model": "bge-m3", "prompt": tp}).encode("utf-8")
    req = urllib.request.Request("http://127.0.0.1:11434/api/embeddings", data=payload, headers={"Content-Type": "application/json"})
    resp = urllib.request.urlopen(req, timeout=10)
    result = json.loads(resp.read().decode("utf-8"))
    emb = torch.tensor(result["embedding"], dtype=torch.float32).unsqueeze(0)
    
    logits = head(emb)
    probs = torch.softmax(logits, dim=-1)
    top3 = torch.topk(probs[0], k=3)
    
    tokens = [f"tok_{top3.indices[i].item()}({top3.values[i].item():.3f})" for i in range(3)]
    print(f"  '{tp}' -> {', '.join(tokens)}")

print("")
print("=== TRAINING PIPELINE COMPLETE ===")
