"""Processamento amostrado; vídeo armazenado sem áudio, para reprodução local."""
import io, math, os, subprocess, tempfile, time
from datetime import timedelta
from pathlib import Path
from uuid import uuid4
import cv2
import imageio_ffmpeg
from PIL import Image
from sqlalchemy import select
from .db import Session
from .models import Video, Job, Occurrence, Evidence, StatusEvent, now
from .rules import candidates, recalculate, distance
from .vision import DemoVisionProvider, GrokVisionProvider

def prepare_video(raw:bytes, upload_dir:Path):
    if len(raw)>50*1024*1024: raise ValueError('Vídeo excede 50 MB.')
    if len(raw)<12 or raw[4:8]!=b'ftyp': raise ValueError('Arquivo não é MP4 válido.')
    output=upload_dir/(str(uuid4())+'.mp4')
    with tempfile.TemporaryDirectory() as tmp:
        src=Path(tmp)/'input.mp4'; src.write_bytes(raw)
        cap=cv2.VideoCapture(str(src))
        fps=cap.get(cv2.CAP_PROP_FPS); count=cap.get(cv2.CAP_PROP_FRAME_COUNT); width=cap.get(cv2.CAP_PROP_FRAME_WIDTH); height=cap.get(cv2.CAP_PROP_FRAME_HEIGHT)
        cap.release()
        if not fps or not math.isfinite(fps) or not count or not width or not height or width*height>25000000: raise ValueError('Vídeo inválido ou ilegível.')
        duration=count/fps
        if not math.isfinite(duration) or duration<=0 or duration>90: raise ValueError('Vídeo deve ter até 90 segundos.')
        try:
            result=subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(),'-nostdin','-v','error','-i',str(src),'-map','0:v:0','-an','-map_metadata','-1','-c:v','libx264','-preset','ultrafast','-pix_fmt','yuv420p','-movflags','+faststart','-y',str(output)],capture_output=True,timeout=120)
            if result.returncode or not output.exists() or output.stat().st_size==0: raise ValueError('Não foi possível preparar o vídeo sem áudio.')
        except subprocess.TimeoutExpired:
            output.unlink(missing_ok=True); raise ValueError('Tempo limite ao preparar o vídeo.')
        except Exception:
            output.unlink(missing_ok=True); raise
    return output,duration

def drawn_route(route,duration):
    """Rota desenhada sem horários: tempos proporcionais à distância acumulada (velocidade constante presumida)."""
    if not isinstance(route,list) or not 2<=len(route)<=500: raise ValueError('Rota deve conter entre 2 e 500 pontos.')
    points=[]
    for p in route:
        try: la=float(p['lat']); lo=float(p['lon'])
        except (TypeError,ValueError,KeyError): raise ValueError('Ponto de rota inválido.')
        if not all(math.isfinite(x) for x in (la,lo)) or not (-90<=la<=90 and -180<=lo<=180): raise ValueError('Ponto de rota fora dos limites.')
        if points and points[-1]==(la,lo): continue
        points.append((la,lo))
    if len(points)<2: raise ValueError('Desenhe ao menos dois pontos distintos.')
    legs=[distance(a[0],a[1],b[0],b[1]) for a,b in zip(points,points[1:])]
    total=sum(legs)
    if not total>0: raise ValueError('Desenhe ao menos dois pontos distintos.')
    out=[{'time':0.0,'lat':points[0][0],'lon':points[0][1]}]; walked=0.0
    for leg,(la,lo) in zip(legs,points[1:]):
        walked+=leg; t=duration*walked/total
        if t<=out[-1]['time']: continue  # trecho desprezível; mantém tempos estritamente crescentes
        out.append({'time':t,'lat':la,'lon':lo})
    if len(out)<2: raise ValueError('Desenhe ao menos dois pontos distintos.')
    out[-1]['time']=duration
    return out

def normalize_route(route,duration,lat,lon,timing='seconds'):
    """Devolve (pontos, route_origin, route_method)."""
    if not route:
        return [{'time':0.0,'lat':lat,'lon':lon},{'time':duration,'lat':lat+0.001,'lon':lon+0.001}], 'simulated', 'simulated'
    if timing=='distance': return drawn_route(route,duration),'provided_unverified','drawn'
    if not isinstance(route,list) or not 2<=len(route)<=500: raise ValueError('Rota deve conter entre 2 e 500 pontos.')
    points=[]
    for p in route:
        try: t=float(p['time']); la=float(p['lat']); lo=float(p['lon'])
        except (TypeError,ValueError,KeyError): raise ValueError('Ponto de rota inválido.')
        if not all(math.isfinite(x) for x in (t,la,lo)) or t<0 or t>duration or not (-90<=la<=90 and -180<=lo<=180): raise ValueError('Ponto de rota fora dos limites.')
        if points and t<=points[-1]['time']: raise ValueError('Timestamps da rota devem crescer.')
        points.append({'time':t,'lat':la,'lon':lo})
    if points[0]['time']!=0 or points[-1]['time']<duration-0.1: raise ValueError('Rota deve cobrir todo o vídeo, desde zero.')
    return points,'provided_unverified','timed'

