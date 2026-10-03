
import struct
import sys
import os

# Path to the BGE-M3 blob (669 MB file)
# We need to find the exact hash first
blob_dir = r"C:\Users\Adiguna\.ollama\models\blobs"
target_size = 669603712  # ~669 MB

bge_blob = None
for fname in os.listdir(blob_dir):
    fpath = os.path.join(blob_dir, fname)
    if os.path.getsize(fpath) == target_size:
        bge_blob = fpath
        break

if not bge_blob:
    print("ERROR: BGE-M3 blob not found!")
    sys.exit(1)

print(f"Found BGE-M3 blob: {bge_blob}")
print(f"File size: {os.path.getsize(bge_blob)} bytes")
print("")

# Parse GGUF Header
with open(bge_blob, 'rb') as f:
    # Magic number
    magic = f.read(4)
    if magic != b'GGUF':
        print(f"ERROR: Not a GGUF file! Magic: {magic}")
        sys.exit(1)
    print("[OK] Valid GGUF file")
    
    # Version
    version = struct.unpack('<I', f.read(4))[0]
    print(f"GGUF Version: {version}")
    
    # Tensor count
    tensor_count = struct.unpack('<Q', f.read(8))[0]
    print(f"Tensor Count: {tensor_count}")
    
    # KV pair count
    kv_count = struct.unpack('<Q', f.read(8))[0]
    print(f"Key-Value Pair Count: {kv_count}")
    print("")
    
    # Read KV pairs
    print("=== KEY-VALUE METADATA ===")
    for i in range(kv_count):
        # Key type and length
        key_len = struct.unpack('<Q', f.read(8))[0]
        key_name = f.read(key_len).decode('utf-8')
        
        # Value type
        val_type = struct.unpack('<I', f.read(4))[0]
        
        # Read value based on type
        if val_type == 0:  # UINT8
            val = struct.unpack('<B', f.read(1))[0]
        elif val_type == 1:  # INT8
            val = struct.unpack('<b', f.read(1))[0]
        elif val_type == 2:  # UINT16
            val = struct.unpack('<H', f.read(2))[0]
        elif val_type == 3:  # INT16
            val = struct.unpack('<h', f.read(2))[0]
        elif val_type == 4:  # UINT32
            val = struct.unpack('<I', f.read(4))[0]
        elif val_type == 5:  # INT32
            val = struct.unpack('<i', f.read(4))[0]
        elif val_type == 6:  # FLOAT32
            val = struct.unpack('<f', f.read(4))[0]
        elif val_type == 7:  # BOOL
            val = bool(struct.unpack('<B', f.read(1))[0])
        elif val_type == 8:  # STRING
            str_len = struct.unpack('<Q', f.read(8))[0]
            val = f.read(str_len).decode('utf-8')
        elif val_type == 9:  # ARRAY
            arr_type = struct.unpack('<I', f.read(4))[0]
            arr_len = struct.unpack('<Q', f.read(8))[0]
            val = f"<Array of {arr_len} items (type {arr_type})>"
            # Skip array contents for now
            # In full parser, we would read each element
        else:
            val = f"<Unknown type {val_type}>"
        
        # Print important keys only to avoid spam
        if any(k in key_name.lower() for k in ['architecture', 'embedding', 'block', 'layer', 'head', 'vocab', 'context']):
            print(f"  {key_name}: {val}")

print("")
print("=== PARSING COMPLETE ===")
print("Next step: Extract tensor shapes for decoder head construction")
