"""TSd do RELGER do TQS × a leitura dos 13 pontos «MT MX» da VGESFS (VI.11c3b, D-2438).

Para cada trecho de torção do RELGER.LST («T O R C A O», Xi–Xf em cm a partir da face do apoio da esquerda) com
Tsd ≥ 0,02 tf·m: o maior |MT|·1,4 dos 13 pontos da VGESFS (entre os eixos efetivos dos apoios, a = mín(t/2; 0,3·h) da
face, 14.6.2.4) lido (1) na poligonal que liga os pontos, entre Xi e Xf, e (2) só nos pontos que caem entre Xi e Xf.
Conta quantos batem com o RELGER na 2.ª casa. Uso: python tools/bench/tsd_torcao_relger.py <pasta da obra TQS> [--lista]
Dados da obra só no material privado.
"""
import re,sys,glob
import numpy as np
def run(pav):
    mt={}; L={}; H={}; apo={}; viga=None; sec=None
    for ln in open(pav+'/VGESFS.LST',encoding='latin-1'):
        m=re.match(r"\s+VIGA =\s+\d+ - (\S+)",ln)
        if m: viga=m.group(1); sec=None; continue
        if 'VAO    COMPRIM' in ln: sec='geo'; continue
        if 'R.APOIO' in ln: sec='apo'; continue
        if 'ESFORCOS PROVENIENTES' in ln: sec=None
        m=re.match(r"MT MX\.VAO=\s*(\d+)\s+(.*)",ln)
        if m: mt[(viga,int(m.group(1)))]=np.array([abs(float(x)) for x in m.group(2).split()])*1.4; continue
        p=ln.split()
        if sec=='geo' and len(p)>=10 and p[0].isdigit(): L[(viga,int(p[0]))]=float(p[1]); H[(viga,int(p[0]))]=float(p[3])
        if sec=='apo' and len(p)>=5 and p[0].isdigit(): apo[(viga,int(p[0]))]=float(p[3])
    viga=None; out=[]; prevT=False
    for ln in open(pav+'/RELGER.LST',encoding='latin-1'):
        m=re.match(r"Viga=\s*\d+\s+(\S+)",ln)
        if m: viga=m.group(1)
        m=re.match(r"Vao=\s*(\d+)",ln)
        if m: vao=int(m.group(1))
        if ln.startswith('T O R C A O'): prevT=True; continue
        if ln.startswith('CISALH') or ln.startswith('---') or not ln.strip(): 
            if not ln.strip(): continue
            prevT=False
        m=re.match(r"\[tf,cm\]\s+([\d.]+)-\s*([\d.]+)\.\s+([\d.]+)\s+([\d.]+)",ln)
        if m and prevT:
            k=(viga,vao)
            if k not in mt or k not in L: continue
            xi,xf,tsd=float(m.group(1))/100,float(m.group(2))/100,float(m.group(3))
            h=H[k]; ta=apo.get((viga,vao),0); tb=apo.get((viga,vao+1),0)
            ea=min(ta/2,0.3*h); eb=min(tb/2,0.3*h)
            xs=np.linspace(0,L[k],13)
            fa=ea; 
            s=np.linspace(fa+xi,fa+xf,400)
            val=np.interp(s,xs,mt[k]).max()
            pts=mt[k][(xs>=fa+xi-1e-6)&(xs<=fa+xf+1e-6)]
            out.append((pav.split('/')[-2],viga,vao,xi,xf,tsd,round(val,3),round(pts.max() if len(pts) else 0,3)))
    return out
tot=ok=okp=0
for pav in sorted(p for p in glob.glob(sys.argv[1]+'/*/VIGAS') if __import__('os').path.exists(p+'/VGESFS.LST')):
    for r in run(pav):
        if r[5]<0.02: continue
        tot+=1; ok+=abs(round(r[6]+1e-9,2)-r[5])<0.011; okp+=abs(round(r[7]+1e-9,2)-r[5])<0.011
        if '--lista' in sys.argv: print(r)
print('trechos', tot, 'poligonal', ok, 'só nos pontos', okp)
