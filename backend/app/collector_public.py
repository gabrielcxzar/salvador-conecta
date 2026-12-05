"""Serviço público mínimo; a administração permanece na API local."""
from pathlib import Path
from typing import Annotated
from fastapi import FastAPI, File, Form, Header, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field
from . import collector_store as store

app=FastAPI(docs_url=None,redoc_url=None,openapi_url=None)
STATIC=Path(__file__).resolve().parent/'collector_web'
@app.middleware('http')
async def limits_and_headers(request,call_next):
    if request.method=='POST':
        length=request.headers.get('content-length')
        if not length or not length.isdigit():return JSONResponse({'error':'Tamanho da requisição obrigatório.'},status_code=411)
        limit=store.MAX_IMAGE+65536 if request.url.path=='/capture' else 8192
        if int(length)>limit:return JSONResponse({'error':'Requisição muito grande.'},status_code=413)
    response=await call_next(request)
    response.headers['Cache-Control']='no-store'
    response.headers['X-Content-Type-Options']='nosniff'
    response.headers['Referrer-Policy']='no-referrer'
    response.headers['Content-Security-Policy']="default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' blob:; connect-src 'self'; media-src 'self' blob:; frame-ancestors 'none'; base-uri 'none'"
    return response
@app.exception_handler(store.CollectorError)
async def error_handler(request,exc):return JSONResponse({'error':str(exc)},status_code=exc.status)
@app.get('/')
def index():return FileResponse(STATIC/'index.html',media_type='text/html')
@app.get('/app.js')
def javascript():return FileResponse(STATIC/'app.js',media_type='text/javascript')
@app.get('/style.css')
def stylesheet():return FileResponse(STATIC/'style.css',media_type='text/css')
class Pair(BaseModel):
    code:Annotated[str,Field(min_length=1,max_length=64)]
@app.post('/pair')
def pair(data:Pair):return store.pair(data.code)
def token(header):
    if not header or not header.startswith('Bearer ') or len(header)>200:raise HTTPException(401,'Credencial necessária.')
    return header[7:]
@app.post('/heartbeat')
def heartbeat(session_id:Annotated[str,Form(max_length=64)],authorization:Annotated[str|None,Header()]=None):return store.heartbeat(session_id,token(authorization))
@app.post('/capture')
async def capture(file:UploadFile=File(...),session_id:str=Form(...),capture_id:str=Form(...),captured_at:str=Form(...),lat:float|None=Form(None),lon:float|None=Form(None),accuracy:float|None=Form(None),location_at:str|None=Form(None),authorization:Annotated[str|None,Header()]=None):
    credential=token(authorization)
    c=store.connect()
    try:store.authorized(c,session_id,credential)
    finally:c.close()
    return store.receive(session_id,credential,capture_id,captured_at,lat,lon,accuracy,location_at,await file.read(store.MAX_IMAGE+1))
@app.post('/stop')
def stop(session_id:Annotated[str,Form(max_length=64)],authorization:Annotated[str|None,Header()]=None):return store.stop(session_id,token(authorization))
