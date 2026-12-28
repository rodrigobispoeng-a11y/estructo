"""Capturas da MET.29i (viga em perfil U): xvfb-run -a -s "-screen 0 1760x1000x24" python tools/bench/capturar_met29i.py <pasta>.

O galpão dos testes, sem dados de obra, com duas vigas U entre as vigas W do mezanino. Calcula a ligação do projeto e a leva ao 3D.
"""
from __future__ import annotations

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests"), str(RAIZ / "tools" / "bench")]


def main(pasta: str) -> None:
    from capturar_met29l import principal
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from test_viga_u_met29i import U8, com_u

    from estructo.aplicacoes import ligacoes_do_portico as lp
    from estructo.modelo import elementos as el
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app)
    saida = Path(pasta)
    saida.mkdir(parents=True, exist_ok=True)

    def foto(janela, nome: str) -> None:
        janela.raise_()
        QTest.qWait(900)
        app.primaryScreen().grabWindow(janela.winId()).save(str(saida / f"met29i-{nome}.png"))
    j, g = JanelaPrincipal(), com_u()
    vigas = g.e.pavimentos[1].vigas
    vigas.append(el.Viga(nome="V4", pontos=[(9.0, 0.0), (9.0, 5.0)], perfil=U8))
    for v in vigas[2:]:
        v.cargas.append(el.CargaAplicada(valor=2.5))
    das_u = {v.id for v in vigas[2:]}
    j.definir_projeto(g.projeto)
    delas = [x for x in lp.lugares(g.e) if x.pecas[0] in das_u]
    aberta = j.ligacoes.criar(delas)
    calc = aberta.calc
    calc.resize(1700, 960)
    calc.modos.setCurrentIndex(0)
    calc.escolher_item("viga")
    foto(calc, "1-calculadora")
    calc.calcular()
    foto(calc, "2-tensoes")
    aberta.importar()
    print(*[(x.nome, len(x.lugares), x.resultado) for x in g.e.ligacoes_projeto], j.statusBar().currentMessage(), sep="\n")
    calc.close()
    principal(j, app, delas[0], saida / "met29i-3-principal.png", (1.0, 0.7, 0.35), 3.0)


if __name__ == "__main__":
    main(sys.argv[1])
