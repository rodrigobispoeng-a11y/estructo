"""AS.4s: o canto da treliça de banzo em perfil I na calculadora «Ligação metálica»: a modelagem, a verificação e o uso (quadros do GIF).

xvfb-run -a -s "-screen 0 1760x1000x24" env QT_QPA_PLATFORM=xcb python tools/bench/capturar_as4s.py <pasta de saída>"""
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ)]


def main(saida: Path) -> None:
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from estructo.aco import ligacao_tipos as lt
    from estructo_ui.janelas import calculadora_ligacao_metalica as cl
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app)
    saida.mkdir(parents=True, exist_ok=True)
    w = cl.CalculadoraLigacaoMetalica(calcular_ao_abrir=False)
    w.resize(1760, 1000)
    w.show()
    quadros = []

    def foto(nome: str = "", espera: int = 1500) -> None:
        QTest.qWait(espera)
        tela = app.primaryScreen().grabWindow(w.winId())
        quadros.append(tela)
        tela.save(str(saida / (f"AS.4s-{nome}.png" if nome else f"quadro-{len(quadros):02d}.png")))

    foto()
    w.tipo.setCurrentIndex(w.tipo.findData(lt.CANTO))
    w.viga.setCurrentText("W 150 × 22,5")
    w.pilar.setCurrentText("W 150 × 22,5")
    foto()
    w.escolher_item(cl.PORTICO)
    w.inclinacao.setValue(53.3)                             # a tangente do banzo curvo junto do apoio
    foto()
    w.escolher_item(cl.BARRAS)
    w.barras.item(0, 2).setText("-30")
    foto("modelagem")
    w.escolher_item(cl.CHAPA)
    foto()
    w.escolher_item(cl.PARAFUSOS)
    foto("parafusos")
    w.escolher_item(cl.ESFORCOS_ITEM)
    foto()
    w.calcular()
    foto("verificacao")
    w.ver(cl.VON_MISES)
    foto("tensoes")
    w.exportador.exportar_pdf(str(saida / "AS.4s-memorial.pdf"))
    print(w.resultado.aproveitamento, w.resultado.ok)
    from PIL import Image
    ims = [Image.fromqpixmap(q).convert("RGB").resize((1144, 650)) for q in quadros]
    ims[0].save(saida / "AS.4s-uso.gif", save_all=True, append_images=ims[1:], duration=[1500] * (len(ims) - 1) + [3500], loop=0)
    for q in saida.glob("quadro-*.png"):
        q.unlink()


if __name__ == "__main__":
    main(Path(sys.argv[1]))
