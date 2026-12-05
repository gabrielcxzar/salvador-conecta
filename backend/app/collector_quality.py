"""Triagem visual heurística e local; não determina adequação semântica da imagem."""
import os
from functools import lru_cache
from pathlib import Path
import cv2
import numpy as np

def limit(name,default):
    try:
        value=float(os.getenv(name,str(default)))
        return value if np.isfinite(value) else default
    except (TypeError,ValueError):return default

@lru_cache(maxsize=512)
def _evaluate(path,mtime,size,blur,light_min,light_max):
    try:
        image=cv2.imdecode(np.fromfile(path,dtype=np.uint8),cv2.IMREAD_COLOR)
        if image is None or image.size==0:raise ValueError('imagem indisponível')
        height,width=image.shape[:2]
        scale=640/max(width,height)
        image=cv2.resize(image,(max(1,round(width*scale)),max(1,round(height*scale))),interpolation=cv2.INTER_AREA if scale<1 else cv2.INTER_LINEAR)
        gray=cv2.cvtColor(image,cv2.COLOR_BGR2GRAY)
        sharpness=float(cv2.Laplacian(gray,cv2.CV_64F).var());brightness=float(gray.mean())
        classification='poor_lighting' if brightness<light_min or brightness>light_max else ('possible_blur' if sharpness<blur else 'adequate')
        return {'classification':classification,'sharpness':round(sharpness,2),'brightness':round(brightness,2)}
    except (OSError,ValueError,cv2.error):return {'classification':'not_evaluated','sharpness':None,'brightness':None}

def evaluate(path):
    try:
        stat=Path(path).stat()
        return _evaluate(str(path),stat.st_mtime_ns,stat.st_size,limit('COLLECTOR_BLUR_THRESHOLD',50),limit('COLLECTOR_LIGHT_MIN',45),limit('COLLECTOR_LIGHT_MAX',210))
    except OSError:return {'classification':'not_evaluated','sharpness':None,'brightness':None}
