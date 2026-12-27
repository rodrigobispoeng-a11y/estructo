"""MET.38: a biblioteca de ligações por categoria, a peça errada recusada, a ligação criada pelo último clique, a emenda, a calculadora e o tema escuro.
MET.38c: a procura pelo código, a estrela das favoritas e o padrão do usuário, da janela de salvar ao uso.

QT_SCALE_FACTOR=2 xvfb-run -a -s "-screen 0 3520x2000x24" python tools/bench/capturar_met38.py <pasta de saída>"""
import os
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]
os.environ["ESTRUCTO_PADROES_LIGACAO"] = str(Path(tempfile.mkdtemp()) / "padroes.json")
FONTE = "DejaVuSans-Bold.ttf"


def main(saida: Path) -> None:
    from PIL import Image, ImageDraw, ImageFont
    from PySide6.QtCore import QSettings, Qt, QTimer
    from PySide6.QtGui import QImage
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from test_macros_de_ligacao_met28 import galpao

    from estructo.aplicacoes import catalogo_ligacoes as ct
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app)
    quadros = []                                              # do filme: (imagem, ms)

    def abrir(categoria):
        j = JanelaPrincipal(QSettings(tempfile.mktemp(), QSettings.Format.IniFormat))
        j.definir_projeto(galpao().projeto)
        v = j.abrir_ligacoes_por_categoria()
        v.resize(1700, 960)
        v.acao_rotulos.setChecked(False)
        v.caixa_nomes.setChecked(False)
        v.usar("selecionar")
        v.categorias.abrir_categoria(categoria)
        return j, j.projeto.edificios[0], v, v.quadro_3d

    def olhar(q, alvo, escala, giro, altura):
        q.olhar(giro, altura)
        q.grab()
        q._ajustar = False  # noqa: SLF001
        q.camera.alvo, q.camera.escala = alvo, escala
        q.update()

    def imagem(v):
        app.processEvents()
        im = v.grab().toImage().convertToFormat(QImage.Format.Format_RGB888)
        return Image.frombytes("RGB", (im.width(), im.height()), bytes(im.constBits()), "raw", "RGB", im.bytesPerLine())

    def filmar(v, ms):
        QTest.qWait(80)
        quadros.append((imagem(v).resize((1190, 672)), ms))

    def foto(v, nome):
        QTest.qWait(400)
        app.primaryScreen().grabWindow(v.winId()).save(str(saida / f"met38-{nome}.png"))

    def clicar(q, ponto):
        QTest.mouseClick(q, Qt.MouseButton.LeftButton, pos=q._t(ponto).toPoint())  # noqa: SLF001

    def cartao(v, ident):
        lista = v.categorias.cartoes
        item = lista.item(v.categorias.mostrados().index(ident))
        QTest.mouseClick(lista.viewport(), Qt.MouseButton.LeftButton, pos=lista.visualItemRect(item).center())

    j, e, v, q = abrir(ct.ENGASTADAS)
    v1 = e.pavimentos[1].vigas[0]
    cota = next(x.peca.a[2] for x in q.conteudo.pecas if x.peca.id == v1.id)
    no_pilar, na_viga = (0.0, 0.0, cota - 0.45), (0.45, 0.0, cota)
    olhar(q, (0.1, 0.0, cota - 0.24), 860.0, 25.0, 18.0)
    filmar(v, 1400)
    cartao(v, "topo-pilar-estendida")
    foto(v, "1-escolhida")
    filmar(v, 2200)
    clicar(q, na_viga)                                        # fora de ordem
    foto(v, "2-fora-de-ordem")
    filmar(v, 2400)
    clicar(q, no_pilar)
    foto(v, "3-segundo-passo")
    filmar(v, 2200)
    clicar(q, na_viga)
    foto(v, "4-criada")
    filmar(v, 3000)
    quadros[0][0].save(saida / "met38-biblioteca.gif", save_all=True, append_images=[im for im, _ms in quadros[1:]], duration=[ms for _im, ms in quadros], loop=0)

    v.usar("selecionar")
    v._peca_clicada("", False)  # noqa: SLF001
    olhar(q, (3.0, 0.0, cota), 420.0, 25.0, 18.0)
    v.usar("talas")
    clicar(q, (2.2, 0.0, cota))
    foto(v, "5-emenda")
    v._esc()  # noqa: SLF001
    v.categorias.procura.setText("mísula")
    foto(v, "6-procura")
    v.categorias.procura.clear()

    # MET.38c: do código ao padrão do usuário
    quadros.clear()
    olhar(q, (0.1, 0.0, cota - 0.24), 860.0, 25.0, 18.0)
    v._peca_clicada("", False)  # noqa: SLF001
    if e.ligacoes_metalicas:
        v.desfazer() if v.desfazer else None
    b = v.categorias
    b.abrir_categoria(ct.ENGASTADAS)
    for ident in ("topo-pilar", "base-quimico", "talas", "no-parafusado"):
        b.padroes.favoritar(ident)
    b.abrir_categoria("Favoritas")
    foto(v, "10-favoritas")
    filmar(v, 2000)
    b.procura.setText("203")
    foto(v, "11-codigo")
    filmar(v, 1800)
    b.procura.returnPressed.emit()
    filmar(v, 1500)
    v.painel_ligacao.campos["espessura"].definir_valor(31.5)
    v.painel_ligacao.campos["sobra_cima"].definir_valor(120.0)
    filmar(v, 1500)

    def na_janela():
        w = app.activeModalWidget()
        w.nome.setText("Topo com chapa de 31,5 mm, padrão do escritório")
        app.processEvents()
        QTest.qWait(300)
        imagem(w).save(saida / "met38-12-salvar.png")
        quadros.append((colar(imagem(v), imagem(w)).resize((1190, 672)), 2600))
        w.accept()

    def colar(fundo, janela):
        fundo.paste(janela, ((fundo.width - janela.width) // 2, (fundo.height - janela.height) // 2))
        return fundo
    QTimer.singleShot(300, na_janela)
    v.painel_ligacao.botao_padrao.click()
    b.procura.clear()
    filmar(v, 1800)
    padrao = next(m.id for m in b.por_id.values() if m.do_usuario)
    v.usar("selecionar")
    cartao(v, padrao)
    foto(v, "13-padrao")
    filmar(v, 2200)
    clicar(q, no_pilar)
    filmar(v, 1500)
    clicar(q, na_viga)
    foto(v, "14-padrao-criado")
    filmar(v, 3000)
    quadros[0][0].save(saida / "met38-padroes.gif", save_all=True, append_images=[im for im, _ms in quadros[1:]], duration=[ms for _im, ms in quadros], loop=0)
    menu = b.menu_de(padrao)
    menu.popup(v.mapToGlobal(v.rect().center()))
    QTest.qWait(200)
    imagem(menu).save(saida / "met38-15-menu.png")
    menu.close()

    # todos os cartões numa folha, uma faixa por categoria
    v.categorias.setParent(None)
    v.categorias.resize(1130, 900)
    v.categorias.show()
    faixas, lista = [], v.categorias.cartoes
    for nome_da in ct.CATEGORIAS:
        v.categorias.abrir_categoria(nome_da)
        im = imagem(lista)
        fim = max(lista.visualItemRect(lista.item(i)).bottom() for i in range(lista.count())) + 6
        faixas.append((v.categorias.categoria(), im.crop((0, 0, im.width, min(round(fim * lista.devicePixelRatioF()), im.height)))))
    folha = Image.new("RGB", (faixas[0][1].width + 40, sum(im.height + 70 for _n, im in faixas) + 20), "white")
    fonte, y = ImageFont.truetype(FONTE, 34), 14
    for nome, im in faixas:
        ImageDraw.Draw(folha).text((24, y), nome, font=fonte, fill="#1E2633")
        folha.paste(im, (20, y + 48))
        y += im.height + 70
    folha.save(saida / "met38-9-todas.png")
    v.hide()
    j.resize(1700, 900)
    j.show()
    j.ribbon.mostrar_etapa(2)
    j.ribbon.setCurrentIndex(j.ribbon.nomes_das_abas().index("Ligações e fabricação"))
    foto(j, "7-janela-principal")

    aplicar_tema(app, "escuro")
    _j, _e, v, q = abrir(ct.NOS)
    v.usar("no-parafusado")
    foto(v, "8-escuro")


if __name__ == "__main__":
    pasta = Path(sys.argv[1])
    pasta.mkdir(parents=True, exist_ok=True)
    main(pasta)
