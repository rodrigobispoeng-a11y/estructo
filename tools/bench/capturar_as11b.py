"""AS.11b: as escadas na biblioteca por categoria. Do cartão à escada pronta na vista de lado, a marinheiro na planta, a procura pelo código, o padrão do
usuário, o tema escuro e a folha com todos os cartões.

QT_SCALE_FACTOR=2 xvfb-run -a -s "-screen 0 3520x2000x24" python tools/bench/capturar_as11b.py <pasta de saída>"""
import os
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]
os.environ["ESTRUCTO_PADROES_LIGACAO"] = str(Path(tempfile.mkdtemp()) / "padroes.json")


def main(saida: Path) -> None:
    from PIL import Image
    from PySide6.QtCore import QEvent, QPointF, QSettings, Qt
    from PySide6.QtGui import QImage, QMouseEvent
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from test_macros_de_ligacao_met28 import galpao

    from estructo.aplicacoes import catalogo_ligacoes as ct
    from estructo.modelo import vistas_trabalho as vt
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app)
    quadros = []                                              # do filme: (imagem, ms)
    de_lado = vt.VistaTrabalho(nome="Escada, de lado", origem=(1.5, 0.0, 0.0), u=(0.0, -1.0, 0.0), v=(0.0, 0.0, 1.0))
    planta = vt.VistaTrabalho(nome="Planta do térreo", origem=(0.0, 0.0, 0.0), u=(1.0, 0.0, 0.0), v=(0.0, 1.0, 0.0))

    def abrir(vista):
        j = JanelaPrincipal(QSettings(tempfile.mktemp(), QSettings.Format.IniFormat))
        j.definir_projeto(galpao().projeto)
        v = j.abrir_ligacoes_por_categoria()
        v.resize(1700, 960)
        v._criar_vista(vista)  # noqa: SLF001
        v.usar("selecionar")
        v.categorias.abrir_categoria(ct.ESCADAS)
        QTest.qWait(300)
        if vista is de_lado:                                  # cabe a escada, que fica fora do galpão
            v.quadro._centro, v.quadro._escala = (2.2, 2.6), 62.0  # noqa: SLF001
            v.quadro.update()
        return j, j.projeto.edificios[0], v

    def imagem(v):
        app.processEvents()
        im = v.grab().toImage().convertToFormat(QImage.Format.Format_RGB888)
        return Image.frombytes("RGB", (im.width(), im.height()), bytes(im.constBits()), "raw", "RGB", im.bytesPerLine())

    def filmar(v, ms):
        QTest.qWait(80)
        quadros.append((imagem(v).resize((1190, 672)), ms))

    def foto(v, nome):
        QTest.qWait(400)
        app.primaryScreen().grabWindow(v.winId()).save(str(saida / f"as11b-{nome}.png"))

    def mover(q, ponto):
        p = QPointF(q._ponto_na_tela(ponto))  # noqa: SLF001
        app.sendEvent(q, QMouseEvent(QEvent.Type.MouseMove, p, q.mapToGlobal(p), Qt.MouseButton.NoButton, Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier))
        return p.toPoint()

    def clicar(q, ponto):
        QTest.mouseClick(q, Qt.MouseButton.LeftButton, pos=mover(q, ponto))

    def cartao(v, ident):
        lista = v.categorias.cartoes
        item = lista.item(v.categorias.mostrados().index(ident))
        lista.scrollToItem(item)
        QTest.mouseClick(lista.viewport(), Qt.MouseButton.LeftButton, pos=lista.visualItemRect(item).center())

    j, e, v = abrir(de_lado)
    q = v.quadro
    v1 = e.pavimentos[1].vigas[0]
    cota = next(i.cota for i in e.instancias() if i.pavimento_id == e.pavimentos[1].id)
    pe, topo = (1.5, -1.85 * cota, 0.0), (1.5, 0.0, cota)
    print(v1.nome, cota)
    filmar(v, 1500)
    cartao(v, "escada-reta")
    foto(v, "1-escolhida")
    filmar(v, 2400)
    clicar(q, pe)
    mover(q, (1.5, -0.6 * cota, 0.6 * cota))
    foto(v, "2-segundo-ponto")
    filmar(v, 2400)
    mover(q, topo)
    filmar(v, 900)
    clicar(q, topo)
    foto(v, "3-criada")
    filmar(v, 2400)
    v.abrir_3d()
    QTest.qWait(300)
    v.acao_rotulos.setChecked(False)
    v.caixa_nomes.setChecked(False)
    v.quadro_3d.olhar(305, 24)
    v.quadro_3d.grab()
    v.quadro_3d._ajustar = False  # noqa: SLF001
    v.quadro_3d.camera.alvo, v.quadro_3d.camera.escala = (1.6, -3.0, 2.4), 88.0
    foto(v, "4-criada-3d")
    filmar(v, 2600)
    quadros[0][0].save(saida / "as11b-biblioteca.gif", save_all=True, append_images=[im for im, _ms in quadros[1:]], duration=[ms for _im, ms in quadros], loop=0)

    v._criar_vista(planta)  # noqa: SLF001
    v.usar("selecionar")
    v.categorias.procura.setText("marinheiro")
    cartao(v, "marinheiro-perfil")
    foto(v, "5-planta")
    v._esc()  # noqa: SLF001
    v.categorias.procura.setText("1011")
    foto(v, "6-codigo")
    v.categorias.procura.clear()

    v.categorias.setParent(None)
    v.categorias.resize(760, 900)
    v.categorias.show()
    v.categorias.abrir_categoria(ct.ESCADAS)
    imagem(v.categorias).save(saida / "as11b-7-todas.png")

    aplicar_tema(app, "escuro")
    _j, _e, v = abrir(de_lado)
    v.usar("helicoidal")
    foto(v, "8-escuro")


if __name__ == "__main__":
    pasta = Path(sys.argv[1])
    pasta.mkdir(parents=True, exist_ok=True)
    main(pasta)
