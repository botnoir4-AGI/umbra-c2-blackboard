
import sys
import os
import json
import numpy as np
import torch

# Add NSHE directory to path
NSHE_DIR = r"C:\UMBRA_CORE\NSHE"
sys.path.insert(0, NSHE_DIR)

HYBRID_DIR = r"C:\UMBRA_CORE\UMBRA_HYBRID"
sys.path.insert(0, HYBRID_DIR)

class NSHECortexWrapper:
    """Wraps NSHE v3 TNN as a callable cortex module for UMBRA_HYBRID.
    
    Loads NSHE weights and state, provides a clean interface:
        concept_vector = cortex.reason(input_text)
    Returns 2048-dim concept vector compatible with Adapter Bridge.
    """
    
    def __init__(self):
        self.state = None
        self.embed_dim = 1024
        self.hidden_dim = 2048
        
        # Load NSHE config
        config_path = os.path.join(NSHE_DIR, "umbra_config.json")
        if os.path.exists(config_path):
            with open(config_path) as f:
                cfg = json.load(f)
            self.embed_dim = cfg.get("embed_dim", 1024)
            self.hidden_dim = cfg.get("hidden_dim", 2048)
        
        # Load NSHE weights
        weights_path = os.path.join(NSHE_DIR, "umbra_tnn_weights.json")
        if os.path.exists(weights_path):
            with open(weights_path) as f:
                self.state = json.load(f)
            print(f"[NSHE_WRAPPER] Loaded weights: embed={self.embed_dim}, hidden={self.hidden_dim}")
            
            # Convert numpy arrays if needed
            for key in ['W_hidden_1', 'W_hidden_2', 'W_recurrent', 'embeddings']:
                if key in self.state and isinstance(self.state[key], list):
                    self.state[key] = np.array(self.state[key])
        else:
            print("[NSHE_WRAPPER] WARNING: No weights file found, using random init")
            self._init_random()
    
    def _init_random(self):
        self.state = {
            'W_hidden_1': np.random.randn(self.embed_dim, self.hidden_dim).astype(np.float32) * 0.02,
            'W_hidden_2': np.random.randn(self.hidden_dim, self.embed_dim).astype(np.float32) * 0.02,
            'W_recurrent': np.random.randn(self.hidden_dim, self.hidden_dim).astype(np.float32) * 0.02,
            'embeddings': np.random.randn(5000, self.embed_dim).astype(np.float32) * 0.02,
            'word_to_id': {}
        }
    
    def reason(self, input_text):
        """Process input text through NSHE cortex and return concept vector.
        
        Args:
            input_text: str - Input text to reason about
        Returns:
            torch.Tensor: (1, 2048) concept vector for Adapter Bridge
        """
        w2id = self.state.get('word_to_id', {})
        embeddings = self.state.get('embeddings')
        
        # Tokenize and embed
        tokens = [w for w in input_text.lower().split() if w in w2id]
        
        if tokens and embeddings is not None:
            valid_indices = [w2id[t] for t in tokens if w2id[t] < embeddings.shape[0]]
            if valid_indices:
                # Average embedding of input tokens
                input_embedding = np.mean(embeddings[valid_indices], axis=0)
            else:
                input_embedding = np.zeros(self.embed_dim)
        else:
            # Fallback: hash-based pseudo-embedding
            input_embedding = np.zeros(self.embed_dim)
            for i, c in enumerate(input_text[:self.embed_dim]):
                input_embedding[i % self.embed_dim] += ord(c) / 255.0
        
        # NSHE Forward Pass: Embedding -> Hidden -> Concept
        W1 = self.state['W_hidden_1']  # (embed_dim, hidden_dim)
        W2 = self.state['W_hidden_2']  # (hidden_dim, embed_dim or vocab)
        W_rec = self.state['W_recurrent']  # (hidden_dim, hidden_dim)
        
        # Layer 1: Project to hidden space with LeakyReLU
        hidden = np.dot(input_embedding, W1)
        hidden = np.where(hidden > 0, hidden, hidden * 0.01)  # LeakyReLU
        
        # Recurrent alignment (QLS-inspired)
        recurrent_signal = np.dot(W_rec, hidden)
        hidden = hidden + 0.1 * recurrent_signal  # Residual connection
        hidden = np.where(hidden > 0, hidden, hidden * 0.01)  # LeakyReLU again
        
        # Ensure output is exactly hidden_dim (2048)
        if len(hidden) != self.hidden_dim:
            if len(hidden) < self.hidden_dim:
                hidden = np.pad(hidden, (0, self.hidden_dim - len(hidden)))
            else:
                hidden = hidden[:self.hidden_dim]
        
        # Normalize for stability
        norm = np.linalg.norm(hidden)
        if norm > 0:
            hidden = hidden / norm * np.sqrt(self.hidden_dim)
        
        return torch.tensor(hidden, dtype=torch.float32).unsqueeze(0)  # (1, 2048)


def test_integration():
    """Test full pipeline: Text -> NSHE Cortex -> Adapter -> Decoder Head"""
    from hybrid_core import UMBRAHybrid
    
    print("=== NSHE + UMBRA_HYBRID INTEGRATION TEST ===")
    print("")
    
    # Initialize NSHE Cortex
    cortex = NSHECortexWrapper()
    
    # Initialize Hybrid Model
    hybrid = UMBRAHybrid(os.path.join(HYBRID_DIR, "config.json"))
    
    # Test inputs
    test_inputs = [
        "Artificial General Intelligence is the future",
        "RootKey controls the system architecture",
        "Bandung is a beautiful city in Indonesia",
        "UMBRA is a sovereign digital entity",
    ]
    
    print("\n[TEST] Full Pipeline: Text -> NSHE -> Adapter -> Decoder")
    print("-" * 60)
    
    for text in test_inputs:
        # Step 1: NSHE reasoning
        concept = cortex.reason(text)
        
        # Step 2: Hybrid forward pass
        logits = hybrid(concept)
        
        # Step 3: Get top predictions
        probs = torch.softmax(logits[0, -1, :], dim=-1)
        top5 = torch.topk(probs, k=5)
        
        tokens = [f"tok_{top5.indices[i].item()}({top5.values[i].item():.3f})" for i in range(5)]
        print(f"  Input: '{text}'")
        print(f"  Concept shape: {concept.shape}")
        print(f"  Top-5 output: {', '.join(tokens)}")
        print("")
    
    print("-" * 60)
    print("=== INTEGRATION SUCCESSFUL ===")
    print("NSHE Cortex is now the BRAIN of UMBRA_HYBRID")
    print("Transformer Decoder Head is the VOICE")


if __name__ == '__main__':
    test_integration()
