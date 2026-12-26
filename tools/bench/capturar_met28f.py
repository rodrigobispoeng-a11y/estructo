"""MET.28f: a calculadora «Ligação metálica» com a chapa de topo na alma de outra viga, e ela no 3D da estrutura depois do «Importar ligações».

xvfb-run -a -s "-screen 0 1760x1000x24" python tools/bench/capturar_met28f.py <pasta de saída>"""
import sys
from dataclasses import replace
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]
RECORTADA = "W 310 × 38,7"


def main(saida: Path) -> None:
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from test_cantoneiras_na_alma_met28d import dimensionada_no
    from test_ligacoes_do_projeto_met29 import importar
    from test_ligacoes_do_projeto_met29d import W20, com_viga_em_viga, na_entrada, na_v1

    from estructo.aco import ligacao_guardada as lgu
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
        app.primaryScreen().grabWindow(janela.winId()).save(str(saida / f"met28f-{nome}.png"))
    c = cj.CalculadoraLigacaoMetalica(calcular_ao_abrir=False)
    c.resize(1700, 960)
    c.show()
    a = "ASTM A572 Gr. 50"
    p = lt.sugerir(lt.TOPO, lgu.barra("Viga", RECORTADA, a), lgu.barra("Viga de apoio", RECORTADA, a), apoio=lt.VIGA)
    p.casos = {"ELU 1": (0.0, 0.0, -160.0, 0.0, 0.0, 0.0)}
    c.abrir_dados(p, 5.0, 6.0)
    c.atualizar_previa()
    c.escolher_item(cj.CHAPA)
    foto(c, "1-modelagem")
    print(c.calcular(), c.estado.texto.text())
    c.modos.setCurrentIndex(1)
    c.ver(cj.VON_MISES)
    c.vista.girar(-65.0)                                     # de lado, com a alma recortada à vista
    c.vista.enquadrar()
    foto(c, "2-resultado")
    c.close()
    g = com_viga_em_viga()
    lugar = na_v1(g)[0]
    p = replace(na_entrada(lgp.VIGA, lt.TOPO, W20, RECORTADA), casos={"ELU 1": (0.0, 0.0, -20.0, 0.0, 0.0, 0.0)})
    dimensionada_no(g, lgp.VIGA, p, [lugar.pecas])
    print(importar(g).fora)
    lugar = next(x for x in lp.lugares(g.e) if x.no == lgp.VIGA)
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
    q.camera.alvo, q.camera.escala = tuple(float(v) for v in lugar.pontas[0].o), 900.0
    foto(vista, "3-no-3d")


if __name__ == "__main__":
    pasta = Path(sys.argv[1])
    pasta.mkdir(parents=True, exist_ok=True)
    main(pasta)
