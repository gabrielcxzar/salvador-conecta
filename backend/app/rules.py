import math, os
from datetime import datetime, timezone
from sqlalchemy import select
from .models import Occurrence, Evidence, Poi

def distance(a,b,c,d):
    p1,p2=map(math.radians,(a,c)); dp=math.radians(c-a); dl=math.radians(d-b)
    x=math.sin(dp/2)**2+math.cos(p1)*math.cos(p2)*math.sin(dl/2)**2
    return 6371000*2*math.asin(min(1,math.sqrt(x)))
def candidates(db, occurrence, captured_at=None):
    def usable(o): return o.location_verified or (o.origin == 'demo' and o.location_source == 'simulated')
    if not usable(occurrence) or captured_at is None: return []
    out=[]
    for o in db.scalars(select(Occurrence).where(Occurrence.origin==occurrence.origin, Occurrence.category==occurrence.category, Occurrence.id!=occurrence.id, Occurrence.status.notin_(['rejected']))):
        if not usable(o): continue
        ev=list(db.scalars(select(Evidence).where(Evidence.occurrence_id==o.id, Evidence.association_status=='confirmed')))
        captures=[e.captured_at for e in ev if e.captured_at and e.purpose=='operational']
        if not captures: continue
        last=max(c.replace(tzinfo=timezone.utc) for c in captures)
        capture=captured_at.replace(tzinfo=timezone.utc)
        if abs((capture-last).total_seconds()) > int(os.getenv('DEDUP_DAYS', '30'))*86400: continue
        m=distance(occurrence.lat,occurrence.lon,o.lat,o.lon)
        if m<=float(os.getenv('DEDUP_METERS', '20')): out.append((m,o.id))
    return [x[1] for x in sorted(out)]
def recalculate(db, o):
    ev=list(db.scalars(select(Evidence).where(Evidence.occurrence_id==o.id, Evidence.association_status=='confirmed')))
    captures=[e.captured_at for e in ev if e.captured_at and e.purpose=='operational']
    days=len({c.date() for c in captures})
    pois=list(db.scalars(select(Poi).where(Poi.origin==o.origin)))
    near=any(distance(o.lat,o.lon,p.lat,p.lon)<=300 for p in pois)
    loc_known=o.location_verified or (o.origin=='demo' and o.location_source=='simulated')
    vals={'severity':{'low':10,'medium':20,'high':30}[o.severity], 'persistence':20 if days>=3 else 10 if days>=2 else 0, 'essential_service_proximity':25 if near and loc_known else 0, 'accessibility':{'unknown':0,'affected':15,'blocked':25}[o.impact]}
    missing=[]
    if not pois: missing.append('Base de serviços essenciais indisponível')
    if not loc_known: missing.append('Localização não verificada')
    if o.impact=='unknown': missing.append('Impacto de acesso não avaliado')
    if not captures: missing.append('Data de captura operacional desconhecida')
    if os.getenv('PRIORITY_VERSION','2.0') == '1.0':
        o.priority_score=sum(vals.values()); o.priority_factors={**vals,'incomplete':bool(missing),'missing':missing,'version':'1.0', 'note':'Proximidade em linha reta não comprova bloqueio de acesso.'}; return
    vulnerability = o.vulnerability if o.origin == 'demo' else None
    if vulnerability is None: missing.append('Vulnerabilidade territorial indisponível')
    def part(value, available, reason, source):
        return {'value':value,'available':available,'justification':reason,'source':source}
    components={
        'severity':part(vals['severity'],True,'Severidade estimada ou revisada.','IA preliminar / revisão humana'),
        'persistence':part(15 if days>=3 else 8 if days>=2 else 0,bool(captures),f'{days} dia(s) com captura operacional confirmada; não prova persistência atual.','Histórico de evidências'),
        'essential_service_proximity':part(20 if near and loc_known else 0,bool(pois) and loc_known,'Até 300 m em linha reta; não demonstra bloqueio.' if near and loc_known else 'Sem proximidade comprovada.','Pontos sintéticos' if o.origin=='demo' else 'OpenStreetMap, dados colaborativos incompletos'),
        'accessibility':part({'unknown':0,'affected':12,'blocked':20}[o.impact],o.impact!='unknown','Avaliação manual do acesso.','Operador'),
        'vulnerability':part({'low':5,'medium':10,'high':15}.get(vulnerability,0),vulnerability is not None,'Valor sintético, sem inferência sobre o território real.' if vulnerability else 'Sem dados territoriais validados.','Simulação' if vulnerability else 'Indisponível')}
    o.priority_score=sum(x['value'] for x in components.values()); o.priority_factors={'components':components,'incomplete':bool(missing),'missing':missing,'version':'2.0','note':'Valores experimentais; pontuações incompletas não são diretamente comparáveis.'}
