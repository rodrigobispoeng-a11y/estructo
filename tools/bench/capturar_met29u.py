"""Capturas da MET.29u (vigas U dos dois lados do apoio): xvfb-run -a -s "-screen 0 1760x1000x24" python tools/bench/capturar_met29u.py <pasta>.

O galpão dos testes, sem dados de obra, com duas vigas U 8" na mesma linha, uma de cada lado de uma viga W.
"""
from __future__ import annotations

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]


def main(pasta: str) -> None:
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    from test_vigas_u_dos_dois_lados_met29u import _com_as_duas
    app = QApplication.instance() or QApplication([])
    from estructo.aplicacoes import ligacoes_do_portico as lp
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app)
    saida = Path(pasta)
    saida.mkdir(parents=True, exist_ok=True)

    def foto(janela, nome: str) -> None:
        janela.raise_()
        QTest.qWait(900)
        app.primaryScreen().grabWindow(janela.winId()).save(str(saida / f"met29u-{nome}.png"))

    j, g = JanelaPrincipal(), _com_as_duas(True)
    j.definir_projeto(g.projeto)
    vigas = g.e.pavimentos[1].vigas
    par = [x for x in lp.lugares(g.e) if x.pecas[1:] == (vigas[0].id,) and x.pecas[0] in (vigas[2].id, vigas[3].id)]
    aberta = j.ligacoes.criar(par)
    calc = aberta.calc
    calc.resize(1700, 960)
    calc.elemento.setValue(15.0)
    um = {"ELU 1": (0.0, 0.0, -12.0, 0.0, 0.0, 0.0)}
    calc.escrever_casos_dos_lados(um, um)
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
    q.camera.alvo, q.camera.escala = (par[0].ponto[0], par[0].ponto[1], par[0].ponto[2]), 1500.0
    foto(vista, "3-no-3d")
    print(*[(x.nome, len(x.lugares), x.resultado) for x in g.e.ligacoes_projeto], sep="\n")
    j.ligacoes.fechar()


if __name__ == "__main__":
    main(sys.argv[1])
