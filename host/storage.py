"""Small durable queue shared by native host and worker."""
import json, sqlite3, uuid, time
from pathlib import Path
from host.core import normalize_url
from license_engine import LicenseState, FREE_VIDEO_LIMIT, public_key, protect_state
DEFAULTS={'folder':str(Path.home()/'Downloads'/'RAINY'),'quality':1080,'format':'mp4','oneClick':False,'audio_quality':192,'showFloating':False}
class ClosingConnection(sqlite3.Connection):
    def __exit__(self,exc_type,exc_value,traceback):
        try:return super().__exit__(exc_type,exc_value,traceback)
        finally:self.close()

class Store:
    def __init__(self,path):
        self.path=str(path); Path(path).parent.mkdir(parents=True,exist_ok=True)
        self.license=LicenseState(Path(path).parent)
        with self.db() as c:
            c.execute('CREATE TABLE IF NOT EXISTS jobs (id TEXT PRIMARY KEY, data TEXT NOT NULL)')
            c.execute("BEGIN IMMEDIATE")
            c.execute("CREATE TABLE IF NOT EXISTS quota (job_id TEXT PRIMARY KEY, state TEXT NOT NULL CHECK(state IN ('reserved','done')))")
            c.execute('CREATE TABLE IF NOT EXISTS settings (id INTEGER PRIMARY KEY, data TEXT NOT NULL)')
            c.execute("CREATE TABLE IF NOT EXISTS quota_seal (id INTEGER PRIMARY KEY CHECK(id=1), seal BLOB NOT NULL)")
            if not c.execute("SELECT 1 FROM quota_seal").fetchone():
                self._seal(c)
    def _quota_bytes(self,c):
        return json.dumps(c.execute("SELECT job_id,state FROM quota ORDER BY job_id").fetchall(),separators=(",",":")).encode()
    def _seal(self,c):
        c.execute("INSERT OR REPLACE INTO quota_seal VALUES(1,?)",(protect_state(self._quota_bytes(c)),))
    def _check_seal(self,c):
        row=c.execute("SELECT seal FROM quota_seal WHERE id=1").fetchone()
        try:
            if row and protect_state(row[0],True)==self._quota_bytes(c):return
        except OSError:pass
        raise ValueError("FREE таталтын бүртгэл гэмтсэн. Админтай холбогдоно уу.")
    def db(self):
        c=sqlite3.connect(self.path,timeout=15,factory=ClosingConnection)
        try:c.execute('PRAGMA journal_mode=WAL');return c
        except Exception:c.close();raise
    def settings(self,values=None):
        with self.db() as c:
            row=c.execute('SELECT data FROM settings WHERE id=1').fetchone()
            data={**DEFAULTS,**(json.loads(row[0]) if row else {})}
            if values is not None:
                data.update({k:v for k,v in values.items() if k in DEFAULTS})
                if data['quality'] not in (360,480,720,1080,1440,2160) or data['format'] not in ('mp3','mp4') or not isinstance(data['oneClick'],bool) or not isinstance(data['showFloating'],bool) or data['audio_quality'] not in (128,192,256,320): raise ValueError('Тохиргооны сонголт буруу.')
                if not isinstance(data['folder'],str) or len(data['folder'])>1024: raise ValueError('Хавтасны зам хэт урт байна.')
                p=Path(data['folder']).expanduser()
                if not p.is_absolute(): raise ValueError('Хадгалах хавтасны бүтэн замыг оруулна уу.')
                data['folder']=str(p)
                c.execute('INSERT OR REPLACE INTO settings VALUES (1,?)',(json.dumps(data),))
            return data
    def remaining(self):
        if self.license.is_pro(public_key()): return None
        with self.db() as c:
            c.execute("BEGIN")
            self._check_seal(c)
            return max(0, FREE_VIDEO_LIMIT - c.execute("SELECT COUNT(*) FROM quota").fetchone()[0])
    def snapshot(self):
        with self.db() as c:
            all_jobs=[json.loads(r[0]) for r in c.execute('SELECT data FROM jobs ORDER BY rowid DESC')]
        active=[j for j in reversed(all_jobs) if j['status'] in ('queued','downloading','processing','interrupted')]
        history=[j for j in all_jobs if j['status'] not in ('queued','downloading','processing','interrupted')]
        jobs=active[:50]+history[:50]
        result={'jobs':jobs,'settings':self.settings(),'active_count':sum(j['status'] in ('queued','downloading','processing') for j in active),'omitted':len(all_jobs)-len(jobs),'remaining':self.remaining()}
        while len(json.dumps(result,ensure_ascii=False).encode('utf-8'))>800000 and jobs:
            jobs.pop(); result['omitted']+=1
        return result
    def enqueue(self,job):
        data={**self.settings(),**job}; data['url']=normalize_url(data['url'])
        if data['format'] not in ('mp3','mp4') or data['quality'] not in (360,480,720,1080,1440,2160) or data['audio_quality'] not in (128,192,256,320): raise ValueError('Таталтын тохиргоо буруу.')
        if not isinstance(data['folder'],str) or len(data['folder'])>1024: raise ValueError('Хавтасны зам хэт урт байна.')
        folder=Path(data['folder']).expanduser()
        if not folder.is_absolute(): raise ValueError('Хавтасны бүтэн зам шаардлагатай.')
        data['folder']=str(folder)
        with self.db() as c:
            c.execute('BEGIN IMMEDIATE')
            jobs=[json.loads(r[0]) for r in c.execute('SELECT data FROM jobs')]
            if any(j['url']==data['url'] and j['status'] in ('queued','downloading','processing') for j in jobs): raise ValueError('Энэ бичлэг таталтын дараалалд байна.')
            data={k:data[k] for k in ('url','folder','quality','format','audio_quality')}
            data.update(id=uuid.uuid4().hex,title=str(job.get('title') or data['url'])[:300],status='queued',progress=0,speed=None,eta=None,error='',output_path='',created=time.time())
            self._check_seal(c)
            if not self.license.is_pro(public_key()):
                if c.execute("SELECT COUNT(*) FROM quota").fetchone()[0]>=FREE_VIDEO_LIMIT:
                    raise ValueError('FREE: 10 таталтын эрх дууссан. PRO Lifetime лиценз авна уу.')
                c.execute("INSERT INTO quota VALUES (?, 'reserved')",(data['id'],))
                self._seal(c)
            c.execute('INSERT INTO jobs VALUES (?,?)',(data['id'],json.dumps(data)))
        return data
    def get(self,id):
        with self.db() as c:
            row=c.execute('SELECT data FROM jobs WHERE id=?',(id,)).fetchone()
        return json.loads(row[0]) if row else None
    def update(self,id,fields):
        allowed={'status','progress','speed','eta','error','output_path','title','pid'}
        with self.db() as c:
            c.execute('BEGIN IMMEDIATE'); row=c.execute('SELECT data FROM jobs WHERE id=?',(id,)).fetchone()
            if not row: raise ValueError('Таталт олдсонгүй.')
            data=json.loads(row[0])
            if data['status'] in ('cancelled','done','error','interrupted'): return
            bounded={k:v for k,v in fields.items() if k in allowed}
            for key,limit in [('error',1400),('title',300),('output_path',2048)]:
                if key in bounded: bounded[key]=str(bounded[key])[:limit]
            data.update(bounded)
            self._check_seal(c)
            if data['status']=='done':
                c.execute("UPDATE quota SET state='done' WHERE job_id=? AND state='reserved'",(id,))
            elif data['status'] in ('error','cancelled','interrupted'):
                c.execute("DELETE FROM quota WHERE job_id=? AND state='reserved'",(id,))
            self._seal(c)
            c.execute('UPDATE jobs SET data=? WHERE id=?',(json.dumps(data),id))
    def recover(self):
        with self.db() as c:
            jobs=[json.loads(r[0]) for r in c.execute('SELECT data FROM jobs')]
        for j in jobs:
            if j['status'] in ('downloading','processing'): self.update(j['id'],{'status':'interrupted','error':'Таталт тасарсан. Дахин дараалалд оруулна уу.'})
    def next(self):
        with self.db() as c:
            for row in c.execute('SELECT data FROM jobs ORDER BY rowid'):
                j=json.loads(row[0])
                if j['status']=='queued': return j
