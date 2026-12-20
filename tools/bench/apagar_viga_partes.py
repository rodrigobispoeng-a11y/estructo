"""Apagar (e mover) viga no domínio, parte a parte, sem a tela (frente B, 20/12/2026): o tempo de cada etapa do comando
(planejar, `ajustar_lajes`, `Historico.executar` e, dentro dele, as cópias do J.22 e o `aplicar`) e quantas vezes cada
nervurada é copiada. Python puro, gc desligado, n repetições com desfazer.
Uso: apagar_viga_partes.py <obra.estr> <pavimento> [n] [viga] [apagar|mover]"""
import sys, time, gc, os, copy, statistics
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from estructo.modelo import arquivo, comandos as cm, elementos as el
from estructo.modelo.contorno_lajes import ajustar_lajes

ARQ, PAV = sys.argv[1:3]
N = int(sys.argv[3]) if len(sys.argv) > 3 else 20
NOME = sys.argv[4] if len(sys.argv) > 4 and sys.argv[4] != "-" else None
ACAO = sys.argv[5] if len(sys.argv) > 5 else "apagar"
projeto = arquivo.abrir(ARQ)
ed = projeto.edificios[0]
pav = next(p for p in ed.pavimentos if p.nome == PAV)
viga = next(v for v in pav.vigas if v.nome == NOME) if NOME else pav.vigas[len(pav.vigas) // 2]
hist = cm.Historico(projeto); hist.conferir_depois = True
T = {}
def cron(dono, nome, rot):
    orig = getattr(dono, nome)
    def f(*a, **k):
        t = time.perf_counter()
        try:
            return orig(*a, **k)
        finally:
            T[rot] = T.get(rot, 0.0) + (time.perf_counter() - t) * 1000
    setattr(dono, nome, f)
CONT = {"nervura": 0}
_cn = el._copia_da_nervura
def _cn2(self, memo):
    CONT["nervura"] += 1
    return _cn(self, memo)
for c in vars(el).values():
    if isinstance(c, type) and getattr(c, "__deepcopy__", None) is _cn:
        c.__deepcopy__ = _cn2
cron(cm, "_estado", "  _estado (J.22)")
cron(cm, "aplicar", "  aplicar")
cron(cm, "_erros_dos_elementos", "  _erros_dos_elementos")
cron(cm, "_instantaneo", "  _instantaneo")
R = {}
gc.disable()
for i in range(N + 2):
    T.clear(); CONT["nervura"] = 0
    t0 = time.perf_counter()
    if ACAO == "mover":
        dif = cm.mover(ed, [viga.id], 0.0, 0.05) if hasattr(cm, "mover") else None
    else:
        dif = cm.apagar(ed, [viga.id], propagar=True)
    t1 = time.perf_counter(); n_plan = CONT["nervura"]
    dif = ajustar_lajes(ed, dif)
    t2 = time.perf_counter(); n_aj = CONT["nervura"]
    hist.executar(dif)
    t3 = time.perf_counter()
    hist.desfazer()
    if i >= 2:
        for k, v in (("planejar", t1 - t0), ("ajustar_lajes", t2 - t1), ("executar", t3 - t2), ("total", t3 - t0)):
            R.setdefault(k, []).append(v * 1000)
        for k, v in T.items():
            R.setdefault(k, []).append(v)
        R.setdefault("cópias de nervura (planejar/ajustar/total)", []).append((n_plan, n_aj - n_plan, CONT["nervura"]))
print(f"{PAV} {viga.nome} {ACAO} n={N}")
for k, v in R.items():
    if isinstance(v[0], tuple):
        print(f"  {k}: {v[0]}")
    else:
        print(f"  {k:28s} P50 {statistics.median(v):7.2f} ms")
