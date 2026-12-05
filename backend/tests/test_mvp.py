import io, os, sys, tempfile
from pathlib import Path
from PIL import Image
from fastapi.testclient import TestClient
from pydantic import ValidationError
import pytest
from datetime import datetime, timezone, timedelta

temp=tempfile.TemporaryDirectory()
os.environ['DATABASE_URL']='sqlite:///'+str(Path(temp.name)/'test.db').replace('\\','/')
os.environ['UPLOAD_DIR']=str(Path(temp.name)/'uploads')
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.main import app
from app.vision import VisionResult, DemoVisionProvider
from app.rules import distance
from app.db import engine, Session
from app.models import Occurrence, Evidence
from app.rules import candidates
from app.video import interpolate

@pytest.fixture(scope='session', autouse=True)
def cleanup_database():
    yield
    engine.dispose()
    temp.cleanup()

@pytest.fixture
def client():
    with TestClient(app,client=('127.0.0.1',50000)) as c: yield c
def png():
    b=io.BytesIO(); Image.new('RGB',(24,24),'gray').save(b,format='PNG'); return b.getvalue()
def send(c, **fields):
    data={'lat':'-12.97','lon':'-38.50','location_source':'simulated','provider':'demo','captured_at':datetime.now(timezone.utc).isoformat(),'purpose':'operational', **fields}
    return c.post('/api/v1/analyses',data=data,files={'file':('imagem.png',png(),'image/png')})
def test_contract_and_demo():
    result,_=DemoVisionProvider().analyze(png(),'image/png','multiple')
    assert len(result.detections)==2
    assert not DemoVisionProvider().analyze(png(),'image/png','negative')[0].detections
    assert DemoVisionProvider().analyze(png(),'image/png','ambiguous')[0].image_assessment=='insufficient'
    with pytest.raises(ValidationError): VisionResult.model_validate({'schema_version':'1.0','image_assessment':'insufficient','detections':[result.detections[0].model_dump()]})
def test_upload_persistence_and_lifecycle(client):
    assert client.get('/api/v1/health').json()['status']=='ok'
    assert client.post('/api/v1/analyses',data={'lat':'-12','lon':'-38','location_source':'manual'},files={'file':('x.png',b'not image','image/png')}).status_code==400
    assert client.post('/api/v1/analyses',data={'lat':'-12','lon':'-38','location_source':'manual','provider':'grok'},files={'file':('x.png',png(),'image/png')}).status_code==400
    response=send(client,lat='-12.98',lon='-38.51'); assert response.status_code==202
    job=client.get('/api/v1/analyses/'+response.json()['id']).json(); assert job['status']=='completed'
    oid=job['occurrence_ids'][0]; o=client.get('/api/v1/occurrences/'+oid).json()
    assert o['origin']=='demo' and o['evidence_count']==1 and o['priority_factors']['incomplete']
    assert client.get('/api/v1/evidence/'+o['evidence'][0]['id']+'/image').status_code==200
    assert client.patch('/api/v1/occurrences/'+oid+'/status',json={'status':'resolved'}).status_code==409
    for status in ['validated','in_progress','awaiting_verification']:
        assert client.patch('/api/v1/occurrences/'+oid+'/status',json={'status':status}).status_code==200
    assert client.patch('/api/v1/occurrences/'+oid+'/status',json={'status':'resolved'}).status_code==409
    assert client.post('/api/v1/occurrences/'+oid+'/verification',data={'captured_at':(datetime.now(timezone.utc)+timedelta(seconds=2)).isoformat(),'purpose':'operational'},files={'file':('verification.png',png(),'image/png')}).status_code==202
    resolved=client.patch('/api/v1/occurrences/'+oid+'/status',json={'status':'resolved'}); assert resolved.status_code==200
    assert len(resolved.json()['status_history'])==5
