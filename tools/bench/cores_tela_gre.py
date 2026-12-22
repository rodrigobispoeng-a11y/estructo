"""GR.6: cor da tela de cada nível do GRE####.DWG do TQS, medida numa captura do editor de grelhas (EAG).

cores_tela_gre.py <captura.png> <dwg> <x0_px> <x0_m> <y0_px> <y0_m> <px por m>

Desenha cada entidade do DWG (linhas, círculos, blocos como disco de 5 px, textos como retângulo) na escala da
captura (x_px = x0_px + (x − x0_m)·s; y_px = y0_px + (y0_m − y)·s; ajustar pelas bordas dos pilares) e, em cada
nível, conta as cores (canal máx. > 150) nos pixels que só ele ocupa. A captura vem de `eag_tela.ps1` (PrintWindow da
janela do EAG, sem tomar a tela do usuário). Os arquivos do TQS não entram no repositório."""
import collections
import math
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
import numpy as np
from PIL import Image, ImageDraw

from estructo.tqs import dwg_r10 as r

img,dwg=sys.argv[1],sys.argv[2]; x0px,x0,y0px,y0,s=map(float,sys.argv[3:8])
im=np.array(Image.open(img).convert('RGB')).astype(int); H,W=im.shape[:2]
d=r.conteudo(dwg); t=r.tabela_niveis(d)
P=lambda x,y:(x0px+(x-x0)*s, y0px+(y0-y)*s)
camadas={}
def cam(n):
  if n not in camadas: camadas[n]=Image.new('L',(W,H),0)
  return ImageDraw.Draw(camadas[n])
for e in r.entidades_r10(d):
  if e.propria: continue
  n=t.get(e.nivel,(e.nivel,0))[0]; g=cam(n)
  if e.tipo==1:
    x1,y1,x2,y2=struct.unpack_from('<4d',e.registro,8); g.line([P(x1,y1),P(x2,y2)],fill=255,width=3)
  elif e.tipo==3:
    x,y,rr=struct.unpack_from('<3d',e.registro,8); (a,b)=P(x,y); rp=rr*s+1; g.ellipse([a-rp,b-rp,a+rp,b+rp],outline=255,width=3)
  elif e.tipo==14:
    x,y=struct.unpack_from('<2d',e.registro,10); (a,b)=P(x,y); g.ellipse([a-5,b-5,a+5,b+5],fill=255)
  elif e.tipo==7:
    tt=r.texto_r10(e)
    if tt:
      x,y,h,txt,ang=tt; (a,b)=P(x,y); L=len(txt)*h*0.9*s; hh=h*s; ca,sa=math.cos(math.radians(ang)),math.sin(math.radians(ang))
      cs=[(0,0),(L,0),(L,hh),(0,hh)]
      g.polygon([(a+u*ca-v*sa, b-(u*sa+v*ca)) for u,v in cs],fill=255)
A={n:np.array(c)>0 for n,c in camadas.items()}
cont=sum(a.astype(int) for a in A.values())
for n in sorted(A):
  m=A[n]&(cont==1)
  v=im[m]; v=v[v.max(1)>150]
  c=collections.Counter('%02x%02x%02x'%tuple(x) for x in v)
  print(n, int(m.sum()), c.most_common(4))
