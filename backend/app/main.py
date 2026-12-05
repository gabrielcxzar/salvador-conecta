import io, os, time, json
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal
from uuid import uuid4
from fastapi import FastAPI, BackgroundTasks, Depends, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.exceptions import RequestValidationError
from PIL import Image, UnidentifiedImageError
from shapely.geometry import Point, shape
from pydantic import BaseModel
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session as DBSession
from .db import Base, engine, Session, upgrade_existing_sqlite
from .models import Occurrence, Evidence, Job, StatusEvent, Poi, Video, Sector, SectorIndicator, now
from .rules import candidates, recalculate, distance
from .vision import DemoVisionProvider, GrokVisionProvider
from .video import prepare_video, normalize_route, run_video, interpolate
from .location import metadata as image_metadata, search_address
from .collector_admin import router_for as collector_router

UPLOADS=Path(os.getenv('UPLOAD_DIR','./uploads')).resolve()
UPLOADS.mkdir(parents=True,exist_ok=True)
TRANSITIONS={'pending_review':['validated','rejected'],'validated':['in_progress'],'in_progress':['awaiting_verification'],'awaiting_verification':['resolved','in_progress'],'resolved':['reopened'],'reopened':['in_progress'],'rejected':[]}
@asynccontextmanager
async def lifespan(app):
    upgrade_existing_sqlite()
    Base.metadata.create_all(engine)
    with Session() as db:
        for job in db.scalars(select(Job).where(Job.status.in_(['queued','processing']))):
            job.status='failed'; job.error_code='INTERRUPTED'
        db.commit()
    yield
app=FastAPI(title='Salvador Conecta',version='0.1.0',lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=['http://localhost:5173','http://127.0.0.1:5173'],allow_methods=['*'],allow_headers=['*'])
def db_session():
    with Session() as db: yield db
@app.exception_handler(HTTPException)
async def http_error(request, exc):
    return JSONResponse(status_code=exc.status_code,content={'error':{'code':str(exc.status_code),'message':str(exc.detail),'details':{}}})
@app.exception_handler(RequestValidationError)
async def validation_error(request, exc):
    return JSONResponse(status_code=422,content={'error':{'code':'INVALID_INPUT','message':'Dados inválidos.','details':{'fields':[str(e['loc']) for e in exc.errors()]}}})
def occurrence_data(db,o,detail=False):
    evidence=list(db.scalars(select(Evidence).where(Evidence.occurrence_id==o.id)))
    context=sorted({e.purpose or 'unknown' for e in evidence})
    d={'id':o.id,'origin':o.origin,'category':o.category,'description':o.description,'severity':o.severity,'lat':o.lat,'lon':o.lon,'location_source':o.location_source,'location_verified':o.location_verified,'status':o.status,'impact':o.impact,'immediate_risk':o.immediate_risk,'priority_score':o.priority_score,'priority_factors':o.priority_factors,'evidence_count':len(evidence),'evidence_purposes':context,'capture_unknown':not any(e.captured_at for e in evidence),'created_at':o.created_at,'updated_at':o.updated_at}
    if detail:
        def evidence_data(e):
            job=db.get(Job,e.job_id) if e.job_id else None
            return {'id':e.id,'job_id':e.job_id,'observed_at':e.observed_at,'captured_at':e.captured_at,'uploaded_at':e.uploaded_at or (job.created_at if job else None),'processed_at':e.processed_at or (e.observed_at if job and job.status=='completed' else None),'processed_at_source':'explicit' if e.processed_at else ('legacy_registration' if job and job.status=='completed' else 'unknown'),'validated_at':e.validated_at,'purpose':e.purpose or 'unknown','frame_offset_seconds':e.frame_offset_seconds,'confidence_label':e.confidence_label,'association_status':e.association_status,'candidate_id':e.candidate_id,'origin':e.origin,'has_image':bool(e.image_path)}
        d['evidence']=[evidence_data(e) for e in evidence]
        d['status_history']=[{'from_status':s.from_status,'to_status':s.to_status,'note':s.note,'created_at':s.created_at} for s in db.scalars(select(StatusEvent).where(StatusEvent.occurrence_id==o.id).order_by(StatusEvent.created_at))]
    return d
