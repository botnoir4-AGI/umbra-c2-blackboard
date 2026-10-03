
import sys
import os
import json
import numpy as np
import torch

NSHE_DIR = r"C:\UMBRA_CORE\NSHE"
HYBRID_DIR = r"C:\UMBRA_CORE\UMBRA_HYBRID"
sys.path.insert(0, HYBRID_DIR)

class NSHECortexWrapper:
    def __init__(self):
        self.embed_dim = 1024
        self.hidden_dim = 2048
        self.state = None
        
        config_path = os.path.join(NSHE_DIR, "umbra_config.json")
        if os.path.exists(config_path):
            with open(config_path) as f:
                cfg = json.load(f)
            self.embed_dim = cfg.get("embed_dim", 1024)
            self.hidden_dim = cfg.get("hidden_dim", 2048)
        
        weights_path = os.path.join(NSHE_DIR, "umbra_tnn_weights.json")
        if os.path.exists(weights_path):
            with open(weights_path) as f:
                self.state = json.load(f)
            
            # Convert lists to numpy arrays
            for key in ['embeddings', 'W_attention', 'W_hidden', 'W_output']:
                if key in self.state and isinstance(self.state[key], list):
                    self.state[key] = np.array(self.state[key], dtype=np.float32)
            
            # Build word_to_id from vocab
            self.word_to_id = {}
            if 'vocab' in self.state:
                for idx, word in enumerate(self.state['vocab']):
                    if isinstance(word, str):
                        self.word_to_id[word.lower()] = idx
            
            emb_shape = self.state['embeddings'].shape if 'embeddings' in self.state else 'N/A'
            hid_shape = self.state['W_hidden'].shape if 'W_hidden' in self.state else 'N/A'
            att_shape = self.state['W_attention'].shape if 'W_attention' in self.state else 'N/A'
            out_shape = self.state['W_output'].shape if 'W_output' in self.state else 'N/A'
            vocab_size = len(self.word_to_id)
            
            print(f"[NSHE_WRAPPER] Loaded successfully:")
            print(f"  embeddings: {emb_shape}")
            print(f"  W_hidden:   {hid_shape}")
            print(f"  W_attention:{att_shape}")
            print(f"  W_output:   {out_shape}")
            print(f"  vocab:      {vocab_size} words")
        else:
            print("[NSHE_WRAPPER] No weights found, using random init")
            self._init_random()
    
    def _init_random(self):
        self.state = {
            'embeddings': np.random.randn(5000, self.embed_dim).astype(np.float32) * 0.02,
            'W_hidden': np.random.randn(self.embed_dim, self.hidden_dim).astype(np.float32) * 0.02,
            'W_attention': np.random.randn(self.hidden_dim, self.hidden_dim).astype(np.float32) * 0.02,
            'W_output': np.random.randn(self.hidden_dim, self.embed_dim).astype(np.float32) * 0.02,
        }
        self.word_to_id = {}
    
    def reason(self, input_text):
        embeddings = self.state['embeddings']
        W_hidden = self.state['W_hidden']
        W_attention = self.state['W_attention']
        
        # Tokenize
        tokens = [w for w in input_text.lower().split() if w in self.word_to_id]
        
        if tokens:
            indices = [self.word_to_id[t] for t in tokens if self.word_to_id[t] < embeddings.shape[0]]
            if indices:
                input_emb = np.mean(embeddings[indices], axis=0)
            else:
                input_emb = np.zeros(self.embed_dim)
        else:
            input_emb = np.zeros(self.embed_dim)
            for i, c in enumerate(input_text[:self.embed_dim]):
                input_emb[i % self.embed_dim] += ord(c) / 255.0
        
        # NSHE Forward: Embed -> Hidden (LeakyReLU) -> Attention -> Concept
        hidden = np.dot(input_emb, W_hidden)
        hidden = np.where(hidden > 0, hidden, hidden * 0.01)
        
        # Self-attention mechanism
        attn_signal = np.dot(W_attention, hidden)
        hidden = hidden + 0.1 * attn_signal
        hidden = np.where(hidden > 0, hidden, hidden * 0.01)
        
        # Ensure correct dimension
        if len(hidden) != self.hidden_dim:
            if len(hidden) < self.hidden_dim:
                hidden = np.pad(hidden, (0, self.hidden_dim - len(hidden)))
            else:
                hidden = hidden[:self.hidden_dim]
        
        # Normalize
        norm = np.linalg.norm(hidden)
        if norm > 0:
            hidden = hidden / norm * np.sqrt(self.hidden_dim)
        
        return torch.tensor(hidden, dtype=torch.float32).unsqueeze(0)


def test_integration():
    from hybrid_core import UMBRAHybrid
    
    print("=== NSHE + UMBRA_HYBRID INTEGRATION TEST ===")
    print("")
    
    cortex = NSHECortexWrapper()
    hybrid = UMBRAHybrid(os.path.join(HYBRID_DIR, "config.json"))
    
    test_inputs = [
        "Artificial General Intelligence is the future",
        "RootKey controls the system architecture",
        "Bandung is a beautiful city in Indonesia",
        "UMBRA is a sovereign digital entity",
    ]
    
    print("\n[TEST] Full Pipeline: Text -> NSHE Cortex -> Adapter -> Decoder Head")
    print("-" * 60)
    
    for text in test_inputs:
        concept = cortex.reason(text)
        logits = hybrid(concept)
        probs = torch.softmax(logits[0, -1, :], dim=-1)
        top5 = torch.topk(probs, k=5)
        tokens = [f"tok_{top5.indices[i].item()}({top5.values[i].item():.3f})" for i in range(5)]
        print(f"  Input: '{text}'")
        print(f"  Concept: {concept.shape}, norm={concept.norm().item():.2f}")
        print(f"  Output:  {', '.join(tokens)}")
        print("")
    
    print("-" * 60)
    print("=== INTEGRATION SUCCESSFUL ===")
    print("NSHE Cortex (brain) + Transformer Decoder (voice) = ONE ENTITY")

if __name__ == '__main__':
    test_integration()
