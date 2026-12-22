"""VE.26 (22/12/2026): tempo por LINHA da troca de combinação no visualizador de esforços (as funções vetoriais têm poucas
linhas e muitas contas: o relógio por linha pesa pouco e mostra onde a memória nova custa, o que o cProfile não vê).
Imprime a troca sem o relógio (P50) e, com ele, as linhas mais caras (P50 por troca). LER= e N= como em
medir_troca_quadro.py:
  python tools/bench/linhas_troca_visualizador.py <raiz> <obra.estr> <pavimento> [quantas=40]"""
import os
import pickle
import sys
import time

RAIZ, ARQ, PAV = sys.argv[1:4]
QUANTAS = int(sys.argv[4]) if len(sys.argv) > 4 else 40
N = int(os.environ.get("N", "25"))
sys.path.insert(0, RAIZ)
os.chdir(RAIZ)
os.environ.setdefault("ESTRUCTO_SEM_VIGIA", "1")
os.environ.setdefault("ESTRUCTO_PREPARO_FOLHAS", "0")
from PySide6.QtWidgets import QApplication  # noqa: E402

app = QApplication([])
from estructo_ui import coleta_lixo, prioridade_tela  # noqa: E402

coleta_lixo.instalar(app)
prioridade_tela.instalar()
from estructo.analitico import vista as va  # noqa: E402
from estructo.analitico import visualizador_esforcos as ve  # noqa: E402
from estructo.modelo import arquivo  # noqa: E402
from estructo_ui.janelas import visualizador_esforcos as vz  # noqa: E402

projeto = arquivo.abrir(ARQ)
ed = projeto.edificios[0]
coleta_lixo.congelar_projetos()
coleta_lixo.congelar_projeto(projeto)
with open(os.environ["LER"], "rb") as f:
    guardados = pickle.load(f)
chave = next(c for _r, c in va.modelos_do_edificio(ed) if c and not va.chave_da_grelha(c)[1]
             and next(p for p in ed.pavimentos if p.id == va.chave_da_grelha(c)[0]).nome == PAV)
j = vz.VisualizadorEsforcos(projeto, ed, chave, "My", resolver=lambda _p, _e, c: guardados[c], em_segundo_plano=False)
j.resize(1400, 900)
j.show()
app.processEvents()
j.vista.desenhar_agora()
n = j.combinacao.count()
SEGUIR = {f.__code__ for f in (ve.cena, ve._Avaliador.componentes, ve._Avaliador.fila, ve._Avaliador.estrutura,
                               ve.cores_tqs, vz.atores_diagramas, vz.barra_de_legenda, vz.tabela_de_cores,
                               vz.VisualizadorEsforcos.redesenhar, vz.VisualizadorEsforcos._desenhar_diagramas,
                               vz.VistaEsforcos.desenhar)}
SEGUIR |= {c for f in list(SEGUIR) for c in f.co_consts if hasattr(c, "co_code")}
soma: dict = {}
agora = time.perf_counter


def rastro(quadro, evento, _arg):
    if quadro.f_code not in SEGUIR:
        return None
    estado = [quadro.f_lineno, agora()]
    nome = quadro.f_code.co_name

    def linha(q, ev, _a):
        t = agora()
        k = (nome, estado[0])
        soma[k] = soma.get(k, 0.0) + t - estado[1]
        estado[0] = q.f_lineno
        estado[1] = agora()
        return linha
    return linha


sem, com, por_linha = [], [], []
for r in range(2 * (N + 3)):
    rel = r % 2 == 1
    soma.clear()
    if rel:
        sys.settrace(rastro)
    t0 = agora()
    j.combinacao.setCurrentIndex((1 + r * 5) % n)
    t1 = agora()
    sys.settrace(None)
    j.vista.desenhar_agora()
    app.processEvents()
    if r >= 6:
        (com if rel else sem).append((t1 - t0) * 1000)
        if rel:
            por_linha.append(dict(soma))


def p50(xs):
    return sorted(xs)[len(xs) // 2]


print(f"{PAV}: troca P50 sem o relógio {p50(sem):.1f} ms, com ele {p50(com):.1f} ms")
import linecache  # noqa: E402
arq = {c.co_name: c.co_filename for c in SEGUIR}
linhas = sorted(((p50([d.get(k, 0.0) * 1000 for d in por_linha]), k) for k in {k for d in por_linha for k in d}),
                reverse=True)[:QUANTAS]
for ms, (nome, li) in linhas:
    print(f"{ms:7.2f} ms  {nome}:{li}  {linecache.getline(arq[nome], li).strip()[:110]}")
sys.stdout.flush()
os._exit(0)
