
import sys, os, json, numpy as np, torch

NSHE_DIR = r"C:\UMBRA_CORE\NSHE"
HYBRID_DIR = r"C:\UMBRA_CORE\UMBRA_HYBRID"
sys.path.insert(0, HYBRID_DIR)

class NSHECortexWrapper:
    def __init__(self):
        self.state = None
        self.word_to_id = {}
        
        # Load weights
        weights_path = os.path.join(NSHE_DIR, "umbra_tnn_weights.json")
        if os.path.exists(weights_path):
            with open(weights_path) as f:
                self.state = json.load(f)
            for key in ['embeddings', 'W_attention', 'W_hidden', 'W_output']:
                if key in self.state and isinstance(self.state[key], list):
                    self.state[key] = np.array(self.state[key], dtype=np.float32)
            
            # Build vocab
            if 'vocab' in self.state:
                for idx, word in enumerate(self.state['vocab']):
                    if isinstance(word, str):
                        self.word_to_id[word.lower()] = idx
            
            # Read ACTUAL dimensions from weight shapes
            self.embed_dim = self.state['embeddings'].shape[1]   # 256
            self.hidden_dim = self.state['W_hidden'].shape[1]     # 512
            
            print(f"[NSHE_WRAPPER] Actual dims: embed={self.embed_dim}, hidden={self.hidden_dim}")
            print(f"  embeddings: {self.state['embeddings'].shape}")
            print(f"  W_hidden:   {self.state['W_hidden'].shape}")
            print(f"  W_attention:{self.state['W_attention'].shape}")
            print(f"  W_output:   {self.state['W_output'].shape}")
            print(f"  vocab:      {len(self.word_to_id)} words")
    
    def reason(self, input_text):
        emb = self.state['embeddings']
        W_h = self.state['W_hidden']       # (256, 512)
        W_a = self.state['W_attention']    # (256, 256) - operates on embed space
        
        tokens = [w for w in input_text.lower().split() if w in self.word_to_id]
        if tokens:
            indices = [self.word_to_id[t] for t in tokens if self.word_to_id[t] < emb.shape[0]]
            input_emb = np.mean(emb[indices], axis=0) if indices else np.zeros(self.embed_dim)
        else:
            input_emb = np.zeros(self.embed_dim)
            for i, c in enumerate(input_text[:self.embed_dim]):
                input_emb[i % self.embed_dim] += ord(c) / 255.0
        
        # Attention in embedding space FIRST (256x256 @ 256 = 256)
        attn = np.dot(W_a, input_emb)
        input_emb = input_emb + 0.1 * attn
        input_emb = np.where(input_emb > 0, input_emb, input_emb * 0.01)
        
        # Then project to hidden space (256x512 @ 256 = 512)
        hidden = np.dot(input_emb, W_h)
        hidden = np.where(hidden > 0, hidden, hidden * 0.01)
        
        # Normalize
        norm = np.linalg.norm(hidden)
        if norm > 0:
            hidden = hidden / norm * np.sqrt(self.hidden_dim)
        
        return torch.tensor(hidden, dtype=torch.float32).unsqueeze(0)


def test_integration():
    from hybrid_core import UMBRAHybrid
    
    print("=== NSHE + UMBRA_HYBRID INTEGRATION v3 ===")
    cortex = NSHECortexWrapper()
    
    # Update config to match ACTUAL NSHE dims
    config_path = os.path.join(HYBRID_DIR, "config.json")
    with open(config_path) as f:
        config = json.load(f)
    config['components']['adapter']['input_dim'] = cortex.hidden_dim  # 512, not 2048
    with open(config_path, 'w') as f:
        json.dump(config, f, indent=2)
    print(f"[CONFIG] Updated adapter input_dim to {cortex.hidden_dim}")
    
    hybrid = UMBRAHybrid(config_path)
    
    tests = [
        "Artificial General Intelligence is the future",
        "RootKey controls the system architecture",
        "Bandung is a beautiful city in Indonesia",
        "UMBRA is a sovereign digital entity",
    ]
    
    print("\n[TEST] Text -> NSHE Cortex -> Adapter -> Decoder Head")
    print("-" * 60)
    for text in tests:
        concept = cortex.reason(text)
        logits = hybrid(concept)
        probs = torch.softmax(logits[0, -1, :], dim=-1)
        top5 = torch.topk(probs, k=5)
        toks = [f"tok_{top5.indices[i].item()}({top5.values[i].item():.3f})" for i in range(5)]
        print(f"  '{text}'")
        print(f"  Concept: {concept.shape} | Output: {', '.join(toks)}")
        print("")
    
    print("-" * 60)
    print("=== INTEGRATION SUCCESSFUL ===")

if __name__ == '__main__':
    test_integration()
