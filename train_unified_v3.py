
import torch
import torch.nn as nn
import torch.nn.functional as F
import torch.optim as optim
import numpy as np
import json
import os
import random

print("=== UNIFIED CORTEX TRAINING v3 (VOCAB-AWARE) ===")
print("")

# Load NSHE vocab
with open(r"C:\UMBRA_CORE\NSHE\umbra_tnn_weights.json") as f:
    nshe_state = json.load(f)
vocab = nshe_state.get('vocab', [])
word_to_id = {w.lower(): i for i, w in enumerate(vocab) if isinstance(w, str)}
vocab_size = len(vocab)

# Common English function words that ARE in NSHE vocab
# We verify each word exists before using it
common_words = ["the", "is", "a", "and", "of", "in", "to", "for", "on", "with",
                "system", "data", "model", "network", "learning", "core", "software",
                "using", "patterns", "embedded", "systems", "methods", "design",
                "architecture", "engineering", "process", "analysis", "control",
                "signal", "digital", "processing", "algorithm", "structure",
                "neural", "training", "output", "input", "layer", "function",
                "memory", "state", "time", "space", "flow", "through", "from"]

# Filter to only words that exist in NSHE vocab
valid_common = [w for w in common_words if w in word_to_id]
print(f"[DATA] Valid common words: {len(valid_common)}/{len(common_words)}")
print(f"[DATA] Vocab size: {vocab_size}")

# Build training sentences using ONLY valid words
sentence_templates = [
    ["the", "system", "is", "running"],
    ["the", "model", "learns", "patterns"],
    ["neural", "network", "processing", "data"],
    ["the", "core", "handles", "control"],
    ["digital", "signal", "processing", "methods"],
    ["embedded", "systems", "design", "patterns"],
    ["the", "algorithm", "generates", "output"],
    ["software", "engineering", "using", "patterns"],
    ["the", "architecture", "enables", "flow"],
    ["data", "flows", "through", "the", "system"],
    ["the", "network", "learns", "from", "data"],
    ["training", "enables", "learning", "over", "time"],
    ["the", "process", "adapts", "the", "structure"],
    ["memory", "stores", "state", "over", "time"],
    ["the", "function", "maps", "input", "to", "output"],
    ["control", "flow", "through", "the", "layer"],
    ["the", "core", "processes", "signal", "data"],
    ["analysis", "of", "the", "system", "state"],
    ["the", "model", "adapts", "over", "time"],
    ["digital", "processing", "enables", "control"],
    ["the", "network", "structure", "enables", "learning"],
    ["software", "design", "using", "embedded", "methods"],
    ["the", "algorithm", "processes", "input", "data"],
    ["neural", "layer", "processing", "signal", "flow"],
    ["the", "system", "adapts", "the", "architecture"],
    ["patterns", "in", "the", "data", "flow"],
    ["the", "core", "enables", "digital", "processing"],
    ["learning", "from", "the", "system", "state"],
    ["the", "model", "structure", "enables", "analysis"],
    ["control", "of", "the", "embedded", "system"],
] * 4  # Repeat for more signal

# Verify ALL words in each sentence exist in vocab
training_sequences = []
for template in sentence_templates:
    tokens = []
    valid = True
    for w in template:
        if w in word_to_id:
            tokens.append(word_to_id[w])
        else:
            valid = False
            break
    if valid and len(tokens) >= 3:
        training_sequences.append(tokens)

print(f"[DATA] {len(training_sequences)} verified training sequences (100% vocab-valid)")

