
import torch
import torch.nn as nn
import torch.optim as optim
import random

print("=== PHASE 2 FAST: TRAIN (20 EPOCHS) ===")

data = torch.load(r"C:\UMBRA_CORE\infra\train_data.pt", weights_only=True)
embeddings = data["embeddings"]
targets = data["targets"]
print(f"[DATA] {len(embeddings)} samples loaded")

head = nn.Linear(1024, 5000)
optimizer = optim.Adam(head.parameters(), lr=0.001)
criterion = nn.CrossEntropyLoss()

print("[TRAIN] 20 epochs starting...")
for epoch in range(20):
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
    avg = total_loss / len(embeddings)
    if (epoch+1) % 5 == 0 or epoch == 0:
        print(f"  Epoch {epoch+1:>2}/20 | Loss: {avg:.4f}")

torch.save(head.state_dict(), r"C:\UMBRA_CORE\infra\decoder_head.pt")
print("")
print("[SAVED] decoder_head.pt")

# Quick test
print("[TEST] Post-training output:")
for i in range(3):
    logits = head(embeddings[i].unsqueeze(0))
    probs = torch.softmax(logits, dim=-1)
    top3 = torch.topk(probs[0], k=3)
    toks = [f"tok_{top3.indices[j].item()}({top3.values[j].item():.3f})" for j in range(3)]
    print(f"  Sample {i}: {', '.join(toks)}")

print("")
print("=== DONE ===")