def test_dedup_review_and_isolation(client):
    first=send(client,lat='-12.91',lon='-38.41').json()['id']
    first_oid=client.get('/api/v1/analyses/'+first).json()['occurrence_ids'][0]
    second=send(client,lat='-12.91001',lon='-38.41001').json()['id']
    second_oid=client.get('/api/v1/analyses/'+second).json()['occurrence_ids'][0]
    ev=client.get('/api/v1/occurrences/'+second_oid).json()['evidence'][0]
    assert ev['association_status']=='suggested' and ev['candidate_id']==first_oid
    assert client.post('/api/v1/evidence/'+ev['id']+'/association/confirm').json()['occurrence_id']==first_oid
    assert client.get('/api/v1/occurrences/'+first_oid).json()['evidence_count']==2
    assert client.get('/api/v1/occurrences?origin=real').json()['total']==0
    assert distance(-12.91,-38.41,-12.91001,-38.41001)<20
def test_review_recalculates(client):
    job=send(client,lat='-12.92',lon='-38.42').json()['id']
    oid=client.get('/api/v1/analyses/'+job).json()['occurrence_ids'][0]
    r=client.patch('/api/v1/occurrences/'+oid+'/review',json={'severity':'high','impact':'blocked','immediate_risk':True}).json()
    assert r['priority_factors']['version']=='2.0' and r['priority_factors']['components']['severity']['value']==30
    assert r['priority_factors']['components']['accessibility']['value']==20 and r['immediate_risk']
    assert r['priority_factors']['components']['vulnerability']['available'] is False

def test_cross_origin_cannot_be_candidate(client):
    with Session() as db:
        demo=Occurrence(origin='demo',category='pothole',description='demo',severity='low',lat=-12.93,lon=-38.43,location_source='embedded',location_verified=True)
        real=Occurrence(origin='real',category='pothole',description='real',severity='low',lat=-12.93,lon=-38.43,location_source='embedded',location_verified=True)
        db.add_all([demo,real]); db.flush(); db.add(Evidence(occurrence_id=demo.id,origin='demo',captured_at=datetime.now(timezone.utc),purpose='operational')); db.flush()
        assert demo.id not in candidates(db,real,datetime.now(timezone.utc))
        db.rollback()

def test_failed_real_call_does_not_fall_back(client,monkeypatch):
    monkeypatch.delenv('XAI_API_KEY',raising=False)
    r=send(client,provider='grok',privacy_verified='true',location_source='simulated')
    job=client.get('/api/v1/analyses/'+r.json()['id']).json()
    assert job['origin']=='real' and job['provider']=='grok' and job['status']=='failed'
    assert not job.get('occurrence_ids')

def test_separate_suggestion(client):
    send(client,lat='-12.94',lon='-38.44')
    job=send(client,lat='-12.94001',lon='-38.44001').json()['id']
    oid=client.get('/api/v1/analyses/'+job).json()['occurrence_ids'][0]
    evidence=client.get('/api/v1/occurrences/'+oid).json()['evidence'][0]
    assert evidence['association_status']=='suggested'
    result=client.post('/api/v1/evidence/'+evidence['id']+'/association/separate').json()
    assert result['occurrence_id']==oid and result['association_status']=='confirmed'

def test_historical_evidence_does_not_prove_current_persistence(client):
    job=send(client,lat='-12.95',lon='-38.45',purpose='historical',captured_at='2020-01-01T12:00:00Z').json()['id']
    oid=client.get('/api/v1/analyses/'+job).json()['occurrence_ids'][0]
    o=client.get('/api/v1/occurrences/'+oid).json()
    assert o['evidence'][0]['captured_at'].startswith('2020-01-01')
    assert not o['priority_factors']['components']['persistence']['available']
    assert o['evidence'][0]['uploaded_at'] and o['evidence'][0]['processed_at']

def make_video():
    import cv2, numpy as np,subprocess,imageio_ffmpeg
    p=Path(temp.name)/'fixture.mp4'
    writer=cv2.VideoWriter(str(p),cv2.VideoWriter_fourcc(*'mp4v'),10,(64,64))
    assert writer.isOpened()
    for i in range(35): writer.write(np.full((64,64,3),i*4,dtype=np.uint8))
    writer.release()
    with_audio=Path(temp.name)/'fixture-audio.mp4'
    r=subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(),'-v','error','-y','-i',str(p),'-f','lavfi','-i','sine=frequency=440:duration=3.5','-shortest','-c:v','copy','-c:a','aac',str(with_audio)],capture_output=True)
    assert r.returncode==0
    return with_audio.read_bytes()

