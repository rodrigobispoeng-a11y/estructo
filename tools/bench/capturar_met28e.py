"""MET.28e: a calculadora «Ligação metálica» com as cantoneiras soldadas, e elas no 3D da estrutura depois do «Importar ligações».

xvfb-run -a -s "-screen 0 1760x1000x24" python tools/bench/capturar_met28e.py <pasta de saída>"""
import math
import sys
from dataclasses import replace
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]


def main(saida: Path) -> None:
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from test_ligacoes_do_projeto_met29 import dimensionada, importar
    from test_ligacoes_do_projeto_met29d import galpao, na_entrada

    from estructo.aco import ligacao_tipos as lt
    from estructo.aplicacoes import ligacoes_do_portico as lp
    from estructo.modelo import ligacoes_projeto as lgp
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas import calculadora_ligacao_metalica as cj
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app)

    def foto(janela, nome: str) -> None:
        janela.raise_()
        QTest.qWait(900)
        app.primaryScreen().grabWindow(janela.winId()).save(str(saida / f"met28e-{nome}.png"))
    c = cj.CalculadoraLigacaoMetalica(calcular_ao_abrir=False)
    c.resize(1700, 960)
    c.show()
    c.tipo.setCurrentIndex(c.tipo.findData(lt.CANTONEIRAS))
    c.solda_na_viga.setChecked(True)
    c.solda_no_apoio.setChecked(True)
    c.atualizar_previa()
    c.escolher_item(cj.CHAPA)
    foto(c, "1-modelagem")
    print(c.calcular(), c.estado.texto.text())
    c.modos.setCurrentIndex(1)
    c.abas.setCurrentWidget(c.soldas)
    foto(c, "2-soldas")
    c.close()
    g = galpao()
    lugar = next(x for x in lp.lugares(g.e) if x.no == lgp.MESA and x.calculavel)
    p = replace(na_entrada(lgp.MESA, lt.CANTONEIRAS), solda_na_viga=True, solda_no_apoio=True, solda_alma=6 / math.sqrt(2))
    dimensionada(g, p, [lugar.pecas])
    print(importar(g).fora)
    j = JanelaPrincipal()
    j.definir_projeto(g.projeto)
    vista = j.abrir_vista_de_trabalho()
    vista.resize(1700, 960)
    vista.acao_rotulos.setChecked(False)
    vista.abrir_3d()
    q = vista.quadro_3d
    q.olhar(300.0, 25.0)
    q.grab()
    q._ajustar = False
    o = lugar.pontas[0].o
    q.camera.alvo, q.camera.escala = tuple(float(v) for v in o), 900.0
    foto(vista, "3-no-3d")


if __name__ == "__main__":
    pasta = Path(sys.argv[1])
    pasta.mkdir(parents=True, exist_ok=True)
    main(pasta)
