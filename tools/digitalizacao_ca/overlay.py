"""Curvas de nível da grade digitalizada (vermelho tracejado) sobre a figura da norma, para conferência (D-472)."""
import json, numpy as np, matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
from PIL import Image
from scipy.interpolate import RegularGridInterpolator
import calib
t=json.load(open('tabelas.json'))
G4=json.load(open('f4_grid.json'))
cfg={'f4':('fig-040.png',[float(np.mean(p)) for p in G4['cols']],[float(np.mean(p)) for p in G4['rows']],(460,1460,300,1790),np.arange(0.7,2.25,0.1)),
     'f5':('fig-041.png',[578,615,656,707,766,844,954,984,1017,1054,1094,1146,1205,1282,1333,1392],
           [1341,1389,1448,1525,1577,1636,1713,1817,1846,1883,1920,1957,2005],(540,1430,1290,2040),np.arange(0.7,1.65,0.1))}
for f,(img,cols,rows,crop,niveis) in cfg.items():
    c=json.load(open(f+'_comps.json'))
    _,_,px,py=calib.eixos(c['cx'],c['cy'],cols,rows)
    gx,gy=np.array(t[f]['log_l1_l2']),np.array(t[f]['log_h_l1'])
    it=RegularGridInterpolator((gx,gy),np.array(t[f]['ca']))
    lx=np.linspace(gx[0],gx[-1],600); ly=np.linspace(gy[0],gy[-1],600)
    LX,LY=np.meshgrid(lx,ly); Z=it(np.stack([LX.ravel(),LY.ravel()],1)).reshape(LX.shape)
    inv=lambda pts,v: np.interp(v,[b for a,b in sorted(pts,key=lambda q:q[1])],[a for a,b in sorted(pts,key=lambda q:q[1])])
    PX=inv(px,LX); PY=inv(py,LY)
    im=np.array(Image.open(img).convert('L'))
    x0,x1,y0,y1=crop
    fig=plt.figure(figsize=((x1-x0)/150,(y1-y0)/150),dpi=150); ax=fig.add_axes([0,0,1,1])
    ax.imshow(im[y0:y1,x0:x1],cmap='gray',extent=(x0,x1,y1,y0))
    cs=ax.contour(PX,PY,Z,levels=niveis,colors='red',linewidths=0.9,linestyles='--')
    ax.clabel(cs,fmt='%.1f',fontsize=7,colors='red')
    ax.set_xlim(x0,x1); ax.set_ylim(y1,y0); ax.axis('off')
    fig.savefig(f+'_overlay.png'); print(f)
