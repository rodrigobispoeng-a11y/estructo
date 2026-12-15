"""PL.1 e PL.2: capturas do relatório de pilares no layout do TQS (pasta Pilares do pavimento e as três páginas).

capturar_pl1.py <raiz do repo> <projeto .estr> <pasta de saída> [nome do pavimento]

Processa o global (pórtico e pilares), escolhe a pasta Pilares do pavimento na árvore e grava: a janela com os itens
da pasta, a lista de pilares do pavimento, a página do primeiro pilar e a análise local do lance dele. Rodar com janela
real (xvfb-run, QT_QPA_PLATFORM=xcb) para a captura ficar como a tela do Windows."""
import os
import sys
import time

if __name__ == "__main__":
    raiz, estr, saida = sys.argv[1:4]
    nome_pav = sys.argv[4] if len(sys.argv) > 4 else ""
    sys.path.insert(0, raiz)
    os.chdir(raiz)
    os.makedirs(saida, exist_ok=True)
    from PySide6.QtWidgets import QApplication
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
    j.show()

    def esperar(s):
        fim = time.perf_counter() + s
        while time.perf_counter() < fim:
            app.processEvents()
            time.sleep(0.02)
    esperar(1.0)
    pavs = sorted(edificio.pavimentos, key=lambda p: -p.cota)
    pav = next((p for p in pavs if p.nome == nome_pav), None) or pavs[len(pavs) // 2]
    j.selecionar_na_arvore(("grupo", edificio.id, pav.id, "pilares_pavimento"))
    esperar(1.5)
    lista = j.itens.lista
    for i in range(lista.topLevelItemCount()):
        cab = lista.topLevelItem(i)
        if cab.text(0).startswith("Relatórios") and cab.childCount():
            lista.setCurrentItem(cab.child(0))
            j.itens._ao_clicar(cab.child(0))
    esperar(1.5)
    j.grab().save(os.path.join(saida, "PL1-pasta-pilares.png"))
    from estructo import relatorios_pilares_tqs as rpt
    from estructo import relatorios_resultados as rr
    rel = j.mostrar_relatorios(f"tqs/pilares/{pav.id}")
    esperar(1.5)
    rel.resize(1400, 900)
    esperar(0.5)
    rel.grab().save(os.path.join(saida, "PL1-pilares.png"))
    ctx = rel.contexto
    g = ctx.grupo("pilares")
    pilar = next(el.elemento_id for el in g.elementos if rpt.lances_do_pavimento(ctx, el.elemento_id, pav.id))
    rel.ir(f"tqs/pilar/{pilar}/{pav.id}")
    esperar(1.0)
    rel.grab().save(os.path.join(saida, "PL1-pilar.png"))
    la = rpt.lances_do_pavimento(ctx, pilar, pav.id)[0]
    rel.ir(f"tqs/lance/{pilar}/{la.numero}/{pav.id}")
    esperar(1.0)
    rel.grab().save(os.path.join(saida, "PL1-analise-local.png"))
    rel.ir(f"tqs/selec/{pav.id}")                      # PL.2
    esperar(1.0)
    rel.grab().save(os.path.join(saida, "PL2-selec.png"))
    rel.gravar_listagem("SELEC.LST", os.path.join(saida, "SELEC.LST"))
    with open(os.path.join(saida, "PL1-paginas.html"), "w", encoding="utf-8") as f:
        f.write(rr.pagina(f"tqs/pilares/{pav.id}", ctx))
    print("ok", pav.nome, flush=True)
    os._exit(0)