def get_occ(db,id):
    o=db.get(Occurrence,id)
    if not o: raise HTTPException(404,'Ocorrência não encontrada.')
    return o
def clean_image(raw):
    if len(raw)>10*1024*1024: raise HTTPException(413,'Imagem excede 10 MB.')
    try:
        with Image.open(io.BytesIO(raw)) as im:
            if im.format not in ('JPEG','PNG') or im.width*im.height>25000000: raise HTTPException(400,'Use JPEG ou PNG de até 25 megapixels.')
            im.load(); im=im.convert('RGB'); out=io.BytesIO(); im.save(out,format='JPEG',quality=90)
            return out.getvalue()
    except (UnidentifiedImageError,OSError,Image.DecompressionBombError): raise HTTPException(400,'Imagem inválida.')
def parse_capture(value):
    if not value: return None
    try:
        dt=datetime.fromisoformat(value.replace('Z','+00:00'))
        if dt.tzinfo is None: raise ValueError()
        return dt.astimezone(timezone.utc)
    except ValueError: raise HTTPException(422,'Data de captura deve incluir fuso horário.')

def process(job_id, image, lat, lon, location_source, case, target=None, captured_at=None, purpose='unknown', location_metadata=None):
    path=None
    started=time.monotonic()
    with Session() as db:
        job=db.get(Job,job_id)
        try:
            job.status='processing'; db.commit()
            if target:
                result,metrics=DemoVisionProvider().analyze(image,'image/jpeg','negative')
                metrics={'model':'none','note':'Somente armazenamento para revisão humana.'}
            else:
                provider=DemoVisionProvider() if job.provider=='demo' else GrokVisionProvider()
                result,metrics=provider.analyze(image,'image/jpeg',case)
            ids=[]; evidence_ids=[]
            if target or result.detections:
                path=UPLOADS / (str(uuid4())+'.jpg'); path.write_bytes(image)
            if target:
                o=get_occ(db,target)
                e=Evidence(occurrence_id=o.id,job_id=job.id,image_path=str(path),origin=job.origin,confidence_label='medium',captured_at=captured_at,uploaded_at=job.created_at,processed_at=now(),purpose=purpose); db.add(e); db.flush(); evidence_ids.append(e.id); ids.append(o.id); recalculate(db,o)
            else:
                for d in result.detections:
                    o=Occurrence(origin=job.origin,category=d.category,description=d.description,severity=d.severity,lat=lat,lon=lon,location_source=location_source)
                    db.add(o); db.flush()
                    options=candidates(db,o,captured_at if purpose=='operational' else None)
                    e=Evidence(occurrence_id=o.id,job_id=job.id,image_path=str(path),origin=job.origin,confidence_label=d.confidence_label,association_status='suggested' if options else 'confirmed',candidate_id=options[0] if options else None,captured_at=captured_at,uploaded_at=job.created_at,processed_at=now(),purpose=purpose)
                    db.add(e); db.add(StatusEvent(occurrence_id=o.id,from_status=None,to_status='pending_review',note='Detecção preliminar.')); db.flush(); recalculate(db,o)
                    ids.append(o.id); evidence_ids.append(e.id)
            job.status='completed'; job.completed_at=now(); job.result={'occurrence_ids':ids,'evidence_ids':evidence_ids,'image_assessment':result.image_assessment,'metrics':metrics,'location':location_metadata}; db.commit()
        except Exception as exc:
            db.rollback()
            if path and path.exists(): path.unlink()
            job=db.get(Job,job_id); job.status='failed'; job.completed_at=now(); job.error_code='INVALID_STRUCTURED_RESPONSE' if isinstance(exc, (ValidationError, ValueError, KeyError)) else 'ANALYSIS_FAILED'; job.result={'location':location_metadata,'metrics':{'model':os.getenv('XAI_MODEL','grok-4.7') if job.provider=='grok' else job.provider,'latency_ms':round((time.monotonic()-started)*1000),'structured_ok':False if job.error_code=='INVALID_STRUCTURED_RESPONSE' else None,'input_tokens':None,'output_tokens':None}}; db.commit()

