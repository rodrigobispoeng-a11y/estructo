"""VE.23 (22/12/2026): troca de combinação e 1º quadro do visualizador de esforços, A/B alternado no mesmo processo
(a nuvem oscila ±3 ms entre rodadas). A = como antes: soma das parcelas em numpy e atores velhos soltos na troca;
B = VE.23: soma pelo núcleo compilado e atores soltos depois do quadro. A coluna «depois» é o que roda depois do
1º quadro (em B, soltar os atores). Uso e LER=/GUARDAR=/N= como em medir_troca_quadro.py:
  python tools/bench/ab_troca_ve23.py <raiz> <obra.estr> <pavimento> [<pavimento> ...]"""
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



from estructo.analitico import visualizador_esforcos as ve
SOMA = list(ve._NUCLEO_SOMA) or [ve._nucleo_soma()]
for pav in PAVS:
    j = vz.VisualizadorEsforcos(projeto, ed, chave_do(pav), "My", resolver=resolver, em_segundo_plano=False)
    j.resize(1400, 900)
    j.show()
    fim = time.time() + 2
    while time.time() < fim:
        app.processEvents()
    j.vista.desenhar_agora()
    n = j.combinacao.count()
    res = {m: ([], [], []) for m in "AB"}
    for r in range(2 * (N + 3)):
        m = "AB"[r % 2]
        ve._NUCLEO_SOMA[:] = [None] if m == "A" else SOMA
        i = (1 + (r // 2) * 5 + (r % 2) * 2) % n
        t0 = time.perf_counter()
        j.combinacao.setCurrentIndex(i)
        if m == "A":
            j._soltar_descartados()
        t1 = time.perf_counter()
        j.vista.desenhar_agora()
        t2 = time.perf_counter()
        app.processEvents()
        t3 = time.perf_counter()
        if r >= 6:
            for lst, v in zip(res[m], (t1 - t0, t2 - t1, t3 - t2)):
                lst.append(v * 1000)
    for m in "AB":
        print(pav, m, "troca", p50(res[m][0]), "| 1º quadro", p50(res[m][1]), "| depois", p50(res[m][2]), flush=True)
    j.close()
    app.processEvents()
os._exit(0)