def interpolate(route,t):
    if t<=route[0]['time']: return route[0]['lat'],route[0]['lon']
    for a,b in zip(route,route[1:]):
        if t<=b['time']:
            f=(t-a['time'])/(b['time']-a['time'])
            return a['lat']+(b['lat']-a['lat'])*f,a['lon']+(b['lon']-a['lon'])*f
    return route[-1]['lat'],route[-1]['lon']

def run_video(job_id, captured_at, purpose, case, upload_dir):
    with Session() as db:
        job=db.get(Job,job_id); v=db.scalar(select(Video).where(Video.job_id==job_id)); started=time.monotonic()
        provider=DemoVisionProvider() if job.provider=='demo' else GrokVisionProvider()
        frames=[]; all_ids=[]; errors=0; tokens_in=0; tokens_out=0; cost_known=True
        try:
            job.status='processing'; db.commit()
            cap=cv2.VideoCapture(v.path)
            for i in range(v.frames_total):
                offset=round(i*v.interval_seconds,3); saved=None
                try:
                    cap.set(cv2.CAP_PROP_POS_MSEC,offset*1000); ok,frame=cap.read()
                    if not ok: raise ValueError('Falha ao decodificar frame')
                    ok,buf=cv2.imencode('.jpg',frame,[cv2.IMWRITE_JPEG_QUALITY,85])
                    if not ok: raise ValueError('Falha ao codificar frame')
                    result,metrics=provider.analyze(buf.tobytes(),'image/jpeg',case)
                    ids=[]; evidences=[]
                    if result.detections:
                        saved=upload_dir/(str(uuid4())+'.jpg'); Image.open(io.BytesIO(buf.tobytes())).convert('RGB').save(saved,'JPEG',quality=85)
                    lat,lon=interpolate(v.route,offset)
                    frame_capture=captured_at+timedelta(seconds=offset) if captured_at else None
                    for d in result.detections:
                        o=Occurrence(origin=job.origin,category=d.category,description=d.description,severity=d.severity,lat=lat,lon=lon,location_source='simulated' if v.route_origin=='simulated' else 'manual')
                        db.add(o); db.flush()
                        opts=candidates(db,o,frame_capture if purpose=='operational' else None)
                        if not opts:
                            # Mesmo vídeo: proximidade da câmera sugere revisão, nunca confirmação.
                            same_video=[]
                            earlier=db.scalars(select(Evidence).where(Evidence.job_id==job.id,Evidence.association_status=='confirmed',Evidence.frame_offset_seconds<offset))
                            for previous in earlier:
                                prior=db.get(Occurrence,previous.occurrence_id)
                                if prior and prior.origin==o.origin and prior.category==o.category and prior.status not in ('resolved','rejected'):
                                    meters=distance(lat,lon,prior.lat,prior.lon)
                                    if meters<=float(os.getenv('DEDUP_METERS','20')):same_video.append((meters,prior.id))
                            opts=[v[1] for v in sorted(same_video)]
                        e=Evidence(occurrence_id=o.id,job_id=job.id,image_path=str(saved),origin=job.origin,confidence_label=d.confidence_label,association_status='suggested' if opts else 'confirmed',candidate_id=opts[0] if opts else None,captured_at=frame_capture,uploaded_at=job.created_at,processed_at=now(),purpose=purpose,frame_offset_seconds=offset)
                        db.add(e);db.add(StatusEvent(occurrence_id=o.id,from_status=None,to_status='pending_review',note='Detecção preliminar em vídeo.'));db.flush();recalculate(db,o)
                        ids.append(o.id);evidences.append(e.id)
                    frames.append({'offset_seconds':offset,'status':'completed','assessment':result.image_assessment,'occurrence_ids':ids,'evidence_ids':evidences,'detections':[d.model_dump() for d in result.detections],'metrics':metrics})
                    all_ids.extend(ids)
                    if metrics.get('input_tokens') is None or metrics.get('output_tokens') is None: cost_known=False
                    else: tokens_in+=metrics['input_tokens'];tokens_out+=metrics['output_tokens']
                except Exception:
                    db.rollback()
                    if saved: saved.unlink(missing_ok=True)
                    errors+=1;cost_known=False;frames.append({'offset_seconds':offset,'status':'failed','error':'FRAME_ANALYSIS_FAILED'})
                v=db.scalar(select(Video).where(Video.job_id==job_id));job=db.get(Job,job_id)
                v.frames=list(frames);v.frames_done=i+1;db.commit()
            cap.release()
            job.status='completed_with_errors' if errors else 'completed';job.completed_at=now()
            job.result={'video_id':v.id,'occurrence_ids':all_ids,'frame_errors':errors,'metrics':{'latency_ms':round((time.monotonic()-started)*1000),'input_tokens':tokens_in if cost_known else None,'output_tokens':tokens_out if cost_known else None,'cost_estimate_usd':round((tokens_in*2+tokens_out*6)/1000000,6) if cost_known and job.provider=='grok' else None}}
            db.commit()
        except Exception:
            db.rollback();job=db.get(Job,job_id);job.status='failed';job.error_code='VIDEO_PROCESSING_FAILED';job.completed_at=now();db.commit()
