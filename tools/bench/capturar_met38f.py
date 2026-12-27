"""MET.38f: a tampa, as duas vigas no mesmo apoio, os tubos parafusados e o joelho com diagonal criados pelos cliques na ordem, e a prancha da chapa em bisel.

QT_SCALE_FACTOR=2 xvfb-run -a -s "-screen 0 3520x2000x24" python tools/bench/capturar_met38f.py <pasta de saída>"""
import os
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tools" / "bench")]
os.environ["ESTRUCTO_PADROES_LIGACAO"] = str(Path(tempfile.mkdtemp()) / "padroes.json")
# modelo → (alvo da câmera, escala, giro, altura, o ponto clicado em cada peça)
CENAS = {
    "tampa": ((0.0, 0.0, 0.95), 900.0, 300.0, 28.0, [(0.0, -0.075, 0.95)]),
    "duas-vigas-pilar": ((0.0, 0.0, 1.2), 760.0, 115.0, 20.0, [(0.0, 0.10, 1.75), (0.75, 0.0, 1.2), (-0.75, 0.0, 1.2)]),
    "duas-vigas-atravessa": ((0.0, 0.0, 1.2), 760.0, 115.0, 20.0, [(0.0, 0.075, 1.75), (0.75, 0.0, 1.2), (-0.75, 0.0, 1.2)]),
    "no-tubo-rasgada": ((0.35, 0.0, 1.2), 760.0, 70.0, 14.0, [(0.0, 0.10, 0.7), (1.0, 0.0, 1.98), (1.0, 0.0, 0.42)]),
    "no-tubo-sanduiche": ((0.35, 0.0, 1.2), 760.0, 290.0, 14.0, [(0.0, -0.10, 0.7), (1.0, 0.0, 1.98), (1.0, 0.0, 0.42)]),
    "joelho-reforco-diagonal": ((0.12, 0.0, 2.38), 1000.0, 300.0, 14.0, [(0.0, -0.08, 1.98), (0.6, 0.0, 2.46)]),
}
GUARDAR = {("tampa", 0): "1-tampa-passo", ("duas-vigas-pilar", 2): "2-duas-vigas-ultimo-passo", ("duas-vigas-atravessa", 3): "3-chapa-que-atravessa", ("no-tubo-rasgada", 9): "4-tubo-rasgado",
           ("no-tubo-sanduiche", 9): "5-tubo-sanduiche", ("joelho-reforco-diagonal", 2): "6-joelho-diagonal"}


def main(saida: Path) -> None:
    from PIL import Image
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QImage
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])

    from estructo.aplicacoes import catalogo_ligacoes as ct
    from estructo.modelo import comandos as cm
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista_trabalho.figura_da_ligacao import exemplo
    from estructo_ui.vista_trabalho.janela import JanelaVistaTrabalho
    aplicar_tema(app)
    quadros = []                                              # do filme: (imagem, ms)
    ultimo = None

    def imagem(v):
        app.processEvents()
        im = v.grab().toImage().convertToFormat(QImage.Format.Format_RGB888)
        return Image.frombytes("RGB", (im.width(), im.height()), bytes(im.constBits()), "raw", "RGB", im.bytesPerLine())

    def passo(v, ident, k, ms):
        QTest.qWait(250)
        im = imagem(v)
        quadros.append((im.resize((1190, 672)), ms))
        if (ident, k) in GUARDAR:
            im.save(saida / f"met38f-{GUARDAR[ident, k]}.png")

    for ident, (alvo, escala, giro, altura, cliques) in CENAS.items():
        m = ct.POR_ID[ident]
        projeto, e, ids = exemplo(m)
        h = cm.Historico(projeto)
        v = JanelaVistaTrabalho(projeto, e, lambda dif, h=h: h.executar(dif) or True)
        v.resize(1700, 960)
        v.show()
        v.abrir_3d()
        v.abrir_categorias()
        v.acao_rotulos.setChecked(False)
        v.caixa_nomes.setChecked(False)
        v.categorias.abrir_categoria(m.categoria)
        q = v.quadro_3d
        q.olhar(giro, altura)
        q.grab()
        q._ajustar = False  # noqa: SLF001
        q.camera.alvo, q.camera.escala = alvo, escala
        q.update()
        lista = v.categorias.cartoes
        item = lista.item(v.categorias.mostrados().index(ident))
        lista.scrollToItem(item)
        QTest.mouseClick(lista.viewport(), Qt.MouseButton.LeftButton, pos=lista.visualItemRect(item).center())
        passo(v, ident, 0, 1600)
        for k, (onde, i) in enumerate(zip(cliques, ids), 1):
            QTest.mouseClick(q, Qt.MouseButton.LeftButton, pos=q._t(onde).toPoint())  # noqa: SLF001
            assert i in v.ordem or v.ligacao is not None, (ident, k, v.rotulo_instrucao.text())
            passo(v, ident, k, 1400 if k < len(cliques) else 2600)
        if m.mais:
            v.aplicar_ligacao()
            passo(v, ident, 9, 2600)
        assert e.ligacoes_metalicas, ident
        v.close()
        ultimo = projeto, e
    quadros[0][0].save(saida / "met38f-macros.gif", save_all=True, append_images=[im for im, _ms in quadros[1:]], duration=[ms for _im, ms in quadros], loop=0)
    prancha(*ultimo, saida)


def prancha(projeto, e, saida: Path) -> None:
    """A folha das chapas do joelho, com a diagonal em bisel."""
    from capturar_pre11d import png

    from estructo.desenho import etapas_detalhamento as ed
    from estructo.desenho import gerar_folhas as gf
    from estructo.desenho import saida_folha
    from estructo.modelo import comandos as cm
    cm.aplicar(e, ed.estrutura_metalica(projeto, e).diferenca)
    f = gf.gerar(e, (gf.METALICAS,), None, projeto.criterios_pranchas)
    e.folhas += f.novas
    cm.aplicar(e, f.diferenca)
    tmp = Path(tempfile.mkdtemp()) / "f.pdf"
    x = next(x for x in e.folhas if "chapas" in x.titulo)
    saida_folha.exportar_pdf(projeto, e, x, tmp, projeto.criterios_pranchas)
    png(tmp, saida / "met38f-7-prancha.png", 200)


if __name__ == "__main__":
    pasta = Path(sys.argv[1])
    pasta.mkdir(parents=True, exist_ok=True)
    main(pasta)
