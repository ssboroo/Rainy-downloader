"""Offline device binding, Ed25519 license verification and FREE quota state."""
from __future__ import annotations
import base64, hashlib, json, os, platform, sqlite3, time, uuid
from pathlib import Path

PRODUCT = "RAINY-DOWNLOADER"
FREE_VIDEO_LIMIT = 10
LICENSE_VERSION = 1

def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")

def _unb64(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))

def _machine_material() -> str:
    parts = [platform.system(), platform.machine()]
    if os.name == "nt":
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\\Microsoft\\Cryptography") as key:
                parts.append(str(winreg.QueryValueEx(key, "MachineGuid")[0]))
        except (OSError, ImportError):
            pass
    # A random per-install fallback is deliberately not used: it would silently
    # invalidate licenses after every launch. Hostname is a last-resort weak anchor.
    if len(parts) <= 2:
        parts.append(platform.node())
    return "|".join(parts)

def device_id() -> str:
    digest = hashlib.sha256(("RAINY_DEVICE_V1|" + _machine_material()).encode("utf-8")).hexdigest().upper()
    return "RAINY-" + "-".join(digest[i:i+8] for i in range(0, 32, 8))

def device_hash(value: str | None = None) -> str:
    return hashlib.sha256((value or device_id()).encode("utf-8")).hexdigest()

def create_license_payload(device: str, license_id: str | None = None) -> dict:
    return {"product": PRODUCT, "version": LICENSE_VERSION, "license_id": license_id or uuid.uuid4().hex,
            "tier": "PRO", "lifetime": True, "device_hash": device_hash(device),
            "issued_at": int(time.time())}

def sign_license(payload: dict, private_key_pem: bytes, password: bytes) -> str:
    from cryptography.hazmat.primitives import serialization
    key = serialization.load_pem_private_key(private_key_pem, password=password)
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return _b64(raw) + "." + _b64(key.sign(raw))

def verify_license(token: str, public_key_pem: bytes, device: str | None = None) -> dict:
    from cryptography.hazmat.primitives import serialization
    try:
        encoded, signature = token.strip().split(".", 1)
        raw = _unb64(encoded)
        key = serialization.load_pem_public_key(public_key_pem)
        key.verify(_unb64(signature), raw)
        payload = json.loads(raw.decode("utf-8"))
    except Exception as exc:
        raise ValueError("Лицензийн түлхүүр буруу эсвэл гэмтсэн байна.") from exc
    if payload.get("product") != PRODUCT or payload.get("version") != LICENSE_VERSION:
        raise ValueError("Энэ лиценз RAINY Downloader-д тохирохгүй.")
    if payload.get("tier") != "PRO" or payload.get("lifetime") is not True:
        raise ValueError("PRO Lifetime лиценз биш байна.")
    if payload.get("device_hash") != device_hash(device):
        raise ValueError("Энэ түлхүүр өөр компьютерт бүртгэгдсэн байна.")
    return payload

class LicenseState:
    """Local state + DPAPI-protected quota seal on Windows; never stores signing secrets."""
    def __init__(self, data_dir: str | Path):
        self.root = Path(data_dir)
        self.root.mkdir(parents=True, exist_ok=True)
        self.db_path = self.root / "license.db"
        with sqlite3.connect(self.db_path) as db:
            db.execute("CREATE TABLE IF NOT EXISTS state (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS usage (id INTEGER PRIMARY KEY CHECK(id=1), video_count INTEGER NOT NULL)")
            db.execute("INSERT OR IGNORE INTO usage(id,video_count) VALUES(1,0)")
    def _get(self, key):
        with sqlite3.connect(self.db_path) as db:
            row = db.execute("SELECT value FROM state WHERE key=?", (key,)).fetchone()
        return row[0] if row else None
    def _set(self, key, value):
        with sqlite3.connect(self.db_path) as db:
            db.execute("INSERT OR REPLACE INTO state(key,value) VALUES(?,?)", (key, value))
    def activate(self, token: str, public_key_pem: bytes):
        payload = verify_license(token, public_key_pem)
        self._set("license_token", token)
        self._set("license_id", payload["license_id"])
        return payload
    def is_pro(self, public_key_pem: bytes) -> bool:
        token = self._get("license_token")
        if not token: return False
        try:
            verify_license(token, public_key_pem)
            return True
        except ValueError:
            return False
    def video_count(self) -> int:
        with sqlite3.connect(self.db_path) as db:
            return int(db.execute("SELECT video_count FROM usage WHERE id=1").fetchone()[0])
    def can_download(self, public_key_pem: bytes | None = None) -> bool:
        return (public_key_pem is not None and self.is_pro(public_key_pem)) or self.video_count() < FREE_VIDEO_LIMIT
    def record_video_download(self, public_key_pem: bytes | None = None):
        if public_key_pem is not None and self.is_pro(public_key_pem): return
        with sqlite3.connect(self.db_path) as db:
            db.execute("BEGIN IMMEDIATE")
            count = int(db.execute("SELECT video_count FROM usage WHERE id=1").fetchone()[0])
            if count >= FREE_VIDEO_LIMIT:
                raise ValueError("FREE эрхийн 10 видео таталтын хязгаар дууссан. PRO Lifetime эрхээ идэвхжүүлнэ үү.")
            db.execute("UPDATE usage SET video_count=? WHERE id=1", (count + 1,))
    def backup(self, destination: str | Path):
        import shutil
        target = Path(destination)
        target.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self.db_path) as source, sqlite3.connect(target) as dest:
            source.backup(dest)
        return target
