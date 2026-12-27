"""Capturas da MET.28h (raio do canto do recorte nas cantoneiras e na chapa de topo): xvfb-run -a -s "-screen 0 3520x2000x24" env QT_SCALE_FACTOR=2
python tools/bench/capturar_met28h.py <pasta>. O galpão dos testes, sem dados de obra: a V3 apoiada na V1, com o recorte de 40 mm."""
from __future__ import annotations

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests"), str(RAIZ / "tools" / "bench")]


def main(pasta: str) -> None:
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QScrollArea
    from test_macros_de_ligacao_met28 import galpao
    app = QApplication.instance() or QApplication([])
    from estructo.modelo import ligacoes_modelo as lgm
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app)
    saida = Path(pasta)
    saida.mkdir(parents=True, exist_ok=True)
    for nome, macro, valores in (("cantoneiras", lgm.CANTONEIRAS, {}), ("chapa-de-topo", lgm.TOPO, {"espessura": 9.5, "linhas": 2, "borda": 35.0, "passos": "75"})):
        j = JanelaPrincipal()
        g = galpao()
        j.definir_projeto(g.projeto)
        vista = j.abrir_vista_de_trabalho()
        vista.resize(1700, 960)
        vista.acao_rotulos.setChecked(False)
        vista.abrir_3d()
        vista.usar(macro)
        painel = vista.painel_ligacao
        painel._escrever({**painel.valores(), "recorte_cima": 40.0, **valores})  # noqa: SLF001
        vista._pecas_da_ligacao({g.v3.id, g.v1.id}, True)  # noqa: SLF001
        q = vista.quadro_3d
        q.olhar(20.0, 14.0)
        q.grab()
        q._ajustar = False  # noqa: SLF001
        q.camera.alvo, q.camera.escala = (3.0, 0.10, 3.86), 1900.0
        assert vista.aplicar_ligacao(), vista.statusBar().currentMessage()
        for a in painel.findChildren(QScrollArea):
            a.verticalScrollBar().setValue(a.verticalScrollBar().maximum())
        QTest.qWait(900)
        app.primaryScreen().grabWindow(vista.winId()).save(str(saida / f"met28h-{nome}.png"))
        vista.close()


if __name__ == "__main__":
    main(sys.argv[1])
