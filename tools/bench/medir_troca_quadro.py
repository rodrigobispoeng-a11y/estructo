"""VE (22/12/2026): troca de combinação e 1º quadro no visualizador de esforços, na máquina do usuário (placa real).
Para cada pavimento: relógio da troca (`setCurrentIndex`; o `process_time` do Windows anda em degraus de 15,6 ms), relógio do 1º quadro depois dela (o VTK remonta os buffers dos
diagramas) e do 2º quadro (a mesma cena, sem remontar): 1º − 2º ≈ o custo da remontagem. P50, mín. e máx. de N trocas
(padrão 30). O modelo é resolvido na hora (vários minutos na obra grande) ou lido de LER=<arq.pk>; GUARDAR=<arq.pk>
grava os resolvidos para as rodadas seguintes. GRANDEZA= escolhe o resultado (padrão My); DETALHE=1 lista cada troca
com a combinação (VE.27: acha o pico da 1ª visita a um caso). Rodar com o venv do app, na raiz de um worktree:
  python tools/bench/medir_troca_quadro.py <raiz> <obra.estr> <pavimento> [<pavimento> ...]"""
import os
import pickle
import sys
import time

RAIZ, ARQ, PAVS = sys.argv[1], sys.argv[2], sys.argv[3:]
N = int(os.environ.get("N", "30"))
sys.path.insert(0, RAIZ)
os.chdir(RAIZ)
os.environ.setdefault("ESTRUCTO_SEM_VIGIA", "1")
os.environ.setdefault("ESTRUCTO_PREPARO_FOLHAS", "0")
from PySide6.QtWidgets import QApplication  # noqa: E402

app = QApplication([])
from estructo_ui.tema.qt import aplicar_tema  # noqa: E402

aplicar_tema(app, "claro")
from estructo_ui import coleta_lixo, prioridade_tela  # noqa: E402

coleta_lixo.instalar(app)
prioridade_tela.instalar()
from estructo.analitico import vista as va  # noqa: E402
from estructo.modelo import arquivo  # noqa: E402
from estructo_ui.janelas import visualizador_esforcos as vz  # noqa: E402

projeto = arquivo.abrir(ARQ)
ed = projeto.edificios[0]
coleta_lixo.congelar_projetos()
coleta_lixo.congelar_projeto(projeto)
guardados = {}
if os.environ.get("LER"):
    with open(os.environ["LER"], "rb") as f:
        guardados = pickle.load(f)


def chave_do(pav):
    return next(c for _r, c in va.modelos_do_edificio(ed) if c and not va.chave_da_grelha(c)[1]
                and next(p for p in ed.pavimentos if p.id == va.chave_da_grelha(c)[0]).nome == pav)


def resolver(_p, _e, chave):
    if chave not in guardados:
        t = time.perf_counter()
        guardados[chave] = vz.resolver_modelo(projeto, ed, chave)
        print("resolvido em", round(time.perf_counter() - t, 1), "s", flush=True)
    return guardados[chave]


def p50(xs):
    xs = sorted(xs)
    return f"P50 {xs[len(xs) // 2]:.1f} mín {xs[0]:.1f} máx {xs[-1]:.1f}"


for pav in PAVS:
    j = vz.VisualizadorEsforcos(projeto, ed, chave_do(pav), os.environ.get("GRANDEZA", "My"), resolver=resolver,
                                em_segundo_plano=False)
    j.resize(1400, 900)
    j.show()
    fim = time.time() + 2
    while time.time() < fim:
        app.processEvents()
    j.vista.desenhar_agora()
    n = j.combinacao.count()
    idx = [(1 + k * 5) % n for k in range(N + 3)]
    troca, q1, q2 = [], [], []
    for r, i in enumerate(idx):
        t0 = time.perf_counter()
        j.combinacao.setCurrentIndex(i)
        t1 = w1 = time.perf_counter()
        j.vista.desenhar_agora()
        w2 = time.perf_counter()
        j.vista.desenhar_agora()
        w3 = time.perf_counter()
        app.processEvents()
        if r >= 3:                                   # as 3 primeiras aquecem
            troca.append((t1 - t0) * 1000)
            q1.append((w2 - w1) * 1000)
            q2.append((w3 - w2) * 1000)
            if os.environ.get("DETALHE"):
                print(f"  {j.combinacao.itemText(i)}: {troca[-1]:.1f} | {q1[-1]:.1f} | {q2[-1]:.1f} ms")
    print(f"{pav}: troca {p50(troca)} | 1º quadro {p50(q1)} | 2º quadro {p50(q2)} ms", flush=True)
    j.close()
    app.processEvents()
if os.environ.get("GUARDAR"):
    with open(os.environ["GUARDAR"], "wb") as f:
        pickle.dump(guardados, f)
os._exit(0)