app.include_router(collector_router(process))

@app.get('/api/v1/health')
def health(): return {'status':'ok','mode':os.getenv('VISION_PROVIDER','demo')}
@app.get('/api/v1/config')
def config(): return {'mode':os.getenv('VISION_PROVIDER','demo'),'providers':['demo','grok'],'grok_configured':bool(os.getenv('XAI_API_KEY')),'categories':['pothole','illegal_dumping']}
@app.post('/api/v1/media/metadata')
async def media_metadata(file:UploadFile=File(...)):
    try: return image_metadata(await file.read(10*1024*1024+1))
    except ValueError as exc: raise HTTPException(400,str(exc))
class AddressQuery(BaseModel):
    query:str
@app.post('/api/v1/geo/search')
def address_search(data:AddressQuery):
    try: return {'items':search_address(data.query),'source':'OpenStreetMap Nominatim; ODbL','note':'Endereço aproximado, sujeito a confirmação.'}
    except ValueError as exc: raise HTTPException(422,str(exc))
    except Exception: raise HTTPException(503,'Geocodificação indisponível. Selecione no mapa ou informe coordenadas.')
@app.post('/api/v1/analyses',status_code=202)
async def create_analysis(background:BackgroundTasks,file:UploadFile=File(...),lat:float=Form(...),lon:float=Form(...),location_source:Literal['manual','simulated','embedded']=Form(...),provider:Literal['demo','grok']=Form('demo'),privacy_verified:bool=Form(False),demo_case:Literal['pothole','illegal_dumping','negative','ambiguous','multiple']=Form('pothole'),captured_at:str=Form(''),purpose:Literal['test','bench_test','historical','operational','unknown']=Form('unknown'),location_method:Literal['unknown','exif','address','map','device','manual','simulated']=Form('unknown'),location_accuracy_m:float|None=Form(None),capture_source:Literal['unknown','exif','manual']=Form('unknown'),db:DBSession=Depends(db_session)):
    if not (-90<=lat<=90 and -180<=lon<=180): raise HTTPException(422,'Coordenadas inválidas.')
    if provider=='grok' and not privacy_verified: raise HTTPException(400,'Confirme a revisão de privacidade antes de enviar ao provedor externo.')
    if location_accuracy_m is not None and not 0<=location_accuracy_m<=1000000: raise HTTPException(422,'Precisão de localização inválida.')
    image=clean_image(await file.read(10*1024*1024+1))
    capture=parse_capture(captured_at)
    job=Job(origin='demo' if provider=='demo' else 'real',provider=provider,status='queued',media_kind='image'); db.add(job); db.commit(); db.refresh(job)
    loc={'method':location_method,'accuracy_m':location_accuracy_m,'note':'Posição aproximada da câmera ou do ponto informado; não é a posição comprovada do defeito.','capture_source':capture_source}
    background.add_task(process,job.id,image,lat,lon,location_source,demo_case,None,capture,purpose,loc)
    return {'id':job.id,'status':'queued','origin':job.origin}
@app.get('/api/v1/analyses/{id}')
def analysis(id:str,db:DBSession=Depends(db_session)):
    job=db.get(Job,id)
    if not job: raise HTTPException(404,'Análise não encontrada.')
    return {'id':job.id,'status':job.status,'origin':job.origin,'provider':job.provider,'uploaded_at':job.created_at,'completed_at':job.completed_at,'error_code':job.error_code,**(job.result or {})}
