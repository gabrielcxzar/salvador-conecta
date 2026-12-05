"""Importa somente indicadores agregados do IBGE com dicionários conferidos."""
import csv,io,sys,zipfile
from pathlib import Path
import httpx,openpyxl
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'backend'))
from app.db import Base,engine,Session,upgrade_existing_sqlite
from app.models import Sector,SectorIndicator
BASE='https://ftp.ibge.gov.br/Censos/Censo_Demografico_2022/'
FILES={'income.zip':'Agregados_por_Setores_Censitarios_Rendimento_do_Responsavel/Agregados_por_setores_renda_responsavel_BR_20260508_csv.zip','urban.zip':'Agregados_por_Setores_Censitarios_Caracteristicas_urbanisticas_do_entorno_dos_domicilios/Agregados_por_Setor_csv/Agregados_por_setores_entorno_domic%c3%adlios_BR.zip'}
DICTS={'income_dictionary.xlsx':'Agregados_por_Setores_Censitarios_Rendimento_do_Responsavel/dicionario_de_dados_renda_responsavel_20260508.xlsx','urban_dictionaries.zip':'Agregados_por_Setores_Censitarios_Caracteristicas_urbanisticas_do_entorno_dos_domicilios/dicionarios_de_dados_entorno.zip'}
for name,remote in DICTS.items():
    path=ROOT/'data/geo'/name
    if '--download' in sys.argv:
        r=httpx.get(BASE+remote,timeout=120,follow_redirects=True);r.raise_for_status();path.write_bytes(r.content)
income_book=openpyxl.load_workbook(ROOT/'data/geo/income_dictionary.xlsx',data_only=True)
income={str(row[1]):str(row[2]) for row in list(income_book.active.values)[1:] if len(row)>=3 and row[1]}
with zipfile.ZipFile(ROOT/'data/geo/urban_dictionaries.zip') as z:
    urban_book=openpyxl.load_workbook(io.BytesIO(z.read('dicionario_entorno_domicilios.xlsx')),data_only=True)
    urban={str(row[0]):str(row[1]) for row in list(urban_book.active.values)[1:] if len(row)>=2 and row[0]}
if not all(k in income for k in ['V06004','V06006']) or not all(k in urban for k in ['V05000','V05007']):raise ValueError('Dicionário de indicadores incompatível; revise antes de importar.')
if 'médio' not in income['V06004'].lower() or 'mediano' not in income['V06006'].lower() or 'PAVIMENTADA - NÃO' not in urban['V05007'].upper():raise ValueError('Descrição das variáveis mudou; revise os dicionários.')
def number(value,kind=float):
    try:return kind(value)
    except (ValueError,TypeError):return None
upgrade_existing_sqlite();Base.metadata.create_all(engine)
with Session() as db:
    valid=set(db.query(Sector.id).all());valid={x[0] for x in valid}; counts={}
    for file,remote in FILES.items():
        path=ROOT/'data/geo'/file
        if '--download' in sys.argv:
            r=httpx.get(BASE+remote,timeout=120,follow_redirects=True);r.raise_for_status();path.write_bytes(r.content)
        n=0
        with zipfile.ZipFile(path) as z:
            name=next(x for x in z.namelist() if x.endswith('.csv'))
            with z.open(name) as stream:
                for row in csv.DictReader(io.TextIOWrapper(stream,encoding='utf-8-sig'),delimiter=';'):
                    sid=row.get('CD_SETOR') or row.get('CD_setor')
                    if sid not in valid:continue
                    obj=db.get(SectorIndicator,sid)
                    if obj is None:obj=SectorIndicator(sector_id=sid);db.add(obj)
                    if file=='income.zip':obj.income_mean=number(row.get('V06004'));obj.income_median=number(row.get('V06006'))
                    else:obj.urban_households=number(row.get('V05000'),int);obj.unpaved_households=number(row.get('V05007'),int)
                    n+=1
        db.flush(); counts[file]=n
    db.commit()
print('Registros agregados importados:',counts)