def test_video_frames_route_and_partial_failure(client,monkeypatch):
    from app.vision import DemoVisionProvider
    original=DemoVisionProvider.analyze
    calls={'n':0}
    def sometimes_fails(self,image,mime,case='pothole'):
        calls['n']+=1
        if calls['n']==2: raise RuntimeError('simulated provider error')
        return original(self,image,mime,case)
    monkeypatch.setattr(DemoVisionProvider,'analyze',sometimes_fails)
    response=client.post('/api/v1/videos',data={'lat':'-12.97','lon':'-38.5','interval_seconds':'1','max_frames':'3','provider':'demo','purpose':'test'},files={'file':('video.mp4',make_video(),'video/mp4')})
    assert response.status_code==202, response.text
    video=client.get('/api/v1/videos/'+response.json()['video_id']).json()
    assert video['status']=='completed_with_errors' and video['frames_done']==3 and video['frames_total']==3
    assert [x['status'] for x in video['frames']]==['completed','failed','completed']
    assert video['route_origin']=='simulated' and len(video['result']['occurrence_ids'])==2
    assert client.get('/api/v1/videos/'+video['id']+'/media').status_code==200
    from app.models import Video
    import subprocess,imageio_ffmpeg
    with Session() as db: saved=db.get(Video,video['id']).path
    check=subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(),'-i',saved,'-map','0:a','-f','null','-'],capture_output=True)
    assert check.returncode!=0 and b'Stream map' in check.stderr
    oid=video['result']['occurrence_ids'][0]
    assert client.get('/api/v1/occurrences/'+oid).json()['evidence'][0]['frame_offset_seconds']==0
    a=interpolate([{'time':0,'lat':0,'lon':0},{'time':10,'lat':10,'lon':20}],5)
    assert a==(5,10)
    assert client.post('/api/v1/videos',data={'lat':'-12.97','lon':'-38.5','provider':'grok'},files={'file':('v.mp4',b'bad','video/mp4')}).status_code==400

def test_grok_contract_with_mocked_http(monkeypatch):
    from app.vision import GrokVisionProvider
    from unittest.mock import patch
    class Response:
        def raise_for_status(self):pass
        def json(self):return {'choices':[{'message':{'content':'{"schema_version":"1.0","image_assessment":"sufficient","detections":[]}'}}], 'usage':{'prompt_tokens':120,'completion_tokens':30}}
    class MockClient:
        def __init__(self,**kwargs):pass
        def __enter__(self):return self
        def __exit__(self,*args):pass
        def post(self,url,headers,json):
            assert url=='https://api.x.ai/v1/chat/completions'
            assert json['response_format']['json_schema']['strict'] is True
            assert json['messages'][1]['content'][1]['type']=='image_url'
            prompt=json['messages'][0]['content']
            assert 'sufficient e detections vazio' in prompt and 'Ausência de detecção não significa insuficiência' in prompt and 'Não invente problemas' in prompt
            return Response()
    monkeypatch.setenv('XAI_API_KEY','test-only-secret')
    with patch('app.vision.httpx.Client',MockClient):
        result,metrics=GrokVisionProvider().analyze(png(),'image/png')
    assert result.detections==[] and metrics['structured_ok'] and metrics['input_tokens']==120
    assert 'test-only-secret' not in str(metrics)

@pytest.mark.parametrize('assessment,detections',[
    ('sufficient',[{'category':'pothole','description':'Possível buraco','severity':'high','confidence_label':'medium','bbox':None,'limitations':[]}]),
    ('sufficient',[]),('insufficient',[])])
