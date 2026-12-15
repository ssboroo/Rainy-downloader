"""Offline device binding, Ed25519 license verification and FREE quota state."""
from __future__ import annotations
import base64, hashlib, json, os, platform, sqlite3, time, uuid, subprocess, re
from functools import lru_cache
from pathlib import Path

PRODUCT = "RAINY-DOWNLOADER"
FREE_VIDEO_LIMIT = 10
LICENSE_VERSION = 1

def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")

def _unb64(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))

@lru_cache(maxsize=1)
def _machine_material() -> str:
    if os.name == "nt":
        try:
            command = "$ErrorActionPreference='Stop'; $s=Get-CimInstance Win32_ComputerSystemProduct; $b=Get-CimInstance Win32_BaseBoard; $i=Get-CimInstance Win32_BIOS; @($s.UUID,$b.SerialNumber,$i.SerialNumber) | ConvertTo-Json -Compress"
            result = subprocess.run(["powershell.exe","-NoProfile","-NonInteractive","-Command",command], capture_output=True, text=True, timeout=12, creationflags=subprocess.CREATE_NO_WINDOW, check=True)
            values = json.loads(result.stdout)
            invalid = {"", "NONE", "DEFAULT STRING", "TO BE FILLED BY O.E.M.", "SYSTEM SERIAL NUMBER", "UNKNOWN", "NOT SPECIFIED"}
            anchors = []
            for label, value in zip(("uuid","board","bios"), values):
                v = str(value or "").strip().upper()
                if v not in invalid and set(v.replace("-","")) not in ({"0"},{"F"}):
                    anchors.append(label + ":" + v)
            if anchors:
                return "|".join(anchors)
        except (OSError, ValueError, subprocess.SubprocessError):
            pass
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Cryptography", 0, winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as key:
                return "guid:" + str(winreg.QueryValueEx(key, "MachineGuid")[0])
        except OSError:
            pass
    return "fallback:" + platform.system() + "|" + platform.machine() + "|" + platform.node()

def device_id() -> str:
    digest = hashlib.sha256(("RAINY_DEVICE_V2|" + _machine_material()).encode("utf-8")).hexdigest().upper()
    return "RAINY-" + "-".join(digest[i:i+8] for i in range(0, 32, 8))

def public_key() -> bytes:
    # Generated at build time from the seller's PUBLIC key only.
    try:
        from rainy_public_key import PUBLIC_KEY
        return PUBLIC_KEY
    except ImportError:
        return b""

def device_hash(value: str | None = None) -> str:
    return hashlib.sha256((value or device_id()).encode("utf-8")).hexdigest()

def create_license_payload(device: str, license_id: str | None = None, replaces: str = "") -> dict:
    return {"product": PRODUCT, "version": LICENSE_VERSION, "license_id": license_id or uuid.uuid4().hex,
            "tier": "PRO", "lifetime": True, "device_id_hash": device_hash(device), "replaces_license_id": replaces,
            "issued_at": int(time.time())}

def key_fingerprint(public_key_pem: bytes) -> str:
    """64-bit public-key identifier for diagnosing mismatched builds, not authentication."""
    from cryptography.hazmat.primitives import serialization
    key = serialization.load_pem_public_key(public_key_pem)
    return hashlib.sha256(key.public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)).hexdigest()[:16].upper()

def normalize_license_token(token: str) -> str:
    return "".join(token.split())

def sign_license(payload: dict, private_key_pem: bytes, password: bytes) -> str:
    """Compact R2 token, full Ed25519 signature, device binding and recovery lineage."""
    from cryptography.hazmat.primitives import serialization
    key = serialization.load_pem_private_key(private_key_pem, password=password)
    pub = key.public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo)
    if payload.get("product") != PRODUCT or payload.get("version") != LICENSE_VERSION or payload.get("tier") != "PRO" or payload.get("lifetime") is not True or payload.get("expires_at") is not None:
        raise ValueError("Invalid lifetime payload")
    binding = bytes.fromhex(payload["device_id_hash"])
    if len(binding)!=32: raise ValueError("Invalid device hash")
    previous = bytes.fromhex(payload.get("replaces_license_id") or "")
    lid = bytes.fromhex(payload["license_id"])
    if len(lid)!=16 or len(previous) not in (0,16): raise ValueError("Invalid license ID")
    header = bytes.fromhex(key_fingerprint(pub)) + binding[:8] + lid + int(payload["issued_at"]).to_bytes(4,"big") + previous
    raw = b"RAINY-LIFETIME-R2\0" + header + binding
    return "R2-" + _b64(header) + "." + _b64(key.sign(raw))

