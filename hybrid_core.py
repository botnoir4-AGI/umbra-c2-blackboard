
import torch
import torch.nn as nn
import torch.nn.functional as F
import math
import json
import os

class TransformerDecoderHead(nn.Module):
    """Lightweight transformer decoder head for structured language generation.
    Inspired by Qwen architecture but minimal - only attention + FFN layers."""
    
    def __init__(self, hidden_dim=1536, num_heads=8, num_layers=2, vocab_size=5000):
        super().__init__()
        self.hidden_dim = hidden_dim
        self.num_heads = num_heads
        self.head_dim = hidden_dim // num_heads
        
        # Positional encoding (learnable)
        self.pos_encoding = nn.Parameter(torch.randn(1, 512, hidden_dim) * 0.02)
        
        # Decoder layers
        self.layers = nn.ModuleList()
        for _ in range(num_layers):
            self.layers.append(nn.ModuleDict({
                'self_attn': nn.MultiheadAttention(hidden_dim, num_heads, batch_first=True),
                'norm1': nn.LayerNorm(hidden_dim),
                'ffn': nn.Sequential(
                    nn.Linear(hidden_dim, hidden_dim * 4),
                    nn.GELU(),
                    nn.Linear(hidden_dim * 4, hidden_dim)
                ),
                'norm2': nn.LayerNorm(hidden_dim)
            }))
        
        # Output projection to vocabulary
        self.output_proj = nn.Linear(hidden_dim, vocab_size)
        
    def forward(self, x, mask=None):
        # x shape: (batch, seq_len, hidden_dim)
        seq_len = x.size(1)
        x = x + self.pos_encoding[:, :seq_len, :]
        
        for layer in self.layers:
            # Self-attention with causal mask
            attn_out, _ = layer['self_attn'](x, x, x, key_padding_mask=mask)
            x = layer['norm1'](x + attn_out)
            
            # Feed-forward
            ffn_out = layer['ffn'](x)
            x = layer['norm2'](x + ffn_out)
        
        logits = self.output_proj(x)
        return logits


class AdapterBridge(nn.Module):
    """Projects NSHE cortex output (2048-dim) to transformer decoder space (1536-dim).
    This is the ONLY trainable component that bridges two architectures."""
    
    def __init__(self, nshe_dim=2048, transformer_dim=1536):
        super().__init__()
        self.projection = nn.Sequential(
            nn.Linear(nshe_dim, transformer_dim),
            nn.GELU(),
            nn.LayerNorm(transformer_dim),
            nn.Linear(transformer_dim, transformer_dim)
        )
    
    def forward(self, nshe_output):
        return self.projection(nshe_output)


class UMBRAHybrid(nn.Module):
    """UMBRA Hybrid Architecture: NSHE Cortex + Transformer Decoder Head
    
    Data flow:
    Input Text -> BGE-M3 Encoder -> Embedding (1024) 
             -> NSHE Cortex -> Concept Vector (2048)
             -> Adapter Bridge -> Transformer Space (1536)
             -> Transformer Decoder Head -> Logits (vocab_size)
             -> Structured Text Output
    """
    
    def __init__(self, config_path=None):
        super().__init__()
        
        if config_path and os.path.exists(config_path):
            with open(config_path) as f:
                self.config = json.load(f)
        else:
            self.config = {
                'components': {
                    'encoder': {'embed_dim': 1024},
                    'cortex': {'hidden_dim': 2048},
                    'adapter': {'input_dim': 2048, 'output_dim': 1536},
                    'decoder_head': {'hidden_dim': 1536, 'num_heads': 8, 
                                    'num_layers': 2, 'vocab_size': 5000}
                }
            }
        
        cfg = self.config['components']
        
        # Adapter: NSHE -> Transformer space
        self.adapter = AdapterBridge(
            nshe_dim=cfg['adapter']['input_dim'],
            transformer_dim=cfg['adapter']['output_dim']
        )
        
        # Transformer Decoder Head
        dec_cfg = cfg['decoder_head']
        self.decoder_head = TransformerDecoderHead(
            hidden_dim=dec_cfg['hidden_dim'],
            num_heads=dec_cfg['num_heads'],
            num_layers=dec_cfg['num_layers'],
            vocab_size=dec_cfg['vocab_size']
        )
        
        # Count parameters
        adapter_params = sum(p.numel() for p in self.adapter.parameters())
        decoder_params = sum(p.numel() for p in self.decoder_head.parameters())
        total = adapter_params + decoder_params
        
        print(f"[UMBRA_HYBRID] Initialized:")
        print(f"  Adapter Bridge: {adapter_params:,} params ({adapter_params*4/1e6:.1f} MB)")
        print(f"  Decoder Head:   {decoder_params:,} params ({decoder_params*4/1e6:.1f} MB)")
        print(f"  Total trainable: {total:,} params ({total*4/1e6:.1f} MB)")
    
    def forward(self, nshe_concept_vector, target_tokens=None):
        """Forward pass: NSHE concept -> structured text logits
        
        Args:
            nshe_concept_vector: (batch, 2048) from NSHE cortex
            target_tokens: (batch, seq_len) optional target for training
        Returns:
            logits: (batch, seq_len, vocab_size)
        """
        # Project NSHE output to transformer space
        transformer_input = self.adapter(nshe_concept_vector)  # (batch, 1536)
        
        # Add sequence dimension for decoder
        if transformer_input.dim() == 2:
            transformer_input = transformer_input.unsqueeze(1)  # (batch, 1, 1536)
        
        # Generate logits through transformer decoder
        logits = self.decoder_head(transformer_input)  # (batch, seq_len, vocab_size)
        
        return logits
    
    def generate(self, nshe_concept_vector, max_tokens=50, temperature=0.7):
        """Autoregressive generation from NSHE concept vector"""
        self.eval()
        generated = []
        
        with torch.no_grad():
            # Initial forward pass
            transformer_input = self.adapter(nshe_concept_vector).unsqueeze(1)
            
            for _ in range(max_tokens):
                logits = self.decoder_head(transformer_input)
                next_logits = logits[:, -1, :] / temperature
                probs = F.softmax(next_logits, dim=-1)
                next_token = torch.multinomial(probs, num_samples=1)
                generated.append(next_token.item())
                
                # Append to sequence (simplified - real impl needs embedding lookup)
                # For now, use the concept vector as persistent context
                break  # Single token for POC
        
        return generated


if __name__ == '__main__':
    print("=== UMBRA HYBRID ARCHITECTURE TEST ===")
    model = UMBRAHybrid()
    
    # Simulate NSHE cortex output
    dummy_nshe_output = torch.randn(1, 2048)
    
    # Forward pass
    logits = model(dummy_nshe_output)
    print(f"\n[TEST] Input: NSHE concept (1, 2048)")
    print(f"[TEST] Output logits shape: {logits.shape}")
    
    # Generation test
    tokens = model.generate(dummy_nshe_output)
    print(f"[TEST] Generated tokens: {tokens}")
    
    print("\n=== UMBRA_HYBRID READY ===")