def test_visual_contract_positive_negative_and_unusable(assessment,detections):
    from app.vision import VisionResult
    parsed=VisionResult.model_validate({'schema_version':'1.0','image_assessment':assessment,'detections':detections})
    assert parsed.image_assessment==assessment and len(parsed.detections)==len(detections)

@pytest.mark.parametrize('case,assessment,count',[('pothole','sufficient',1),('negative','sufficient',0),('ambiguous','insufficient',0)])
def test_real_pipeline_with_mocked_positive_negative_and_unusable(client,monkeypatch,case,assessment,count):
    from app.vision import GrokVisionProvider
    monkeypatch.setattr(GrokVisionProvider,'analyze',lambda self,image,mime,unused='pothole':DemoVisionProvider().analyze(image,mime,case))
    response=send(client,provider='grok',privacy_verified='true',location_source='manual',purpose='bench_test')
    assert response.status_code==202
    job=client.get('/api/v1/analyses/'+response.json()['id']).json()
    assert job['status']=='completed' and job['image_assessment']==assessment and len(job['occurrence_ids'])==count

def test_geospatial_location_and_absent_indicators(client):
    from app.models import Poi,Sector
    with Session() as db:
        s=Sector(id='sector-test',municipality_code='2927408',geometry={'type':'Polygon','coordinates':[[[-38.5,-13],[-38.4,-13],[-38.4,-12.9],[-38.5,-12.9],[-38.5,-13]]]},min_lon=-38.5,max_lon=-38.4,min_lat=-13,max_lat=-12.9)
        p=Poi(id='poi-test',name='Ponto de teste',type='school',lat=-12.95,lon=-38.45,origin='real',source='teste')
        o=Occurrence(origin='real',category='pothole',description='teste',severity='high',lat=-12.95,lon=-38.45,location_source='manual',location_verified=True)
        db.add_all([s,p,o]);db.commit();oid=o.id
    out=client.get('/api/v1/occurrences/'+oid+'/territory').json()
    assert out['sector']['id']=='sector-test' and out['sector']['indicators'] is None
    assert out['nearby'][0]['distance_m']==0

def test_image_metadata_missing_and_exif_capture(client):
    from PIL import ExifTags
    from PIL.TiffImagePlugin import IFDRational
    empty=client.post('/api/v1/media/metadata',files={'file':('plain.png',png(),'image/png')}).json()
    assert empty['latitude'] is None and empty['captured_at'] is None
    ex=Image.Exif();ex[ExifTags.IFD.GPSInfo]={1:'S',2:(IFDRational(12),IFDRational(58),IFDRational(20)),3:'W',4:(IFDRational(38),IFDRational(30),IFDRational(0)),31:IFDRational(12)}
    ex[ExifTags.IFD.Exif]={36867:'2022:06:02 15:30:01',36881:'-03:00'}
    b=io.BytesIO();Image.new('RGB',(10,10)).save(b,format='JPEG',exif=ex)
    m=client.post('/api/v1/media/metadata',files={'file':('exif.jpg',b.getvalue(),'image/jpeg')}).json()
    assert abs(m['latitude']-(-12.972222))<0.00001 and m['longitude']==-38.5 and m['accuracy_m']==12
    assert m['captured_at']=='2022-06-02T15:30:01-03:00' and m['capture_timezone_known']
    response=send(client,lat=str(m['latitude']),lon=str(m['longitude']),location_method='exif',location_accuracy_m='12',capture_source='exif')
    result=client.get('/api/v1/analyses/'+response.json()['id']).json()
    assert result['location']['method']=='exif' and result['location']['accuracy_m']==12 and result['location']['capture_source']=='exif'

