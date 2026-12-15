"""Offline administrator key generator. Private key never ships with Downloader."""
import os, sqlite3, uuid, time, getpass
from pathlib import Path
import tkinter as tk
from tkinter import ttk, messagebox, filedialog, simpledialog
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
from license_engine import create_license_payload, sign_license, device_id

DATA = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "RAINYKeyGenerator"
DB = DATA / "keys.db"
PRIVATE = DATA / "private_key.pem"
PUBLIC = DATA / "public_key.pem"

def connect():
    DATA.mkdir(parents=True, exist_ok=True)
    db=sqlite3.connect(DB)
    db.execute("""CREATE TABLE IF NOT EXISTS licenses(
      license_id TEXT PRIMARY KEY, device_id TEXT NOT NULL, token TEXT NOT NULL,
      status TEXT NOT NULL, created_at INTEGER NOT NULL, customer TEXT DEFAULT '',
      note TEXT DEFAULT '', replaces_license_id TEXT DEFAULT '')""")
    return db

def load_or_create_key():
    if PRIVATE.exists():
        password=simpledialog.askstring("Админ нууц үг","Private key нээх нууц үг:",show="*")
        if password is None: raise RuntimeError("Нууц үг оруулаагүй.")
        try:
            key=serialization.load_pem_private_key(PRIVATE.read_bytes(),password=password.encode())
        except Exception as exc: raise RuntimeError("Нууц үг буруу эсвэл private key гэмтсэн.") from exc
    else:
        password=simpledialog.askstring("Шинэ админ түлхүүр","Private key хамгаалах нууц үг үүсгэнэ үү:",show="*")
        if not password or len(password)<12: raise RuntimeError("12-аас доошгүй тэмдэгттэй нууц үг шаардлагатай.")
        key=Ed25519PrivateKey.generate()
        PRIVATE.write_bytes(key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.BestAvailableEncryption(password.encode())))
        PUBLIC.write_bytes(key.public_key().public_bytes(serialization.Encoding.PEM,serialization.PublicFormat.SubjectPublicKeyInfo))
    return key,password.encode()

class Generator(tk.Tk):
    def __init__(self,key,password):
        super().__init__(); self.key=key; self.password=password
        self.title("RAINY Key Generator"); self.geometry("820x620"); self.minsize(720,520)
        self.configure(bg="#F3F6FC")
        top=tk.Frame(self,bg="#F3F6FC"); top.pack(fill="x",padx=24,pady=20)
        tk.Label(top,text="RAINY KEY GENERATOR",font=("Segoe UI",19,"bold"),bg="#F3F6FC",fg="#172B4D").pack(anchor="w")
        tk.Label(top,text="OFFLINE • ED25519 • PRO LIFETIME",font=("Segoe UI",9),bg="#F3F6FC",fg="#63738D").pack(anchor="w")
        form=tk.LabelFrame(self,text="Шинэ лиценз үүсгэх",bg="white",padx=14,pady=12); form.pack(fill="x",padx=24)
        self.device=tk.StringVar(); self.customer=tk.StringVar(); self.note=tk.StringVar()
        for label,var in [("Хэрэглэгчийн Device ID",self.device),("Хэрэглэгч / захиалгын дугаар",self.customer),("Тэмдэглэл",self.note)]:
            row=tk.Frame(form,bg="white"); row.pack(fill="x",pady=5)
            tk.Label(row,text=label,width=28,anchor="w",bg="white").pack(side="left")
            tk.Entry(row,textvariable=var).pack(side="left",fill="x",expand=True)
        buttons=tk.Frame(form,bg="white"); buttons.pack(fill="x",pady=(10,0))
        ttk.Button(buttons,text="Одоогийн PC Device ID",command=lambda:self.device.set(device_id())).pack(side="left")
        ttk.Button(buttons,text="Лиценз үүсгэх",command=self.issue).pack(side="right")
        actions=tk.Frame(self,bg="#F3F6FC"); actions.pack(fill="x",padx=24,pady=12)
        ttk.Button(actions,text="Public key экспортлох",command=self.export_public).pack(side="left",padx=(0,8))
        ttk.Button(actions,text="SQLite backup",command=self.backup).pack(side="left")
        ttk.Button(actions,text="Шинэчилж харах",command=self.refresh).pack(side="right")
        self.tree=ttk.Treeview(self,columns=("device","status","date","customer"),show="headings")
        for col,title,width in [("device","Device ID",290),("status","Төлөв",90),("date","Огноо",145),("customer","Хэрэглэгч",180)]:
            self.tree.heading(col,text=title);self.tree.column(col,width=width)
        self.tree.pack(fill="both",expand=True,padx=24,pady=(0,20)); self.refresh()
    def issue(self):
        device=self.device.get().strip()
        if not device.startswith("RAINY-") or len(device)<20:
            messagebox.showerror("Алдаа","Зөв Device ID оруулна уу.");return
        license_id=uuid.uuid4().hex
        payload=create_license_payload(device,license_id)
        token=sign_license(payload,self.key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.BestAvailableEncryption(self.password)),self.password)
        with connect() as db:
            db.execute("INSERT INTO licenses(license_id,device_id,token,status,created_at,customer,note) VALUES(?,?,?,?,?,?,?)",
                       (license_id,device,token,"ISSUED",int(time.time()),self.customer.get().strip(),self.note.get().strip()))
        self.clipboard_clear();self.clipboard_append(token);self.refresh()
        messagebox.showinfo("Амжилттай","PRO Lifetime түлхүүр үүслээ. Clipboard-д хуулсан.")
    def export_public(self):
        path=filedialog.asksaveasfilename(defaultextension=".pem",initialfile="license_public_key.pem",filetypes=[("PEM","*.pem")])
        if path:
            Path(path).write_bytes(self.key.public_key().public_bytes(serialization.Encoding.PEM,serialization.PublicFormat.SubjectPublicKeyInfo))
            messagebox.showinfo("Public key","Downloader build-д ашиглах public key экспортлогдлоо. Private key-г хэзээ ч бүү хуул.")
    def backup(self):
        path=filedialog.asksaveasfilename(defaultextension=".db",initialfile="RAINY-Key-Generator-backup.db",filetypes=[("SQLite","*.db")])
        if path:
            with connect() as src,sqlite3.connect(path) as dst:src.backup(dst)
            messagebox.showinfo("Backup","SQLite backup амжилттай.")
    def refresh(self):
        for item in self.tree.get_children():self.tree.delete(item)
        with connect() as db:
            for row in db.execute("SELECT device_id,status,datetime(created_at,'unixepoch','localtime'),customer FROM licenses ORDER BY created_at DESC"):
                self.tree.insert("", "end", values=row)

def main():
    root=tk.Tk();root.withdraw()
    try:key,password=load_or_create_key()
    except Exception as exc:messagebox.showerror("RAINY Key Generator",str(exc));return
    root.destroy(); Generator(key,password).mainloop()
