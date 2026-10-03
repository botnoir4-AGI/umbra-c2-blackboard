
import struct
import os
import json

blob_path = r"C:\Users\Adiguna\.ollama\models\blobs\sha256-daec91ffb5dd0c27411bd71f29932917c49cf529a641d0168496c3a501e3062c"

print("=== EXTRACTING BGE-M3 VOCABULARY ===")
print(f"File: {os.path.basename(blob_path)}")
print(f"Size: {os.path.getsize(blob_path) / 1e6:.1f} MB")
print("")

with open(blob_path, 'rb') as f:
    # Skip GGUF header
    magic = f.read(4)
    version = struct.unpack('<I', f.read(4))[0]
    tensor_count = struct.unpack('<Q', f.read(8))[0]
    kv_count = struct.unpack('<Q', f.read(8))[0]
    
    print(f"GGUF v{version}, {tensor_count} tensors, {kv_count} KV pairs")
    print("")
    
    # Search for tokenizer-related KV pairs
    vocab_tokens = []
    vocab_size = 0
    
    for i in range(kv_count):
        key_len = struct.unpack('<Q', f.read(8))[0]
        key_name = f.read(key_len).decode('utf-8', errors='ignore')
        val_type = struct.unpack('<I', f.read(4))[0]
        
        if 'tokenizer.ggml.tokens' in key_name and val_type == 9:  # ARRAY of STRING
            arr_type = struct.unpack('<I', f.read(4))[0]
            arr_len = struct.unpack('<Q', f.read(8))[0]
            vocab_size = arr_len
            print(f"Found vocab array: {arr_len} tokens")
            
            # Read first 20 tokens as sample
            for t in range(min(20, arr_len)):
                str_len = struct.unpack('<Q', f.read(8))[0]
                token = f.read(str_len).decode('utf-8', errors='ignore')
                vocab_tokens.append(token)
            
            # Skip remaining tokens
            for t in range(20, arr_len):
                str_len = struct.unpack('<Q', f.read(8))[0]
                f.seek(str_len, 1)
            
            break
        
        elif 'tokenizer.ggml.model' in key_name and val_type == 8:  # STRING
            str_len = struct.unpack('<Q', f.read(8))[0]
            model_type = f.read(str_len).decode('utf-8', errors='ignore')
            print(f"Tokenizer model: {model_type}")
        
        elif 'vocab' in key_name.lower() and val_type in [4, 5]:  # UINT32/INT32
            val = struct.unpack('<I' if val_type == 4 else '<i', f.read(4))[0]
            print(f"{key_name}: {val}")
        
        else:
            # Skip this KV pair
            if val_type == 0 or val_type == 1:
                f.seek(1, 1)
            elif val_type == 2 or val_type == 3:
                f.seek(2, 1)
            elif val_type == 4 or val_type == 5 or val_type == 6:
                f.seek(4, 1)
            elif val_type == 7:
                f.seek(1, 1)
            elif val_type == 8:  # STRING
                str_len = struct.unpack('<Q', f.read(8))[0]
                f.seek(str_len, 1)
            elif val_type == 9:  # ARRAY
                arr_type = struct.unpack('<I', f.read(4))[0]
                arr_len = struct.unpack('<Q', f.read(8))[0]
                # Estimate skip size (risky but necessary)
                if arr_type == 8:  # Array of strings - can't easily skip
                    print(f"  Skipping array of {arr_len} strings (type {arr_type})")
                    break  # Stop parsing to avoid corruption
                else:
                    elem_sizes = {0:1, 1:1, 2:2, 3:2, 4:4, 5:4, 6:4, 7:1}
                    skip = arr_len * elem_sizes.get(arr_type, 4)
                    f.seek(skip, 1)

print("")
print(f"=== VOCAB SAMPLE (first 20 tokens) ===")
for idx, tok in enumerate(vocab_tokens):
    display = repr(tok) if len(tok) < 30 else repr(tok[:30]) + "..."
    print(f"  [{idx:>4}] {display}")

print("")
print(f"Total vocab size found: {vocab_size}")
