"""MET.14l2h: o travejamento de perfis duplos criado pelos cliques no 3D, com chapas entre as costas, cantoneiras dobradas e travessas, e a prancha das peças.

QT_SCALE_FACTOR=2 xvfb-run -a -s "-screen 0 3520x2000x24" python tools/bench/capturar_met14l2h.py <pasta de saída>"""
import os
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tools" / "bench")]
os.environ["ESTRUCTO_PADROES_LIGACAO"] = str(Path(tempfile.mkdtemp()) / "padroes.json")
# (modelo, alvo da câmera, escala, giro, altura, o ponto clicado em cada peça)
CENAS = (
    ("travejamento-costas", (0.0, 0.0, 1.2), 1500.0, 300.0, -22.0, [(0.0, -0.01, 1.2)]),
    ("travejamento-dobrada", (0.0, 0.0, 1.2), 1500.0, 300.0, 30.0, [(0.05, -0.04, 1.238)]),
    ("travejamento-em-u", (0.0, 0.0, 1.2), 1400.0, 300.0, -32.0, [(0.05, -0.07, 1.2)]),
    ("travejamento-dois-perfis", (0.0, 0.0, 1.2), 1050.0, 300.0, 30.0, [(0.05, -0.15, 1.2), (0.25, 0.15, 1.27)]),
)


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

    def imagem(v):
        app.processEvents()
        im = v.grab().toImage().convertToFormat(QImage.Format.Format_RGB888)
        return Image.frombytes("RGB", (im.width(), im.height()), bytes(im.constBits()), "raw", "RGB", im.bytesPerLine())

    def passo(v, ident, k, ms):
        QTest.qWait(250)
        im = imagem(v)
        quadros.append((im.resize((1190, 672)), ms))
        if k == 9:
            im.save(saida / f"met14l2h-{[c[0] for c in CENAS].index(ident) + 1}-{ident}.png")

    for ident, alvo, escala, giro, altura, cliques in CENAS:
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
            passo(v, ident, k, 1400)
        if m.mais:
            v.aplicar_ligacao()
        passo(v, ident, 9, 2800)
        assert e.ligacoes_metalicas, ident
        v.close()
    quadros[0][0].save(saida / "met14l2h-macros.gif", save_all=True, append_images=[im for im, _ms in quadros[1:]], duration=[ms for _im, ms in quadros], loop=0)
    projeto, e = todos()
    em_3d(app, e, saida)
    prancha(projeto, e, saida)


def todos():
    """Um de cada, em barras de 2,4 m."""
    from estructo.aplicacoes import catalogo_ligacoes as ct
    from estructo.aplicacoes import ligar_pecas as lp
    from estructo.modelo import barras_metalicas as bm
    from estructo.modelo import comandos as cm
    from estructo.modelo import ligacoes_modelo as lm
    from estructo_ui.vista_trabalho.figura_da_ligacao import DE_COSTAS, EM_U, exemplo
    projeto, e, _ids = exemplo(ct.POR_ID["travejamento-costas"])
    h = cm.Historico(projeto)
    e.barras_metalicas.clear()
    for k, (perfis, valores) in enumerate((
            ([DE_COSTAS], {}), ([DE_COSTAS], {"prender": lm.PARAFUSADA}), ([DE_COSTAS], {"peca": lm.CANTONEIRA_DOBRADA}),
            ([EM_U], {"peca": lm.CANTONEIRA_DOBRADA, "prender": lm.PARAFUSADA, "face": lm.EMBAIXO}), (['U 6" × 12,20'] * 2, {}))):
        novas = [bm.BarraMetalica(f"B{k + 1}{'AB'[j]}", inicio=(0.0, 0.45 * k + 0.25 * j, 1.0), fim=(2.4, 0.45 * k + 0.25 * j, 1.0), perfil=p, funcao="Diagonal",
                                  angulo=3.141592653589793 if len(perfis) > 1 and not j or p == EM_U else 0.0) for j, p in enumerate(perfis)]
        e.barras_metalicas += novas
        h.executar(lm.lancar(e, lp.candidatas(e, lm.TRAVEJAMENTO, [b.id for b in novas], valores)))
    return projeto, e


def em_3d(app, e, saida: Path) -> None:
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    from estructo_ui.vista3d.janela import JanelaVista3D
    j = JanelaVista3D(e)
    j.resize(1600, 860)
    j.show()
    j.activateWindow()
    QTest.qWait(900)
    QTest.keyClick(j, Qt.Key.Key_F1)
    j.vista.desenhar_agora()
    QTest.qWait(300)
    k, g = app.primaryScreen().devicePixelRatio(), j.geometry()
    app.primaryScreen().grabWindow(0).copy(int(k * g.x()), int(k * g.y()), int(k * g.width()), int(k * g.height())).save(str(saida / "met14l2h-5-vista-3d.png"))
    j.close()


def prancha(projeto, e, saida: Path) -> None:
    """As folhas do último exemplo."""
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
    for k, x in enumerate(e.folhas):
        saida_folha.exportar_pdf(projeto, e, x, tmp, projeto.criterios_pranchas)
        png(tmp, saida / f"met14l2h-prancha-{k + 1}.png", 200)


if __name__ == "__main__":
    pasta = Path(sys.argv[1])
    pasta.mkdir(parents=True, exist_ok=True)
    main(pasta)
