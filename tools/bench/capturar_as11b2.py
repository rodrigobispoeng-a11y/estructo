"""AS.11b2: a escada em L e a em U na biblioteca por categoria. Os dois cliques na planta, as escadas prontas no 3D e a folha com todos os cartões.

QT_SCALE_FACTOR=2 xvfb-run -a -s "-screen 0 3520x2000x24" python tools/bench/capturar_as11b2.py <pasta de saída>"""
import os
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]
os.environ["ESTRUCTO_PADROES_LIGACAO"] = str(Path(tempfile.mkdtemp()) / "padroes.json")


def main(saida: Path) -> None:
    from PySide6.QtCore import QEvent, QPointF, QSettings, Qt
    from PySide6.QtGui import QMouseEvent
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from test_escada_com_giro_as11 import _mezanino

    from estructo.aplicacoes import catalogo_ligacoes as ct
    from estructo.modelo import conjuntos_metalicos as cj
    from estructo.modelo import vistas_trabalho as vt
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista_trabalho.cargas import FiltroDeCasos
    aplicar_tema(app)
    projeto, e = _mezanino()
    j = JanelaPrincipal(QSettings(tempfile.mktemp(), QSettings.Format.IniFormat))
    j.definir_projeto(projeto)
    e = j.projeto.edificios[0]
    v = j.abrir_ligacoes_por_categoria()
    v.resize(1700, 960)
    v._criar_vista(vt.VistaTrabalho(nome="Planta do térreo", origem=(0.0, 0.0, 0.0), u=(1.0, 0.0, 0.0), v=(0.0, 1.0, 0.0)))  # noqa: SLF001
    v.usar("selecionar")
    v.categorias.abrir_categoria(ct.ESCADAS)
    QTest.qWait(300)
    q = v.quadro
    q._centro, q._escala = (2.0, 0.2), 70.0  # noqa: SLF001
    q.update()

    def foto(nome):
        QTest.qWait(500)
        app.primaryScreen().grabWindow(v.winId()).save(str(saida / f"as11b2-{nome}.png"))

    def mover(ponto):
        p = QPointF(q._ponto_na_tela(ponto))  # noqa: SLF001
        app.sendEvent(q, QMouseEvent(QEvent.Type.MouseMove, p, q.mapToGlobal(p), Qt.MouseButton.NoButton, Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier))
        return p.toPoint()

    def escolher(ident, giro):
        lista = v.categorias.cartoes
        item = lista.item(v.categorias.mostrados().index(ident))
        lista.scrollToItem(item)
        QTest.mouseClick(lista.viewport(), Qt.MouseButton.LeftButton, pos=lista.visualItemRect(item).center())
        v.painel.campos["altura"].definir_valor(3.4)
        v.painel.campos["giro"].definir_valor(giro)
    # em U: desce em y e volta à viga V1; em L: corre em x e sobe à mesma viga
    escolher("escada-em-u", cj.VIRA_A_ESQUERDA)
    foto("1-em-u-escolhida")
    QTest.mouseClick(q, Qt.MouseButton.LeftButton, pos=mover((3.9, -0.5, 0.0)))
    mover((3.9, -2.4, 0.0))
    foto("2-rumo")
    QTest.mouseClick(q, Qt.MouseButton.LeftButton, pos=mover((3.9, -2.4, 0.0)))
    foto("3-em-u-criada")
    escolher("escada-em-l", cj.VIRA_A_ESQUERDA)
    QTest.mouseClick(q, Qt.MouseButton.LeftButton, pos=mover((-2.4, -3.2, 0.0)))
    QTest.mouseClick(q, Qt.MouseButton.LeftButton, pos=mover((-0.5, -3.2, 0.0)))
    foto("4-em-l-criada")
    print([(c.nome, c.tipo, c.parametros["forma"], len(c.barras)) for c in e.conjuntos_metalicos])
    v.abrir_3d()
    QTest.qWait(300)
    v.acao_rotulos.setChecked(False)
    v.caixa_nomes.setChecked(False)
    v.selecao = frozenset()
    v._mostrar()  # noqa: SLF001
    for a in v.findChildren(FiltroDeCasos):
        a._todas(False)  # noqa: SLF001
    v.quadro_3d.olhar(235, 28)
    foto("5-as-duas-3d")
    v.categorias.setParent(None)
    v.categorias.resize(760, 1040)
    v.categorias.show()
    v.categorias.abrir_categoria(ct.ESCADAS)
    QTest.qWait(300)
    v.categorias.grab().save(str(saida / "as11b2-6-todas.png"))


if __name__ == "__main__":
    pasta = Path(sys.argv[1])
    pasta.mkdir(parents=True, exist_ok=True)
    main(pasta)
    sys.stdout.flush()
    os._exit(0)