def verify_license(token: str, public_key_pem: bytes, device: str | None = None) -> dict:
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    token = normalize_license_token(token)
    if not public_key_pem:
        raise ValueError("Энэ хувилбарт админы public key тохируулаагүй байна.")
    try:
        key = serialization.load_pem_public_key(public_key_pem)
        if not isinstance(key, Ed25519PublicKey): raise ValueError("Invalid key type")
        if not token or len(token)>8192: raise ValueError("Invalid length")
        encoded, signature = token.split(".",1)
        compact = encoded.startswith("R2-")
        encoded = encoded[3:] if compact else encoded
        raw = _unb64(encoded)
        sig = _unb64(signature)
        if _b64(raw)!=encoded or _b64(sig)!=signature or len(sig)!=64: raise ValueError("Invalid encoding")
    except Exception as exc:
        raise ValueError("Лицензийн түлхүүрийн формат буруу. Бүтэн түлхүүрээ хуулж оруулна уу.") from exc
    if compact:
        if len(raw) not in (36,52):
            raise ValueError("Лицензийн түлхүүр дутуу эсвэл гэмтсэн байна.")
        if raw[:8].hex().upper()!=key_fingerprint(public_key_pem):
            raise ValueError("Key Generator болон Downloader-ийн public key таарахгүй байна. Админаас тохирох суулгац авна уу.")
        binding = bytes.fromhex(device_hash(device))
        if raw[8:16]!=binding[:8]:
            raise ValueError("Энэ түлхүүр өөр Device ID-д зориулагдсан байна.")
        try:
            key.verify(sig,b"RAINY-LIFETIME-R2\0"+raw+binding)
        except Exception as exc:
            raise ValueError("Лицензийн гарын үсэг буруу эсвэл түлхүүр гэмтсэн байна.") from exc
        return {"product":PRODUCT,"version":LICENSE_VERSION,"license_id":raw[16:32].hex(),"tier":"PRO","lifetime":True,"device_id_hash":binding.hex(),"issued_at":int.from_bytes(raw[32:36],"big"),"replaces_license_id":raw[36:].hex()}
    # Preserve compatibility with previously issued JSON-based licenses.
    try:
        key.verify(sig,raw)
        payload = json.loads(raw.decode("utf-8"))
    except Exception as exc:
        raise ValueError("Лицензийн гарын үсэг буруу. Админы public key таарч байгаа эсэхийг шалгана уу.") from exc
    if not isinstance(payload,dict): raise ValueError("Лицензийн бүтэц буруу.")
    if not isinstance(payload.get("license_id"),str) or not payload["license_id"] or type(payload.get("issued_at")) is not int or payload.get("expires_at") is not None:
        raise ValueError("Лицензийн мэдээлэл буруу.")
    if payload.get("product") != PRODUCT or payload.get("version") != LICENSE_VERSION:
        raise ValueError("Энэ лиценз RAINY Downloader-д тохирохгүй.")
    if payload.get("tier") != "PRO" or payload.get("lifetime") is not True:
        raise ValueError("PRO Lifetime лиценз биш байна.")
    if payload.get("device_id_hash", payload.get("device_hash")) != device_hash(device):
        raise ValueError("Энэ түлхүүр өөр компьютерт бүртгэгдсэн байна.")
    return payload

class ClosingConnection(sqlite3.Connection):
    def __exit__(self,*args):
        try:return super().__exit__(*args)
        finally:self.close()

