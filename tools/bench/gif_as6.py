"""AS.6d e AS.6e em GIF: marcar a abertura circular e a poligonal na planta, a volta no 3D e o guarda-corpo entrando por cima do piso.

QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1760x1100x24" python tools/bench/gif_as6.py <pasta de saída>"""
import math
import os
import sys


class Gif:
    """Quadros da janela, em `largura` px. Uma paleta só para todos: o fundo não pisca e o arquivo encolhe."""

    def __init__(self, largura: int = 1100) -> None:
        self.largura, self.quadros, self.tempos = largura, [], []

    def foto(self, w, ms: int = 100) -> None:
        from PIL import Image
        from PySide6.QtGui import QImage
        from PySide6.QtWidgets import QApplication
        for _ in range(8):
            QApplication.processEvents()
        q = w.screen().grabWindow(w.winId()).toImage().convertToFormat(QImage.Format.Format_RGB888)
        im = Image.frombuffer("RGB", (q.width(), q.height()), bytes(q.constBits()), "raw", "RGB", q.bytesPerLine(), 1)
        self.quadros.append(im.resize((self.largura, round(q.height() * self.largura / q.width())), Image.Resampling.LANCZOS))
        self.tempos.append(ms)

    def gravar(self, caminho: str) -> None:
        from PIL import Image
        amostras = self.quadros[::max(1, len(self.quadros) // 6)]
        w, h = amostras[0].size
        junta = Image.new("RGB", (w, h * len(amostras)))
        for k, a in enumerate(amostras):
            junta.paste(a, (0, k * h))
        paleta = junta.quantize(128)
        fs = [f.quantize(palette=paleta, dither=Image.Dither.NONE) for f in self.quadros]
        fs[0].save(caminho, save_all=True, append_images=fs[1:], duration=self.tempos, loop=0)


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QSplitter

    from estructo.modelo import comandos as cm
    from estructo.modelo import conjuntos_metalicos as cj
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista3d.widget import Vista3D
    from estructo_ui.vista_trabalho.janela import JanelaVistaTrabalho
    from tests.test_macros_metalicas_met20d import _por
    from tools.bench.capturar_as6c import COTA, plataforma
    saida = sys.argv[1]
    os.makedirs(saida, exist_ok=True)
    app = QApplication([])
    aplicar_tema(app)
    projeto, ed = plataforma()
    piso = ed.conjuntos_metalicos[0]
    piso.parametros["requadro"] = cj.SEMPRE
    cm.aplicar(ed, cj.lancar(ed, cj.com_aberturas(piso, [], [])))

    w = JanelaVistaTrabalho(projeto, ed, lambda dif: cm.aplicar(ed, dif) or True)
    w.resize(1600, 950)
    w.show()
    w.recarregar()
    w.abrir_vista(next(v for v in w.vistas if v.nome == "Mezanino"))
    w._mostrar_macro(ed.conjuntos_metalicos[0])  # noqa: SLF001
    aberturas = Gif()
    aberturas.foto(w, 1000)

    def ate(de, para, passos=6):
        """O cursor anda até o ponto, com a linha elástica atrás, e o marca."""
        for k in range(1, passos + 1):
            onde = [a + (b - a) * k / passos for a, b in zip(de, para)]
            w.quadro._cursor = w.vista.no_plano((*onde, COTA))[:2]  # noqa: SLF001
            w.quadro.update()
            aberturas.foto(w, 70)
        w.quadro.marcar((*para, COTA))
        aberturas.foto(w, 250)
    w.painel.forma_abertura.setCurrentText(cj.CIRCULAR)
    w.marcar_abertura()
    ate((5.6, 3.2), (6.25, 2.4))
    ate((6.25, 2.4), (6.95, 2.4))
    aberturas.foto(w, 1200)
    w.painel.forma_abertura.setCurrentText(cj.POLIGONAL)
    w.marcar_abertura()
    pontos = [(3.05, 1.5), (4.45, 1.5), (4.45, 2.6), (3.95, 3.3), (3.05, 3.3)]
    for a, b in zip([(2.4, 1.0), *pontos], pontos):
        ate(a, b, 4)
    w.quadro.fechar_contorno()
    aberturas.foto(w, 1800)
    w.hide()

    def abrir_3d(j):
        j.definir_projeto(projeto)
        j.selecionar_na_arvore(j.nos["Edifícios"].child(0).data())
        j.abrir_editor(j.vista_principal.alvo)
        j.definir_arranjo("Planta e 3D")
        QTest.qWait(1500)                  # o 3D monta depois da planta
        (v3,) = [v for v in j.findChildren(Vista3D) if v.isVisible()]
        divisor = v3.parentWidget()
        while not isinstance(divisor, QSplitter):
            divisor = divisor.parentWidget()
        v3.definir_modo("edificio")
        divisor.setSizes([60, 1300])
        QTest.qWait(1200)
        v3._concluir_recorte()  # noqa: SLF001
        v3.definir_fundo_escuro(False)
        return v3

    def volta(gif, v3, ids, alturas, passos=24, de=-45.0, ate_=135.0):
        """Uma volta em torno de `ids`, da primeira altura do olhar até a última."""
        for k in range(passos + 1):
            u = k / passos
            a = math.radians(de + (ate_ - de) * u)
            v3.orientar((math.cos(a), math.sin(a), alturas[0] + (alturas[1] - alturas[0]) * u))
            v3.enquadrar(ids)
            QTest.qWait(20)
            gif.foto(v3, 900 if k in (0, passos) else 110)
    j = JanelaPrincipal()
    j.resize(1760, 1050)
    j.show()
    v3 = abrir_3d(j)
    (piso,) = ed.conjuntos_metalicos
    chapas = {q.id for q in ed.chapas_metalicas}
    pecas = [i for k, i in piso.criadas.items() if i in chapas and k.startswith("PL")]
    rodapes = [i for k, i in piso.criadas.items() if i in chapas and k.startswith("PL") and "R" in k and 2.5 < next(q for q in ed.chapas_metalicas if q.id == i).origem[0] < 7.5]
    giro = Gif(960)
    volta(giro, v3, rodapes, (1.0, 1.0), 20, -45.0, 45.0)
    volta(giro, v3, rodapes, (1.0, -0.8), 12, 45.0, 60.0)
    giro.gravar(os.path.join(saida, "AS.6e-3d.gif"))
    aberturas.gravar(os.path.join(saida, "AS.6e-marcar.gif"))

    guarda = Gif(960)
    v3.orientar((1, -1, 0.8))
    v3.enquadrar(pecas)
    QTest.qWait(200)
    guarda.foto(v3, 1500)
    _por(ed, cj.GUARDA_CORPO, base=[piso.id], onde=cj.SO_ABERTURAS)
    v3 = abrir_3d(j)
    volta(guarda, v3, pecas, (0.8, 0.8), 24, -45.0, 60.0)
    guarda.gravar(os.path.join(saida, "AS.6d-guarda-corpo.gif"))
    sys.stdout.flush()
    os._exit(0)
