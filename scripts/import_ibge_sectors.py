"""Malha definitiva IBGE 2022: seleciona município 2927408 sem alterar ocorrências."""
import io,sys,zipfile
from pathlib import Path
import httpx, shapefile
from shapely.geometry import shape, mapping
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'backend'))
from app.db import Base, engine, Session, upgrade_existing_sqlite
from app.models import Sector
URL='https://geoftp.ibge.gov.br/organizacao_do_territorio/malhas_territoriais/malhas_de_setores_censitarios__divisoes_intramunicipais/censo_2022/setores/shp/UF/BA_setores_CD2022.zip'
archive=ROOT/'data/geo/BA_setores_CD2022.zip'
if '--download' in sys.argv:
    with httpx.stream('GET',URL,timeout=120,follow_redirects=True) as response:
        response.raise_for_status()
        with archive.open('wb') as f:
            for chunk in response.iter_bytes(): f.write(chunk)
if not archive.exists(): raise SystemExit('Arquivo ausente; execute com --download.')
upgrade_existing_sqlite();Base.metadata.create_all(engine)
with zipfile.ZipFile(archive) as z:
    files=z.namelist()
    pick=lambda ext:io.BytesIO(z.read(next(n for n in files if n.lower().endswith(ext))))
    reader=shapefile.Reader(shp=pick('.shp'),shx=pick('.shx'),dbf=pick('.dbf'),encoding='utf8')
    count=0
    with Session() as db:
        for sr in reader.iterShapeRecords():
            attrs=sr.record.as_dict()
            if attrs['CD_MUN']!='2927408': continue
            geom=shape(sr.shape.__geo_interface__)
            if geom.is_empty: continue
            xmin,ymin,xmax,ymax=geom.bounds
            sid=str(attrs['CD_SETOR']);o=db.get(Sector,sid)
            if not o:o=Sector(id=sid);db.add(o)
            o.municipality_code='2927408';o.neighborhood=attrs.get('NM_BAIRRO') or None;o.situation=attrs.get('SITUACAO') or None;o.geometry=mapping(geom);o.min_lon=xmin;o.min_lat=ymin;o.max_lon=xmax;o.max_lat=ymax;count+=1
        db.commit()
print('Setores IBGE importados/atualizados:',count)
