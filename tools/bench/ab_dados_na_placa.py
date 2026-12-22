"""VE.28 (22/12/2026), protótipo: A = main; B = cores RGBA; C = B e os dados novos nos buffers já na placa, sem o VTK
refazer os índices das linhas. Uso: LER=<arq.pk> N=24 JAN=1400x900 python ab_dados_na_placa.py <raiz> <obra.estr> <pavimento>"""
import os, pickle, sys, time
RAIZ, ARQ, PAVS = sys.argv[1], sys.argv[2], sys.argv[3:]
N=int(os.environ.get("N","20")); W,H=map(int,os.environ.get("JAN","1400x900").split("x"))
sys.path.insert(0,RAIZ); os.chdir(RAIZ)
os.environ["ESTRUCTO_SEM_VIGIA"]="1"; os.environ["ESTRUCTO_PREPARO_FOLHAS"]="0"
from PySide6.QtWidgets import QApplication
app=QApplication([])
from estructo_ui.tema.qt import aplicar_tema
aplicar_tema(app,"claro")
from estructo_ui import coleta_lixo, prioridade_tela
coleta_lixo.instalar(app); prioridade_tela.instalar()
from estructo.analitico import vista as va
from estructo.modelo import arquivo
from estructo_ui.janelas import visualizador_esforcos as vz
projeto=arquivo.abrir(ARQ); ed=projeto.edificios[0]
coleta_lixo.congelar_projetos(); coleta_lixo.congelar_projeto(projeto)
G=pickle.load(open(os.environ["LER"],"rb"))
def chave_do(pav):
    return next(c for _r,c in va.modelos_do_edificio(ed) if c and not va.chave_da_grelha(c)[1]
        and next(p for p in ed.pavimentos if p.id==va.chave_da_grelha(c)[0]).nome==pav)
def resolver(_p,_e,c):
    if c not in G: G[c]=vz.resolver_modelo(projeto,ed,c)
    return G[c]
MODO="A"; ORIG=vz.atores_diagramas; GUARD={}
CAM=("cheio","linha","eixo","eixo_laje","hachura")

import numpy as np
from vtkmodules.util.numpy_support import numpy_to_vtk, vtk_to_numpy
EXTRA=[0.0]
def rgba(at):
    feitos={}
    for c in CAM:
        if c not in at: continue
        pd=at[c][0].GetMapper().GetInput().GetPointData(); s=pd.GetScalars()
        k=s.GetVoidPointer(0) if False else id(vtk_to_numpy(s).base) ; k=s.__this__
        if k not in feitos:
            v=vtk_to_numpy(s); q=np.full((len(v),4),255,np.uint8); q[:,:3]=v; feitos[k]=numpy_to_vtk(q,deep=False)
        pd.SetScalars(feitos[k])
    return at
def novo(*a,**k):
    at=ORIG(*a,**k)
    if MODO=="A": return at
    t=time.perf_counter(); rgba(at)
    if MODO=="C":
        sig=tuple(c for c in CAM if c in at)
        g=GUARD.get("x")
        def arrs(at):
            d={}
            for c in sig:
                p=at[c][0].GetMapper().GetInput()
                for x in (p.GetPoints().GetData(), p.GetPointData().GetScalars()): d.setdefault(x.__this__,x)
            return list(d.values())
        nv=arrs(at)
        if g is not None and g[0]==sig and len(g[1])==len(nv):
            for v,n in zip(g[1],nv): vtk_to_numpy(v)[:]=vtk_to_numpy(n)
            EXTRA[0]+=time.perf_counter()-t
            rw=j.vista.renderer.ren.GetRenderWindow(); rw.MakeCurrent(); cache=rw.GetVBOCache()
            for v in g[1]:
                b=cache.GetVBO(v, 10 if v.GetNumberOfComponents()==3 else 3); b.UploadDataArray(v); b.UnRegister(cache)
            for c in sig: at[c]=g[2][c]
            return at
        GUARD["x"]=(sig,nv,{c:at[c] for c in sig})
    EXTRA[0]+=time.perf_counter()-t
    return at
vz.atores_diagramas=novo
def p50(x): x=sorted(x); return f"{x[len(x)//2]:6.1f}"
_rm=vz.VisualizadorEsforcos._desenhar_diagramas
def des(self):
    if MODO=="C" and "x" in GUARD:
        man={a.__this__ for l in GUARD["x"][2].values() for a in l}
        ren=self.vista.renderer.ren
        self._atores={k:[a for a in l if a.__this__ not in man] for k,l in self._atores.items()}
    return _rm(self)
vz.VisualizadorEsforcos._desenhar_diagramas=des
for pav in PAVS:
    j=vz.VisualizadorEsforcos(projeto,ed,chave_do(pav),"My",resolver=resolver,em_segundo_plano=False)
    j.resize(W,H); j.show()
    fim=time.time()+1.5
    while time.time()<fim: app.processEvents()
    n=j.combinacao.count(); R={"A":[],"B":[],"C":[]}
    for i in range(n): j.combinacao.setCurrentIndex(i)      # 1a visita de cada caso fora da medida
    for bloco in range(9):
        MODO="ABC"[bloco%3]; (GUARD.clear(), j._desenhar_diagramas_limpa() if hasattr(j,'_desenhar_diagramas_limpa') else None)
        for r in range(N//3+3):
            EXTRA[0]=0; t0=time.perf_counter(); j.combinacao.setCurrentIndex((1+r*5+bloco)%n)
            t1=time.perf_counter(); ex=EXTRA[0]; j.vista.desenhar_agora(); t2=time.perf_counter(); j.vista.desenhar_agora()
            t3=time.perf_counter(); app.processEvents(); t4=time.perf_counter()
            if r>=3: R[MODO].append([1000*x for x in (t1-t0-ex,t2-t1,t3-t2,t4-t3,t2-t0-ex)])
    for m in "ABC": print(pav,m,"troca %s | 1o %s | 2o %s | depois %s | troca+1o %s"%tuple(p50(c) for c in zip(*R[m])),flush=True)
    j.close(); app.processEvents()
os._exit(0)
