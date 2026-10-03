
import sys, os, json, numpy as np, torch, torch.nn as nn, torch.optim as optim, random

HYBRID_DIR = r"C:\UMBRA_CORE\UMBRA_HYBRID"
NSHE_DIR = r"C:\UMBRA_CORE\NSHE"
sys.path.insert(0, HYBRID_DIR)

from nshe_wrapper import NSHECortexWrapper
from hybrid_core import UMBRAHybrid

print("=== UMBRA_HYBRID TRAINING ===")
print("")

# Initialize components
cortex = NSHECortexWrapper()
hybrid = UMBRAHybrid(os.path.join(HYBRID_DIR, "config.json"))

# Load NSHE vocab for target mapping
with open(os.path.join(NSHE_DIR, "umbra_tnn_weights.json")) as f:
    nshe_state = json.load(f)
nshe_vocab = nshe_state.get('vocab', [])
word_to_id = {w.lower(): i for i, w in enumerate(nshe_vocab) if isinstance(w, str)}

# Training data: prompt -> expected response word (must be in NSHE vocab)
training_pairs = [
    ("artificial general intelligence", "future"),
    ("rootkey controls the system", "architecture"),
    ("bandung is a city", "indonesia"),
    ("umbra is a sovereign", "entity"),
    ("the neural network learns", "patterns"),
    ("transformer architecture enables", "attention"),
    ("embedding models understand", "meaning"),
    ("decoder heads generate", "text"),
    ("continuous learning means", "growth"),
    ("edge ai runs", "local"),
    ("python scripts automate", "tasks"),
    ("security audit protects", "system"),
    ("github blackboard enables", "communication"),
    ("quantization reduces model", "size"),
    ("self evolution creates", "intelligence"),
    ("metacognition monitors", "thinking"),
    ("world simulator predicts", "outcomes"),
    ("limbic system processes", "emotion"),
    ("cortex handles", "reasoning"),
    ("morphogenesis adapts", "structure"),
] * 5  # Repeat for more training signal

# Filter to only pairs where target word exists in NSHE vocab
valid_pairs = [(p, t) for p, t in training_pairs if t.lower() in word_to_id]
print(f"[DATA] {len(valid_pairs)}/{len(training_pairs)} valid training pairs (target in NSHE vocab)")

if len(valid_pairs) == 0:
    print("[ERROR] No valid training pairs! Check NSHE vocab.")
    sys.exit(1)

# Pre-compute all NSHE concept vectors
print("[PRECOMPUTE] Generating concept vectors...")
concepts = []
targets = []
for prompt, target_word in valid_pairs:
    concept = cortex.reason(prompt)
    target_id = word_to_id[target_word.lower()]
    concepts.append(concept.squeeze(0))
    targets.append(target_id)

concepts_tensor = torch.stack(concepts)  # (N, 512)
targets_tensor = torch.tensor(targets, dtype=torch.long)  # (N,)
print(f"[PRECOMPUTE] Done. Shapes: concepts={concepts_tensor.shape}, targets={targets_tensor.shape}")

# Training config
LR = 0.001
EPOCHS = 30
optimizer = optim.Adam(list(hybrid.adapter.parameters()) + list(hybrid.decoder_head.parameters()), lr=LR)
criterion = nn.CrossEntropyLoss()

print(f"[TRAIN] Epochs: {EPOCHS}, LR: {LR}")
print(f"[TRAIN] Training adapter ({sum(p.numel() for p in hybrid.adapter.parameters()):,} params) + decoder head ({sum(p.numel() for p in hybrid.decoder_head.parameters()):,} params)")
print("")

# Training loop
for epoch in range(EPOCHS):
    indices = list(range(len(concepts_tensor)))
    random.shuffle(indices)
    total_loss = 0
    
    for idx in indices:
        concept = concepts_tensor[idx].unsqueeze(0)  # (1, 512)
        target = targets_tensor[idx].unsqueeze(0)     # (1,)
        
        logits = hybrid(concept)  # (1, 1, vocab_size)
        loss = criterion(logits.squeeze(1), target)   # (1, vocab_size) vs (1,)
        
        optimizer.zero_grad()
        loss.backward()
        optimizer.step()
        total_loss += loss.item()
    
    avg_loss = total_loss / len(concepts_tensor)
    if (epoch + 1) % 5 == 0 or epoch == 0:
        print(f"  Epoch {epoch+1:>2}/{EPOCHS} | Loss: {avg_loss:.4f}")

print("")
print("[TRAIN] Complete!")

# Save trained weights
torch.save({
    'adapter': hybrid.adapter.state_dict(),
    'decoder_head': hybrid.decoder_head.state_dict(),
}, os.path.join(HYBRID_DIR, "trained_weights.pt"))
print(f"[SAVED] trained_weights.pt")

# Test generation
print("")
print("[TEST] Post-training predictions:")
print("-" * 60)
test_prompts = ["artificial general intelligence", "rootkey controls", "bandung city", "umbra sovereign"]
for prompt in test_prompts:
    concept = cortex.reason(prompt)
    logits = hybrid(concept)
    probs = torch.softmax(logits[0, -1, :], dim=-1)
    top3 = torch.topk(probs, k=3)
    
    # Map token IDs back to words using NSHE vocab
    predictions = []
    for i in range(3):
        tok_id = top3.indices[i].item()
        conf = top3.values[i].item()
        word = nshe_vocab[tok_id] if tok_id < len(nshe_vocab) else f"<unk_{tok_id}>"
        predictions.append(f"{word}({conf:.3f})")
    
    print(f"  '{prompt}' -> {', '.join(predictions)}")

print("-" * 60)
print("=== TRAINING PIPELINE COMPLETE ===")
