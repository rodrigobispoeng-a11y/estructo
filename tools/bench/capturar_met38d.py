"""MET.38d: as ligações novas da biblioteca, criadas pelos cliques na obra do teste, e a folha com todos os cartões delas.

QT_SCALE_FACTOR=2 xvfb-run -a -s "-screen 0 3520x2000x24" python tools/bench/capturar_met38d.py <pasta de saída>"""
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]
ATE = {"1": 6, "2": 6, "3": 8, "4": 5, "5": 5, "6": 7, "7": 6, "8": 5, "9": 3}                    # o último número de cada categoria antes desta entrega
CENAS = (("base-nervuras", 25.0, 28.0, 760.0), ("base-travessas", 40.0, 28.0, 760.0), ("base-cisalhamento-cruz", 30.0, -24.0, 760.0),
         ("simples-pilar-travas", 40.0, 30.0, 900.0), ("simples-viga-mesas", 60.0, 24.0, 900.0), ("simples-viga-atras", 200.0, 30.0, 900.0))


def main(saida: Path) -> None:
    import numpy as np
    from PIL import Image, ImageDraw, ImageFont
    from PySide6.QtGui import QImage
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])

    from estructo.aplicacoes import catalogo_ligacoes as ct
    from estructo.modelo import comandos as cm
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista_trabalho.figura_da_ligacao import ALTURA, LARGURA, exemplo
    from estructo_ui.vista_trabalho.janela import JanelaVistaTrabalho
    aplicar_tema(app)
    quadros = []

    def imagem(w):
        app.processEvents()
        im = w.grab().toImage().convertToFormat(QImage.Format.Format_RGB888)
        return Image.frombytes("RGB", (im.width(), im.height()), bytes(im.constBits()), "raw", "RGB", im.bytesPerLine())

    for n, (ident, giro, altura, escala) in enumerate(CENAS, 1):
        m = ct.POR_ID[ident]
        projeto, e, ids = exemplo(m)
        historico = cm.Historico(projeto)
        v = JanelaVistaTrabalho(projeto, e, lambda dif, h=historico: h.executar(dif) or True)
        v.resize(1700, 960)
        v.show()
        v.abrir_3d()
        v.acao_rotulos.setChecked(False)
        v.caixa_nomes.setChecked(False)
        v.abas.setCurrentWidget(v.categorias)
        v.categorias.abrir_categoria(m.categoria)
        v.usar(ident)
        q = v.quadro_3d

        def olhar(q=q, giro=giro, altura=altura, escala=escala, alvo=(0.0, 0.0, 0.0 if m.categoria == ct.BASES else 1.2)):
            q.olhar(giro, altura)
            q.grab()
            q._ajustar = False  # noqa: SLF001
            q.camera.alvo, q.camera.escala = np.array(alvo), escala
            q.update()
            QTest.qWait(250)

        def filmar(ms, v=v):
            quadros.append((imagem(v).resize((1190, 672)), ms))
        olhar()
        filmar(1500)
        for i in ids:
            v._peca_clicada(i, False)  # noqa: SLF001
            olhar()
            filmar(1300)
        quadros[-1] = (quadros[-1][0], 2600)
        app.primaryScreen().grabWindow(v.winId()).save(str(saida / f"met38d-{n}-{ident}.png"))
        v.close()
    quadros[0][0].save(saida / "met38d-ligacoes-novas.gif", save_all=True, append_images=[im for im, _ms in quadros[1:]], duration=[ms for _im, ms in quadros], loop=0)

    # as figuras novas, uma faixa por categoria
    colunas, fonte = 6, ImageFont.truetype("DejaVuSans.ttf", 21)
    forte, w, h = ImageFont.truetype("DejaVuSans-Bold.ttf", 30), LARGURA * 3, ALTURA * 3
    faixas = [(c, [m for m in ct.MODELOS if m.categoria == c and int(m.codigo[1:]) > ATE[m.codigo[0]]]) for c in ct.CATEGORIAS]
    alto = sum(60 + (h + 76) * -(-len(ms) // colunas) for _c, ms in faixas)
    folha, y = Image.new("RGB", (colunas * (w + 16) + 24, alto + 20), "white"), 10
    d = ImageDraw.Draw(folha)
    for c, ms in faixas:
        d.text((20, y + 8), c, font=forte, fill="#1E2633")
        y += 60
        for k, m in enumerate(ms):
            x, topo = 20 + k % colunas * (w + 16), y + k // colunas * (h + 76)
            figura = Image.open(RAIZ / "estructo_ui" / "tema" / "ligacoes" / f"{m.id}.png").convert("RGBA")
            folha.paste(figura, (x, topo), figura)
            linhas, linha = [], ""
            for p in m.titulo.split():
                if d.textlength(f"{linha} {p}", font=fonte) > w - 6:
                    linhas, linha = [*linhas, linha], p
                else:
                    linha = f"{linha} {p}".strip()
            d.multiline_text((x + 4, topo + h + 4), "\n".join([*linhas, linha]), font=fonte, fill="#1E2633")
        y += (h + 76) * -(-len(ms) // colunas)
    folha.save(saida / "met38d-0-todas.png")


if __name__ == "__main__":
    pasta = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(tempfile.mkdtemp())
    pasta.mkdir(parents=True, exist_ok=True)
    main(pasta)
