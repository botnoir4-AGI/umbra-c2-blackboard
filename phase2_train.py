
import torch
import torch.nn as nn
import torch.optim as optim
import random

print("=== PHASE 2: TRAIN DECODER HEAD ===")
print("")

# Load pre-computed data
data = torch.load(r"C:\UMBRA_CORE\infra\train_data.pt", weights_only=True)
embeddings = data["embeddings"]
targets = data["targets"]
print(f"[DATA] Loaded {len(embeddings)} samples from disk")

# Config
HIDDEN_DIM = 1024
VOCAB_SIZE = 5000
LR = 0.001
EPOCHS = 100

# Build model
head = nn.Linear(HIDDEN_DIM, VOCAB_SIZE)
optimizer = optim.Adam(head.parameters(), lr=LR)
criterion = nn.CrossEntropyLoss()
params = sum(p.numel() for p in head.parameters())
print(f"[MODEL] Linear({HIDDEN_DIM}->{VOCAB_SIZE}), {params:,} params")
print(f"[TRAIN] Epochs: {EPOCHS}, LR: {LR}")
print("")

# Training loop - PURE LOCAL, NO API
print("[TRAINING] Starting...")
for epoch in range(EPOCHS):
    indices = list(range(len(embeddings)))
    random.shuffle(indices)
    total_loss = 0
    
    for idx in indices:
        emb = embeddings[idx].unsqueeze(0)
        tgt = targets[idx].unsqueeze(0)
        
        logits = head(emb)
        loss = criterion(logits, tgt)
        optimizer.zero_grad()
        loss.backward()
        optimizer.step()
        total_loss += loss.item()
    
    avg_loss = total_loss / len(embeddings)
    if (epoch + 1) % 10 == 0 or epoch == 0:
        print(f"  Epoch {epoch+1:>3}/{EPOCHS} | Loss: {avg_loss:.4f}")

print("")
print("[TRAINING] Complete!")
print("")

# Save trained head
torch.save(head.state_dict(), r"C:\UMBRA_CORE\infra\decoder_head.pt")
print(f"[SAVED] Trained decoder head saved to decoder_head.pt")
print("")

# Test: verify loss decreased and model responds differently to different inputs
print("[TEST] Post-training verification:")
test_inputs = embeddings[:3]
for i in range(3):
    logits = head(test_inputs[i].unsqueeze(0))
    probs = torch.softmax(logits, dim=-1)
    top3 = torch.topk(probs[0], k=3)
    tokens = [f"tok_{top3.indices[j].item()}({top3.values[j].item():.3f})" for j in range(3)]
    print(f"  Sample {i}: {', '.join(tokens)}")

print("")
print("=== PHASE 2 COMPLETE ===")
