"""Capturas da TK.5f (chapa de topo na viga de apoio, com as mesas recortadas): xvfb-run -a -s "-screen 0 1760x1000x24" python
tools/bench/capturar_tk5f.py <pasta>."""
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
    from estructo.modelo import elementos as el
    from estructo.modelo import ligacoes_modelo as lgm
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app)
    saida = Path(pasta)
    saida.mkdir(parents=True, exist_ok=True)
    j = JanelaPrincipal()
    g = galpao()
    g.mez.vigas.append(el.Viga(nome="V4", pontos=[(4.5, 0.0), (4.5, 5.0)], perfil="W 310 × 38,7"))
    j.definir_projeto(g.projeto)
    vista = j.abrir_vista_de_trabalho()
    vista.resize(1700, 960)
    vista.acao_rotulos.setChecked(False)
    vista.abrir_3d()
    v1, _v2, v3, v4 = j.projeto.edificios[0].pavimentos[1].vigas
    for nome, viga in (("so-em-cima", v3), ("nas-duas-mesas", v4)):
        vista.usar(lgm.TOPO)
        vista._pecas_da_ligacao({viga.id, v1.id}, True)  # noqa: SLF001
        assert vista.aplicar_ligacao(), vista.statusBar().currentMessage()
        chapa = next(c.id for c in reversed(j.projeto.edificios[0].chapas_metalicas))
        vista._peca_clicada_3d(chapa, False)  # noqa: SLF001
        q = vista.quadro_3d
        q.olhar(200.0, 28.0)
        q.grab()
        q._ajustar = False  # noqa: SLF001
        q.camera.alvo, q.camera.escala = (viga.pontos[0][0], 0.05, 3.85), 1000.0
        barra = vista.painel_ligacao.rolagem.verticalScrollBar()
        barra.setValue(barra.maximum() if viga is v3 else 0)              # numa, os campos do recorte; na outra, os da chapa
        QTest.qWait(900)
        app.primaryScreen().grabWindow(vista.winId()).save(str(saida / f"tk-5f-{nome}.png"))


if __name__ == "__main__":
    main(sys.argv[1])
