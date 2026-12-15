import tempfile, unittest
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
from license_engine import LicenseState, create_license_payload, sign_license, verify_license, FREE_VIDEO_LIMIT

class LicenseEngineTests(unittest.TestCase):
    def setUp(self):
        self.private=Ed25519PrivateKey.generate()
        self.private_pem=self.private.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.BestAvailableEncryption(b"test-pass"))
        self.public_pem=self.private.public_key().public_bytes(serialization.Encoding.PEM,serialization.PublicFormat.SubjectPublicKeyInfo)
    def test_device_bound_signed_lifetime_license(self):
        payload=create_license_payload("DEVICE-A")
        token=sign_license(payload,self.private_pem,b"test-pass")
        self.assertEqual(verify_license(token,self.public_pem,"DEVICE-A")["tier"],"PRO")
        with self.assertRaises(ValueError): verify_license(token,self.public_pem,"DEVICE-B")
    def test_tampering_is_rejected(self):
        token=sign_license(create_license_payload("DEVICE-A"),self.private_pem,b"test-pass")
        encoded,signature=token.split(".")
        with self.assertRaises(ValueError): verify_license(encoded+"A."+signature,self.public_pem,"DEVICE-A")
    def test_free_quota_and_pro_unlimited(self):
        with tempfile.TemporaryDirectory() as folder:
            state=LicenseState(folder)
            for _ in range(FREE_VIDEO_LIMIT): state.record_video_download()
            self.assertFalse(state.can_download())
            with self.assertRaises(ValueError): state.record_video_download()
            token=sign_license(create_license_payload(__import__("license_engine").device_id()),self.private_pem,b"test-pass")
            state.activate(token,self.public_pem)
            self.assertTrue(state.can_download(self.public_pem))
            state.record_video_download(self.public_pem)
    def test_sqlite_backup(self):
        with tempfile.TemporaryDirectory() as folder:
            state=LicenseState(folder); state.record_video_download()
            target=Path(folder)/"backup.db"; state.backup(target)
            import sqlite3
            with sqlite3.connect(target,factory=__import__("license_engine").ClosingConnection) as db: self.assertEqual(db.execute("SELECT video_count FROM usage").fetchone()[0],1)

if __name__=="__main__": unittest.main()

class CompactLicenseTests(unittest.TestCase):
    setUp=LicenseEngineTests.setUp
    def test_compact_whitespace_wrong_issuer_and_recovery(self):
        from license_engine import key_fingerprint
        payload=create_license_payload("DEVICE-A",replaces="a"*32)
        token=sign_license(payload,self.private_pem,b"test-pass")
        self.assertTrue(token.startswith("R2-"))
        self.assertLess(len(token),170)
        self.assertEqual(verify_license(" \n"+token[:30]+"\n"+token[30:],self.public_pem,"DEVICE-A"),payload)
        other=Ed25519PrivateKey.generate().public_key().public_bytes(serialization.Encoding.PEM,serialization.PublicFormat.SubjectPublicKeyInfo)
        self.assertNotEqual(key_fingerprint(other),key_fingerprint(self.public_pem))
        with self.assertRaisesRegex(ValueError,"public key таарахгүй"):
            verify_license(token,other,"DEVICE-A")
        with self.assertRaisesRegex(ValueError,"өөр Device ID"):
            verify_license(token,self.public_pem,"DEVICE-B")
    def test_legacy_json_token_still_loads(self):
        from license_engine import _b64
        import json
        payload=create_license_payload("DEVICE-A")
        raw=json.dumps(payload,sort_keys=True,separators=(",",":")).encode()
        old=_b64(raw)+"."+_b64(self.private.sign(raw))
        self.assertEqual(verify_license(old,self.public_pem,"DEVICE-A"),payload)
    def test_compact_regular_length(self):
        token=sign_license(create_license_payload("DEVICE-A"),self.private_pem,b"test-pass")
        self.assertEqual(len(token),138)
