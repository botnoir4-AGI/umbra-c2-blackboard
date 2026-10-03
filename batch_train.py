
import torch
import torch.nn as nn
import torch.nn.functional as F
import torch.optim as optim
from torch.utils.data import DataLoader, Dataset
import numpy as np
import json
import os
import random

print("=== BATCH TRAINING (OPTIMIZED) ===")

nshe_path = r"C:\UMBRA_CORE\NSHE\umbra_tnn_weights.json"
with open(nshe_path) as f:
    nshe_state = json.load(f)
vocab = nshe_state.get('vocab', [])
word_to_id = {w.lower(): i for i, w in enumerate(vocab) if isinstance(w, str)}
vocab_size = len(vocab)

# Generate synthetic SVO sentences
nouns = [w for w in vocab if isinstance(w, str) and w.isalpha() and len(w) > 2][:200]
verbs = ["is", "has", "enables", "processes", "learns", "generates", "protects", "runs", "flows", "adapts"]
adjs = ["fast", "secure", "local", "autonomous", "intelligent", "complex", "simple", "active"]
nouns = [n for n in nouns if n in word_to_id]
verbs = [v for v in verbs if v in word_to_id]
adjs = [a for a in adjs if a in word_to_id]

structures = [
    "the {n1} {v} the {n2}", "{n1} {v} {n2}", "the {n1} is {adj}",
    "{n1} enables {n2}", "the {n1} processes {n2}",
]

training_sequences = []
for _ in range(300):
    struct = random.choice(structures)
    try:
        s = struct.format(n1=random.choice(nouns), n2=random.choice(nouns),
                         v=random.choice(verbs), adj=random.choice(adjs))
        words = s.lower().split()
        if all(w in word_to_id for w in words):
            training_sequences.append([word_to_id[w] for w in words])
    except: pass

print(f"[DATA] {len(training_sequences)} sequences")

# Pad sequences for batching
max_len = max(len(s) for s in training_sequences)
padded_inputs = []
padded_targets = []
for seq in training_sequences:
    inp = seq[:-1] + [0] * (max_len - len(seq) + 1)
    tgt = seq[1:] + [0] * (max_len - len(seq) + 1)
    padded_inputs.append(inp[:max_len-1])
    padded_targets.append(tgt[:max_len-1])

inputs_tensor = torch.tensor(padded_inputs, dtype=torch.long)
targets_tensor = torch.tensor(padded_targets, dtype=torch.long)
dataset = torch.utils.data.TensorDataset(inputs_tensor, targets_tensor)
loader = DataLoader(dataset, batch_size=32, shuffle=True)

class UnifiedCortex(nn.Module):
    def __init__(self, embed_dim=256, vocab_size=2860, num_heads=4, num_layers=3):
        super().__init__()
        self.vocab_size = vocab_size
        self.token_embedding = nn.Embedding(vocab_size, embed_dim)
        self.pos_encoding = nn.Parameter(torch.randn(1, 256, embed_dim) * 0.02)
        self.layers = nn.ModuleList()
        for _ in range(num_layers):
            self.layers.append(nn.ModuleDict({
                'causal_attn': nn.MultiheadAttention(embed_dim, num_heads, batch_first=True),
                'norm1': nn.LayerNorm(embed_dim),
                'reasoning_ffn': nn.Sequential(
                    nn.Linear(embed_dim, embed_dim * 2), nn.LeakyReLU(0.01),
                    nn.Linear(embed_dim * 2, embed_dim)),
                'norm2': nn.LayerNorm(embed_dim)
            }))
        self.output_head = nn.Linear(embed_dim, vocab_size)
        for m in self.modules():
            if isinstance(m, nn.Linear): nn.init.xavier_uniform_(m.weight); nn.init.zeros_(m.bias) if m.bias is not None else None
            elif isinstance(m, nn.Embedding): nn.init.normal_(m.weight, std=0.02)
    
    def forward(self, token_ids):
        B, T = token_ids.shape
        x = self.token_embedding(token_ids) + self.pos_encoding[:, :T, :]
        mask = torch.triu(torch.ones(T, T, device=token_ids.device), diagonal=1).bool()
        for layer in self.layers:
            a, _ = layer['causal_attn'](x, x, x, attn_mask=mask)
            x = layer['norm1'](x + a)
            x = layer['norm2'](x + layer['reasoning_ffn'](x))
        return self.output_head(x)
    
    def generate(self, prompt_tokens, max_new=10, temp=0.7):
        self.eval()
        gen = list(prompt_tokens)
        with torch.no_grad():
            for _ in range(max_new):
                logits = self.forward(torch.tensor([gen], dtype=torch.long))
                nl = logits[0, -1, :] / temp
                v, i = torch.topk(nl, min(40, self.vocab_size))
                p = F.softmax(v, dim=-1)
                gen.append(i[torch.multinomial(p, 1)].item())
        return gen

model = UnifiedCortex(256, vocab_size, 4, 3)
opt = optim.Adam(model.parameters(), lr=0.005)
crit = nn.CrossEntropyLoss(ignore_index=0)

print("[TRAIN] Batch training 50 epochs...")
for epoch in range(50):
    total_loss = 0
    for xb, yb in loader:
        logits = model(xb)
        loss = crit(logits.view(-1, vocab_size), yb.view(-1))
        opt.zero_grad(); loss.backward(); opt.step()
        total_loss += loss.item()
    avg = total_loss / len(loader)
    if (epoch+1) % 10 == 0 or epoch == 0:
        print(f"  Epoch {epoch+1:>2}/50 | Loss: {avg:.4f}")

torch.save(model.state_dict(), r"C:\UMBRA_CORE\UMBRA_HYBRID\unified_batch_trained.pt")
print("[SAVED] unified_batch_trained.pt")

print("\n[TEST] Coherence:")
print("-" * 60)
tests = [("the system", ["the","system"]), ("the network", ["the","network"]), 
         ("data flows", ["data","flows"])]
for pt, pw in tests:
    toks = [word_to_id.get(w,0) for w in pw if w in word_to_id]
    if not toks: continue
    gen = model.generate(toks, 8, 0.7)
    pw_out = [vocab[t] if t<len(vocab) else '?' for t in toks]
    gw = [vocab[t] if t<len(vocab) else '?' for t in gen[len(toks):]]
    print(f"  {' '.join(pw_out)} -> {' '.join(gw)}")
print("-" * 60)
print("=== DONE ===")
