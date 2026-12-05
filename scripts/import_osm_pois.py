"""Importa pontos públicos OSM, mantendo ocorrências e pontos existentes."""
import json, sys
from pathlib import Path
from datetime import datetime, timezone
import httpx
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'backend'))
from app.db import Base, engine, Session, upgrade_existing_sqlite
from app.models import Poi

QUERY='[out:json][timeout:30];area(3600362362)->.a;(node[amenity~"^(school|hospital|clinic|doctors)$"](area.a);way[amenity~"^(school|hospital|clinic|doctors)$"](area.a););out center;'
URL='https://overpass.private.coffee/api/interpreter'
PATH=ROOT/'data/geo/osm-pois.json'
if '--download' in sys.argv:
    r=httpx.get(URL,params={'data':QUERY},headers={'User-Agent':'SalvadorConecta/0.2'},timeout=90)
    r.raise_for_status(); data=r.json()
    if not isinstance(data.get('elements'),list): raise ValueError('Resposta Overpass inválida')
    PATH.write_text(json.dumps(data,ensure_ascii=False),encoding='utf8')
data=json.loads(PATH.read_text(encoding='utf8'))
reference=data.get('osm3s',{}).get('timestamp_osm_base','desconhecida')
upgrade_existing_sqlite(); Base.metadata.create_all(engine)
count=0
with Session() as db:
    for item in data['elements']:
        tags=item.get('tags',{}); amenity=tags.get('amenity')
        if amenity not in ('school','hospital','clinic','doctors'): continue
        coords=item if 'lat' in item else item.get('center',{})
        if 'lat' not in coords or 'lon' not in coords: continue
        if not tags.get('name'): continue
        lat,lon=coords['lat'],coords['lon']
        if not (-13.03<=lat<=-12.70 and -38.72<=lon<=-38.28): continue
        pid='osm-'+item['type']+'-'+str(item['id'])
        obj=db.get(Poi,pid)
        if obj is None: obj=Poi(id=pid,origin='real'); db.add(obj)
        obj.name=tags['name'];obj.type='school' if amenity=='school' else ('hospital' if amenity=='hospital' else 'health')
        obj.lat=lat;obj.lon=lon;obj.source=f'OpenStreetMap / Overpass; ODbL 1.0; base {reference}'
        count+=1
    db.commit()
print('Pontos OSM importados/atualizados:',count)
