"""MET.28d: as cantoneiras na alma no 3D e no painel, e as pranchas delas com a ligação típica na viga inclinada e no pilar U.

xvfb-run -a -s "-screen 0 1760x1000x24" python tools/bench/capturar_met28d.py <pasta de saída> [3d | pranchas]"""
import math
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests"), str(RAIZ / "tools" / "bench")]


def modelo():
    """O galpão das macros com o P3 em U, a V2 descendo 0,60 m, sem macro nenhuma nelas, e cantoneiras na V1 e na V3."""
    from test_macros_de_ligacao_met28 import fazer, galpao

    from estructo.modelo import ligacoes_modelo as lgm
    g = galpao()
    for lance in g.p3.lances:
        lance.perfil = 'U 10" × 29,76'
    g.p3.angulo = math.pi
    g.v2.dfs_fim = g.v2.dfs + 0.6
    g.v3.pontos = [(3.0, 0.0), (3.0, 3.0)]
    fazer(g, lgm.CANTONEIRAS, g.v1, g.p1)
    fazer(g, lgm.CANTONEIRAS, g.v1, g.p2, na_viga=lgm.SOLDADA)
    fazer(g, lgm.CANTONEIRAS, g.v3, g.v1)
    return g


def em_3d(saida: Path) -> None:
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from estructo.modelo import ligacoes_modelo as lgm
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app)
    g = modelo()
    j = JanelaPrincipal()
    j.definir_projeto(g.projeto)
    vista = j.abrir_vista_de_trabalho()
    vista.resize(1700, 960)
    vista.acao_rotulos.setChecked(False)
    vista.abrir_3d()
    q = vista.quadro_3d
    for nome, ponto, escala, giro, altura in (("cantoneiras-pilar", (0.15, 0.0, 3.85), 1000.0, 300.0, 25.0), ("cantoneiras-viga", (3.0, 0.1, 3.9), 1000.0, 50.0, 30.0)):
        q.olhar(giro, altura)
        q.grab()
        q._ajustar = False
        q.camera.alvo, q.camera.escala = ponto, escala
        QTest.qWait(900)
        app.primaryScreen().grabWindow(vista.winId()).save(str(saida / f"met28d-{nome}.png"))
    x = next(x for x in g.e.ligacoes_metalicas if x.tipo == lgm.CANTONEIRAS)
    from estructo_ui.vista_trabalho import quadro as qd
    vista.usar(qd.SELECIONAR)
    vista._peca_clicada(x.criadas["CL"], False)
    QTest.qWait(900)
    app.primaryScreen().grabWindow(vista.winId()).save(str(saida / "met28d-painel.png"))


def em_pranchas(saida: Path) -> None:
    from capturar_pre11d import png
    from PySide6.QtWidgets import QApplication

    from estructo.desenho import etapas_detalhamento as ed
    from estructo.desenho import gerar_folhas as gf
    from estructo.desenho import saida_folha
    from estructo.modelo import comandos as cm
    app = QApplication.instance() or QApplication([])      # noqa: F841 — as fontes
    g = modelo()
    p, e = g.projeto, g.e
    r = ed.estrutura_metalica(p, e)
    print("\n".join(r.avisos))
    cm.aplicar(e, r.diferenca)
    f = gf.gerar(e, (gf.METALICAS,), None, p.criterios_pranchas)
    e.folhas += f.novas
    cm.aplicar(e, f.diferenca)
    tmp = Path(tempfile.mkdtemp())
    for k, x in enumerate(e.folhas, 1):
        saida_folha.exportar_pdf(p, e, x, tmp / "f.pdf", p.criterios_pranchas)
        print(k, x.titulo, x.formato)
        png(tmp / "f.pdf", saida / f"met28d-folha-{k}.png", 130)


if __name__ == "__main__":
    pasta = Path(sys.argv[1])
    pasta.mkdir(parents=True, exist_ok=True)
    {"3d": em_3d, "pranchas": em_pranchas}[(sys.argv[2:] or ["3d"])[0]](pasta)
