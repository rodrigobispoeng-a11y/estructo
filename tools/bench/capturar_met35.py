"""MET.35: capturas das cargas em nó, em barra e em plano sobre a estrutura metálica: um galpão de barras com telhado de duas águas.

QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1760x1000x24" python tools/bench/capturar_met35.py <pasta de saída>"""
import os
import sys


def galpao():
    from estructo.modelo import barras_metalicas as bm
    from estructo.modelo import casos_carga as cc
    from tools.bench.capturar_met20g import vazio
    p, e = vazio()

    def b(a, c, perfil, funcao="Barra", **k):
        e.barras_metalicas.append(bm.BarraMetalica(f"B{len(e.barras_metalicas) + 1}", inicio=a, fim=c, perfil=perfil, funcao=funcao, **k))
    for x in (0.0, 6.0, 12.0):
        for y in (0.0, 12.0):
            b((x, y, 0.0), (x, y, 6.0), "W 310 × 52,0", bm.PILAR)
            b((x, y, 6.0), (x, 6.0, 7.2), "W 310 × 38,7", "Viga de cobertura")
    for x in (0.0, 6.0):
        for y, z in ((0.0, 6.0), (3.0, 6.6), (6.0, 7.2), (9.0, 6.6), (12.0, 6.0)):
            b((x, y, z), (x + 6.0, y, z), "W 200 × 26,6", "Terça", articulada_inicio=True, articulada_fim=True)
    e.casos_carga.append(cc.CasoCarga("Neve", "Variável", "exemplo de caso do usuário"))
    return p, e


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from PySide6.QtCore import QPointF, Qt
    from PySide6.QtWidgets import QApplication

    from estructo.modelo import cargas_3d as c3
    from estructo.modelo import nos_metalicos as nm
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista_trabalho import quadro as qd
    from estructo_ui.vista_trabalho.quadro3d import CARGA_BARRA, CARGA_NO, CARGA_PLANO, EDITAR_CARGA
    saida = sys.argv[1]
    os.makedirs(saida, exist_ok=True)
    app = QApplication([])
    aplicar_tema(app)
    j = JanelaPrincipal()
    j.resize(1600, 900)
    j.show()
    projeto, ed = galpao()
    j.definir_projeto(projeto)

    def girar(n=20):
        for _ in range(n):
            app.processEvents()

    def foto(w, nome):
        girar()
        w.grab().save(os.path.join(saida, f"MET.35-{nome}.png"))
        print(nome, "|", janela.statusBar().currentMessage())
    janela = j.abrir_cargas_na_estrutura(CARGA_BARRA)
    foto(j, "0-ribbon")
    janela.resize(1500, 880)
    girar()
    janela.quadro_3d.enquadrar()
    painel = janela.painel_cargas

    def em(x, y, z):
        return next(b for b in ed.barras_metalicas if all(abs(p - q) < 1e-6 for p, q in zip([(u + v) / 2 for u, v in zip(b.inicio, b.fim)], (x, y, z))))
    barra = CARGA_BARRA
    for carga, ids in ((c3.CargaNaBarra(valor=2.5), [em(3.0, y, z).id for y, z in ((0.0, 6.0), (12.0, 6.0))]),
                       (c3.CargaNaBarra(c3.TRAPEZOIDAL, 1.5, 4.0, 1.0, 5.0, natureza="Variável"), [em(9.0, 0.0, 6.0).id]),
                       (c3.CargaNaBarra(c3.CONCENTRADA, 12.0, inicio=2.0, natureza="Variável"), [em(9.0, 6.0, 7.2).id]),
                       (c3.CargaNaBarra(c3.TRIANGULAR, 3.0, pico=6.0, direcao=c3.X), [em(0.0, y, 3.0).id for y in (0.0, 12.0)]),
                       (c3.CargaNaBarra(c3.MOMENTO, 15.0, inicio=4.0, direcao=c3.Y, natureza="Variável"), [em(12.0, 0.0, 3.0).id])):
        painel.guardadas[barra] = carga
        painel.para_lancar(barra, painel.casos)
        assert janela.lancar_em_pecas(ids), janela.statusBar().currentMessage()
        girar()
    foto(janela, "1-barras")
    neve = f"Variável|{ed.casos_carga[0].id}"
    janela.usar(CARGA_NO)
    painel.guardadas[CARGA_NO] = nm.CargaNoNo("Variável", fx=8.0, fz=20.0)
    painel.para_lancar(CARGA_NO, painel.casos)
    assert janela.lancar_em_nos([(x, 0.0, 6.0) for x in (0.0, 6.0, 12.0)]), janela.statusBar().currentMessage()
    foto(janela, "2-nos")
    janela.usar(CARGA_PLANO)
    cartao = painel.cartoes[0]
    cartao.valor.definir_valor(0.75)
    cartao.caso.definir_valor(neve)
    cartao.projetada.setChecked(True)
    for q in ((0.0, 6.0, 7.2), (12.0, 6.0, 7.2), (12.0, 12.0, 6.0)):
        janela.quadro_3d.marcar(q)
    janela.quadro_3d.apontar(QPointF(*janela.quadro_3d._camera().na_tela((0.0, 12.0, 6.0))), Qt.KeyboardModifier.NoModifier)  # noqa: SLF001
    foto(janela, "3-marcar-plano")
    janela.quadro_3d.marcar((0.0, 12.0, 6.0))
    janela.quadro_3d.marcar((0.0, 6.0, 7.2))
    girar()
    print(janela.statusBar().currentMessage(), len(ed.cargas_de_plano))
    janela.editar_carga("Plano", ed.cargas_de_plano[0].id)
    filtro = janela.filtro_de_casos
    filtro.todas.trigger()
    filtro.mostrar(neve)
    foto(janela, "4-plano")
    filtro.todas.trigger()
    filtro.mostrar("Variável|", False)
    menu = filtro.menu()
    menu.popup(filtro.mapToGlobal(filtro.rect().bottomLeft()))
    girar()
    tela = janela.grab()
    from PySide6.QtGui import QPainter
    p = QPainter(tela)
    p.drawPixmap(filtro.mapTo(janela, filtro.rect().bottomLeft()), menu.grab())
    p.end()
    tela.save(os.path.join(saida, "MET.35-8-filtro.png"))
    menu.close()
    janela.usar(qd.SELECIONAR)
    filtro.todas.trigger()
    for chave in list(filtro.acoes)[1:]:
        filtro.mostrar(chave, False)
    foto(janela, "9-peso-proprio")
    filtro.todas.trigger()
    janela.usar(EDITAR_CARGA)
    janela.editar_carga("Barra", em(9.0, 0.0, 6.0).id)
    foto(janela, "5-editar")
    janela.usar(qd.SELECIONAR)
    foto(janela, "6-todas")
    tabela = janela.abrir_tabela_de_cargas()
    foto(tabela, "7-tabela")