class LicenseState:
    """Local signed-license state; never stores signing secrets."""
    def __init__(self, data_dir: str | Path):
        self.root = Path(data_dir)
        self.root.mkdir(parents=True, exist_ok=True)
        self.db_path = self.root / "license.db"
        with sqlite3.connect(self.db_path,factory=ClosingConnection) as db:
            db.execute("CREATE TABLE IF NOT EXISTS state (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS usage (id INTEGER PRIMARY KEY CHECK(id=1), video_count INTEGER NOT NULL)")
            db.execute("INSERT OR IGNORE INTO usage(id,video_count) VALUES(1,0)")
    def _get(self, key):
        with sqlite3.connect(self.db_path,factory=ClosingConnection) as db:
            row = db.execute("SELECT value FROM state WHERE key=?", (key,)).fetchone()
        return row[0] if row else None
    def _set(self, key, value):
        with sqlite3.connect(self.db_path,factory=ClosingConnection) as db:
            db.execute("INSERT OR REPLACE INTO state(key,value) VALUES(?,?)", (key, value))
    def activate(self, token: str, public_key_pem: bytes):
        payload = verify_license(token, public_key_pem)
        with sqlite3.connect(self.db_path,factory=ClosingConnection) as db:
            db.executemany("INSERT OR REPLACE INTO state VALUES (?,?)", [("license_token", _b64(protect_state(normalize_license_token(token).encode()))), ("license_id", payload["license_id"])])
        return payload
    def is_pro(self, public_key_pem: bytes) -> bool:
        token = self._get("license_token")
        if not token: return False
        try:
            verify_license(protect_state(_unb64(token),True).decode(), public_key_pem)
            return True
        except (ValueError,OSError,UnicodeError):
            return False
    def video_count(self) -> int:
        with sqlite3.connect(self.db_path,factory=ClosingConnection) as db:
            return int(db.execute("SELECT video_count FROM usage WHERE id=1").fetchone()[0])
    def can_download(self, public_key_pem: bytes | None = None) -> bool:
        return (public_key_pem is not None and self.is_pro(public_key_pem)) or self.video_count() < FREE_VIDEO_LIMIT
    def record_video_download(self, public_key_pem: bytes | None = None):
        if public_key_pem is not None and self.is_pro(public_key_pem): return
        with sqlite3.connect(self.db_path,factory=ClosingConnection) as db:
            db.execute("BEGIN IMMEDIATE")
            count = int(db.execute("SELECT video_count FROM usage WHERE id=1").fetchone()[0])
            if count >= FREE_VIDEO_LIMIT:
                raise ValueError("FREE эрхийн 10 видео таталтын хязгаар дууссан. PRO Lifetime эрхээ идэвхжүүлнэ үү.")
            db.execute("UPDATE usage SET video_count=? WHERE id=1", (count + 1,))
    def backup(self, destination: str | Path):
        import shutil
        target = Path(destination)
        target.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self.db_path,factory=ClosingConnection) as source, sqlite3.connect(target,factory=ClosingConnection) as dest:
            source.backup(dest)
        return target

def protect_state(data: bytes, decrypt=False) -> bytes:
    """DPAPI user-bound protection, with no UI; non-Windows test fallback."""
    if os.name != "nt":
        return data
    import ctypes
    from ctypes import wintypes
    class Blob(ctypes.Structure):
        _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_ubyte))]
    buf = (ctypes.c_ubyte * len(data)).from_buffer_copy(data)
    source = Blob(len(data), buf)
    output = Blob()
    crypt = ctypes.WinDLL("crypt32", use_last_error=True)
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.LocalFree.argtypes = [ctypes.c_void_p]
    kernel.LocalFree.restype = ctypes.c_void_p
    fn = crypt.CryptUnprotectData if decrypt else crypt.CryptProtectData
    if not fn(ctypes.byref(source), None, None, None, None, 1, ctypes.byref(output)):
        raise OSError(ctypes.get_last_error(), "DPAPI state error")
    try:
        return ctypes.string_at(output.pbData, output.cbData)
    finally:
        kernel.LocalFree(output.pbData)