def test_address_search_controlled_and_cached(client,monkeypatch):
    from app import location
    calls=[]
    class Response:
        def raise_for_status(self):pass
        def json(self):return [{'lat':'-12.97','lon':'-38.50','display_name':'Rua de teste, Salvador','address':{'city':'Salvador'}},{'lat':'-12.96','lon':'-38.49','display_name':'Outra cidade','address':{'city':'Outra'}}]
    class MockClient:
        def __init__(self,**kwargs):assert 'SalvadorConecta' in kwargs['headers']['User-Agent']
        def __enter__(self):return self
        def __exit__(self,*args):pass
        def get(self,url,params):calls.append(params);return Response()
    monkeypatch.setattr(location.httpx,'Client',MockClient);location._cache.clear();location._last=0
    a=client.post('/api/v1/geo/search',json={'query':'Rua de teste'});b=client.post('/api/v1/geo/search',json={'query':'Rua de teste'})
    assert a.status_code==200 and len(a.json()['items'])==1 and len(calls)==1 and b.json()['items']==a.json()['items']
    assert client.post('/api/v1/geo/search',json={'query':'ab'}).status_code==422

def test_video_suggests_duplicate_in_same_route_without_confirming(client):
    import json
    route=json.dumps([{'time':0,'lat':-12.97,'lon':-38.5},{'time':3.5,'lat':-12.97001,'lon':-38.50001}])
    response=client.post('/api/v1/videos',data={'lat':'-12.97','lon':'-38.5','interval_seconds':'1','max_frames':'3','provider':'demo','purpose':'test','route_json':route},files={'file':('video.mp4',make_video(),'video/mp4')})
    assert response.status_code==202
    video=client.get('/api/v1/videos/'+response.json()['video_id']).json()
    assert video['status']=='completed' and video['route_origin']=='provided_unverified'
    first,second=video['frames'][0]['occurrence_ids'][0],video['frames'][1]['occurrence_ids'][0]
    evidence=client.get('/api/v1/occurrences/'+second).json()['evidence'][0]
    assert evidence['association_status']=='suggested' and evidence['candidate_id']==first
    assert client.get('/api/v1/occurrences/'+first).json()['evidence_count']==1

@pytest.fixture
def collector_dir(tmp_path,monkeypatch):
    from app import collector_store
    monkeypatch.setattr(collector_store,'ROOT',tmp_path)
    monkeypatch.setattr(collector_store,'DB',tmp_path/'collector.db')
    return collector_store

def test_collector_auth_missing_gps_duplicate_stop(client,collector_dir):
    import uuid
    from app.collector_public import app as public
    session=client.post('/api/v1/collector/session').json()
    with TestClient(public) as phone:
        assert phone.get('/docs').status_code==404
        assert phone.get('/api/v1/collector/state').status_code==404
        sid=session['id'];cid=str(uuid.uuid4());now=datetime.now(timezone.utc).isoformat()
        fields={'session_id':sid,'capture_id':cid,'captured_at':now}
        assert phone.post('/capture',data=fields,files={'file':('x.png',png(),'image/png')}).status_code==401
        paired=phone.post('/pair',json={'code':session['pairing_code']});assert paired.status_code==200
        auth={'Authorization':'Bearer '+paired.json()['token']}
        response=phone.post('/capture',data=fields,headers=auth,files={'file':('x.png',png(),'image/png')})
        assert response.status_code==200 and response.json()['status']=='pending_location'
        again=phone.post('/capture',data=fields,headers=auth,files={'file':('x.png',png(),'image/png')})
        assert again.json()['duplicate'] and again.json()['received']==1
        another={**fields,'capture_id':str(uuid.uuid4())}
        assert phone.post('/capture',data=another,headers=auth,files={'file':('x.png',png(),'image/png')}).status_code==429
        assert phone.get('/captures/'+cid+'/image').status_code==404
        assert client.post('/api/v1/collector/approve',json={'capture_ids':[cid],'privacy_confirmed':True}).json()['items'][0]['status']=='rejected'
        assert phone.post('/stop',data={'session_id':sid},headers=auth).status_code==200
        assert phone.post('/heartbeat',data={'session_id':sid},headers=auth).status_code==401
        assert client.post('/api/v1/collector/captures/'+cid+'/discard').status_code==200

