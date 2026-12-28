"""Capturas da AS.3b (ligação montada à mão na biblioteca): xvfb-run -a -s "-screen 0 1760x1000x24" python tools/bench/capturar_as3b.py <pasta>.

A biblioteca é um arquivo temporário; a do escritório não se lê nem se grava."""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]
Z = 3.845                                            # m, o eixo da viga do mezanino


def montar(e):
    """À mão, no primeiro pilar: chapa de topo que desce abaixo da viga, mão-francesa de chapa embaixo dela e oito parafusos."""
    from estructo.modelo import pecas_soldadas as ps
    p1, viga = e.pilares[0], e.pavimentos[1].vigas[0]
    topo = ps.ChapaMetalica("C1", origem=(0.123, 0.0, Z), u=(0.0, 1.0, 0.0), v=(0.0, 0.0, 1.0), contorno=[(-0.1, -0.345), (0.1, -0.345), (0.1, 0.155), (-0.1, 0.155)],
                            espessura=16.0, posicao=ps.FRENTE)
    mao = ps.ChapaMetalica("C2", origem=(0.139, 0.0, Z - 0.155), u=(1.0, 0.0, 0.0), v=(0.0, 0.0, 1.0), espessura=9.5,
                           contorno=[(0.0, 0.0), (0.0, -0.18), (0.02, -0.18), (0.18, -0.02), (0.18, 0.0)])
    e.chapas_metalicas += [topo, mao]
    e.parafusos_metalicos.append(ps.ParafusosMetalicos("PF1", lugares=[(0.123, y, Z + z) for y in (-0.05, 0.05) for z in (-0.29, -0.21, -0.08, 0.09)],
                                                       direcao=(-1.0, 0.0, 0.0), diametro='7/8"'))
    e.soldas_metalicas += [ps.SoldaMetalica("S1", principal=viga.id, secundarias=[topo.id, mao.id], perna=8.0),
                           ps.SoldaMetalica("S2", principal=topo.id, secundarias=[mao.id], perna=6.0)]
    return p1, topo


def main(pasta: str) -> None:
    os.environ["ESTRUCTO_BIBLIOTECA_LIGACOES"] = str(Path(tempfile.mkdtemp()) / "exemplo.estructo-ligacoes.json")
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    from test_ligacoes_do_projeto_met29 import galpao
    app = QApplication.instance() or QApplication([])
    from estructo.aplicacoes import ligacoes_da_biblioteca as lb
    from estructo.modelo import biblioteca_ligacoes as bl
    from estructo.modelo import ligacoes_modelo as lgm
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas.biblioteca_ligacoes import DialogoDetalhe
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app)
    saida = Path(pasta)
    saida.mkdir(parents=True, exist_ok=True)

    def foto(nome: str, janela) -> None:
        QTest.qWait(900)
        app.primaryScreen().grabWindow(janela.winId()).save(str(saida / f"as3b-{nome}.png"))

    def abrir(g):
        j = JanelaPrincipal()
        j.definir_projeto(g.projeto)
        vista = j.abrir_vista_de_trabalho()
        vista.resize(1700, 960)
        vista.acao_rotulos.setChecked(False)
        vista.abrir_3d()
        q = vista.quadro_3d
        q.olhar(235.0, 15.0)
        q.grab()
        q._ajustar = False  # noqa: SLF001
        return j, j.projeto.edificios[0], vista, q

    # a obra em que se monta
    a = galpao()
    _p, chapa = montar(a.e)
    j, e, vista, q = abrir(a)
    q.camera.alvo, q.camera.escala = (0.25, 0.0, Z - 0.05), 620.0
    vista._peca_clicada(chapa.id, False)  # noqa: SLF001
    foto("1-montada-a-mao", vista)
    d = lb.da_montada(e, [chapa.id], "Galpão de exemplo")
    dialogo = DialogoDetalhe(bl.Biblioteca(), d, vista)
    dialogo.show()
    foto("2-guardar", dialogo)
    d = dialogo.resultado()
    dialogo.close()
    d.nome, d.nota = "Topo com mão-francesa", "Mezanino e cobertura do galpão de exemplo"
    assert j.ligacoes.biblioteca.mudar(lambda b: bl.guardar(b, d))

    # a obra nova
    j, e, vista, q = abrir(galpao())
    q.camera.alvo, q.camera.escala = (6.0, 1.0, 4.6), 95.0
    vista.usar(lgm.MONTADA)
    for x in (*e.pilares[:3], *(v for p in e.pavimentos for v in p.vigas[:1])):
        vista._peca_clicada(x.id, False)  # noqa: SLF001
    foto("3-criar-em-varios-nos", vista)
    assert vista.aplicar_ligacao(), vista.statusBar().currentMessage()
    vista._esc()  # noqa: SLF001
    x = next(x for x in e.ligacoes_metalicas if e.pilares[1].id in x.pecas)
    vista._mostrar_ligacao(x, escolher=True)  # noqa: SLF001
    q.camera.alvo, q.camera.escala = (6.0, 0.0, Z - 0.05), 480.0
    foto("4-dos-dois-lados-do-pilar", vista)
    jan = j.ligacoes.biblioteca.abrir()
    jan.arvore.setCurrentItem(jan.arvore.topLevelItem(0))
    foto("5-biblioteca", jan)


if __name__ == "__main__":
    main(sys.argv[1])