@app.get('/api/v1/occurrences')
def occurrences(origin:Literal['demo','real']='demo',status:str|None=None,category:str|None=None,limit:int=100,offset:int=0,db:DBSession=Depends(db_session)):
    q=select(Occurrence).where(Occurrence.origin==origin)
    if status: q=q.where(Occurrence.status==status)
    if category: q=q.where(Occurrence.category==category)
    items=list(db.scalars(q.order_by(Occurrence.created_at.asc())))
    # Avaliações incompletas não são ranqueadas por escore em relação às completas.
    items.sort(key=lambda o:(bool((o.priority_factors or {}).get('incomplete',True)), -(o.priority_score or 0) if not (o.priority_factors or {}).get('incomplete',True) else 0))
    return {'items':[occurrence_data(db,o) for o in items[max(0,offset):max(0,offset)+min(max(1,limit),500)]],'total':len(items)}
@app.get('/api/v1/occurrences/{id}')
def occurrence(id:str,db:DBSession=Depends(db_session)): return occurrence_data(db,get_occ(db,id),True)
class StatusUpdate(BaseModel):
    status:Literal['pending_review','validated','in_progress','awaiting_verification','resolved','reopened','rejected']
    note:str=''
@app.patch('/api/v1/occurrences/{id}/status')
def update_status(id:str,data:StatusUpdate,db:DBSession=Depends(db_session)):
    o=get_occ(db,id)
    if data.status not in TRANSITIONS[o.status]: raise HTTPException(409,'Transição de status inválida.')
    if data.status=='resolved':
        events=list(db.scalars(select(StatusEvent).where(StatusEvent.occurrence_id==id,StatusEvent.to_status=='awaiting_verification')))
        evidence=list(db.scalars(select(Evidence).where(Evidence.occurrence_id==id)))
        if not events or not any(e.captured_at and e.purpose=='operational' and e.captured_at.replace(tzinfo=None)>events[-1].created_at.replace(tzinfo=None) for e in evidence): raise HTTPException(409,'Adicione evidência operacional com captura posterior ao início da verificação.')
    if data.status=='validated':
        for e in db.scalars(select(Evidence).where(Evidence.occurrence_id==id)): e.validated_at=now()
    db.add(StatusEvent(occurrence_id=o.id,from_status=o.status,to_status=data.status,note=data.note)); o.status=data.status; db.commit(); return occurrence_data(db,o,True)
class ReviewUpdate(BaseModel):
    severity:Literal['low','medium','high']|None=None
    impact:Literal['unknown','affected','blocked']|None=None
    immediate_risk:bool|None=None
    location_verified:bool|None=None
@app.patch('/api/v1/occurrences/{id}/review')
def review(id:str,data:ReviewUpdate,db:DBSession=Depends(db_session)):
    o=get_occ(db,id)
    if data.severity: o.severity=data.severity
    if data.impact: o.impact=data.impact
    if data.immediate_risk is not None: o.immediate_risk=data.immediate_risk
    if data.location_verified is not None:
        if o.location_source=='simulated' and data.location_verified: raise HTTPException(409,'Localização simulada não pode ser verificada.')
        if data.location_verified and any(e.purpose=='bench_test' for e in db.scalars(select(Evidence).where(Evidence.occurrence_id==id))): raise HTTPException(409,'Teste de bancada não comprova a localização do problema.')
        was_verified=o.location_verified
        o.location_verified=data.location_verified
        if o.location_verified and not was_verified:
            db.flush()
            evidence=list(db.scalars(select(Evidence).where(Evidence.occurrence_id==o.id)))
            for e in evidence if len(evidence)==1 else []:
                if e.captured_at and e.purpose=='operational':
                    options=candidates(db,o,e.captured_at)
                    if options: e.association_status='suggested';e.candidate_id=options[0]
    recalculate(db,o); db.commit(); return occurrence_data(db,o,True)
