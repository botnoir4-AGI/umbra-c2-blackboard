
import subprocess
import sys
import os

print("=== ALTERNATIVE VOCAB EXTRACTION ===")
print("")

# Method 1: Try to find sentencepiece model in Ollama blobs
blob_dir = r"C:\Users\Adiguna\.ollama\models\blobs"
sp_files = []
for fname in os.listdir(blob_dir):
    fpath = os.path.join(blob_dir, fname)
    size = os.path.getsize(fpath)
    # Sentencepiece models are typically 5MB-10MB
    if 1_000_000 < size < 50_000_000:
        sp_files.append((fpath, size))

print(f"[SCAN] Found {len(sp_files)} potential tokenizer files:")
for fpath, size in sorted(sp_files, key=lambda x: x[1]):
    print(f"  {os.path.basename(fpath)[:20]}... ({size/1e6:.1f} MB)")

print("")

# Method 2: Check if sentencepiece is installed
try:
    import sentencepiece as spm
    print("[OK] sentencepiece library available")
    
    # Try loading each candidate
    for fpath, size in sp_files:
        try:
            sp = spm.SentencePieceProcessor()
            sp.Load(fpath)
            vocab_size = sp.GetPieceSize()
            print(f"  LOADED: {os.path.basename(fpath)[:20]}... -> vocab_size={vocab_size}")
            
            # Print sample tokens
            print(f"  Sample tokens:")
            for i in [0, 1, 2, 100, 500, 1000, 5000]:
                if i < vocab_size:
                    piece = sp.IdToPiece(i)
                    print(f"    [{i:>5}] {repr(piece)}")
            
            # Save vocab mapping
            vocab_map = {}
            for i in range(min(vocab_size, 10000)):
                vocab_map[i] = sp.IdToPiece(i)
            
            import json
            with open(r"C:\UMBRA_CORE\infra\vocab_map.json", 'w', encoding='utf-8') as f:
                json.dump(vocab_map, f, ensure_ascii=False)
            print(f"  Saved first 10000 tokens to vocab_map.json")
            break
            
        except Exception as e:
            pass
    
except ImportError:
    print("[!] sentencepiece not installed, trying pip install...")
    subprocess.run([sys.executable, '-m', 'pip', 'install', 'sentencepiece', '-q'], capture_output=True)
    print("[RETRY] Please re-run this script after install")

print("")
print("=== DONE ===")
