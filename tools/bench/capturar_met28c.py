"""MET.28c: a viga na alma do pilar U e a viga de pavimento inclinada no 3D, e as pranchas delas e da tesoura com uma diagonal cortada.

xvfb-run -a -s "-screen 0 1760x1000x24" python tools/bench/capturar_met28c.py <pasta de saída> [3d | pranchas]"""
import math
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests"), str(RAIZ / "tools" / "bench")]


def modelo():
    """O galpão das macros com o P3 em U aberto para a V1, a V2 descendo 0,60 m e uma tesoura com uma diagonal cortada."""
    from test_macros_de_ligacao_met28 import fazer, galpao

    from estructo.modelo import comandos as cm
    from estructo.modelo import conjuntos_metalicos as cj
    from estructo.modelo import ligacoes_modelo as lgm
    g = galpao()
    for lance in g.p3.lances:
        lance.perfil = 'U 10" × 29,76'
    g.p3.angulo = math.pi
    g.v2.dfs_fim = g.v2.dfs + 0.6
    g.h.executar(cj.lancar(g.e, cj.ConjuntoMetalico("TS1", cj.TESOURA, [(0.0, 9.0, 6.0), (12.0, 9.0, 6.0)])))
    fazer(g, lgm.TOPO, g.v1, g.p3)
    fazer(g, lgm.SIMPLES, g.v2, g.e.pilares[3])
    fazer(g, lgm.TOPO, g.v2, g.e.pilares[4])
    fazer(g, lgm.TALAS, g.v2)
    barras = [b for b in g.e.barras_metalicas if b.nome.startswith("TS1")]
    banzo = next(b for b in barras if b.funcao == "Banzo inferior")
    for d in (b for b in barras if b.funcao == "Diagonal"):
        try:
            fazer(g, lgm.NO, banzo, d)
            break
        except cm.ComandoRecusado:
            continue
    return g


def em_3d(saida: Path) -> None:
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app)
    j = JanelaPrincipal()
    j.definir_projeto(modelo().projeto)
    vista = j.abrir_vista_de_trabalho()
    vista.resize(1700, 960)
    vista.acao_rotulos.setChecked(False)
    vista.abrir_3d()
    q = vista.quadro_3d
    for nome, ponto, escala, giro, altura in (("pilar-u", (11.97, 0.0, 3.85), 1000.0, 215.0, 35.0), ("viga-inclinada-pilar", (0.25, 5.0, 3.85), 800.0, 250.0, 15.0),
                                              ("viga-inclinada-talas", (3.0, 5.0, 3.7), 1000.0, 265.0, 12.0), ("viga-inclinada", (3.0, 5.0, 3.6), 190.0, 265.0, 8.0),
                                              ("diagonal-cortada", (1.3, 9.0, 6.15), 500.0, 262.0, 8.0)):
        q.olhar(giro, altura)
        q.grab()
        q._ajustar = False  # noqa: SLF001
        q.camera.alvo, q.camera.escala = ponto, escala
        QTest.qWait(900)
        app.primaryScreen().grabWindow(vista.winId()).save(str(saida / f"met28c-{nome}.png"))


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
        png(tmp / "f.pdf", saida / f"met28c-folha-{k}.png", 130)


if __name__ == "__main__":
    pasta = Path(sys.argv[1])
    pasta.mkdir(parents=True, exist_ok=True)
    {"3d": em_3d, "pranchas": em_pranchas}[(sys.argv[2:] or ["3d"])[0]](pasta)
