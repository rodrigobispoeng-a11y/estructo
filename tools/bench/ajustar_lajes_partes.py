"""Partes do `ajustar_lajes` (frente B, 20/12/2026): tempo de cada função chamada dentro dele ao apagar (ou mover)
uma viga, sem a tela. Python puro, gc desligado, n repetições.
Uso: ajustar_lajes_partes.py <obra.estr> <pavimento> [n] [viga] [apagar|mover]"""
import sys, time, gc, os, statistics
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from estructo.modelo import arquivo, comandos as cm, contorno_lajes as cl
import estructo.planta as planta

ARQ, PAV = sys.argv[1:3]
N = int(sys.argv[3]) if len(sys.argv) > 3 else 20
NOME = sys.argv[4] if len(sys.argv) > 4 and sys.argv[4] != "-" else None
ACAO = sys.argv[5] if len(sys.argv) > 5 else "apagar"
projeto = arquivo.abrir(ARQ)
ed = projeto.edificios[0]
pav = next(p for p in ed.pavimentos if p.nome == PAV)
viga = next(v for v in pav.vigas if v.nome == NOME) if NOME else pav.vigas[len(pav.vigas) // 2]
T, C = {}, {}
def cron(dono, nome):
    orig = getattr(dono, nome)
    def f(*a, **k):
        t = time.perf_counter()
        try:
            return orig(*a, **k)
        finally:
            T[nome] = T.get(nome, 0.0) + (time.perf_counter() - t) * 1000
            C[nome] = C.get(nome, 0) + 1
    setattr(dono, nome, f)
for nome in ("secoes_dos_pilares", "eixos_dos_paineis", "_faixas_laterais", "_estado_depois", "_perto_do_que_mudou",
             "contorno_coberto", "_perdeu_apoio", "_dividir_lajes_cruzadas", "posicao_do_titulo", "_eixos_perto", "_lado_coberto",
             "apoio_por_lado", "_triagem_guardada", "comprimento_apoiado"):
    if hasattr(cl, nome):
        cron(cl, nome)
cron(planta, "paineis")
R = {}
gc.disable()
for i in range(N + 2):
    T.clear(); C.clear()
    dif = cm.mover(ed, [viga.id], 0.0, 0.05) if ACAO == "mover" else cm.apagar(ed, [viga.id], propagar=True)
    t = time.perf_counter()
    cl.ajustar_lajes(ed, dif)
    tot = (time.perf_counter() - t) * 1000
    if i >= 2:
        R.setdefault("ajustar_lajes", []).append(tot)
        for k, v in T.items():
            R.setdefault(k, []).append(v)
print(f"{PAV} {viga.nome} {ACAO} n={N}")
for k, v in R.items():
    print(f"  {k:28s} P50 {statistics.median(v):7.2f} ms  ({C.get(k, '')}×)")
