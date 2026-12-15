"""PL.2b e PL.4: capturas da listagem CARPIL e da exportação dos relatórios de pilares pelo botão direito.

capturar_pl2b.py <raiz do repo> <projeto .estr> <pasta de saída> [nome do pavimento]

Processa o global (pórtico e pilares), abre a CARPIL do pavimento na janela de Relatórios, grava o CARPIL.LST, mostra
o menu do botão direito na pasta Pilares da árvore e no relatório da lista de itens, e exporta a pasta em PDF e TXT.
Rodar com janela real (xvfb-run, QT_QPA_PLATFORM=xcb)."""
import os
import sys
import time

if __name__ == "__main__":
    raiz, estr, saida = sys.argv[1:4]
    nome_pav = sys.argv[4] if len(sys.argv) > 4 else ""
    sys.path.insert(0, raiz)
    os.chdir(raiz)
    os.makedirs(saida, exist_ok=True)
    from PySide6.QtCore import QPoint
    from PySide6.QtWidgets import QApplication, QMenu
    app = QApplication.instance() or QApplication([])
    from estructo.modelo import arquivo as arq
    from estructo_ui.tema.qt import aplicar_tema
    from tools import emitir_obra as eo
    aplicar_tema(app)
    projeto = arq.abrir(estr)
    edificio = projeto.edificios[0]
    j = eo.janela_sem_dialogos(projeto, edificio)
    t = time.perf_counter()
    j.processar_global(("formas", "grelhas", "portico", "pilares"), edificio=edificio)
    print("global", round(time.perf_counter() - t, 1), flush=True)
    j.resize(1600, 950)
    j.move(0, 0)
    j.show()

    def esperar(s):
        fim = time.perf_counter() + s
        while time.perf_counter() < fim:
            app.processEvents()
            time.sleep(0.02)
    esperar(1.0)
    pavs = sorted(edificio.pavimentos, key=lambda p: -p.cota)
    pav = next((p for p in pavs if p.nome == nome_pav), None) or pavs[len(pavs) // 2]
    dado = ("grupo", edificio.id, pav.id, "pilares_pavimento")
    j.selecionar_na_arvore(dado)
    esperar(1.5)
    # menu da pasta na árvore, aberto ao lado do nó escolhido
    menu = j.menu_exportar_da_pasta(dado)
    rect = j.arvore.visualRect(j.arvore.currentIndex())
    menu.popup(j.arvore.viewport().mapToGlobal(rect.center() + QPoint(20, 6)))
    esperar(1.0)
    app.primaryScreen().grabWindow(0).copy(0, 0, 1600, 950).save(os.path.join(saida, "PL4-menu-arvore.png"))
    menu.close()
    # menu do relatório na lista de itens da pasta
    lista = j.itens.lista
    item = next(lista.topLevelItem(i).child(0) for i in range(lista.topLevelItemCount())
                if lista.topLevelItem(i).text(0).startswith("Relatórios"))
    lista.setCurrentItem(item)
    m2 = QMenu(lista)
    for rotulo, funcao in j.itens.acoes_do_item(item):
        m2.addAction(rotulo)
    m2.popup(lista.viewport().mapToGlobal(lista.visualItemRect(item).center()))
    esperar(1.0)
    app.primaryScreen().grabWindow(0).copy(0, 0, 1600, 950).save(os.path.join(saida, "PL4-menu-itens.png"))
    m2.close()
    rel = j.mostrar_relatorios(f"tqs/carpil/{pav.id}")
    esperar(1.5)
    rel.resize(1400, 900)
    esperar(0.5)
    rel.grab().save(os.path.join(saida, "PL2b-carpil.png"))
    rel.navegador.find("Esforços em pilares - sistema LOCAL")      # a tabela no alto da tela
    barra = rel.navegador.verticalScrollBar()

    def sem_selecao():
        c = rel.navegador.textCursor()
        c.clearSelection()
        rel.navegador.setTextCursor(c)
    barra.setValue(barra.value() + rel.navegador.viewport().height() - 60)
    sem_selecao()
    esperar(0.5)
    rel.grab().save(os.path.join(saida, "PL2b-carpil-tabela.png"))
    rel.navegador.find("Somatória de forças normais")
    barra.setValue(barra.value() + rel.navegador.viewport().height() - 60)
    sem_selecao()
    esperar(0.5)
    rel.grab().save(os.path.join(saida, "PL2b-carpil-reacoes.png"))
    rel.gravar_listagem("CARPIL.LST", os.path.join(saida, "CARPIL.LST"))
    t = time.perf_counter()
    rel.ir(f"tqs/lispil/{pav.id}")                     # PL.3
    print("lispil", round(time.perf_counter() - t, 1), flush=True)
    esperar(1.0)
    rel.grab().save(os.path.join(saida, "PL3-lispil.png"))
    rel.navegador.find("PILAR:")
    barra.setValue(barra.value() + rel.navegador.viewport().height() - 60)
    sem_selecao()
    esperar(0.5)
    rel.grab().save(os.path.join(saida, "PL3-lispil-pilar.png"))
    rel.gravar_listagem("LISPIL.LST", os.path.join(saida, "LISPIL.LST"))
    for formato in ("pdf", "txt"):
        print(j.exportar_pasta_pilares(dado, formato, os.path.join(saida, formato)), flush=True)
    print("ok", pav.nome, flush=True)
    os._exit(0)
