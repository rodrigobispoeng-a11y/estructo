"""MET.20v: a chapa de nó lançada no pé do pilar soldada na placa de base, na vista de trabalho: solta, com quatro e com seis chumbadores.

xvfb-run -a -s "-screen 0 1920x1200x24" python tools/bench/capturar_met20v.py <pasta de saída>"""
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests"), str(RAIZ / "tools" / "bench")]
CASOS = (("1-sem-soldar-na-placa", {}, {"na_base": False}), ("2-soldada-na-placa", {}, {}), ("3-com-seis-chumbadores", {"no_comprimento": 3}, {}))


def main(saida: Path) -> None:
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from test_chapa_de_no_lancada_met20v import _Obra

    from estructo.modelo import ligacoes_modelo as lm
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista_trabalho import quadro as qd
    aplicar_tema(app)
    saida.mkdir(parents=True, exist_ok=True)
    for nome, da_base, do_no in CASOS:
        o = _Obra()
        o.base(**da_base)
        o.no(**do_no)
        j = JanelaPrincipal()
        j.definir_projeto(o.p)
        vista = j.abrir_vista_de_trabalho()
        vista.resize(1700, 960)
        vista.acao_rotulos.setChecked(False)
        vista.abrir_3d()
        q = vista.quadro_3d
        vista.usar(qd.SELECIONAR)
        vista._peca_clicada_3d(o.a(lm.NO).criadas["CH"], False)  # noqa: SLF001
        q.olhar(290.0, 14.0)
        q.grab()
        q._ajustar = False  # noqa: SLF001
        q.camera.alvo, q.camera.escala = (0.12, 0.0, 0.2), 900.0
        vista.raise_()
        QTest.qWait(1500)
        app.primaryScreen().grabWindow(vista.winId()).save(str(saida / f"met20v-{nome}.png"))
        vista.close()


if __name__ == "__main__":
    main(Path(sys.argv[1]))
