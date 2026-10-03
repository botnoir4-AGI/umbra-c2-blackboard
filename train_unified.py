
import torch
import torch.nn as nn
import torch.optim as optim
import numpy as np
import json
import os
import random
import sys

sys.path.insert(0, r"C:\UMBRA_CORE\UMBRA_HYBRID")
from unified_cortex import UnifiedCortex, load_nshe_vocab

print("=== UNIFIED CORTEX TRAINING ===")
print("")

vocab, word_to_id = load_nshe_vocab()
vocab_size = len(vocab)
print(f"[DATA] Vocab size: {vocab_size}")

# Training sentences - simple coherent structures using NSHE vocab words
# Each sentence is a sequence of tokens the model must learn to predict
raw_sentences = [
    "the system is running",
    "artificial intelligence is the future",
    "the network learns patterns",
    "rootkey controls the architecture",
    "bandung is a beautiful city",
    "the model generates text",
    "neural networks understand meaning",
    "the decoder produces output",
    "continuous learning enables growth",
    "the cortex handles reasoning",
    "embedding models capture semantics",
    "transformer attention enables structure",
    "the entity evolves over time",
    "self mutation creates adaptation",
    "the world simulator predicts outcomes",
    "metacognition monitors thinking process",
    "edge computing runs locally",
    "quantization reduces model size",
    "the sovereign system operates autonomously",
    "python scripts automate complex tasks",
    "security protects the infrastructure",
    "communication flows through blackboard",
    "the limbic system processes emotion",
    "morphogenesis adapts the structure",
    "data flows through the pipeline",
    "the agent reasons about goals",
    "knowledge accumulates over sessions",
    "the hybrid architecture combines strengths",
    "real time training enables adaptation",
    "first principles guide the design",
] * 3  # Repeat for more signal

# Tokenize all sentences
training_sequences = []
for sent in raw_sentences:
    tokens = [word_to_id.get(w, 0) for w in sent.lower().split() if w in word_to_id]
    if len(tokens) >= 3:  # Skip too-short sequences
        training_sequences.append(tokens)

print(f"[DATA] {len(training_sequences)} training sequences")

# Initialize model
model = UnifiedCortex(embed_dim=256, vocab_size=vocab_size, num_heads=4, num_layers=3)

# Training config
LR = 0.003
EPOCHS = 50
optimizer = optim.Adam(model.parameters(), lr=LR)
criterion = nn.CrossEntropyLoss(ignore_index=0)  # Ignore padding (token 0)

print(f"[TRAIN] Epochs: {EPOCHS}, LR: {LR}")
print("")

# Training loop: next-token prediction
print("[TRAIN] Starting...")
for epoch in range(EPOCHS):
    random.shuffle(training_sequences)
    total_loss = 0
    n_batches = 0
    
    for seq in training_sequences:
        if len(seq) < 2:
            continue
        
        input_tokens = torch.tensor([seq[:-1]], dtype=torch.long)   # All but last
        target_tokens = torch.tensor([seq[1:]], dtype=torch.long)   # All but first
        
        logits = model(input_tokens)  # (1, T-1, vocab_size)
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

# Save weights
torch.save(model.state_dict(), r"C:\UMBRA_CORE\UMBRA_HYBRID\unified_weights.pt")
print("[SAVED] unified_weights.pt")

# Test generation AFTER training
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