def test_collector_attempt_limit_and_remote_admin(client,collector_dir):
    from app.collector_public import app as public
    session=client.post('/api/v1/collector/session').json()
    with TestClient(public) as phone:
        for _ in range(5):assert phone.post('/pair',json={'code':'WRONG-CODE'}).status_code==401
        assert phone.post('/pair',json={'code':session['pairing_code']}).status_code==429
    assert client.get('/api/v1/collector/state',headers={'Origin':'https://untrusted.example'}).status_code==403
    assert client.get('/api/v1/collector/state',headers={'X-Forwarded-For':'192.0.2.1'}).status_code==403

def test_collector_expired_pair_code(client,collector_dir):
    from app.collector_public import app as public
    session=client.post('/api/v1/collector/session').json()
    db=collector_dir.connect();db.execute('UPDATE sessions SET pair_expires=0 WHERE id=?',(session['id'],));db.close()
    with TestClient(public) as phone:assert phone.post('/pair',json={'code':session['pairing_code']}).status_code==401
    assert client.post('/api/v1/collector/session').status_code==200

def test_collector_state_keeps_all_sessions_and_no_credentials(client,collector_dir):
    first=client.post('/api/v1/collector/session').json()
    assert client.post('/api/v1/collector/session/'+first['id']+'/stop').status_code==200
    second=client.post('/api/v1/collector/session').json()
    state=client.get('/api/v1/collector/state').json()
    assert [s['id'] for s in state['sessions']]==[second['id'],first['id']]
    assert state['session']['id']==second['id']
    assert all('code_hash' not in s and 'token_hash' not in s for s in state['sessions'])

def test_collector_privacy_approval_integrates_existing_flow(client,collector_dir,monkeypatch):
    import uuid
    from app.collector_public import app as public
    from app.vision import DemoVisionProvider,GrokVisionProvider
    monkeypatch.setattr(GrokVisionProvider,'analyze',lambda self,image,mime,case='pothole':DemoVisionProvider().analyze(image,mime,case))
    session=client.post('/api/v1/collector/session').json();sid=session['id'];cid=str(uuid.uuid4());now=datetime.now(timezone.utc).isoformat()
    with TestClient(public) as phone:
        auth={'Authorization':'Bearer '+phone.post('/pair',json={'code':session['pairing_code']}).json()['token']}
        fields={'session_id':sid,'capture_id':cid,'captured_at':now,'lat':'-12.97','lon':'-38.5','accuracy':'22','location_at':now}
        assert phone.post('/capture',data=fields,headers=auth,files={'file':('x.png',png(),'image/png')}).json()['status']=='pending_review'
    state=client.get('/api/v1/collector/state').json()
    assert state['captures'][0]['quality']['classification'] in ('adequate','possible_blur','poor_lighting','not_evaluated')
    assert client.post('/api/v1/collector/approve',json={'capture_ids':[cid],'privacy_confirmed':False}).status_code==422
    approved=client.post('/api/v1/collector/approve',json={'capture_ids':[cid],'privacy_confirmed':True,'purpose':'bench_test'}).json()['items'][0]
    job=client.get('/api/v1/analyses/'+approved['job_id']).json()
    assert job['origin']=='real' and job['provider']=='grok' and job['status']=='completed'
    o=client.get('/api/v1/occurrences/'+job['occurrence_ids'][0]).json()
    assert o['location_verified'] is False and o['evidence'][0]['purpose']=='bench_test'
    assert client.patch('/api/v1/occurrences/'+o['id']+'/review',json={'location_verified':True}).status_code==409
    assert client.post('/api/v1/collector/approve',json={'capture_ids':[cid],'privacy_confirmed':True}).json()['items'][0]['status']=='rejected'

