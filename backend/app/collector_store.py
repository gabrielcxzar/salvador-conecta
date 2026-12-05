"""Armazenamento local isolado do coletor; nenhum método é rota pública por si só."""
import hashlib, hmac, io, os, re, secrets, sqlite3, string, time, uuid
from datetime import datetime, timezone
from pathlib import Path
from PIL import Image, UnidentifiedImageError

ROOT=Path(os.getenv('COLLECTOR_DIR','./collector_data')).resolve()
DB=ROOT/'collector.db'
MAX_IMAGE=2*1024*1024
MAX_CAPTURES=10
SESSION_TTL=1800
PAIR_TTL=300

class CollectorError(Exception):
    def __init__(self,message,status=400):super().__init__(message);self.status=status

def connect():
    ROOT.mkdir(parents=True,exist_ok=True)
    c=sqlite3.connect(DB,timeout=10,isolation_level=None)
    c.row_factory=sqlite3.Row
    c.execute('PRAGMA foreign_keys=ON')
    c.executescript('''CREATE TABLE IF NOT EXISTS sessions (id TEXT PRIMARY KEY, code_hash TEXT NOT NULL, token_hash TEXT, created REAL NOT NULL, pair_expires REAL NOT NULL, expires REAL NOT NULL, status TEXT NOT NULL, attempts INTEGER NOT NULL DEFAULT 0, last_seen REAL, last_capture REAL, received INTEGER NOT NULL DEFAULT 0);
    CREATE TABLE IF NOT EXISTS captures (id TEXT PRIMARY KEY, session_id TEXT NOT NULL REFERENCES sessions(id), file TEXT NOT NULL, captured_at TEXT NOT NULL, received_at REAL NOT NULL, lat REAL, lon REAL, accuracy REAL, location_at TEXT, status TEXT NOT NULL, job_id TEXT);''')
    return c
def digest(value):return hashlib.sha256(value.encode('utf8')).hexdigest()
def iso(value):
    try:
        parsed=datetime.fromisoformat(value.replace('Z','+00:00'))
        if parsed.tzinfo is None: raise ValueError()
        return parsed.astimezone(timezone.utc)
    except (ValueError,AttributeError,TypeError):raise CollectorError('Data inválida ou sem fuso.',422)
def create_session():
    now=time.time();c=connect()
    try:
        c.execute('BEGIN IMMEDIATE')
        c.execute("UPDATE sessions SET status='expired' WHERE (status='waiting' AND pair_expires<=?) OR (status='active' AND expires<=?)",(now,now))
        active=c.execute("SELECT id FROM sessions WHERE status IN ('waiting','active') AND expires>?",(now,)).fetchone()
        if active:raise CollectorError('Já existe uma sessão ativa. Encerre-a antes de criar outra.',409)
        sid=str(uuid.uuid4());code=''.join(secrets.choice(string.ascii_uppercase+string.digits) for _ in range(12))
        c.execute("INSERT INTO sessions(id,code_hash,created,pair_expires,expires,status) VALUES(?,?,?,?,?,'waiting')",(sid,digest(code),now,now+PAIR_TTL,now+SESSION_TTL));c.commit()
        return {'id':sid,'pairing_code':code,'pair_expires_at':now+PAIR_TTL,'expires_at':now+SESSION_TTL}
    except: c.rollback();raise
    finally:c.close()
def pair(code):
    now=time.time();c=connect()
    try:
        c.execute('BEGIN IMMEDIATE')
        row=c.execute("SELECT * FROM sessions WHERE status='waiting' ORDER BY created DESC LIMIT 1").fetchone()
        if not row or now>row['pair_expires'] or now>row['expires']:raise CollectorError('Código inválido ou expirado.',401)
        if row['attempts']>=5:raise CollectorError('Pareamento bloqueado. Crie uma nova sessão localmente.',429)
        if not hmac.compare_digest(row['code_hash'],digest(code.strip().upper())):
            c.execute('UPDATE sessions SET attempts=attempts+1 WHERE id=?',(row['id'],));c.commit();raise CollectorError('Código inválido ou expirado.',401)
        token=secrets.token_urlsafe(32);c.execute("UPDATE sessions SET token_hash=?,status='active',last_seen=? WHERE id=?",(digest(token),now,row['id']));c.commit()
        return {'session_id':row['id'],'token':token,'expires_at':row['expires'],'max_captures':MAX_CAPTURES}
    except: c.rollback();raise
    finally:c.close()
def authorized(c,sid,token):
    row=c.execute('SELECT * FROM sessions WHERE id=?',(sid,)).fetchone()
    if not row or row['status']!='active' or row['expires']<=time.time() or not row['token_hash'] or not hmac.compare_digest(row['token_hash'],digest(token)):raise CollectorError('Sessão inválida ou expirada.',401)
    return row
def heartbeat(sid,token):
    c=connect()
    try:
        c.execute('BEGIN IMMEDIATE');authorized(c,sid,token)
        c.execute('UPDATE sessions SET last_seen=? WHERE id=?',(time.time(),sid));c.commit()
        return {'status':'active'}
    except:c.rollback();raise
    finally:c.close()
def validate_image(raw):
    if not raw or len(raw)>MAX_IMAGE:raise CollectorError('Imagem inválida ou maior que 2 MB.',413)
    try:
        with Image.open(io.BytesIO(raw)) as im:
            if im.format not in ('JPEG','PNG') or im.width*im.height>16000000:raise CollectorError('Formato ou tamanho de imagem inválido.',400)
            im.load();b=io.BytesIO();im.convert('RGB').save(b,'JPEG',quality=85);return b.getvalue()
    except (UnidentifiedImageError,OSError,Image.DecompressionBombError):raise CollectorError('Imagem inválida.',400)
