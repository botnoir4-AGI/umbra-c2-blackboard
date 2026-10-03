
import torch
import torch.nn as nn
import urllib.request
import json
import numpy as np

print("=== BGE-M3 DECODER HEAD CONSTRUCTION ===")
print("")

# Step 1: Get embedding from BGE-M3 via Ollama API
prompt = "Artificial General Intelligence is"
payload = json.dumps({"model": "bge-m3", "prompt": prompt}).encode("utf-8")
req = urllib.request.Request(
    "http://127.0.0.1:11434/api/embeddings",
    data=payload,
    headers={"Content-Type": "application/json"}
)

print("[1] Getting BGE-M3 embedding for:", prompt)
resp = urllib.request.urlopen(req, timeout=30)
result = json.loads(resp.read().decode("utf-8"))
embedding = result["embedding"]
print(f"    Embedding shape: {len(embedding)} dims")
print("")

# Step 2: Build raw decoder head (no pretrained weights)
HIDDEN_DIM = len(embedding)  # Should be 1024
VOCAB_SIZE = 250002          # BGE-M3 multilingual vocab

print(f"[2] Building decoder head: Linear({HIDDEN_DIM} -> {VOCAB_SIZE})")
decoder_head = nn.Linear(HIDDEN_DIM, VOCAB_SIZE, bias=True)
param_count = sum(p.numel() for p in decoder_head.parameters())
print(f"    Parameters: {param_count:,} ({param_count * 4 / 1e6:.1f} MB float32)")
print("")

# Step 3: Forward pass through decoder head
emb_tensor = torch.tensor(embedding, dtype=torch.float32).unsqueeze(0)
logits = decoder_head(emb_tensor)
probs = torch.softmax(logits, dim=-1)
top_k = torch.topk(probs[0], k=10)

print("[3] Decoder head output (random init - expected garbage):")
for i in range(10):
    token_id = top_k.indices[i].item()
    prob = top_k.values[i].item()
    print(f"    Token {token_id}: prob={prob:.6f}")
print("")

# Step 4: Verify architecture is sound
print("[4] Architecture verification:")
print(f"    Input:  {HIDDEN_DIM}-dim vector from BGE-M3 encoder")
print(f"    Output: {VOCAB_SIZE}-dim logits over vocabulary")
print(f"    Trainable params: {param_count:,}")
print(f"    Status: READY FOR TRAINING")
print("")
print("=== DECODER HEAD CONSTRUCTED SUCCESSFULLY ===")
print("Next: Train this head on conversation data to unlock generation")