@app.post('/api/v1/evidence/{id}/association/{action}')
def association(id:str,action:Literal['confirm','reject','separate'],db:DBSession=Depends(db_session)):
    e=db.get(Evidence,id)
    if not e: raise HTTPException(404,'Evidência não encontrada.')
    if e.association_status!='suggested' or not e.candidate_id: raise HTTPException(409,'Não há sugestão pendente.')
    source=get_occ(db,e.occurrence_id); target=get_occ(db,e.candidate_id)
    if source.origin!=target.origin or source.category!=target.category: raise HTTPException(409,'Associação incompatível.')
    if action=='confirm':
        if target.status=='resolved': raise HTTPException(409,'Reabra a ocorrência encerrada antes de associar.')
        e.occurrence_id=target.id; db.add(StatusEvent(occurrence_id=source.id,from_status=source.status,to_status='rejected',note='Evidência associada a outra ocorrência.')); source.status='rejected'
    e.association_status='confirmed'; e.candidate_id=None; db.flush(); recalculate(db,source); recalculate(db,target); db.commit()
    return {'evidence_id':e.id,'occurrence_id':e.occurrence_id,'association_status':e.association_status}
@app.post('/api/v1/occurrences/{id}/verification',status_code=202)
async def verification(id:str,background:BackgroundTasks,file:UploadFile=File(...),captured_at:str=Form(''),purpose:Literal['test','historical','operational','unknown']=Form('unknown'),db:DBSession=Depends(db_session)):
    o=get_occ(db,id)
    if o.status!='awaiting_verification': raise HTTPException(409,'A ocorrência não aguarda verificação.')
    image=clean_image(await file.read(10*1024*1024+1))
    capture=parse_capture(captured_at)
    # Verification stores the image for human review and does not send it to an external service.
    job=Job(origin=o.origin,provider='verification',status='queued'); db.add(job); db.commit(); db.refresh(job)
    background.add_task(process,job.id,image,o.lat,o.lon,o.location_source,'negative',o.id,capture,purpose)
    return {'id':job.id,'status':'queued'}
@app.get('/api/v1/evidence/{id}/image')
def image(id:str,db:DBSession=Depends(db_session)):
    e=db.get(Evidence,id)
    if not e or not e.image_path or not Path(e.image_path).is_file() or Path(e.image_path).resolve().parent!=UPLOADS: raise HTTPException(404,'Imagem indisponível.')
    return FileResponse(e.image_path,media_type='image/jpeg')
@app.get('/api/v1/dashboard/summary')
def summary(origin:Literal['demo','real']='demo',db:DBSession=Depends(db_session)):
    items=list(db.scalars(select(Occurrence).where(Occurrence.origin==origin)))
    return {'total':len(items),'pending':sum(o.status=='pending_review' for o in items),'in_progress':sum(o.status in ('validated','in_progress','awaiting_verification','reopened') for o in items),'resolved':sum(o.status=='resolved' for o in items)}
@app.get('/api/v1/geo/pois')
def pois(origin:Literal['demo','real']='demo',db:DBSession=Depends(db_session)):
    return {'items':[{'id':p.id,'name':p.name,'type':p.type,'lat':p.lat,'lon':p.lon,'origin':p.origin,'source':p.source} for p in db.scalars(select(Poi).where(Poi.origin==origin))]}

