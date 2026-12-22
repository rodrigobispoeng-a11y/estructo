"""VE.28 (22/12/2026): troca de combinação e 1º quadro do visualizador de esforços, A/B em blocos no mesmo processo.
A = os atores dos diagramas refeitos a cada combinação (como antes); B = VE.28 (`DadosNaPlaca`: os mesmos atores, com os
pontos e as cores mandados aos buffers que já estão na placa). Todos os casos são visitados antes da medida (sem o pico
da 1ª visita, VE.27). ALVO=rotulos (VE.29): A = os valores pelo posicionador de rótulos do VTK, B = num desenho só, os
dois com os dados na placa. GR=D (padrão My): a grandeza.
LER=<arq.pk> (o de medir_troca_quadro.py), N= trocas por modo (padrão 45), JAN=1400x900:
  python tools/bench/ab_dados_na_placa.py <raiz> <obra.estr> <pavimento> [<pavimento> ...]"""
import os
import pickle
import sys
import time

RAIZ, ARQ, PAVS = sys.argv[1], sys.argv[2], sys.argv[3:]
N = int(os.environ.get("N", "45"))
ALVO, GRANDEZA = os.environ.get("ALVO", "placa"), os.environ.get("GR", "My")
LARGURA, ALTURA = map(int, os.environ.get("JAN", "1400x900").split("x"))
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
        guardados[chave] = vz.resolver_modelo(projeto, ed, chave)
    return guardados[chave]


MODO = "B"
FAZER = vz.atores_diagramas


def atores_no_modo(*a, na_placa=None, **k):
    if ALVO == "rotulos":
        if MODO == "A":
            k["dpi"] = None
        return FAZER(*a, na_placa=na_placa, **k)
    if MODO == "A" and na_placa is not None:
        na_placa.esquecer()
    return FAZER(*a, na_placa=na_placa if MODO == "B" else None, **k)


vz.atores_diagramas = atores_no_modo


def mediana(xs):
    xs = sorted(xs)
    return f"{xs[len(xs) // 2]:.1f} (máx {xs[-1]:.0f})"


for pav in PAVS:
    j = vz.VisualizadorEsforcos(projeto, ed, chave_do(pav), GRANDEZA, resolver=resolver, em_segundo_plano=False)
    j.resize(LARGURA, ALTURA)
    j.show()
    fim = time.time() + 1.5
    while time.time() < fim:
        app.processEvents()
    n = j.combinacao.count()
    for i in range(n):
        j.combinacao.setCurrentIndex(i)
    res = {m: ([], [], [], [], []) for m in "AB"}
    for bloco in range(6):
        MODO = "AB"[bloco % 2]
        for r in range(N // 3 + 3):
            t0 = time.perf_counter()
            j.combinacao.setCurrentIndex((1 + r * 5 + bloco) % n)
            t1 = time.perf_counter()
            j.vista.desenhar_agora()
            t2 = time.perf_counter()
            j.vista.desenhar_agora()
            t3 = time.perf_counter()
            app.processEvents()
            t4 = time.perf_counter()
            if r >= 3:                           # as 3 primeiras de cada bloco aquecem
                for lst, v in zip(res[MODO], (t1 - t0, t2 - t1, t3 - t2, t4 - t3, t2 - t0)):
                    lst.append(v * 1000)
    for m in "AB":
        print(pav, m, "| ".join(f"{nome} {mediana(v)} " for nome, v in
                                zip(("troca", "1º quadro", "2º", "depois", "troca + 1º"), res[m])), flush=True)
    j.close()
    app.processEvents()
os._exit(0)