def receive(sid,token,capture_id,captured_at,lat,lon,accuracy,location_at,raw):
    try: capture_id=str(uuid.UUID(capture_id));uuid.UUID(sid)
    except (ValueError,TypeError):raise CollectorError('Identificador inválido.',422)
    capture=iso(captured_at); now=time.time()
    if abs(capture.timestamp()-now)>600:raise CollectorError('Horário de captura fora da janela permitida.',422)
    if (lat is None)!=(lon is None):raise CollectorError('Latitude e longitude devem ser informadas juntas.',422)
    if lat is not None:
        if not(-90<=lat<=90 and -180<=lon<=180) or accuracy is None or not(0<=accuracy<=1000000) or not location_at:raise CollectorError('Dados de GPS inválidos.',422)
        location=iso(location_at)
        if abs((capture-location).total_seconds())>30:raise CollectorError('Leitura GPS antiga; envie a captura sem localização.',422)
    elif accuracy is not None or location_at:raise CollectorError('GPS incompleto.',422)
    image=validate_image(raw);c=connect();path=None
    try:
        c.execute('BEGIN IMMEDIATE');row=authorized(c,sid,token)
        existing=c.execute('SELECT session_id,status FROM captures WHERE id=?',(capture_id,)).fetchone()
        if existing:
            if existing['session_id']!=sid:raise CollectorError('Identificador já utilizado.',409)
            c.commit();return {'id':capture_id,'status':existing['status'],'duplicate':True,'received':row['received']}
        if row['received']>=MAX_CAPTURES:raise CollectorError('Limite de capturas atingido.',429)
        if row['last_capture'] and now-row['last_capture']<4.5:raise CollectorError('Aguarde antes da próxima captura.',429)
        path=ROOT/(str(uuid.uuid4())+'.jpg');path.write_bytes(image)
        status='pending_location' if lat is None else 'pending_review'
        c.execute('INSERT INTO captures(id,session_id,file,captured_at,received_at,lat,lon,accuracy,location_at,status) VALUES(?,?,?,?,?,?,?,?,?,?)',(capture_id,sid,str(path),capture.isoformat(),now,lat,lon,accuracy,location_at,status))
        c.execute('UPDATE sessions SET received=received+1,last_seen=?,last_capture=? WHERE id=?',(now,now,sid));c.commit()
        return {'id':capture_id,'status':status,'duplicate':False,'received':row['received']+1}
    except:
        c.rollback()
        if path:path.unlink(missing_ok=True)
        raise
    finally:c.close()
def stop(sid,token=None):
    c=connect()
    try:
        c.execute('BEGIN IMMEDIATE')
        if token is not None:authorized(c,sid,token)
        row=c.execute('SELECT id FROM sessions WHERE id=?',(sid,)).fetchone()
        if not row:raise CollectorError('Sessão inexistente.',404)
        c.execute("UPDATE sessions SET status='closed',token_hash=NULL,last_seen=? WHERE id=?",(time.time(),sid));c.commit()
        return {'status':'closed'}
    except:c.rollback();raise
    finally:c.close()
def snapshot():
    c=connect()
    try:
        s=c.execute('SELECT id,created,pair_expires,expires,status,attempts,last_seen,received FROM sessions ORDER BY created DESC LIMIT 1').fetchone()
        if not s:return {'session':None,'captures':[]}
        session=dict(s)
        if (session['status']=='active' and session['expires']<=time.time()) or (session['status']=='waiting' and session['pair_expires']<=time.time()):session['status']='expired'
        caps=[dict(r) for r in c.execute('SELECT id,session_id,captured_at,received_at,lat,lon,accuracy,location_at,status,job_id FROM captures WHERE session_id=? ORDER BY received_at',(s['id'],))]
        return {'session':session,'captures':caps}
    finally:c.close()
def capture_record(cid):
    c=connect()
    try:
        row=c.execute('SELECT * FROM captures WHERE id=?',(cid,)).fetchone()
        if not row:raise CollectorError('Captura não encontrada.',404)
        return dict(row)
    finally:c.close()
def claim_capture(cid,job_id):
    c=connect()
    try:
        c.execute('BEGIN IMMEDIATE');row=c.execute('SELECT * FROM captures WHERE id=?',(cid,)).fetchone()
        if not row:raise CollectorError('Captura não encontrada.',404)
        if row['status']!='pending_review' or row['lat'] is None:raise CollectorError('Captura indisponível para análise ou sem GPS.',409)
        c.execute("UPDATE captures SET status='approved',job_id=? WHERE id=?",(job_id,cid));c.commit();return dict(row)
    except:c.rollback();raise
    finally:c.close()
def discard(cid):
    c=connect()
    try:
        c.execute('BEGIN IMMEDIATE');row=c.execute('SELECT * FROM captures WHERE id=?',(cid,)).fetchone()
        if not row:raise CollectorError('Captura não encontrada.',404)
        if row['status'] not in ('pending_review','pending_location'):raise CollectorError('Captura já processada ou descartada.',409)
        c.execute("UPDATE captures SET status='discarded' WHERE id=?",(cid,));c.commit()
        path=Path(row['file']).resolve()
        if path.parent==ROOT:path.unlink(missing_ok=True)
        return {'status':'discarded'}
    except:c.rollback();raise
    finally:c.close()
def release_claim(cid,job_id):
    c=connect()
    try:c.execute("UPDATE captures SET status='pending_review',job_id=NULL WHERE id=? AND job_id=? AND status='approved'",(cid,job_id))
    finally:c.close()