@app.post('/api/v1/videos',status_code=202)
async def upload_video(background:BackgroundTasks,file:UploadFile=File(...),lat:float=Form(...),lon:float=Form(...),provider:Literal['demo','grok']=Form('demo'),privacy_verified:bool=Form(False),interval_seconds:float=Form(5),max_frames:int=Form(6),route_json:str=Form(''),route_timing:Literal['seconds','distance']=Form('seconds'),media_source:Literal['synthetic','recorded','unknown']=Form('unknown'),captured_at:str=Form(''),purpose:Literal['test','historical','operational','unknown']=Form('unknown'),demo_case:Literal['pothole','illegal_dumping','negative','ambiguous','multiple']=Form('pothole'),db:DBSession=Depends(db_session)):
    if provider=='grok' and not privacy_verified: raise HTTPException(400,'Confirme revisão de privacidade de todo o vídeo antes da análise externa.')
    if not (-90<=lat<=90 and -180<=lon<=180) or not 1<=interval_seconds<=90 or not 1<=max_frames<=10: raise HTTPException(422,'Limites de localização ou amostragem inválidos.')
    # Conteúdo sintético nunca é evidência operacional, mesmo quando analisado por provedor real.
    if media_source=='synthetic' and purpose=='operational': raise HTTPException(422,'Vídeo sintético não pode ser registrado como evidência operacional.')
    captured=parse_capture(captured_at)
    try: route=json.loads(route_json) if route_json.strip() else []
    except ValueError: raise HTTPException(422,'JSON da rota inválido.')
    raw=await file.read(50*1024*1024+1)
    try:
        path,duration=prepare_video(raw,UPLOADS)
        try: route,route_origin,route_method=normalize_route(route,duration,lat,lon,route_timing)
        except Exception: path.unlink(missing_ok=True);raise
    except (ValueError,TimeoutError) as exc: raise HTTPException(400,str(exc))
    total=min(max_frames,max(1,int((duration-0.001)//interval_seconds)+1))
    job=Job(origin='demo' if provider=='demo' else 'real',provider=provider,status='queued',media_kind='video');db.add(job);db.flush()
    video=Video(job_id=job.id,path=str(path),duration=duration,route=route,route_origin=route_origin,route_method=route_method,media_source=media_source,purpose=purpose,interval_seconds=interval_seconds,max_frames=max_frames,frames_total=total,frames_done=0,frames=[]);db.add(video);db.commit();db.refresh(job);db.refresh(video)
    background.add_task(run_video,job.id,captured,purpose,demo_case,UPLOADS)
    return {'id':job.id,'video_id':video.id,'status':'queued','frames_total':total,'estimated_cost_usd':round(total*0.004524,6) if provider=='grok' else 0,'cost_note':'Cenário ilustrativo baseado na primeira chamada; não é orçamento garantido.'}

def video_labels(v):
    return {'media_source':v.media_source or 'unknown','route_method':v.route_method or ('simulated' if v.route_origin=='simulated' else 'timed'),'purpose':v.purpose or 'unknown'}

@app.get('/api/v1/videos')
def videos(origin:Literal['demo','real']|None=None,db:DBSession=Depends(db_session)):
    q=select(Video,Job).join(Job,Job.id==Video.job_id)
    if origin: q=q.where(Job.origin==origin)
    items=[]
    for v,job in db.execute(q.order_by(Job.created_at.desc())):
        frames=v.frames or []
        items.append({'id':v.id,'job_id':v.job_id,'origin':job.origin,'provider':job.provider,'status':job.status,'duration':v.duration,'route_origin':v.route_origin,**video_labels(v),'frames_done':v.frames_done,'frames_total':v.frames_total,'detections':sum(len(f.get('detections') or []) for f in frames),'frame_errors':sum(f.get('status')=='failed' for f in frames),'uploaded_at':job.created_at})
    return {'items':items}

def video_events(db,v):
    """Uma entrada por detecção, ligando instante do vídeo, posição da câmera, evidência e ocorrência atual."""
    events=[]
    for index,f in enumerate(v.frames or []):
        if f.get('status')!='completed': continue
        lat,lon=interpolate(v.route,f['offset_seconds'])
        evidence_ids=f.get('evidence_ids') or []
        for n,d in enumerate(f.get('detections') or []):
            e=db.get(Evidence,evidence_ids[n]) if n<len(evidence_ids) else None
            o=db.get(Occurrence,e.occurrence_id) if e else None
            events.append({'id':f"{index}-{n}",'frame_index':index,'offset_seconds':f['offset_seconds'],'category':d.get('category'),'severity':d.get('severity'),'confidence_label':d.get('confidence_label'),'description':d.get('description'),'bbox':d.get('bbox'),'camera_lat':lat,'camera_lon':lon,'evidence_id':e.id if e else None,'has_image':bool(e and e.image_path),'occurrence_id':o.id if o else None,'association_status':e.association_status if e else None,'candidate_id':e.candidate_id if e else None,'occurrence_status':o.status if o else None,'priority_score':o.priority_score if o else None,'priority_incomplete':bool((o.priority_factors or {}).get('incomplete',True)) if o else None})
    return events

@app.get('/api/v1/videos/{id}')
def video_detail(id:str,db:DBSession=Depends(db_session)):
    v=db.get(Video,id)
    if not v: raise HTTPException(404,'Vídeo não encontrado.')
    job=db.get(Job,v.job_id)
    ev=list(db.scalars(select(Evidence).where(Evidence.job_id==job.id)))
    consolidated=sum(1 for e in ev if len(list(db.scalars(select(Evidence.id).where(Evidence.occurrence_id==e.occurrence_id,Evidence.association_status=='confirmed'))))>1 and e.association_status=='confirmed')
    return {'id':v.id,'job_id':job.id,'origin':job.origin,'provider':job.provider,'status':job.status,'duration':v.duration,'route':v.route,'route_origin':v.route_origin,**video_labels(v),'interval_seconds':v.interval_seconds,'frames_done':v.frames_done,'frames_total':v.frames_total,'frames':v.frames,'events':video_events(db,v),'consolidated_evidences':consolidated,'result':job.result,'uploaded_at':job.created_at,'completed_at':job.completed_at}

@app.get('/api/v1/videos/{id}/media')
def video_media(id:str,db:DBSession=Depends(db_session)):
    v=db.get(Video,id)
    if not v or not Path(v.path).is_file() or Path(v.path).resolve().parent!=UPLOADS: raise HTTPException(404,'Vídeo indisponível.')
    return FileResponse(v.path,media_type='video/mp4')
@app.get('/api/v1/occurrences/{id}/territory')
def territory(id:str,db:DBSession=Depends(db_session)):
    o=get_occ(db,id)
    if not o.location_verified: return {'available':False,'reason':'Localização não verificada.','nearby':[],'sector':None}
    ps=[{'id':p.id,'name':p.name,'type':p.type,'distance_m':round(distance(o.lat,o.lon,p.lat,p.lon)), 'source':p.source} for p in db.scalars(select(Poi).where(Poi.origin=='real'))]
    ps=sorted((p for p in ps if p['distance_m']<=1000),key=lambda p:p['distance_m'])[:20]
    possible=db.scalars(select(Sector).where(Sector.min_lon<=o.lon,Sector.max_lon>=o.lon,Sector.min_lat<=o.lat,Sector.max_lat>=o.lat))
    matches=[s for s in possible if shape(s.geometry).covers(Point(o.lon,o.lat))]
    sectors=[]
    for s in matches:
        i=db.get(SectorIndicator,s.id)
        sectors.append({'id':s.id,'neighborhood':s.neighborhood,'situation':s.situation,'source':'IBGE Censo 2022','reference_date':'2022-07-31','indicators':{'income_mean':i.income_mean,'income_median':i.income_median,'urban_households':i.urban_households,'unpaved_households':i.unpaved_households} if i else None})
    return {'available':True,'nearby':ps,'sector':sectors[0] if len(sectors)==1 else None,'sector_matches':sectors,'note':'Distâncias em linha reta não comprovam acesso ou bloqueio; dados podem estar incompletos. Limites censitários não indicam vulnerabilidade.'}

@app.get('/api/v1/geo/sectors')
def sectors(db:DBSession=Depends(db_session)):
    indicators={i.sector_id:i for i in db.scalars(select(SectorIndicator))}
    return {'type':'FeatureCollection','features':[{'type':'Feature','geometry':s.geometry,'properties':{'id':s.id,'neighborhood':s.neighborhood,'situation':s.situation,'income_mean':indicators[s.id].income_mean if s.id in indicators else None,'urban_households':indicators[s.id].urban_households if s.id in indicators else None,'unpaved_households':indicators[s.id].unpaved_households if s.id in indicators else None}} for s in db.scalars(select(Sector))], 'source':'IBGE Censo 2022; informações agregadas, não representam renda individual'}
