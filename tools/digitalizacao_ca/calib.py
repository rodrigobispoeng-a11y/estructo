"""Calibração dos eixos por trechos: linear em log10 entre linhas de grade consecutivas (exata em cada linha de grade),
em vez de uma reta única. Os valores de cada linha vêm do ajuste global arredondado para o valor 'redondo' mais próximo."""
import json, numpy as np
REDONDOS=[0.2,0.25,0.3,0.35,0.4,0.5,0.6,0.7,0.8,0.9,1.0,1.5,2.0,2.5,3.0,3.5,4.0,5.0,6.0,7.0,8.0,9.0,10,15,20,25,30,35,40,50]
def _eixo(pixels, c):
    pts=[]
    for pc in pixels:
        v=10**np.polyval(c,pc); s=min(REDONDOS,key=lambda n:abs(np.log10(n/v)))
        if abs(np.log10(v/s))<0.012: pts.append((pc,np.log10(s)))
    pts.sort(); p=np.array([a for a,_ in pts]); l=np.array([b for _,b in pts])
    if p[0] > p[-1] or (len(p)>1 and np.polyval(c,p[1])<np.polyval(c,p[0])):  # pixel crescente com valor decrescente
        pass
    def f(x):
        # interp por trechos; fora das linhas extremas, extrapola com o trecho da ponta
        esc=np.ndim(x)==0; x=np.atleast_1d(np.asarray(x,float)); r=np.interp(x,p,l)
        lo=x<p[0]; hi=x>p[-1]
        r[lo]=l[0]+(x[lo]-p[0])*(l[1]-l[0])/(p[1]-p[0]); r[hi]=l[-1]+(x[hi]-p[-1])*(l[-1]-l[-2])/(p[-1]-p[-2])
        return float(r[0]) if esc else r
    return f, pts
def eixos(cx, cy, cols, rows):
    fx,px=_eixo(cols,cx); fy,py=_eixo(rows,cy)
    return (lambda x: 10**fx(x)), (lambda y: 10**fy(y)), px, py
