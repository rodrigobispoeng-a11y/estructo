"""MET.35d: capturas e GIF dos comprimentos de flambagem e travamento digitados na barra, no galpão da MET.35.

QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1760x1000x24" python tools/bench/capturar_met35d.py <pasta de saída>"""
import os
import sys

if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from types import SimpleNamespace

    from PySide6.QtCore import QPointF
    from PySide6.QtGui import QColor, QPainter, QPen
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QWidget

    from estructo.aco import relatorio
    from estructo.aco import verificacao_edificio as ve
    from estructo.analitico import cargas, portico
    from estructo.analitico import combinacoes as cm
    from estructo.execucao_global import ResultadoGlobal
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas.relatorio_global import NavegadorRelatorios
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista_trabalho.quadro import SELECIONAR
    from tools.bench.capturar_met35 import galpao
    saida = sys.argv[1]
    os.makedirs(saida, exist_ok=True)
    app = QApplication([])
    aplicar_tema(app)
    j = JanelaPrincipal()
    j.resize(1600, 900)
    j.show()
    projeto, _ed = galpao()
    j.definir_projeto(projeto)
    ed = j.projeto.edificios[0]
    for b in ed.barras_metalicas:
        if b.funcao == "Viga de cobertura":
            b.carga_permanente, b.carga_variavel = 2.0, 6.0
    quadros = []

    def girar(n=25):
        for _ in range(n):
            app.processEvents()

    def verificar():
        s = cargas.carregar_portico(j.projeto, ed, portico.gerar(j.projeto, ed))
        r = ve.verificar(j.projeto, ed, (s, cm.resolver_casos(s)))
        j.resultado_global = (ed.id, ResultadoGlobal((), metalicas=r), "", 0.0)
        return r
    verificar()
    janela = j.abrir_nos_e_barras()
    janela.resize(1500, 880)
    girar()
    janela.usar(SELECIONAR)
    for chave in list(janela.filtro_de_casos.acoes):
        janela.filtro_de_casos.mostrar(chave, False)
    janela.quadro_3d.mostrar_nomes = False
    janela.quadro_3d.olhar(-60.0, 30.0)
    janela.quadro_3d.enquadrar()

    def quadro(alvo=None, vezes=1):
        girar()
        tela = janela.grab()
        if alvo is not None:
            p = QPainter(tela)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setPen(QPen(QColor("#C0392B"), 3))
            p.drawEllipse(QPointF(alvo.mapTo(janela, alvo.rect().center())), 13, 13)
            p.end()
        quadros.extend([tela] * vezes)
        return tela

    def foto(nome):
        quadro(vezes=2).save(os.path.join(saida, f"MET.35d-{nome}.png"))
    viga = next(b for b in ed.barras_metalicas if b.funcao == "Viga de cobertura")
    quadro(vezes=2)
    painel = janela.propriedades

    def escolher(ids):
        janela.definir_selecao(ids)
        janela.elementoClicado.emit("", False)
        girar()
    escolher({viga.id})
    for nome, grupo in painel.grupos.items():
        if nome != "Flambagem e travamentos":
            grupo.botao.setChecked(False)
    girar()
    painel.rolagem.ensureWidgetVisible(painel.campos["flamb_lb_baixo"], 0, 60)
    foto("1-no-automatico")
    for chave, texto in (("kly", "3,00"), ("lb_cima", "3,00"), ("lb_baixo", "3,00")):
        campo = painel.campos[f"flamb_{chave}"].editor
        campo.setFocus()
        quadro(campo)
        QTest.keyClicks(campo, texto)
        quadro(campo, 2)
    foto("2-digitados")
    painel._aplicar()  # noqa: SLF001
    girar()
    print(viga.flambagem)
    r = verificar()
    ctx = SimpleNamespace(resultado=SimpleNamespace(metalicas=r), edificio=ed, projeto=j.projeto)
    dona = QWidget()
    dona.contexto = ctx
    folha = NavegadorRelatorios(dona)
    dona.resize(1100, 560)
    dona.show()
    folha.setHtml(relatorio.pagina_do_elemento(ctx, viga.id))
    folha.resize(1100, 560)
    folha.show()
    girar()
    folha.grab().save(os.path.join(saida, "MET.35d-3-relatorio.png"))
    escolher(set())
    escolher({viga.id})
    painel.rolagem.ensureWidgetVisible(painel.campos["flamb_lb_baixo"], 0, 60)
    quadro(vezes=3)
    from PIL import Image
    imagens = []
    for tela in quadros:
        m = tela.toImage().convertToFormat(tela.toImage().Format.Format_RGB888)
        imagens.append(Image.frombytes("RGB", (m.width(), m.height()), bytes(m.constBits()), "raw", "RGB", m.bytesPerLine()).resize(
            (1100, round(1100 * m.height() / m.width())), Image.Resampling.LANCZOS))
    imagens[0].save(os.path.join(saida, "MET.35d-uso.gif"), save_all=True, append_images=imagens[1:], duration=800, loop=0)
