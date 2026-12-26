"""AS.4t: o canto da treliça de banzo em perfil I, das «Ligações do projeto» ao 3D e à folha, antes e depois do cálculo. A análise é de verdade.

xvfb-run -a -s "-screen 0 1760x1100x24" env QT_QPA_PLATFORM=xcb python tools/bench/capturar_as4t.py <pasta de saída>"""
import copy
import math
import os
import sys

if __name__ == "__main__":
    RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    sys.path[:0] = [RAIZ, os.path.join(RAIZ, "tools", "bench"), os.path.join(RAIZ, "tests")]
    import capturar_as4a
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication

    from estructo.aplicacoes import importar_ligacoes as il
    from estructo.aplicacoes import ligacoes_do_projeto as lj
    from estructo.modelo import ligacoes_modelo as lgm
    from estructo.modelo import ligacoes_projeto as lgp
    from estructo.modelo import nos_metalicos as nm
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista_trabalho import quadro as qd
    from tests.test_canto_nas_ligacoes_do_projeto_as4t import girada
    from tests.test_macros_de_ligacao_met28 import fazer
    saida = sys.argv[1]
    os.makedirs(saida, exist_ok=True)
    app = QApplication([])
    aplicar_tema(app)
    quadros = []

    def foto(janela, nome: str) -> None:
        janela.raise_()
        QTest.qWait(900)
        tela = app.primaryScreen().grabWindow(janela.winId())
        tela.save(os.path.join(saida, f"AS.4t-{nome}.png"))
        quadros.append(tela)
        print(nome, flush=True)

    g = girada()
    e = g.e
    for k in range(1, 8):                                    # 5 kN em cada nó do banzo superior
        x = 1.5 * k
        e.nos_metalicos.append(nm.NoMetalico(ponto=(x, 0.0, g.z + 1.5 - 12.75 + math.sqrt(12.75**2 - (x - 6) ** 2)), cargas=[nm.CargaNoNo(fz=5.0)]))
    # o canto como a macro o desenha, ainda sem cálculo
    for m, d in (("M1", "D1"), ("M9", "D8")):
        fazer(g, lgm.TOPO, g.b["BS1"], g.b[m])
        fazer(g, lgm.NO, g.b[m], g.b["BS1"], g.b[d])
    p = copy.deepcopy(g.projeto)
    capturar_as4a.folhas(p, p.edificios[0], saida, "AS.4t-antes")
    print([a.mensagem for a in il.avisos_da_central(g.projeto, e) if a.codigo == "ACO-08"])
    j = JanelaPrincipal()
    j.definir_projeto(g.projeto)
    lista = j.ligacoes.abrir_lista()
    lista.resize(1500, 700)
    lista.sugerir_bt.click()
    QTest.qWait(300)

    def abrir_o_canto() -> None:
        lista.arvore.clearSelection()
        for i in range(lista.arvore.topLevelItemCount()):
            item = lista.arvore.topLevelItem(i)
            item.setExpanded(item.text(0).startswith(canto.nome))
            if item.isExpanded():
                item.setSelected(True)
                lista.arvore.scrollToItem(item.child(item.childCount() - 1))
    canto = next(x for x in e.ligacoes_projeto if x.no == lgp.CANTO)
    print(canto.nome, len(canto.lugares), canto.entrada["casos"])
    abrir_o_canto()
    foto(lista, "1-lista-antes")
    y, a = lj.ajustar(copy.deepcopy(canto))
    print("ajustar:", a.ok, a.motivo, y.resultado)
    j.ligacoes.guardar(y)
    j.ligacoes.abrir(canto.id)
    calc = j.ligacoes.calculadoras[canto.id].calc
    calc.resize(1700, 1000)
    calc.calcular()
    foto(calc, "2-calculadora")
    x = next(x for x in e.ligacoes_projeto if x.id == canto.id)
    print(il.situacao(e, x, j.ligacoes.chave(), g.projeto))
    vista = j.abrir_vista_de_trabalho()
    vista.resize(1700, 1000)
    vista.acao_rotulos.setChecked(False)
    vista.abrir_3d()
    vista.usar(qd.SELECIONAR)

    def de_perto(nome: str) -> None:
        q = vista.quadro_3d
        vista.definir_selecao(())
        q.olhar(250.0, 12.0)
        q.grab()
        q._ajustar = False                                                           # noqa: SLF001
        q.camera.alvo, q.camera.escala = (0.35, 0.0, g.z + 0.05), 620.0
        foto(vista, nome)
    de_perto("3-modelo-antes")
    j.ligacoes.importar([canto.id])
    de_perto("4-modelo-depois")
    calc.close()
    abrir_o_canto()
    foto(lista, "5-lista-depois")
    print([a.mensagem for a in il.avisos_da_central(g.projeto, e) if a.codigo == "ACO-08"], len(il.cantos_aceitos(g.projeto, e, j.ligacoes.chave())))
    capturar_as4a.folhas(g.projeto, e, saida, "AS.4t-depois")
    from PIL import Image
    ims = [Image.fromqpixmap(q).convert("RGB") for q in quadros]
    telas = []
    for im in ims:
        im.thumbnail((1190, 700))
        t = Image.new("RGB", (1190, 700), "white")
        t.paste(im, ((1190 - im.width) // 2, (700 - im.height) // 2))
        telas.append(t)
    telas[0].save(os.path.join(saida, "AS.4t-uso.gif"), save_all=True, append_images=telas[1:], duration=[2200] * (len(telas) - 1) + [3500], loop=0)
    os._exit(0)
