import json, numpy as np, matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
from PIL import Image
from scipy.interpolate import RegularGridInterpolator
t=json.load(open('tabelas.json'))
XG=[0.25,0.3,0.4,0.5,0.6,0.7,0.8,0.9,1.0,1.5,2.0,2.5,3.0,3.5,4.0]
cfg={'f4':('fig-040.png',[0.5,0.6,0.7,0.8,0.9,1.0,1.5,2.0,2.5,3.0,4.0,5.0,6.0,7.0,8.0,9.0,10,15,20,25,30,35,40],(460,1460,300,1790),np.arange(0.7,2.25,0.1)),
     'f5':('fig-041.png',[0.5,0.6,0.7,0.8,0.9,1.0,1.5,2.0,2.5,3.0,4.0,5.0,6.0],(540,1430,1290,2040),np.arange(0.7,1.65,0.1))}
for f,(img,YG,crop,niveis) in cfg.items():
    c=json.load(open(f+'_comps.json')); cx,cy=c['cx'],c['cy']
    it=RegularGridInterpolator((np.log10(XG),np.log10(YG)),np.array(t[f]))
    lx=np.linspace(np.log10(0.25),np.log10(4),300); ly=np.linspace(np.log10(YG[0]),np.log10(YG[-1]),300)
    LX,LY=np.meshgrid(lx,ly); Z=it(np.stack([LX.ravel(),LY.ravel()],1)).reshape(LX.shape)
    PX=(LX-cx[1])/cx[0]; PY=(LY-cy[1])/cy[0]
    im=np.array(Image.open(img).convert('L'))
    x0,x1,y0,y1=crop
    fig=plt.figure(figsize=((x1-x0)/150,(y1-y0)/150),dpi=150); ax=fig.add_axes([0,0,1,1])
    ax.imshow(im[y0:y1,x0:x1],cmap='gray',extent=(x0,x1,y1,y0))
    cs=ax.contour(PX,PY,Z,levels=niveis,colors='red',linewidths=1.2,linestyles='--')
    ax.clabel(cs,fmt='%.1f',fontsize=7,colors='red')
    ax.set_xlim(x0,x1); ax.set_ylim(y1,y0); ax.axis('off')
    fig.savefig(f+'_overlay.png'); print(f)
