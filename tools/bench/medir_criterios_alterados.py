"""Central de critérios aberta no filtro «Alterados do padrão» (frente JA, JA.28, 20/12/2026): no notebook, com a obra
importada (centenas de sobrescritas vindas dos critérios do TQS), a abertura levava ~0,7 s, mesmo depois do JA.18 e do
JA.26. Este roteiro põe sobrescritas sintéticas em N critérios do projeto (valores válidos diferentes do padrão, em escopo escritório
e, a cada 4ª, também no 1º edifício) e mede a janela solta, construtor e 1ª pintura, em processo novo.

Uso: xvfb-run -a python tools/bench/medir_criterios_alterados.py <raiz> <obra.estr> [n_criterios=300] [vezes=7]
Variáveis: SO_EDIFICIO=1 põe só valores no 1º edifício (como a OBRA-7 do notebook); PAVS=1 põe também, a cada 3º critério, um valor em cada pavimento (como na obra importada); PERFIL=1 grava um cProfile da última abertura (cumulativo, 35 linhas); FILTRO=todos abre sem o filtro."""
import cProfile, os, pstats, statistics, sys, time
RAIZ, ARQ = sys.argv[1:3]
N = int(sys.argv[3]) if len(sys.argv) > 3 else 300
VEZES = int(sys.argv[4]) if len(sys.argv) > 4 else 7
PAVS = os.environ.get("PAVS") == "1"
SO_EDIFICIO = os.environ.get("SO_EDIFICIO") == "1"
sys.path.insert(0, RAIZ); os.chdir(RAIZ)
os.environ.setdefault("ESTRUCTO_SEM_VIGIA", "1")
from PySide6.QtCore import QEvent
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from estructo_ui.tema.qt import aplicar_tema
aplicar_tema(app, "claro")
from estructo_ui import coleta_lixo
coleta_lixo.instalar(app)
from estructo import criterios as cr
from estructo.modelo import Criterio, arquivo
from estructo_ui.janelas.criterios import JanelaCriterios


def valor_diferente(d):
    """Um valor válido diferente do padrão (ou None se o critério não aceita outro)."""
    if d.tipo == "número":
        for v in (d.padrao * 1.1 if d.padrao else d.minimo, (d.minimo + d.maximo) / 2, d.maximo, d.minimo):
            if v != d.padrao and d.valido(v):
                return v
        return None
    if d.tipo == "sim/não":
        return not d.padrao
    if d.tipo == "escolha":
        return next((o for o in d.opcoes if o != d.padrao), None)
    return None


def sobrescritas(projeto, n):
    saida = []
    ed = projeto.edificios[0].id if projeto.edificios else ""
    for i, d in enumerate(d for d in cr.CATALOGO if valor_diferente(d) is not None):
        if i >= n:
            break
        if SO_EDIFICIO:                                           # JA.30: como a obra importada (15, só edifício)
            if ed and "edifício" in d.escopos:
                saida.append(Criterio(d.chave, valor_diferente(d), "edifício", ed))
            continue
        saida.append(Criterio(d.chave, valor_diferente(d), "escritório", ""))
        if ed and i % 4 == 0 and "edifício" in d.escopos:
            saida.append(Criterio(d.chave, valor_diferente(d), "edifício", ed))
        if PAVS and i % 3 == 0 and "pavimento" in d.escopos:     # obra importada: valores por pavimento
            saida += [Criterio(d.chave, valor_diferente(d), "pavimento", p.id)
                      for e in projeto.edificios for p in e.pavimentos]
    return saida


if __name__ == "__main__":
    projeto = arquivo.abrir(ARQ)
    projeto.criterios = sobrescritas(projeto, N)
    coleta_lixo.congelar_projetos()
    so_alterados = os.environ.get("FILTRO", "alterados") == "alterados"
    tempos, construtores = [], []
    perfil = cProfile.Profile() if os.environ.get("PERFIL") else None
    for vez in range(VEZES):
        ultima = vez == VEZES - 1
        if perfil and ultima:
            perfil.enable()
        t0 = time.perf_counter()
        janela = JanelaCriterios(projeto, so_alterados=so_alterados)
        t1 = time.perf_counter()
        janela.show()
        app.processEvents()
        t2 = time.perf_counter()
        if perfil and ultima:
            perfil.disable()
        construtores.append((t1 - t0) * 1000)
        tempos.append((t2 - t0) * 1000)
        janela.close()
        janela.deleteLater()
        app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        app.processEvents()
    print(f"{len(projeto.criterios)} sobrescritas, {'alterados' if so_alterados else 'todos'}: "
          f"construtor 1ª {construtores[0]:.0f} ms, P50 {statistics.median(construtores):.0f} ms; "
          f"até a 1ª pintura 1ª {tempos[0]:.0f} ms, P50 {statistics.median(tempos):.0f} ms")
    if perfil:
        pstats.Stats(perfil).sort_stats("cumulative").print_stats(35)
