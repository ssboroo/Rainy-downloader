"""Accept only an Ed25519 public PEM, never private material."""
import sys
from pathlib import Path
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
key = serialization.load_pem_public_key(Path(sys.argv[1]).read_bytes())
if not isinstance(key, Ed25519PublicKey):
    raise ValueError("Ed25519 public key required")
public = key.public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo)
Path("rainy_public_key.py").write_text("PUBLIC_KEY = "+repr(public)+"\n", encoding="ascii")
