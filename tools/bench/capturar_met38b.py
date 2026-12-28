"""MET.38b: as chapas nas mesas, o cruzamento em X e a chapa em volta do pilar criados pelos cliques na ordem, com a linha de comando.

QT_SCALE_FACTOR=2 xvfb-run -a -s "-screen 0 3520x2000x24" python tools/bench/capturar_met38b.py <pasta de saída>"""
import os
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]
os.environ["ESTRUCTO_PADROES_LIGACAO"] = str(Path(tempfile.mkdtemp()) / "padroes.json")


def main(saida: Path) -> None:
    import numpy as np
    from PIL import Image
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QImage
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from test_macros_da_calculadora_met38b import painel, vao

    from estructo.aplicacoes import catalogo_ligacoes as ct
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista_trabalho.janela import JanelaVistaTrabalho
    aplicar_tema(app)
    quadros = []                                              # do filme: (imagem, ms)

    def abrir(g, categoria, alvo, escala, giro, altura):
        g.e.pavimentos[0].vigas, g.e.pilares = [], []
        for p in g.e.pavimentos:
            p.vigas = []
        v = JanelaVistaTrabalho(g.projeto, g.e, lambda dif: g.h.executar(dif) or True)
        v.resize(1700, 960)
        v.show()
        v.abrir_3d()
        v.abrir_categorias()
        v.acao_rotulos.setChecked(False)
        v.caixa_nomes.setChecked(False)
        v.categorias.abrir_categoria(categoria)
        q = v.quadro_3d
        q.olhar(giro, altura)
        q.grab()
        q._ajustar = False  # noqa: SLF001
        q.camera.alvo, q.camera.escala = alvo, escala
        q.update()
        return v

    def imagem(v):
        app.processEvents()
        im = v.grab().toImage().convertToFormat(QImage.Format.Format_RGB888)
        return Image.frombytes("RGB", (im.width(), im.height()), bytes(im.constBits()), "raw", "RGB", im.bytesPerLine())

    def passo(v, ms, nome=""):
        QTest.qWait(300)
        im = imagem(v)
        quadros.append((im.resize((1190, 672)), ms))
        if nome:
            im.save(saida / f"met38b-{nome}.png")

    def cartao(v, ident):
        lista = v.categorias.cartoes
        item = lista.item(v.categorias.mostrados().index(ident))
        lista.scrollToItem(item)
        QTest.mouseClick(lista.viewport(), Qt.MouseButton.LeftButton, pos=lista.visualItemRect(item).center())

    def clicar(v, ponto, ident):
        q = v.quadro_3d
        QTest.mouseClick(q, Qt.MouseButton.LeftButton, pos=q._t(ponto).toPoint())  # noqa: SLF001
        assert ident in v.ordem or v.ligacao is not None, (ident, v.ordem, v.rotulo_instrucao.text())

    # a chapa em volta do pilar: quatro cliques
    g = vao(y=4.0)
    v = abrir(g, ct.NOS, (0.42, 50.32, 4.0), 700.0, 235.0, 42.0)
    passo(v, 1300)
    cartao(v, "contorno")
    passo(v, 1900, "1-canto-escolhida")
    dentro = (np.array([1.0, 0.8, 0.0]) / np.hypot(1.0, 0.8))
    cliques = [(0.0, 50.0, 4.45), (0.75, 50.0, 4.155), (0.0, 50.75, 4.155), tuple(np.array([0.0, 50.0, 4.0]) + 0.62 * dentro)]
    for k, (onde, x) in enumerate(zip(cliques, (g.C[0], g.V[0], g.V[3], g.D[0]))):
        clicar(v, onde, x.id)
        passo(v, 1700 if k < 3 else 3200, {2: "2-canto-ultimo-passo", 3: "3-canto-criada"}.get(k, ""))
    v.close()

    # o cruzamento, com as chapas de nó das pontas já postas
    from test_macros_da_calculadora_met38b import nas_pontas
    g = painel()
    nas_pontas(g)
    v = abrir(g, ct.NOS, (2.5, 50.0, 2.0), 620.0, 285.0, 14.0)
    cartao(v, "cruzamento")
    passo(v, 1800)
    clicar(v, (2.95, 50.0, 2.27), g.D1.id)
    passo(v, 1800, "4-x-segundo-passo")
    clicar(v, (2.05, 50.0, 2.27), g.D2.id)
    passo(v, 3200, "5-x-criada")
    v.close()

    # as chapas nas mesas
    from test_macros_do_assento_met14k3 import cena
    g = cena()
    v = abrir(g, ct.ENGASTADAS, (0.12, 50.0, 4.0), 800.0, 305.0, 20.0)
    cartao(v, "chapas-de-mesa")
    passo(v, 1800)
    clicar(v, (0.0, 50.0, 3.62), g.C1.id)
    passo(v, 1700)
    clicar(v, (0.45, 50.0, 4.0), g.V1.id)
    passo(v, 3200, "6-mesas-criada")
    quadros[0][0].save(saida / "met38b-tres-ligacoes.gif", save_all=True, append_images=[im for im, _ms in quadros[1:]], duration=[ms for _im, ms in quadros], loop=0)


if __name__ == "__main__":
    pasta = Path(sys.argv[1])
    pasta.mkdir(parents=True, exist_ok=True)
    main(pasta)
