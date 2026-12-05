"""Recria somente os registros demo; nunca exclui registros reais."""
import sys
import os
from pathlib import Path
from datetime import datetime, timedelta, timezone
from PIL import Image, ImageDraw
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
from sqlalchemy import delete, select
from app.db import Base, engine, Session
from app.models import Occurrence, Evidence, Job, StatusEvent, Poi
from app.rules import recalculate
Base.metadata.create_all(engine)
upload_dir=Path(os.getenv('UPLOAD_DIR','./uploads')).resolve()
upload_dir.mkdir(parents=True,exist_ok=True)
image_path=upload_dir/'demo-synthetic.jpg'
image=Image.new('RGB',(640,360),'#d7e9df')
draw=ImageDraw.Draw(image)
draw.rectangle((0,240,640,360),fill='#82958f')
draw.text((24,24),'IMAGEM SINTETICA - DEMONSTRACAO',fill='#164c40')
draw.ellipse((250,250,390,315),fill='#53645f')
image.save(image_path,format='JPEG')
with Session() as db:
    ids=list(db.scalars(select(Occurrence.id).where(Occurrence.origin=='demo')))
    db.execute(delete(StatusEvent).where(StatusEvent.occurrence_id.in_(ids)))
    db.execute(delete(Evidence).where(Evidence.origin=='demo'))
    db.execute(delete(Occurrence).where(Occurrence.origin=='demo'))
    db.execute(delete(Job).where(Job.origin=='demo'))
    db.execute(delete(Poi).where(Poi.origin=='demo'))
    pois=[Poi(name='Unidade de saúde simulada',type='health',lat=-12.9734,lon=-38.5015,origin='demo',source='Dados sintéticos'),Poi(name='Escola simulada',type='school',lat=-12.982,lon=-38.483,origin='demo',source='Dados sintéticos')]
    db.add_all(pois); db.flush()
    rows=[('pothole','Possível buraco na via — cenário simulado.',-12.973,-38.501,'high','pending_review','blocked','high',True),('illegal_dumping','Possível descarte irregular — cenário simulado.',-12.982,-38.484,'medium','in_progress','affected','medium',False),('pothole','Reparo acompanhado — cenário simulado.',-12.99,-38.51,'low','resolved','unknown',None,False),('pothole','Nova observação próxima — sugestão simulada.',-12.97301,-38.50101,'medium','pending_review','unknown',None,False)]
    entries=[]
    for cat,desc,lat,lon,sev,status,impact,vuln,risk in rows:
        o=Occurrence(origin='demo',category=cat,description=desc,lat=lat,lon=lon,location_source='simulated',severity=sev,status=status,impact=impact,vulnerability=vuln,immediate_risk=risk)
        db.add(o); db.flush(); entries.append(o)
        db.add(StatusEvent(occurrence_id=o.id,from_status=None,to_status='pending_review',note='Registro sintético.'))
        if status!='pending_review': db.add(StatusEvent(occurrence_id=o.id,from_status='pending_review',to_status=status,note='Histórico de demonstração.'))
        db.add(Evidence(occurrence_id=o.id,origin='demo',image_path=str(image_path),confidence_label='medium',association_status='confirmed'))
    db.add(Evidence(occurrence_id=entries[0].id,origin='demo',image_path=str(image_path),confidence_label='high',observed_at=datetime.now(timezone.utc)-timedelta(days=2),association_status='confirmed'))
    ev=db.scalar(select(Evidence).where(Evidence.occurrence_id==entries[3].id)); ev.association_status='suggested'; ev.candidate_id=entries[0].id
    db.flush()
    for o in entries: recalculate(db,o)
    db.commit()
print('Dados sintéticos recriados; dados reais preservados.')
