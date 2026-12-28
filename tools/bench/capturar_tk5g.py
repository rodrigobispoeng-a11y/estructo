"""Capturas da TK.5g e da TK.5h (chapa simples inclinada com a viga e tipo de solda): xvfb-run -a -s "-screen 0 1760x1000x24" python
tools/bench/capturar_tk5g.py <pasta>."""
from __future__ import annotations

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]


def main(pasta: str) -> None:
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    from test_macros_de_ligacao_met28 import galpao
    app = QApplication.instance() or QApplication([])
    from estructo.modelo import ligacoes_modelo as lgm
    from estructo.modelo import pecas_soldadas as ps
    from estructo.modelo.barras_metalicas import BarraMetalica
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app)
    saida = Path(pasta)
    saida.mkdir(parents=True, exist_ok=True)
    j = JanelaPrincipal()
    g = galpao()
    g.e.barras_metalicas.append(BarraMetalica("I1", inicio=(6.0, 0.0, 1.0), fim=(9.0, 0.0, 2.0), perfil="W 310 × 38,7"))
    j.definir_projeto(g.projeto)
    vista = j.abrir_vista_de_trabalho()
    vista.resize(1700, 960)
    vista.acao_rotulos.setChecked(False)
    vista.abrir_3d()
    e = j.projeto.edificios[0]
    p2, i1 = next(p for p in e.pilares if p.nome == "P2"), e.barras_metalicas[-1]
    vista.usar(lgm.SIMPLES)
    vista._pecas_da_ligacao({i1.id, p2.id}, True)  # noqa: SLF001
    painel = vista.painel_ligacao
    for nome, valores in (("chapa-a-prumo", {}), ("chapa-inclinada", {"inclinada": True, "colunas": 2, "solda": ps.TOTAL})):
        painel._escrever({**painel.valores(), **valores})  # noqa: SLF001
        assert vista.aplicar_ligacao(), vista.statusBar().currentMessage()
        chapa = next(c.id for c in reversed(j.projeto.edificios[0].chapas_metalicas))
        vista._peca_clicada_3d(chapa, False)  # noqa: SLF001
        q = vista.quadro_3d
        q.olhar(90.0, 6.0)
        q.grab()
        q._ajustar = False  # noqa: SLF001
        q.camera.alvo, q.camera.escala = (6.1, 0.0, 1.03), 1000.0
        barra = painel.rolagem.verticalScrollBar()
        barra.setValue(barra.maximum() if valores else 0)                 # numa, os campos da chapa; na outra, os da solda
        QTest.qWait(900)
        app.primaryScreen().grabWindow(vista.winId()).save(str(saida / f"tk-5g-{nome}.png"))


if __name__ == "__main__":
    main(sys.argv[1])
