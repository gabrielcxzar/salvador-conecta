"""EXIF local e geocodificação deliberada, sem inferir posição do defeito."""
import io, os, threading, time
from datetime import datetime
import httpx
from PIL import Image, ExifTags, UnidentifiedImageError

def metadata(raw: bytes):
    if len(raw)>10*1024*1024: raise ValueError('Imagem excede 10 MB.')
    try:
        with Image.open(io.BytesIO(raw)) as im:
            if im.format not in ('JPEG','PNG') or im.width*im.height>25000000: raise ValueError('Use JPEG ou PNG válido.')
            exif=im.getexif(); gps=exif.get_ifd(ExifTags.IFD.GPSInfo) if exif else {}
            sub=exif.get_ifd(ExifTags.IFD.Exif) if exif else {}
            def point(value,ref):
                if not value or len(value)!=3 or ref not in ('N','S','E','W'): return None
                d,m,s=map(float,value)
                if m<0 or m>=60 or s<0 or s>=60: return None
                return (d+m/60+s/3600)*(-1 if ref in ('S','W') else 1)
            lat=point(gps.get(2),gps.get(1));lon=point(gps.get(4),gps.get(3))
            if lat is None or lon is None or not (-90<=lat<=90 and -180<=lon<=180): lat=lon=None
            accuracy=None
            try:
                if gps.get(31) is not None and 0<=float(gps[31])<=100000: accuracy=float(gps[31])
            except (ValueError,ZeroDivisionError,TypeError): pass
            raw_date=sub.get(36867) or exif.get(306)
            date=None;offset=sub.get(36881);timezone_known=False
            if raw_date:
                try:
                    date=datetime.strptime(str(raw_date),'%Y:%m:%d %H:%M:%S').isoformat()
                    if offset and len(str(offset))==6 and str(offset)[0] in '+-':
                        datetime.fromisoformat(date+str(offset));date+=str(offset);timezone_known=True
                except ValueError: pass
            return {'latitude':lat,'longitude':lon,'accuracy_m':accuracy,'captured_at':date,'capture_timezone_known':timezone_known,'note':'GPS identifica a câmera, não necessariamente a posição do problema.'}
    except (UnidentifiedImageError,OSError,Image.DecompressionBombError,TypeError,KeyError,ZeroDivisionError): raise ValueError('Imagem ou metadados inválidos.')

_lock=threading.Lock()
_last=0.0
_cache={}
def search_address(query):
    global _last
    q=query.strip()
    if len(q)<3 or len(q)>120: raise ValueError('Informe entre 3 e 120 caracteres.')
    key=q.casefold(); url=os.getenv('GEOCODER_URL','https://nominatim.openstreetmap.org/search')
    with _lock:
        cached=_cache.get((url,key))
        if cached and time.monotonic()-cached[0]<3600:return cached[1]
        delay=1.1-(time.monotonic()-_last)
        if delay>0:time.sleep(delay)
        _last=time.monotonic()
        with httpx.Client(timeout=12,headers={'User-Agent':'SalvadorConecta-Hackathon/1.0 (urban infrastructure prototype)'}) as client:
            response=client.get(url,params={'q':q+', Salvador, Bahia, Brasil','format':'jsonv2','addressdetails':1,'limit':5,'countrycodes':'br','viewbox':'-38.72,-12.70,-38.28,-13.03','bounded':1})
            response.raise_for_status(); raw=response.json()
        if not isinstance(raw,list): raise ValueError('Resposta de geocodificação inválida.')
        results=[]
        for item in raw:
            address=item.get('address') or {}
            city=' '.join(str(address.get(k,'')) for k in ('city','town','municipality'))
            if 'salvador' not in city.casefold(): continue
            try: lat=float(item['lat']);lon=float(item['lon'])
            except (ValueError,KeyError,TypeError):continue
            if not(-13.04<=lat<=-12.70 and -38.72<=lon<=-38.28):continue
            results.append({'label':str(item.get('display_name','Localização aproximada')),'lat':lat,'lon':lon,'accuracy_m':None})
        _cache[(url,key)]=(time.monotonic(),results)
        return results
