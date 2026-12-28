"""Capturas da MET.20o (placa de base do pilar treliçado, do U e da cantoneira): xvfb-run -a -s "-screen 0 1760x1000x24" python tools/bench/capturar_met20o.py <pasta>.

O mastro treliçado dos testes, sem dados de obra, sobre uma sapata: com banzos em U e com quatro cantoneiras; depois, a base no 3D."""
from __future__ import annotations

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]


def main(pasta: str) -> None:
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from estructo.aplicacoes import ligacoes_do_projeto as lj
    from estructo.modelo import ligacoes_projeto as lgp
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    from tests.test_base_trelicado_u_l_met20o import CANTONEIRA, _mastro
    aplicar_tema(app)
    saida = Path(pasta)
    saida.mkdir(parents=True, exist_ok=True)
    for nome, valores in (("u", {"banzo": 'U 6" × 12,20'}), ("cantoneira", {"banzos": "4", "banzo": CANTONEIRA, "profundidade": 0.6})):
        p, _e, _q = _mastro(**valores)
        j = JanelaPrincipal()
        j.definir_projeto(p)
        lida = j.ligacoes.leitura()
        x = lj.nova(lida, [q for q in lida.lugares if q.no == lgp.BASE])
        j.ligacoes.guardar(x)
        calc = j.ligacoes.abrir(x.id).calc
        calc.resize(1700, 960)
        calc.ajustar()
        calc.abas.setCurrentWidget(calc.soldas)
        calc.raise_()
        QTest.qWait(1500)
        app.primaryScreen().grabWindow(calc.winId()).save(str(saida / f"MET.20o-{nome}.png"))
        print(nome, calc.resultado is not None and max(v.conferencia.aproveitamento for v in calc.resultado.verificacoes))
        j.ligacoes.fechar()


if __name__ == "__main__":
    main(sys.argv[1])
