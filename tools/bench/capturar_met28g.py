"""MET.28g: chapa de topo com a W 310 de um lado e a W 150 do outro, na calculadora «Ligação metálica» e no 3D, importada e pelas macros automáticas.

xvfb-run -a -s "-screen 0 1760x1000x24" python tools/bench/capturar_met28g.py <pasta de saída>"""
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]


def main(saida: Path) -> None:
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from test_filas_nao_alinhadas_met28g import W15, W31, _dois, _lancar, _obra
    from test_ligacoes_do_projeto_met29 import importar, leitura
    from test_ligacoes_do_projeto_met29d import aprovada, na_v1

    from estructo.aco import ligacao_tipos as lt
    from estructo.aplicacoes import ligacoes_do_projeto as lj
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas import calculadora_ligacao_metalica as cj
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app)

    def foto(janela, nome: str) -> None:
        janela.raise_()
        QTest.qWait(900)
        app.primaryScreen().grabWindow(janela.winId()).save(str(saida / f"met28g-{nome}.png"))
    c = cj.CalculadoraLigacaoMetalica(calcular_ao_abrir=False)
    c.resize(1700, 960)
    c.show()
    p = _dois(W31, W15)
    p.casos = {"ELU 1": (0.0, 0.0, -90.0, 0.0, 0.0, 0.0)}
    p.outra.casos = {"ELU 1": (0.0, 0.0, -30.0, 0.0, 0.0, 0.0)}
    c.abrir_dados(p, 5.0, 3.0)
    c.atualizar_previa()
    c.escolher_item(cj.PARAFUSOS)
    c.vista.enquadrar()
    foto(c, "1-calculadora")
    print(c.calcular(), c.estado.texto.text())
    c.modos.setCurrentIndex(1)
    c.vista.enquadrar()
    foto(c, "2-resultado")
    c.close()
    for nome in ("3-importada", "4-macros"):
        g, v1, alta, baixa = _obra()
        if nome == "3-importada":
            aprovada(g, lj.nova(leitura(g), sorted(na_v1(g), key=lambda q: q.perfis[0] != W31), lt.TOPO))
            print(importar(g).fora)
        else:
            for v in (baixa, alta):
                print(_lancar(g, v, v1)[1].avisos)
        j = JanelaPrincipal()
        j.definir_projeto(g.projeto)
        vista = j.abrir_vista_de_trabalho()
        vista.resize(1700, 960)
        vista.acao_rotulos.setChecked(False)
        vista.abrir_3d()
        q = vista.quadro_3d
        q.olhar(325.0, 12.0)
        q.grab()
        q._ajustar = False
        q.camera.alvo, q.camera.escala = (3.0, 0.0, 3.84), 1100.0
        foto(vista, nome)


if __name__ == "__main__":
    pasta = Path(sys.argv[1])
    pasta.mkdir(parents=True, exist_ok=True)
    main(pasta)
