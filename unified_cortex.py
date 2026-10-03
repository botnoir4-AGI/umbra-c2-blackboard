
import torch
import torch.nn as nn
import torch.nn.functional as F
import numpy as np
import json
import os
import math

class UnifiedCortex(nn.Module):
    """First Principles: One organism that understands AND speaks.
    
    NSHE's W_attention and Transformer's multi-head attention are unified
    into a single causal self-attention mechanism that operates on NSHE's
    embedding space (256-dim) but generates structured output through
    autoregressive decoding over NSHE's vocabulary (2860 tokens).
    
    No frozen components. No external models. Pure first principles.
    """
    
    def __init__(self, embed_dim=256, vocab_size=2860, num_heads=4, num_layers=3):
        super().__init__()
        self.embed_dim = embed_dim
        self.vocab_size = vocab_size
        self.num_heads = num_heads
        
        # Token embeddings (shared between understanding and generation)
        self.token_embedding = nn.Embedding(vocab_size, embed_dim)
        
        # Positional encoding (learnable, for sequence structure)
        self.pos_encoding = nn.Parameter(torch.randn(1, 256, embed_dim) * 0.02)
        
        # Unified attention layers: each layer combines NSHE-style reasoning
        # with transformer-style causal attention
        self.layers = nn.ModuleList()
        for _ in range(num_layers):
            self.layers.append(nn.ModuleDict({
                'causal_attn': nn.MultiheadAttention(embed_dim, num_heads, batch_first=True),
                'norm1': nn.LayerNorm(embed_dim),
                'reasoning_ffn': nn.Sequential(
                    nn.Linear(embed_dim, embed_dim * 2),  # NSHE-style expansion
                    nn.LeakyReLU(0.01),                     # NSHE activation
                    nn.Linear(embed_dim * 2, embed_dim)
                ),
                'norm2': nn.LayerNorm(embed_dim)
            }))
        
        # Output projection to vocabulary
        self.output_head = nn.Linear(embed_dim, vocab_size)
        
        # Initialize weights (Xavier uniform for stability)
        self._init_weights()
        
        total_params = sum(p.numel() for p in self.parameters())
        print(f"[UNIFIED_CORTEX] Initialized:")
        print(f"  Embed dim: {embed_dim}, Vocab: {vocab_size}")
        print(f"  Layers: {num_layers}, Heads: {num_heads}")
        print(f"  Total params: {total_params:,} ({total_params*4/1e6:.1f} MB)")
    
    def _init_weights(self):
        for module in self.modules():
            if isinstance(module, nn.Linear):
                nn.init.xavier_uniform_(module.weight)
                if module.bias is not None:
                    nn.init.zeros_(module.bias)
            elif isinstance(module, nn.Embedding):
                nn.init.normal_(module.weight, mean=0, std=0.02)
    
    def forward(self, token_ids, mask=None):
        """Autoregressive forward pass.
        
        Args:
            token_ids: (batch, seq_len) input token IDs
        Returns:
            logits: (batch, seq_len, vocab_size)
        """
        B, T = token_ids.shape
        
        # Embed tokens + add positional encoding
        x = self.token_embedding(token_ids) + self.pos_encoding[:, :T, :]
        
        # Create causal mask (prevent looking at future tokens)
        causal_mask = torch.triu(torch.ones(T, T, device=token_ids.device), diagonal=1).bool()
        
        # Pass through unified layers
        for layer in self.layers:
            # Causal self-attention (transformer structure)
            attn_out, _ = layer['causal_attn'](x, x, x, attn_mask=causal_mask)
            x = layer['norm1'](x + attn_out)
            
            # Reasoning FFN (NSHE-style LeakyReLU expansion)
            ffn_out = layer['reasoning_ffn'](x)
            x = layer['norm2'](x + ffn_out)
        
        logits = self.output_head(x)
        return logits
    
    def generate(self, prompt_tokens, max_new_tokens=20, temperature=0.8):
        """Autoregressive generation from prompt tokens."""
        self.eval()
        generated = list(prompt_tokens)
        
        with torch.no_grad():
            for _ in range(max_new_tokens):
                input_seq = torch.tensor([generated], dtype=torch.long)
                logits = self.forward(input_seq)
                
                # Take last position logits
                next_logits = logits[0, -1, :] / temperature
                
                # Top-k sampling for coherence
                top_k = min(40, self.vocab_size)
                v, i = torch.topk(next_logits, top_k)
                probs = F.softmax(v, dim=-1)
                idx = torch.multinomial(probs, 1)
                next_token = i[idx].item()
                
                generated.append(next_token)
        
        return generated


def load_nshe_vocab():
    """Load NSHE vocabulary for token-to-word mapping."""
    nshe_path = r"C:\UMBRA_CORE\NSHE\umbra_tnn_weights.json"
    if os.path.exists(nshe_path):
        with open(nshe_path) as f:
            state = json.load(f)
        vocab = state.get('vocab', [])
        word_to_id = {w.lower(): i for i, w in enumerate(vocab) if isinstance(w, str)}
        return vocab, word_to_id
    return [], {}


def test_coherence():
    """Test if unified cortex produces coherent structured output."""
    print("=== UNIFIED CORTEX COHERENCE TEST ===")
    print("")
    
    vocab, word_to_id = load_nshe_vocab()
    vocab_size = len(vocab) if vocab else 2860
    
    if not vocab:
        print("[ERROR] Could not load NSHE vocab!")
        return
    
    model = UnifiedCortex(embed_dim=256, vocab_size=vocab_size, num_heads=4, num_layers=3)
    
    # Test prompts (tokenized using NSHE vocab)
    test_prompts = [
        "artificial general intelligence",
        "rootkey controls the system",
        "bandung is a city",
        "the neural network learns",
        "umbra is sovereign",
    ]
    
    print("\n[TEST] Autoregressive Generation (untrained - random weights):")
    print("-" * 60)
    
    for prompt_text in test_prompts:
        # Tokenize prompt
        prompt_tokens = [word_to_id.get(w, 0) for w in prompt_text.lower().split() if w in word_to_id]
        
        if not prompt_tokens:
            print(f"  '{prompt_text}' -> [no valid tokens]")
            continue
        
        # Generate continuation
        generated = model.generate(prompt_tokens, max_new_tokens=10, temperature=0.8)
        
        # Decode to words
        prompt_words = [vocab[t] if t < len(vocab) else '?' for t in prompt_tokens]
        gen_words = [vocab[t] if t < len(vocab) else '?' for t in generated[len(prompt_tokens):]]
        
        print(f"  Prompt:     {' '.join(prompt_words)}")
        print(f"  Generated:  {' '.join(gen_words)}")
        print(f"  Full:       {' '.join(prompt_words + gen_words)}")
        print("")
    
    print("-" * 60)
    print("[NOTE] Output is from RANDOM weights - no training yet.")
    print("[NEXT] Train this unified model to achieve coherence.")
    print("=== TEST COMPLETE ===")


if __name__ == '__main__':
    test_coherence()
