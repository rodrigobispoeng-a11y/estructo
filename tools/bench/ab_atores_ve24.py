"""VE.24 (22/12/2026): troca de combinação e 1º quadro do visualizador de esforços, A/B em blocos no mesmo processo.
A = como antes: atores novos a cada troca; B = VE.24: os atores ficam na cena (`reaproveitar_atores`); C = B e os
pontos à placa como estão, sem o VTK varrer a faixa deles para o deslocamento e a escala (experimento: muda o
arredondamento de até ~0,1 % dos pixels). Uso e LER=/N= como em medir_troca_quadro.py:
  python tools/bench/ab_atores_ve24.py <raiz> <obra.estr> <pavimento> [<pavimento> ...]"""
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


def manter(*_a):
    """A: como antes do VE.24, nenhum ator aproveitado."""
    return ()


def sem_deslocamento(*a, **k):
    """C: os mapeadores dos diagramas sem o deslocamento/escala automático do VTK."""
    atores = ATORES(*a, **k)
    for c in vz.CAMADAS_REAPROVEITADAS:
        for ator in atores.get(c, []):
            ator.GetMapper().SetVBOShiftScaleMethod(0)
    return atores


ATORES, REAPROVEITAR = vz.atores_diagramas, vz.reaproveitar_atores
for pav in PAVS:
    res = {m: ([], [], [], []) for m in "ABC"}
    for m in "ABCABC":                             # em blocos: a troca de modo no meio soltaria os atores de B
        vz.reaproveitar_atores = manter if m == "A" else REAPROVEITAR
        vz.atores_diagramas = sem_deslocamento if m == "C" else ATORES
        j = vz.VisualizadorEsforcos(projeto, ed, chave_do(pav), "My", resolver=resolver, em_segundo_plano=False)
        j.resize(1400, 900)
        j.show()
        fim = time.time() + 1.5
        while time.time() < fim:
            app.processEvents()
        j.vista.desenhar_agora()
        n = j.combinacao.count()
        for r in range(N // 2 + 3):
            t0 = time.perf_counter()
            j.combinacao.setCurrentIndex((1 + r * 5) % n)
            t1 = time.perf_counter()
            j.vista.desenhar_agora()
            t2 = time.perf_counter()
            j.vista.desenhar_agora()
            t3 = time.perf_counter()
            app.processEvents()
            if r >= 3:                           # as 3 primeiras aquecem
                for lst, v in zip(res[m], (t1 - t0, t2 - t1, t3 - t2, t2 - t0)):
                    lst.append(v * 1000)
        j.close()
        app.processEvents()
    for m in "ABC":
        print(pav, m, "troca", p50(res[m][0]), "| 1º quadro", p50(res[m][1]), "| 2º", p50(res[m][2]),
              "| troca + 1º", p50(res[m][3]), flush=True)
os._exit(0)