# Model definition (inline)
class UnifiedCortex(nn.Module):
    def __init__(self, embed_dim=256, vocab_size=2860, num_heads=4, num_layers=3):
        super().__init__()
        self.embed_dim = embed_dim
        self.vocab_size = vocab_size
        self.token_embedding = nn.Embedding(vocab_size, embed_dim)
        self.pos_encoding = nn.Parameter(torch.randn(1, 256, embed_dim) * 0.02)
        self.layers = nn.ModuleList()
        for _ in range(num_layers):
            self.layers.append(nn.ModuleDict({
                'causal_attn': nn.MultiheadAttention(embed_dim, num_heads, batch_first=True),
                'norm1': nn.LayerNorm(embed_dim),
                'reasoning_ffn': nn.Sequential(
                    nn.Linear(embed_dim, embed_dim * 2),
                    nn.LeakyReLU(0.01),
                    nn.Linear(embed_dim * 2, embed_dim)
                ),
                'norm2': nn.LayerNorm(embed_dim)
            }))
        self.output_head = nn.Linear(embed_dim, vocab_size)
        for module in self.modules():
            if isinstance(module, nn.Linear):
                nn.init.xavier_uniform_(module.weight)
                if module.bias is not None:
                    nn.init.zeros_(module.bias)
            elif isinstance(module, nn.Embedding):
                nn.init.normal_(module.weight, mean=0, std=0.02)
    
    def forward(self, token_ids):
        B, T = token_ids.shape
        x = self.token_embedding(token_ids) + self.pos_encoding[:, :T, :]
        causal_mask = torch.triu(torch.ones(T, T, device=token_ids.device), diagonal=1).bool()
        for layer in self.layers:
            attn_out, _ = layer['causal_attn'](x, x, x, attn_mask=causal_mask)
            x = layer['norm1'](x + attn_out)
            ffn_out = layer['reasoning_ffn'](x)
            x = layer['norm2'](x + ffn_out)
        return self.output_head(x)
    
    def generate(self, prompt_tokens, max_new_tokens=10, temperature=0.7):
        self.eval()
        generated = list(prompt_tokens)
        with torch.no_grad():
            for _ in range(max_new_tokens):
                input_seq = torch.tensor([generated], dtype=torch.long)
                logits = self.forward(input_seq)
                next_logits = logits[0, -1, :] / temperature
                top_k = min(40, self.vocab_size)
                v, i = torch.topk(next_logits, top_k)
                probs = F.softmax(v, dim=-1)
                idx = torch.multinomial(probs, 1)
                next_token = i[idx].item()
                generated.append(next_token)
        return generated

model = UnifiedCortex(embed_dim=256, vocab_size=vocab_size, num_heads=4, num_layers=3)
total_params = sum(p.numel() for p in model.parameters())
print(f"[MODEL] {total_params:,} params ({total_params*4/1e6:.1f} MB)")

LR = 0.003
EPOCHS = 80
optimizer = optim.Adam(model.parameters(), lr=LR)
criterion = nn.CrossEntropyLoss(ignore_index=0)

print(f"[TRAIN] Epochs: {EPOCHS}, LR: {LR}")
print("")

for epoch in range(EPOCHS):
    random.shuffle(training_sequences)
    total_loss = 0
    n_batches = 0
    for seq in training_sequences:
        if len(seq) < 2:
            continue
        input_tokens = torch.tensor([seq[:-1]], dtype=torch.long)
        target_tokens = torch.tensor([seq[1:]], dtype=torch.long)
        logits = model(input_tokens)
        loss = criterion(logits.view(-1, vocab_size), target_tokens.view(-1))
        optimizer.zero_grad()
        loss.backward()
        optimizer.step()
        total_loss += loss.item()
        n_batches += 1
    avg_loss = total_loss / max(n_batches, 1)
    if (epoch + 1) % 10 == 0 or epoch == 0:
        print(f"  Epoch {epoch+1:>2}/{EPOCHS} | Loss: {avg_loss:.4f}")

print("")
print("[TRAIN] Complete!")
torch.save(model.state_dict(), r"C:\UMBRA_CORE\UMBRA_HYBRID\unified_weights_v3.pt")
print("[SAVED] unified_weights_v3.pt")

print("")
print("[TEST] Post-training generation:")
print("-" * 60)

test_prompts_text = ["the system", "neural network", "the model", "data flows", "the core"]
for prompt_text in test_prompts_text:
    prompt_tokens = [word_to_id[w] for w in prompt_text.split() if w in word_to_id]
    if not prompt_tokens:
        continue
    generated = model.generate(prompt_tokens, max_new_tokens=8, temperature=0.7)
    prompt_words = [vocab[t] if t < len(vocab) else '?' for t in prompt_tokens]
    gen_words = [vocab[t] if t < len(vocab) else '?' for t in generated[len(prompt_tokens):]]
    print(f"  Prompt:    {' '.join(prompt_words)}")
    print(f"  Generated: {' '.join(gen_words)}")
    print(f"  Full:      {' '.join(prompt_words + gen_words)}")
    print("")

print("-" * 60)
print("=== TRAINING v3 COMPLETE ===")
