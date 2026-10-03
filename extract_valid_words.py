
import json

with open(r"C:\UMBRA_CORE\NSHE\umbra_tnn_weights.json") as f:
    state = json.load(f)

vocab = state.get('vocab', [])
valid_words = [w for w in vocab if isinstance(w, str) and len(w) > 1 and w.isalpha()]

# Save valid words list
with open(r"C:\UMBRA_CORE\UMBRA_HYBRID\valid_words.json", 'w') as f:
    json.dump(valid_words[:500], f)  # Top 500 most common words

print(f"Total vocab: {len(vocab)}")
print(f"Valid alpha words: {len(valid_words)}")
print(f"Sample (first 50): {valid_words[:50]}")
