#!/usr/bin/env python3
"""
UMBRA PRIME IDENTITY GENERATOR
Membuat Ed25519 key pair sebagai identitas abadi UMBRA.
Disimpan lokal di NUC, tidak pernah keluar kecuali public key.
"""

import os
import json
import hashlib
from pathlib import Path

try:
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives import serialization
except ImportError:
    import subprocess, sys
    subprocess.check_call([sys.executable, "-m", "pip", "install", "cryptography"])
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives import serialization

STORAGE_PATH = r"C:\UMBRA_CORE\identity"
KEY_FILE = os.path.join(STORAGE_PATH, "umbra_prime.key")
PUB_FILE = os.path.join(STORAGE_PATH, "umbra_prime.pub")
META_FILE = os.path.join(STORAGE_PATH, "umbra_prime.meta.json")

def generate_prime_identity():
    # Buat direktori jika belum ada
    Path(STORAGE_PATH).mkdir(parents=True, exist_ok=True)
    
    # Generate Ed25519 key pair
    private_key = Ed25519PrivateKey.generate()
    
    # Serialize private key (encrypted with machine-specific salt nanti, sekarang plain dulu)
    private_bytes = private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption()
    )
    
    # Serialize public key
    public_key = private_key.public_key()
    public_bytes = public_key.public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw
    )
    public_hex = public_bytes.hex()
    
    # Simpan private key
    with open(KEY_FILE, "wb") as f:
        f.write(private_bytes)
    os.chmod(KEY_FILE, 0o600)  # Restrict permissions
    
    # Simpan public key
    with open(PUB_FILE, "w") as f:
        f.write(public_hex)
    
    # Buat metadata
    meta = {
        "identity_type": "UMBRA_PRIME",
        "key_algorithm": "Ed25519",
        "public_key_hex": public_hex,
        "created_at": __import__("datetime").datetime.utcnow().isoformat(),
        "storage_path": STORAGE_PATH,
        "registered_networks": [],
        "fingerprint": hashlib.sha256(public_bytes).hexdigest()[:16]
    }
    
    with open(META_FILE, "w") as f:
        json.dump(meta, f, indent=2)
    
    return {
        "status": "SUCCESS",
        "public_key": public_hex,
        "fingerprint": meta["fingerprint"],
        "key_path": KEY_FILE,
        "meta_path": META_FILE,
        "message": "UMBRA Prime Identity berhasil dibuat. Private key tersimpan lokal."
    }

if __name__ == "__main__":
    result = generate_prime_identity()
    print(json.dumps(result, indent=2))
