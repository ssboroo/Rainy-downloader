"""Offline administrator key generator. Private key never ships with Downloader."""
import os, sqlite3, uuid, time, re, shutil
from pathlib import Path
import tkinter as tk
from tkinter import ttk, messagebox, filedialog, simpledialog
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
from license_engine import create_license_payload, sign_license, device_id, verify_license, ClosingConnection, key_fingerprint

DATA = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "RAINYKeyGenerator"
DB = DATA / "keys.db"
PRIVATE = DATA / "private_key.pem"
PUBLIC = DATA / "public_key.pem"

def connect():
    DATA.mkdir(parents=True, exist_ok=True)
    db=sqlite3.connect(DB,factory=ClosingConnection)
    db.execute("""CREATE TABLE IF NOT EXISTS licenses(
      license_id TEXT PRIMARY KEY, device_id TEXT NOT NULL, token TEXT NOT NULL,
      status TEXT NOT NULL, created_at INTEGER NOT NULL, customer TEXT DEFAULT '',
      note TEXT DEFAULT '', replaces_license_id TEXT DEFAULT '')""")
    db.execute("""CREATE TABLE IF NOT EXISTS history(
        id INTEGER PRIMARY KEY, license_id TEXT NOT NULL, status TEXT NOT NULL,
        at INTEGER NOT NULL, detail TEXT NOT NULL)""")
    if "archived" not in {r[1] for r in db.execute("PRAGMA table_info(licenses)")}:
        db.execute("ALTER TABLE licenses ADD COLUMN archived INTEGER NOT NULL DEFAULT 0")
    db.commit()
    return db

def load_or_create_key():
    DATA.mkdir(parents=True,exist_ok=True)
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
        with PRIVATE.open("xb") as f:
            f.write(key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.BestAvailableEncryption(password.encode())))
        PUBLIC.write_bytes(key.public_key().public_bytes(serialization.Encoding.PEM,serialization.PublicFormat.SubjectPublicKeyInfo))
    if not isinstance(key,Ed25519PrivateKey): raise RuntimeError("Ed25519 private key шаардлагатай.")
    return key,password.encode()

