
import torch
import torch.nn as nn
import torch.nn.functional as F
import torch.optim as optim
import numpy as np
import json
import os
import random

print("=== UNIFIED CORTEX TRAINING (SELF-CONTAINED) ===")
print("")

# Load NSHE vocab
nshe_path = r"C:\UMBRA_CORE\NSHE\umbra_tnn_weights.json"
with open(nshe_path) as f:
    nshe_state = json.load(f)
vocab = nshe_state.get('vocab', [])
word_to_id = {w.lower(): i for i, w in enumerate(vocab) if isinstance(w, str)}
vocab_size = len(vocab)
print(f"[DATA] Vocab size: {vocab_size}")

# Define model inline (no import needed)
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

# Training sentences
raw_sentences = [
    "the system is running", "artificial intelligence is the future",
    "the network learns patterns", "rootkey controls the architecture",
    "bandung is a beautiful city", "the model generates text",
    "neural networks understand meaning", "the decoder produces output",
    "continuous learning enables growth", "the cortex handles reasoning",
    "embedding models capture semantics", "transformer attention enables structure",
    "the entity evolves over time", "self mutation creates adaptation",
    "the world simulator predicts outcomes", "metacognition monitors thinking process",
    "edge computing runs locally", "quantization reduces model size",
    "the sovereign system operates autonomously", "python scripts automate complex tasks",
    "security protects the infrastructure", "communication flows through blackboard",
    "the limbic system processes emotion", "morphogenesis adapts the structure",
    "data flows through the pipeline", "the agent reasons about goals",
    "knowledge accumulates over sessions", "the hybrid architecture combines strengths",
    "real time training enables adaptation", "first principles guide the design",
] * 3

training_sequences = []
for sent in raw_sentences:
    tokens = [word_to_id.get(w, 0) for w in sent.lower().split() if w in word_to_id]
    if len(tokens) >= 3:
        training_sequences.append(tokens)

print(f"[DATA] {len(training_sequences)} training sequences")

model = UnifiedCortex(embed_dim=256, vocab_size=vocab_size, num_heads=4, num_layers=3)
total_params = sum(p.numel() for p in model.parameters())
print(f"[MODEL] {total_params:,} params ({total_params*4/1e6:.1f} MB)")

LR = 0.003
EPOCHS = 50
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

torch.save(model.state_dict(), r"C:\UMBRA_CORE\UMBRA_HYBRID\unified_weights.pt")
print("[SAVED] unified_weights.pt")

print("")
print("[TEST] Post-training generation:")
print("-" * 60)

test_prompts = ["the system", "artificial intelligence", "neural network", "rootkey controls", "bandung is"]
for prompt_text in test_prompts:
    prompt_tokens = [word_to_id.get(w, 0) for w in prompt_text.lower().split() if w in word_to_id]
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
print("=== TRAINING COMPLETE ===")
