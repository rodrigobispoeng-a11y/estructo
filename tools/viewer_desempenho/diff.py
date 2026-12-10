"""Compara as capturas do comparar.js pixel a pixel: python diff.py saida.json [pasta para as PNG]."""
import json,sys,base64,io
from PIL import Image, ImageChops
import numpy as np
d=json.load(open(sys.argv[1])); pasta=sys.argv[2] if len(sys.argv)>2 else None
for nome,(a,b) in d.items():
    if 'erro' in a or 'erro' in b: print(nome,'ERRO',a.get('erro') or b.get('erro')); continue
    A=np.array(Image.open(io.BytesIO(base64.b64decode(a['u'].split(',')[1]))).convert('RGB')).astype(int)
    B=np.array(Image.open(io.BytesIO(base64.b64decode(b['u'].split(',')[1]))).convert('RGB')).astype(int)
    D=np.abs(A-B).max(axis=2); n=(D>0).sum()
    print(f"{nome:12s} pixels diferentes {n:7d} ({100*n/D.size:.4f} %)  maior diferença {D.max()}")
    if pasta:
        Image.fromarray(A.astype('uint8')).save(f"{pasta}/{nome}-antes.png"); Image.fromarray(B.astype('uint8')).save(f"{pasta}/{nome}-depois.png")
        if n: Image.fromarray(((D>0)*255).astype('uint8')).save(f"{pasta}/{nome}-dif.png")
