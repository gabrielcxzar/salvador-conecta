import base64, os, time
from typing import Literal, Protocol
import httpx
from pydantic import BaseModel, ConfigDict, Field, model_validator

class Detection(BaseModel):
    model_config = ConfigDict(extra='forbid')
    category: Literal['pothole', 'illegal_dumping']
    description: str = Field(min_length=1, max_length=500)
    severity: Literal['low', 'medium', 'high']
    confidence_label: Literal['low', 'medium', 'high']
    bbox: tuple[float, float, float, float] | None
    limitations: list[str]
    @model_validator(mode='after')
    def valid_bbox(self):
        if self.bbox and (any(x < 0 or x > 1 for x in self.bbox) or self.bbox[0] >= self.bbox[2] or self.bbox[1] >= self.bbox[3]): raise ValueError('bounding box inválido')
        return self
class VisionResult(BaseModel):
    model_config = ConfigDict(extra='forbid')
    schema_version: Literal['1.0']
    image_assessment: Literal['sufficient', 'insufficient']
    detections: list[Detection] = Field(max_length=20)
    @model_validator(mode='after')
    def insufficient_empty(self):
        if self.image_assessment == 'insufficient' and self.detections: raise ValueError('imagem insuficiente não pode ter detecções')
        return self
class VisionProvider(Protocol):
    def analyze(self, image: bytes, mime: str, case: str = 'pothole') -> tuple[VisionResult, dict]: ...
class DemoVisionProvider:
    def analyze(self, image, mime, case='pothole'):
        items = {'negative': [], 'ambiguous': [], 'pothole': ['pothole'], 'illegal_dumping': ['illegal_dumping'], 'multiple': ['pothole', 'illegal_dumping']}[case]
        result = {'schema_version':'1.0', 'image_assessment':'insufficient' if case == 'ambiguous' else 'sufficient', 'detections':[{'category':c, 'description':'Possível buraco no pavimento (simulação).' if c == 'pothole' else 'Possível descarte irregular (simulação).', 'severity':'medium', 'confidence_label':'medium', 'bbox':None, 'limitations':['Resultado preparado, não é análise visual real.']} for c in items]}
        return VisionResult.model_validate(result), {'model':'demo', 'latency_ms':0, 'input_tokens':None, 'output_tokens':None, 'structured_ok':True}
class GrokVisionProvider:
    def analyze(self, image, mime, case='pothole'):
        key = os.getenv('XAI_API_KEY')
        if not key: raise RuntimeError('XAI_API_KEY não configurada')
        model = os.getenv('XAI_MODEL', 'grok-4.7')
        start = time.monotonic()
        instruction=('Analise apenas a infraestrutura visível, buscando buracos e descarte irregular de lixo ou entulho. '
          'Se a via ou área procurada estiver suficientemente visível e não houver problemas nessas categorias, retorne image_assessment sufficient e detections vazio. '
          'Use insufficient somente quando enquadramento, iluminação, obstrução ou qualidade impedirem avaliar a infraestrutura procurada; nesse caso detections deve ser vazio. '
          'Ausência de detecção não significa insuficiência e não comprova que toda a via esteja em boas condições. Não invente problemas. '
          'Não infira coordenadas ou identificação de pessoas. Confiança é qualitativa. Responda em português.')
        payload = {'model':model,'messages':[{'role':'system','content':instruction},{'role':'user','content':[{'type':'text','text':'Analise esta imagem de infraestrutura urbana.'},{'type':'image_url','image_url':{'url':'data:'+mime+';base64,'+base64.b64encode(image).decode()}}]}], 'response_format':{'type':'json_schema','json_schema':{'name':'urban_detections','strict':True,'schema':VisionResult.model_json_schema()}}}
        with httpx.Client(timeout=90) as client:
            r = client.post('https://api.x.ai/v1/chat/completions', headers={'Authorization':'Bearer '+key}, json=payload)
            r.raise_for_status()
            data = r.json()
        result = VisionResult.model_validate_json(data['choices'][0]['message']['content'])
        usage = data.get('usage', {})
        return result, {'model':model,'latency_ms':round((time.monotonic()-start)*1000),'input_tokens':usage.get('prompt_tokens'),'output_tokens':usage.get('completion_tokens'),'structured_ok':True}
