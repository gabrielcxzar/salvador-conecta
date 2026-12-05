"""Administração local da coleta; nunca incluída no servidor público 8003."""
import ipaddress, os
from pathlib import Path
from typing import Literal
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session as DBSession
from . import collector_store as store
from . import collector_quality
from .db import Session
from .models import Job

def local_only(request:Request):
    try:loopback=ipaddress.ip_address(request.client.host).is_loopback
    except (ValueError,AttributeError):loopback=False
    if not loopback or any(x in request.headers for x in ('x-forwarded-for','forwarded','cf-connecting-ip','x-real-ip')):raise HTTPException(403,'Administração disponível apenas localmente.')
    origin=request.headers.get('origin')
    allowed={'http://127.0.0.1:5174','http://localhost:5174','http://127.0.0.1:5173','http://localhost:5173','http://127.0.0.1:8002','http://localhost:8002'}
    allowed.update(x.strip() for x in os.getenv('COLLECTOR_ADMIN_ORIGINS','').split(',') if x.strip())
    if origin and origin not in allowed:raise HTTPException(403,'Origem não autorizada.')
def db_session():
    with Session() as db:yield db
class Approval(BaseModel):
    capture_ids:list[str]=Field(min_length=1,max_length=10)
    privacy_confirmed:Literal[True]
    purpose:Literal['test','bench_test','operational']='test'

def router_for(process):
    router=APIRouter(prefix='/api/v1/collector',dependencies=[Depends(local_only)])
    def wrap(fn,*args):
        try:return fn(*args)
        except store.CollectorError as exc:raise HTTPException(exc.status,str(exc))
    @router.post('/session')
    def create():return wrap(store.create_session)
    @router.get('/state')
    def state(db:DBSession=Depends(db_session)):
        data=store.snapshot()
        urlfile=store.ROOT/'public_url.txt'
        if urlfile.is_file():
            from urllib.parse import urlsplit
            url=urlfile.read_text(encoding='utf-8').strip(); parsed=urlsplit(url)
            if parsed.scheme=='https' and parsed.hostname and parsed.hostname.endswith('.trycloudflare.com') and not (parsed.query or parsed.fragment or parsed.username or parsed.password) and parsed.path in ('','/'):
                data['public_url']=url
        for capture in data['captures']:
            job=db.get(Job,capture['job_id']) if capture['job_id'] else None
            capture['analysis_status']=job.status if job else None
            capture['result']=job.result if job else None
            capture['error_code']=job.error_code if job else None
            record=store.capture_record(capture['id'])
            path=Path(record['file']).resolve()
            capture['quality']=collector_quality.evaluate(path) if capture['status']!='discarded' and path.parent==store.ROOT else {'classification':'not_evaluated','sharpness':None,'brightness':None}
        return data
    @router.post('/session/{sid}/stop')
    def close(sid:str):return wrap(store.stop,sid)
    @router.get('/captures/{cid}/image')
    def image(cid:str):
        r=wrap(store.capture_record,cid);path=Path(r['file']).resolve()
        if r['status']=='discarded' or path.parent!=store.ROOT or not path.is_file():raise HTTPException(404,'Imagem indisponível.')
        return FileResponse(path,media_type='image/jpeg',headers={'Cache-Control':'no-store'})
    @router.post('/captures/{cid}/discard')
    def discard(cid:str):return wrap(store.discard,cid)
    @router.post('/approve')
    def approve(data:Approval,background:BackgroundTasks,db:DBSession=Depends(db_session)):
        results=[]
        for cid in dict.fromkeys(data.capture_ids):
            job=None
            try:
                r=store.capture_record(cid);path=Path(r['file']).resolve()
                if path.parent!=store.ROOT or not path.is_file():raise store.CollectorError('Imagem indisponível.',404)
                image=path.read_bytes()
                job=Job(origin='real',provider='grok',status='queued',media_kind='image');db.add(job);db.flush()
                store.claim_capture(cid,job.id);db.commit()
                location={'method':'device','accuracy_m':r['accuracy'],'location_at':r['location_at'],'note':'Posição aproximada da câmera; não é localização comprovada do defeito.','capture_source':'device'}
                from datetime import datetime
                captured=datetime.fromisoformat(r['captured_at'])
                background.add_task(process,job.id,image,r['lat'],r['lon'],'manual','pothole',None,captured,data.purpose,location)
                results.append({'capture_id':cid,'job_id':job.id,'status':'queued'})
            except store.CollectorError as exc:
                db.rollback();results.append({'capture_id':cid,'error':str(exc),'status':'rejected'})
            except Exception:
                if job and job.id:store.release_claim(cid,job.id)
                db.rollback();results.append({'capture_id':cid,'error':'Falha ao registrar análise.','status':'rejected'})
        return {'items':results}
    return router
