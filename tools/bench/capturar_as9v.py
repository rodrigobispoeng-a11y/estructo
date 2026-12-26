"""AS.9v: a telha à flexão entre os apoios: a macro da parede, o relatório antes e depois e o GIF do uso.

QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1760x1100x24" python tools/bench/capturar_as9v.py <pasta de saída>"""
import os
import sys

TAMANHO = (1200, 700)

if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from types import SimpleNamespace

    from PIL import Image, ImageDraw, ImageFont
    from PySide6.QtGui import QImage
    from PySide6.QtWidgets import QApplication, QScrollArea, QVBoxLayout, QWidget

    from estructo import relatorios_resultados as rr
    from estructo.aco import relatorio as ra
    from estructo.modelo import conjuntos_metalicos as cj
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas.relatorio_global import NavegadorRelatorios
    from estructo_ui.tema.qt import aplicar_tema
    from tests.test_calha_na_parede_as9q import _com_parede, _verificador
    from tests.test_macros_metalicas_met20e import _vento
    saida = sys.argv[1]
    os.makedirs(saida, exist_ok=True)
    app = QApplication([])
    aplicar_tema(app)
    letra, quadros, tempos = ImageFont.truetype("DejaVuSans.ttf", 20), [], []

    def quadro(w, texto, ms, nome=""):
        for _ in range(40):
            app.processEvents()
        q = w.screen().grabWindow(w.winId()).toImage().convertToFormat(QImage.Format.Format_RGB888)
        imagem = Image.frombuffer("RGB", (q.width(), q.height()), bytes(q.constBits()), "raw", "RGB", q.bytesPerLine(), 1).copy()
        if nome:
            imagem.save(os.path.join(saida, f"AS.9v-{nome}.png"))
        imagem.thumbnail(TAMANHO)
        folha = Image.new("RGB", (TAMANHO[0], TAMANHO[1] + 40), "white")
        folha.paste(imagem, ((TAMANHO[0] - imagem.width) // 2, 0))
        ImageDraw.Draw(folha).text((14, TAMANHO[1] + 8), texto, fill="#202D29", font=letra)
        quadros.append(folha)
        tempos.append(ms)

    projeto, ed, telha = _com_parede(telha_na_parede=True)
    _vento(ed, cobertura=True, v0=35.0, categoria="IV")
    parede = next(c for c in ed.conjuntos_metalicos if c.tipo == cj.REVESTIR)
    metalicas = _verificador(projeto, ed).resultado()
    folha = QWidget()
    folha.contexto = None
    navegador = NavegadorRelatorios(folha)
    QVBoxLayout(folha).addWidget(navegador)
    folha.resize(1500, 870)

    def relatorio(texto, ms, nome=""):
        ctx = SimpleNamespace(projeto=projeto, edificio=ed, resultado=SimpleNamespace(metalicas=metalicas))
        navegador.setHtml(rr._pagina("".join(ra._flexao(ctx, metalicas))))  # noqa: SLF001
        folha.show()
        folha.raise_()
        quadro(folha, texto, ms, nome)
        folha.hide()

    j = JanelaPrincipal()
    j.resize(1700, 1000)
    j.show()
    j.definir_projeto(projeto)
    w = j.abrir_macro_metalica(cj.REVESTIR)
    w.resize(1600, 930)
    w.abrir_vista(next(v for v in w.vistas if v.nome == "Pilares P1, P3, P5, P7"))
    w.caixa_fora.setChecked(True)

    def macro(texto, ms, nome="", **valores):
        w.show()
        w.raise_()
        w.abrir_macro(parede.id)
        for chave, v in valores.items():
            campo = w.painel.campos[chave]
            (campo.definir_valor if hasattr(campo, "definir_valor") else campo.setValue)(v)
        if valores:
            w.aplicar_macro()
        for _ in range(10):
            app.processEvents()
        for area in w.findChildren(QScrollArea):
            area.ensureWidgetVisible(w.painel.campos["pontas"])
        quadro(w, texto, ms, nome)
        w.hide()

    macro("Telha da parede, de 0,43 mm, livre no pé", 2400)
    relatorio("O balanço do pé não atende, e o relatório diz o que resolve", 4000, "relatorio-antes")
    macro("A telha é presa no pé: «Pontas da telha»", 2600, "macro", pontas=cj.NO_PE)
    relatorio("A conta sai na hora, com o vento do último processamento", 4000, "relatorio-depois")
    j.hide()

    paleta = [q.quantize(128) for q in quadros]
    paleta[0].save(os.path.join(saida, "AS.9v-uso.gif"), save_all=True, append_images=paleta[1:], duration=tempos, loop=0)
    sys.stdout.flush()
    os._exit(0)
