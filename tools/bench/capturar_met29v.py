"""Capturas da MET.29v (viga que chega ao topo do pilar): xvfb-run -a -s "-screen 0 1760x1000x24" python tools/bench/capturar_met29v.py <pasta>.

O galpão dos testes, sem dados de obra, com as vigas da cobertura no topo dos pilares.
"""
from __future__ import annotations

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]


def main(pasta: str) -> None:
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    from test_ligacoes_do_projeto_met29 import galpao
    app = QApplication.instance() or QApplication([])
    from estructo.aplicacoes import ligacoes_do_portico as lp
    from estructo_ui.janelas.calculadora_ligacao_metalica import PILAR
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app)
    saida = Path(pasta)
    saida.mkdir(parents=True, exist_ok=True)

    def foto(janela, nome: str) -> None:
        janela.raise_()
        QTest.qWait(900)
        app.primaryScreen().grabWindow(janela.winId()).save(str(saida / f"met29v-{nome}.png"))

    j, g = JanelaPrincipal(), galpao()
    j.definir_projeto(g.projeto)
    da_cobertura = [x for x in lp.lugares(g.e) if x.fim_do_pilar is not None and len(x.pontas) == 1]
    aberta = j.ligacoes.criar(da_cobertura)
    calc = aberta.calc
    calc.resize(1700, 960)
    calc.elemento.setValue(20.0)
    calc.escrever_casos({"ELU 1": (0.0, 0.0, -60.0, 0.0, 40.0, 0.0)})
    calc.escolher_item(PILAR)
    calc.modos.setCurrentIndex(0)
    foto(calc, "1-calculadora")
    calc.calcular()
    foto(calc, "2-tensoes")
    aberta.importar()
    vista = j.abrir_nos_e_barras()
    vista.resize(1700, 960)
    vista.acao_rotulos.setChecked(False)
    q = vista.quadro_3d
    q.olhar(215.0, 25.0)
    q.grab()
    q._ajustar = False  # noqa: SLF001
    q.camera.alvo, q.camera.escala = tuple(da_cobertura[0].ponto), 1500.0
    foto(vista, "3-no-3d")
    print(*[(x.nome, len(x.lugares), x.resultado) for x in g.e.ligacoes_projeto], sep="\n")
    j.ligacoes.fechar()


if __name__ == "__main__":
    main(sys.argv[1])
