"""Capturas da MET.29c (ajustar a ligação até passar): xvfb-run -a -s "-screen 0 1760x1000x24" python tools/bench/capturar_met29c.py <pasta>.

Um galpão pequeno, sem dados de obra, com malha de 80 mm para a captura não demorar.
"""
from __future__ import annotations

import copy
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]


def main(pasta: str) -> None:
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    from test_ligacoes_do_projeto_met29 import galpao
    app = QApplication.instance() or QApplication([])
    from estructo.aco import ligacao_tipos as lt
    from estructo.modelo import elementos as el
    from estructo.modelo import ligacoes_projeto as lgp
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas.calculadora_ligacao_metalica import CalculadoraLigacaoMetalica
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app)
    saida = Path(pasta)
    saida.mkdir(parents=True, exist_ok=True)

    def foto(janela, nome: str) -> None:
        janela.raise_()
        QTest.qWait(900)
        app.primaryScreen().grabWindow(janela.winId()).save(str(saida / f"met29c-{nome}.png"))

    calc = CalculadoraLigacaoMetalica(calcular_ao_abrir=False)
    calc.resize(1700, 960)
    calc.show()
    calc.tipo.setCurrentIndex(calc.tipo.findData(lt.BASE))
    calc.escrever_casos({"ELU 1": (-100.0, 0.0, -60.0, 0.0, 90.0, 0.0)})
    calc.elemento.setValue(80.0)
    calc.calcular()
    foto(calc, "1-antes")
    calc.ajustar()
    foto(calc, "2-depois")
    calc.sugerir()
    calc.escrever_casos({"ELU 1": (-2900.0, 0.0, 0.0, 0.0, 0.0, 0.0)})
    calc.calcular()
    calc.ajustar()
    foto(calc, "3-sem-solucao")
    calc.close()

    j = JanelaPrincipal()
    g = galpao()
    e = g.e
    for v in e.pavimentos[1].vigas:                         # o mezanino carregado; a cobertura leve
        v.cargas = [el.CargaAplicada(valor=9.0), el.CargaAplicada(natureza=el.NATUREZAS_CARGA[1], valor=8.0)]
    for v in e.pavimentos[2].vigas:
        v.cargas = [el.CargaAplicada(valor=1.5)]
    j.definir_projeto(g.projeto)
    lista = j.ligacoes.abrir_lista()
    lista.resize(1500, 620)
    lista.sugerir_bt.click()
    QTest.qWait(300)
    for x in list(e.ligacoes_projeto):
        y = copy.deepcopy(x)
        y.entrada["elemento"] = 80.0
        j.ligacoes.guardar(y)
    j.ligacoes.calcular(pai=lista)
    lista.arvore.collapseAll()
    foto(lista, "4-lista-antes")
    j.ligacoes.ajustar(pai=lista)
    lista.arvore.collapseAll()
    foto(lista, "5-lista-depois")
    print(*[(x.nome, x.no == lgp.MESA, x.resultado) for x in e.ligacoes_projeto], lista.aviso.text(), sep="\n")
    j.ligacoes.fechar()


if __name__ == "__main__":
    main(sys.argv[1])
