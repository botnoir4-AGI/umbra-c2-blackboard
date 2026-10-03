
import struct
import sys
import os

blob_dir = r"C:\Users\Adiguna\.ollama\models\blobs"
target_size = 1157671200  # ~1.1 GB (BGE-M3 actual size from manifest)

bge_blob = None
for fname in os.listdir(blob_dir):
    fpath = os.path.join(blob_dir, fname)
    if os.path.getsize(fpath) == target_size:
        bge_blob = fpath
        break

if not bge_blob:
    print("ERROR: BGE-M3 blob not found!")
    sys.exit(1)

print(f"Found BGE-M3 blob: {os.path.basename(bge_blob)}")
print(f"File size: {os.path.getsize(bge_blob)} bytes")
print("")

with open(bge_blob, 'rb') as f:
    magic = f.read(4)
    if magic != b'GGUF':
        print("ERROR: Not GGUF!")
        sys.exit(1)
    
    version = struct.unpack('<I', f.read(4))[0]
    tensor_count = struct.unpack('<Q', f.read(8))[0]
    kv_count = struct.unpack('<Q', f.read(8))[0]
    
    print(f"GGUF v{version} | Tensors: {tensor_count} | KV Pairs: {kv_count}")
    print("")
    
    vocab_size = "Unknown"
    hidden_dim = "Unknown"
    
    for i in range(kv_count):
        try:
            key_len = struct.unpack('<Q', f.read(8))[0]
            key_name = f.read(key_len).decode('utf-8', errors='ignore')
            val_type = struct.unpack('<I', f.read(4))[0]
            
            if val_type == 4 or val_type == 5:  # UINT32/INT32
                val = struct.unpack('<I' if val_type==4 else '<i', f.read(4))[0]
            elif val_type == 6:  # FLOAT32
                val = struct.unpack('<f', f.read(4))[0]
            elif val_type == 8:  # STRING
                str_len = struct.unpack('<Q', f.read(8))[0]
                if str_len > 1000:  # Skip large strings
                    f.seek(str_len, 1)
                    val = "<Skipped large string>"
                else:
                    val = f.read(str_len).decode('utf-8', errors='ignore')
            elif val_type == 9:  # ARRAY
                arr_type = struct.unpack('<I', f.read(4))[0]
                arr_len = struct.unpack('<Q', f.read(8))[0]
                # Skip array contents
                f.seek(arr_len * 4, 1)  # Approximate skip
                val = f"<Array[{arr_len}]>"
            else:
                f.read(8)  # Skip unknown
                val = "<Skipped>"
            
            if 'vocab' in key_name.lower() and 'size' in key_name.lower():
                vocab_size = val
            if 'embedding' in key_name.lower() and 'length' in key_name.lower():
                hidden_dim = val
                
        except Exception as e:
            print(f"Error at KV {i}: {e}")
            break

print(f"=== CRITICAL METADATA ===")
print(f"Hidden Dimension (Embedding Length): {hidden_dim}")
print(f"Vocabulary Size: {vocab_size}")
print(f"Tensor Count: {tensor_count}")
print("")
print("=== READY FOR DECODER HEAD CONSTRUCTION ===")
