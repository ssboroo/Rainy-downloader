import tempfile, unittest, sqlite3
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
from host.storage import Store
from license_engine import LicenseState, device_id, create_license_payload, sign_license, verify_license
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization

class QuotaTests(unittest.TestCase):
    def test_concurrent_reservations_and_persistence(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"queue.db"
            s=Store(path)
            def add(i):
                try:return Store(path).enqueue({"url":f"https://youtu.be/{i}","folder":folder})
                except ValueError:return None
            with ThreadPoolExecutor(max_workers=16) as pool:
                jobs=[j for j in pool.map(add,range(30)) if j]
            self.assertEqual(len(jobs),10)
            self.assertEqual(Store(path).remaining(),0)
            s.update(jobs[0]["id"],{"status":"done"})
            s.update(jobs[0]["id"],{"status":"done"})
            s.update(jobs[1]["id"],{"status":"error"})
            s.update(jobs[2]["id"],{"status":"cancelled"})
            self.assertEqual(Store(path).remaining(),2)
            self.assertIsNotNone(add(101));self.assertIsNotNone(add(102));self.assertIsNone(add(103))
    def test_tampered_quota(self):
        with tempfile.TemporaryDirectory() as folder:
            s=Store(Path(folder)/"queue.db")
            s.enqueue({"url":"https://youtu.be/a","folder":folder})
            with sqlite3.connect(s.path) as c:c.execute("DELETE FROM quota")
            with self.assertRaises(ValueError):s.remaining()
    def test_reactivate_and_unlimited(self):
        with tempfile.TemporaryDirectory() as folder:
            k=Ed25519PrivateKey.generate()
            pem=k.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.BestAvailableEncryption(b"password1234"))
            pub=k.public_key().public_bytes(serialization.Encoding.PEM,serialization.PublicFormat.SubjectPublicKeyInfo)
            with self.assertRaises((TypeError,ValueError)):serialization.load_pem_private_key(pem,None)
            token=sign_license(create_license_payload(device_id()),pem,b"password1234")
            s=Store(Path(folder)/"queue.db")
            s.license.activate(token,pub);s.license.activate(token,pub)
            with patch("host.storage.public_key",return_value=pub):
                for i in range(15):s.enqueue({"url":f"https://youtu.be/{i}","folder":folder})
                self.assertIsNone(s.remaining())
            with self.assertRaises(ValueError):verify_license(token,pub,"other")