def test_collector_visual_quality_is_local_configurable_and_non_destructive(tmp_path,monkeypatch):
    import cv2, numpy as np
    from app.collector_quality import evaluate
    grid=(np.indices((480,640)).sum(axis=0)//8%2*160+48).astype(np.uint8)
    kernel=np.zeros((1,31),np.float32);kernel[:]=1/31
    images={'sharp':grid,'blur':cv2.GaussianBlur(grid,(51,51),15),'motion':cv2.filter2D(grid,-1,kernel),'dark':np.full((480,640),20,np.uint8),'bright':np.full((480,640),240,np.uint8)}
    paths={name:tmp_path/(name+'.png') for name in images}
    for name,img in images.items():ok,buf=cv2.imencode(".png",img);assert ok;buf.tofile(paths[name])  # imencode+tofile aceita caminhos Unicode no Windows
    assert evaluate(paths['sharp'])['classification']=='adequate'
    assert evaluate(paths['blur'])['classification']=='possible_blur'
    assert evaluate(paths['motion'])['classification']=='possible_blur'
    assert evaluate(paths['dark'])['classification']=='poor_lighting'
    assert evaluate(paths['bright'])['classification']=='poor_lighting'
    assert evaluate(tmp_path/'missing.png')['classification']=='not_evaluated'
    monkeypatch.setenv('COLLECTOR_BLUR_THRESHOLD','10000000')
    assert evaluate(paths['sharp'])['classification']=='possible_blur'
    assert all(path.exists() for path in paths.values())

def test_drawn_route_timing_is_proportional_to_distance():
    from app.video import normalize_route
    route,origin,method=normalize_route([{'lat':0,'lon':0},{'lat':0,'lon':0},{'lat':0,'lon':0.001},{'lat':0,'lon':0.003}],12,0,0,'distance')
    assert origin=='provided_unverified' and method=='drawn'
    assert [p['time'] for p in route][0]==0 and route[-1]['time']==12 and len(route)==3
    assert abs(route[1]['time']-4)<0.01
    with pytest.raises(ValueError): normalize_route([{'lat':1,'lon':1},{'lat':1,'lon':1}],12,0,0,'distance')
    with pytest.raises(ValueError): normalize_route([{'lat':91,'lon':1},{'lat':1,'lon':1}],12,0,0,'distance')

def test_video_media_source_origin_filter_events_and_range(client):
    import json
    drawn=json.dumps([{'lat':-12.9601,'lon':-38.4601},{'lat':-12.9611,'lon':-38.4611},{'lat':-12.9621,'lon':-38.4601}])
    bad=client.post('/api/v1/videos',data={'lat':'-12.96','lon':'-38.46','provider':'demo','purpose':'operational','media_source':'synthetic'},files={'file':('video.mp4',make_video(),'video/mp4')})
    assert bad.status_code==422
    r=client.post('/api/v1/videos',data={'lat':'-12.9601','lon':'-38.4601','interval_seconds':'1','max_frames':'3','provider':'demo','purpose':'test','media_source':'synthetic','route_json':drawn,'route_timing':'distance','demo_case':'multiple'},files={'file':('video.mp4',make_video(),'video/mp4')})
    assert r.status_code==202, r.text
    vid=r.json()['video_id']
    v=client.get('/api/v1/videos/'+vid).json()
    assert v['media_source']=='synthetic' and v['route_method']=='drawn' and v['route_origin']=='provided_unverified' and v['purpose']=='test'
    assert v['route'][0]['time']==0 and abs(v['route'][-1]['time']-v['duration'])<1e-9
    assert len(v['events'])==6 and [e['offset_seconds'] for e in v['events']]==[0,0,1,1,2,2]
    ev=v['events'][0]
    assert ev['evidence_id'] and ev['has_image'] and ev['occurrence_id'] and ev['occurrence_status']=='pending_review'
    assert abs(ev['camera_lat']-(-12.9601))<1e-9 and ev['priority_incomplete'] is True
    listed=client.get('/api/v1/videos?origin=demo').json()['items']
    item=next(i for i in listed if i['id']==vid)
    assert item['origin']=='demo' and item['media_source']=='synthetic' and item['detections']==6 and item['frame_errors']==0
    assert all(i['origin']=='demo' for i in listed)
    assert all(i['id']!=vid for i in client.get('/api/v1/videos?origin=real').json()['items'])
    assert len(client.get('/api/v1/videos').json()['items'])>=len(listed)
    part=client.get('/api/v1/videos/'+vid+'/media',headers={'Range':'bytes=0-99'})
    assert part.status_code==206 and len(part.content)==100
