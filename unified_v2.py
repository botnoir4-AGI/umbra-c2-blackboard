import torch
import torch.nn as nn
import torch.nn.functional as F
import numpy as np
import json
import os

class UnifiedCortex(nn.Module):
    def __init__(self, nshe_weights_path):
        super().__init__()
        with open(nshe_weights_path) as f:
            nshe = json.load(f)
        
        emb_np = np.array(nshe['embeddings'], dtype=np.float32)
        self.embeddings = nn.Embedding.from_pretrained(torch.tensor(emb_np), freeze=False)
        
        w_attn_np = np.array(nshe['W_attention'], dtype=np.float32)
        self.concept_attn = nn.Linear(256, 256)
        with torch.no_grad():
            self.concept_attn.weight.copy_(torch.tensor(w_attn_np))
        
        w_hid_np = np.array(nshe['W_hidden'], dtype=np.float32)
        self.proj = nn.Linear(256, 512)
        with torch.no_grad():
            self.proj.weight.copy_(torch.tensor(w_hid_np.T))
        
        self.pos_enc = nn.Parameter(torch.randn(1, 64, 512) * 0.02)
        self.attn1 = nn.MultiheadAttention(512, 4, batch_first=True)
        self.norm1 = nn.LayerNorm(512)
        self.ffn1 = nn.Sequential(nn.Linear(512, 2048), nn.GELU(), nn.Linear(2048, 512))
        self.norm2 = nn.LayerNorm(512)
        self.out_head = nn.Linear(512, 2860)
        
        total = sum(p.numel() for p in self.parameters())
        print(f'[UnifiedCortex] {total:,} params ({total*4/1e6:.1f} MB)')
    
    def forward(self, input_ids):
        emb = self.embeddings(input_ids)
        concept = self.concept_attn(emb)
        concept = F.leaky_relu(concept, 0.01)
        concept = emb + 0.1 * concept
        hidden = self.proj(concept)
        hidden = F.leaky_relu(hidden, 0.01)
        seq_len = hidden.size(1)
        hidden = hidden + self.pos_enc[:, :seq_len, :]
        mask = torch.triu(torch.ones(seq_len, seq_len, device=hidden.device), diagonal=1).bool()
        attn_out, _ = self.attn1(hidden, hidden, hidden, attn_mask=mask)
        hidden = self.norm1(hidden + attn_out)
        hidden = self.norm2(hidden + self.ffn1(hidden))
        return self.out_head(hidden)
    
    def generate(self, seed_tokens, max_len=15, temp=0.8):
        self.eval()
        gen = list(seed_tokens)
        with torch.no_grad():
            for _ in range(max_len):
                ids = torch.tensor([gen], dtype=torch.long)
                logits = self.forward(ids)
                nxt = logits[0, -1, :] / temp
                probs = F.softmax(nxt, dim=-1)
                tok = torch.multinomial(probs, 1).item()
                gen.append(tok)
        return gen

def test():
    print('=== UNIFIED CORTEX TEST ===')
    wp = r'C:\UMBRA_CORE\NSHE\umbra_tnn_weights.json'
    with open(wp) as f:
        st = json.load(f)
    vocab = st.get('vocab', [])
    w2i = {w.lower(): i for i, w in enumerate(vocab) if isinstance(w, str)}
    i2w = {i: w for w, i in w2i.items()}
    
    model = UnifiedCortex(wp)
    
    prompts = ['the future of intelligence', 'rootkey controls system', 'neural network learns']
    print('')
    for p in prompts:
        toks = [w2i[w] for w in p.lower().split() if w in w2i]
        if not toks:
            continue
        gen = model.generate(toks, max_len=10)
        in_w = [i2w.get(t, '?') for t in toks]
        out_w = [i2w.get(t, '?') for t in gen]
        print(f'  IN:  {" ".join(in_w)}')
        print(f'  OUT: {" ".join(out_w)}')
        print('')
    print('=== DONE ===')

if __name__ == '__main__':
    test()
