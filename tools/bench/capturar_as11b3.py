"""AS.11b3: a escada de longarina central, a de três lances e o guarda-corpo na biblioteca por categoria. Os cliques na planta e na vista de lado, as peças prontas
no 3D e a folha com todos os cartões.

QT_SCALE_FACTOR=2 xvfb-run -a -s "-screen 0 3520x2000x24" python tools/bench/capturar_as11b3.py <pasta de saída>"""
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
    from PySide6.QtWidgets import QApplication, QSplitter
    app = QApplication.instance() or QApplication([])
    from tests.test_escada_dois_patamares_as11e import _pontos
    from tests.test_macros_metalicas_met20d import _por
    from tools.bench.capturar_as11c import mezanino

    from estructo.aplicacoes import catalogo_ligacoes as ct
    from estructo.modelo import conjuntos_metalicos as cj
    from estructo.modelo import vistas_trabalho as vt
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista3d.widget import Vista3D
    aplicar_tema(app)
    projeto, e = mezanino({k: {} for k in "abcd"})
    for lista in (e.conjuntos_metalicos, e.barras_metalicas, e.chapas_metalicas, e.parafusos_metalicos, e.soldas_metalicas):
        lista.clear()
    reta = _por(e, cj.ESCADA, [(10.0, -4.6, 0.0), (10.0, 0.0, 3.06)])
    j = JanelaPrincipal(QSettings(tempfile.mktemp(), QSettings.Format.IniFormat))
    j.definir_projeto(projeto)
    e = j.projeto.edificios[0]
    v = j.abrir_ligacoes_por_categoria()
    v.resize(1700, 960)

    def vista(centro, escala, **dela):
        v._criar_vista(vt.VistaTrabalho(**dela))  # noqa: SLF001
        v.usar("selecionar")
        v.categorias.abrir_categoria(ct.ESCADAS)
        QTest.qWait(300)
        v.quadro._centro, v.quadro._escala = centro, escala  # noqa: SLF001
        v.quadro.update()

    def foto(nome):
        QTest.qWait(500)
        app.primaryScreen().grabWindow(v.winId()).save(str(saida / f"as11b3-{nome}.png"))

    def mover(ponto):
        q = v.quadro
        p = QPointF(q._ponto_na_tela(ponto))  # noqa: SLF001
        app.sendEvent(q, QMouseEvent(QEvent.Type.MouseMove, p, q.mapToGlobal(p), Qt.MouseButton.NoButton, Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier))
        return p.toPoint()

    def clicar(ponto):
        QTest.mouseClick(v.quadro, Qt.MouseButton.LeftButton, pos=mover(ponto))

    def escolher(ident):
        lista = v.categorias.cartoes
        item = lista.item(v.categorias.mostrados().index(ident))
        lista.scrollToItem(item)
        QTest.mouseClick(lista.viewport(), Qt.MouseButton.LeftButton, pos=lista.visualItemRect(item).center())
        if ct.POR_ID[ident].por_pontos:
            v.painel.campos["altura"].definir_valor(3.06)
    vista((5.6, -1.6), 62.0, nome="Planta do térreo", origem=(0.0, 0.0, 0.0), u=(1.0, 0.0, 0.0), v=(0.0, 1.0, 0.0))
    v.caixa_fora.setChecked(True)
    v.quadro._centro, v.quadro._escala = (5.6, -1.6), 62.0  # noqa: SLF001
    escolher("escada-central")
    clicar((6.8, -4.6, 0.0))
    mover((6.8, 0.0, 0.0))
    foto("1-central-segundo-ponto")
    clicar((6.8, 0.0, 0.0))
    foto("2-central-criada")
    escolher("escada-tres-lances-l")
    pe, rumo = _pontos({"subida": cj.PELA_ALTURA, "altura": 3.06, "lances": cj.TRES_LANCES, "forma": cj.EM_L, "forma2": cj.EM_L}, 4.4)
    clicar(pe)
    clicar(rumo)
    foto("3-tres-lances-criada")
    v.caixa_fora.setChecked(False)
    vista((-1.8, 1.9), 150.0, nome="Lado da escada ES1", origem=(10.54, 0.0, 0.0), u=(0.0, 1.0, 0.0), v=(0.0, 0.0, 1.0))
    escolher("guarda-corpo")
    foto("4-guarda-corpo-escolhido")
    barra = next(b for b in e.barras_metalicas if b.id == reta.barras["LD1"])
    clicar(tuple((a + b) / 2 for a, b in zip(barra.inicio, barra.fim)))
    foto("5-guarda-corpo-peca-clicada")
    QTest.keyClick(v.quadro, Qt.Key.Key_Return)
    foto("6-guarda-corpo-criado")
    print([(c.nome, c.tipo, len(c.barras), c.base) for c in e.conjuntos_metalicos])
    v.hide()
    j.resize(1700, 960)
    j.show()
    j.selecionar_na_arvore(j.nos["Edifícios"].child(0).data())
    j.abrir_editor(j.vista_principal.alvo)
    j.definir_arranjo("Planta e 3D")
    QTest.qWait(1500)                      # o 3D monta depois da planta
    (v3,) = [x for x in j.findChildren(Vista3D) if x.isVisible()]
    divisor = v3.parentWidget()
    while not isinstance(divisor, QSplitter):
        divisor = divisor.parentWidget()
    v3.definir_modo("edificio")
    divisor.setSizes([60, 1300])
    QTest.qWait(1500)
    v3._concluir_recorte()  # noqa: SLF001
    v3.definir_fundo_escuro(False)
    v3.orientar((-0.45, -1, 0.55))
    v3.enquadrar([x.id for x in e.barras_metalicas])
    QTest.qWait(700)
    app.primaryScreen().grabWindow(v3.winId()).save(str(saida / "as11b3-7-as-tres-3d.png"))
    v.categorias.setParent(None)
    v.categorias.resize(760, 1240)
    v.categorias.show()
    v.categorias.abrir_categoria(ct.ESCADAS)
    QTest.qWait(300)
    v.categorias.grab().save(str(saida / "as11b3-8-todas.png"))


if __name__ == "__main__":
    pasta = Path(sys.argv[1])
    pasta.mkdir(parents=True, exist_ok=True)
    main(pasta)
    sys.stdout.flush()
    os._exit(0)