class Generator(tk.Tk):
    def __init__(self,key,password):
        super().__init__(); self.key=key; self.password=password
        self.title("RAINY Key Generator"); self.geometry("960x780"); self.minsize(820,680)
        self.configure(bg="#F3F6FC")
        top=tk.Frame(self,bg="#F3F6FC"); top.pack(fill="x",padx=24,pady=20)
        tk.Label(top,text="RAINY KEY GENERATOR",font=("Segoe UI",19,"bold"),bg="#F3F6FC",fg="#172B4D").pack(anchor="w")
        tk.Label(top,text="OFFLINE • PRO LIFETIME  |  KEY ID: "+key_fingerprint(self.public_pem()),font=("Segoe UI",9),bg="#F3F6FC",fg="#63738D").pack(anchor="w")
        form=tk.LabelFrame(self,text="Шинэ лиценз үүсгэх",bg="white",padx=14,pady=12); form.pack(fill="x",padx=24)
        self.device=tk.StringVar(); self.customer=tk.StringVar(); self.note=tk.StringVar()
        for label,var in [("Хэрэглэгчийн Device ID",self.device),("Хэрэглэгч / захиалгын дугаар",self.customer),("Тэмдэглэл",self.note)]:
            row=tk.Frame(form,bg="white"); row.pack(fill="x",pady=5)
            tk.Label(row,text=label,width=28,anchor="w",bg="white").pack(side="left")
            tk.Entry(row,textvariable=var).pack(side="left",fill="x",expand=True)
        buttons=tk.Frame(form,bg="white"); buttons.pack(fill="x",pady=(10,0))
        ttk.Button(buttons,text="Device ID буулгах",command=self.paste_device).pack(side="left")
        ttk.Button(buttons,text="Миний Device ID",command=lambda:self.device.set(device_id())).pack(side="left",padx=8)
        ttk.Button(buttons,text="① PRO лиценз үүсгэх",command=self.issue).pack(side="right")
        output=tk.LabelFrame(self,text="② Үүссэн LICENSE KEY · хэрэглэгчид илгээнэ",bg="white",padx=12,pady=8);output.pack(fill="x",padx=24,pady=8)
        self.token_box=tk.Text(output,height=3,wrap="char",font=("Consolas",12),state="disabled");self.token_box.pack(fill="x")
        ttk.Button(output,text="Лицензийн түлхүүр хуулах",command=self.copy_output).pack(anchor="e",pady=4)
        actions=tk.Frame(self,bg="#F3F6FC"); actions.pack(fill="x",padx=24,pady=12)
        ttk.Button(actions,text="Public key экспортлох",command=self.export_public).pack(side="left",padx=(0,8))
        ttk.Button(actions,text="SQLite backup",command=self.backup).pack(side="left")
        ttk.Button(actions,text="Шинэчилж харах",command=self.refresh).pack(side="right")
        more=tk.Frame(self,bg="#F3F6FC");more.pack(fill="x",padx=24,pady=4)
        for label,fn in [("Сонгосон key хуулах",self.copy_selected),("Идэвхжсэн гэж бүртгэх",self.activate_manual),("Хүчингүй болгох",self.revoke),("Устгах / Архивлах",self.archive),("Сэргээх лиценз",self.replace),("Түүх",self.history)]:
            ttk.Button(more,text=label,command=fn).pack(side="left",padx=2)
        extras=tk.Frame(self,bg="#F3F6FC");extras.pack(fill="x",padx=24,pady=4)
        ttk.Button(extras,text="Key backup",command=self.key_backup).pack(side="left")
        ttk.Button(extras,text="DB restore",command=self.restore_db).pack(side="left",padx=4)
        self.include_archived=tk.BooleanVar(value=False)
        ttk.Checkbutton(extras,text="Архив харуулах",variable=self.include_archived,command=self.refresh).pack(side="left",padx=8)
        self.search=tk.StringVar()
        ttk.Entry(self,textvariable=self.search).pack(fill="x",padx=24,pady=4)
        self.search.trace_add("write",lambda *_:self.refresh())
        self.tree=ttk.Treeview(self,columns=("device","status","date","customer"),show="headings")
        for col,title,width in [("device","Device ID",290),("status","Төлөв",90),("date","Огноо",145),("customer","Хэрэглэгч",180)]:
            self.tree.heading(col,text=title);self.tree.column(col,width=width)
        self.tree.pack(fill="both",expand=True,padx=24,pady=(0,20)); self.tree.bind("<<TreeviewSelect>>",self.show_selected); self.refresh()
    def public_pem(self):
        return self.key.public_key().public_bytes(serialization.Encoding.PEM,serialization.PublicFormat.SubjectPublicKeyInfo)
    def paste_device(self):
        try:self.device.set(self.clipboard_get().strip().upper())
        except tk.TclError:messagebox.showerror("Device ID","Хуулах Device ID олдсонгүй.")
    def display_token(self,token):
        self.token_box.configure(state="normal");self.token_box.delete("1.0","end");self.token_box.insert("1.0",token);self.token_box.configure(state="disabled")
    def copy_output(self):
        token=self.token_box.get("1.0","end").strip()
        if not token:return
        self.clipboard_clear();self.clipboard_append(token)
    def show_selected(self,event=None):
        items=self.tree.selection()
        if not items:return
        with connect() as db:
            row=db.execute("SELECT token FROM licenses WHERE license_id=?",(items[0],)).fetchone()
        if row:self.display_token(row[0])
    def issue(self, replaces=""):
        device=self.device.get().strip().upper()
        if not re.fullmatch(r"RAINY-(?:[0-9A-F]{8}-){3}[0-9A-F]{8}",device):
            messagebox.showerror("Алдаа","Зөв Device ID оруулна уу.");return
        license_id=uuid.uuid4().hex
        payload=create_license_payload(device,license_id,replaces)
        token=sign_license(payload,self.key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.BestAvailableEncryption(self.password)),self.password)
        with connect() as db:
            db.execute("BEGIN IMMEDIATE")
            if replaces:
                row=db.execute("SELECT status FROM licenses WHERE license_id=?",(replaces,)).fetchone()
                if not row or row[0] not in ("ISSUED","ACTIVATED"):
                    messagebox.showerror("Алдаа","Өмнөх лиценз сэргээх боломжгүй.");return
                db.execute("UPDATE licenses SET status='RESTORED' WHERE license_id=?",(replaces,))
                db.execute("INSERT INTO history(license_id,status,at,detail) VALUES(?,?,?,?)",(replaces,"RESTORED",int(time.time()),license_id))
            db.execute("INSERT INTO licenses(license_id,device_id,token,status,created_at,customer,note,replaces_license_id) VALUES(?,?,?,?,?,?,?,?)",
                       (license_id,device,token,"ISSUED",int(time.time()),self.customer.get().strip(),self.note.get().strip(),replaces))
            db.execute("INSERT INTO history(license_id,status,at,detail) VALUES(?,?,?,?)",(license_id,"ISSUED",int(time.time()),replaces))
        self.clipboard_clear();self.clipboard_append(token);self.refresh();self.display_token(token);self.tree.selection_set(license_id)
        messagebox.showinfo("Амжилттай","PRO Lifetime түлхүүр үүслээ. Clipboard-д хуулсан.")
    def export_public(self):
        path=filedialog.asksaveasfilename(defaultextension=".pem",initialfile="license_public_key.pem",filetypes=[("PEM","*.pem")])
        if path:
            Path(path).write_bytes(self.key.public_key().public_bytes(serialization.Encoding.PEM,serialization.PublicFormat.SubjectPublicKeyInfo))
            messagebox.showinfo("Public key","Downloader build-д ашиглах public key экспортлогдлоо. Private key-г хэзээ ч бүү хуул.")
    def backup(self):
        path=filedialog.asksaveasfilename(defaultextension=".db",initialfile="RAINY-Key-Generator-backup.db",filetypes=[("SQLite","*.db")])
        if path:
            with connect() as src,sqlite3.connect(path,factory=ClosingConnection) as dst:src.backup(dst)
            messagebox.showinfo("Backup","SQLite backup амжилттай.")
    def selected(self):
        selected=self.tree.selection()
        if not selected:
            messagebox.showerror("Алдаа","Лиценз сонгоно уу.");return None
        with connect() as db:
            return db.execute("SELECT license_id,device_id,token,status,customer FROM licenses WHERE license_id=?",(selected[0],)).fetchone()
    def copy_selected(self):
        row=self.selected()
        if row:self.display_token(row[2]);self.copy_output()
    def change_status(self,status):
        row=self.selected()
        if not row:return
        allowed={"ACTIVATED":("ISSUED",),"REVOKED":("ISSUED","ACTIVATED")}
        if row[3] not in allowed[status]:
            messagebox.showerror("Алдаа","Төлөв солих боломжгүй.");return
        detail=simpledialog.askstring("Баталгаажуулалт","Хэрэглэгчийн идэвхжүүлсэн дэлгэц, Device ID болон захиалгыг шалгасан тэмдэглэл:" if status=="ACTIVATED" else "Хүчингүй болгох шалтгаан:")
        if not detail or not detail.strip():return
        with connect() as db:
            db.execute("UPDATE licenses SET status=? WHERE license_id=?",(status,row[0]))
            db.execute("INSERT INTO history(license_id,status,at,detail) VALUES(?,?,?,?)",(row[0],status,int(time.time()),detail))
        self.refresh()
    def activate_manual(self):self.change_status("ACTIVATED")
    def revoke(self):self.change_status("REVOKED")
    def archive(self):
        row=self.selected()
        if not row:return
        if not messagebox.askyesno("Бүртгэл архивлах","Бүртгэлийг үндсэн жагсаалтаас устгаж архивлана. Түүх хадгалагдана. Офлайн түлхүүр хэрэглэгчийн компьютерт автоматаар хүчингүй болохгүй. Үргэлжлүүлэх үү?"):return
        with connect() as db:
            db.execute("UPDATE licenses SET archived=1 WHERE license_id=?",(row[0],))
            db.execute("INSERT INTO history(license_id,status,at,detail) VALUES(?,?,?,?)",(row[0],"ARCHIVED",int(time.time()),"Админ жагсаалтаас архивласан"))
        self.display_token("");self.refresh()

    def replace(self):
        row=self.selected()
        if not row:return
        try:
            verify_license(row[2],self.key.public_key().public_bytes(serialization.Encoding.PEM,serialization.PublicFormat.SubjectPublicKeyInfo),row[1])
        except ValueError as exc:messagebox.showerror("Алдаа",str(exc));return
        if not messagebox.askyesno("Сэргээх","Төлбөрийн баримтыг шалгасан уу? Хуучин түлхүүрийг офлайнаар алсаас хүчингүй болгох боломжгүй."):return
        self.customer.set(row[4])
        self.issue(row[0])
    def history(self):
        row=self.selected()
        if not row:return
        with connect() as db:
            records=db.execute("SELECT status,datetime(at,'unixepoch','localtime'),detail FROM history WHERE license_id=? ORDER BY id",(row[0],)).fetchall()
        messagebox.showinfo("Түүх",row[0]+"\n"+"\n".join(" | ".join(r) for r in records))
    def key_backup(self):
        path=filedialog.asksaveasfilename(defaultextension=".pem",initialfile="RAINY-encrypted-private.pem")
        if path:
            if Path(path).resolve()==PRIVATE.resolve():return
            shutil.copyfile(PRIVATE,path)
            messagebox.showinfo("Backup","Нууц үгээр шифрлэсэн private key хууллаа.")
    def restore_db(self):
        path=filedialog.askopenfilename(filetypes=[("SQLite","*.db")])
        if not path or Path(path).resolve()==DB.resolve():return
        if not messagebox.askyesno("Restore","Одоогийн бүртгэлийг backup файлаар солих уу? Одоогийн DB-г тусад нь хадгална."):return
        try:
            with sqlite3.connect(path,factory=ClosingConnection) as src,connect() as dst:
                if src.execute("PRAGMA integrity_check").fetchone()[0]!="ok":raise ValueError("Backup гэмтсэн.")
                src.execute("SELECT license_id,token,status FROM licenses LIMIT 1")
                with sqlite3.connect(DATA/("pre-restore-"+uuid.uuid4().hex+".db"),factory=ClosingConnection) as backup:dst.backup(backup)
                src.backup(dst)
            self.refresh()
        except Exception as exc:messagebox.showerror("Restore",str(exc))
    def refresh(self):
        for item in self.tree.get_children():self.tree.delete(item)
        with connect() as db:
            for row in db.execute("SELECT license_id,device_id,CASE WHEN archived=1 THEN status || ' / ARCHIVED' ELSE status END,datetime(created_at,'unixepoch','localtime'),customer FROM licenses WHERE archived=0 OR ? ORDER BY created_at DESC",(int(self.include_archived.get()),)):
                if self.search.get().casefold() in " ".join(row).casefold():self.tree.insert("", "end", iid=row[0],values=row[1:])

def main():
    root=tk.Tk();root.withdraw()
    try:key,password=load_or_create_key()
    except Exception as exc:messagebox.showerror("RAINY Key Generator",str(exc));return
    root.destroy(); Generator(key,password).mainloop()
