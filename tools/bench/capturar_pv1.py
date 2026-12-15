"""PV.1: capturas da pasta do pavimento (armaduras de lajes, grelha ELU/ELS, pranchas e quantitativos, com miniatura).

capturar_pv1.py <raiz do repo> <projeto .estr> <pasta de saída> [nome do pavimento]

Processa o global com o detalhamento, gera as folhas, escolhe o pavimento na árvore e grava: a janela com os itens da
pasta, a vista principal com a miniatura de cada produto, a grelha ELU e ELS abertas pelo duplo clique e a página de
quantitativos. Rodar com janela real (xvfb-run, QT_QPA_PLATFORM=xcb) para a captura ficar como a tela do Windows."""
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
    from estructo import processamento as pr
    j.processar_global(tuple(g[0] for g in pr.GRUPOS), edificio=edificio, detalhar=True)
    print("global", round(time.perf_counter() - t, 1), flush=True)
    t = time.perf_counter()
    j.gerar_detalhamento()
    print("gerar", round(time.perf_counter() - t, 1), flush=True)
    j.resize(1600, 950)
    j.show()

    def esperar(s):
        fim = time.perf_counter() + s
        while time.perf_counter() < fim:
            app.processEvents()
            time.sleep(0.02)
    esperar(1.0)
    pavs = sorted(edificio.pavimentos, key=lambda p: -p.cota)
    pav = next((p for p in pavs if p.nome == nome_pav), None) or next(p for p in pavs if p.lajes)
    lista = j.itens.lista

    def clicar(secao, k=0):
        for i in range(lista.topLevelItemCount()):
            cab = lista.topLevelItem(i)
            if cab.text(0).startswith(secao) and cab.childCount() > k:
                lista.scrollToItem(cab, lista.ScrollHint.PositionAtTop)
                lista.setCurrentItem(cab.child(k))
                j.itens._ao_clicar(cab.child(k))
                return
    # PV.1 (15/12 09h33 UTC): cada produto na sua subpasta do pavimento
    for pasta, secao, arquivo in (("lajes", "Pranchas", "PV1-pasta-lajes.png"),
                                  ("vigas", "Pranchas", "PV1-pasta-vigas.png"),
                                  ("grelha", "Grelha", "PV1-pasta-grelha.png"),
                                  ("grelha", "Grelha#1", "PV1-pasta-grelha-els.png"),
                                  ("plantas", "Pranchas", "PV1-pasta-plantas.png"),
                                  ("listagens", "Quantitativos", "PV1-pasta-listagens.png")):
        j.selecionar_na_arvore(("grupo", edificio.id, pav.id, pasta))
        esperar(1.5)
        nome_secao, _, k = secao.partition("#")
        clicar(nome_secao, int(k or 0))
        esperar(2.0)
        j.grab().save(os.path.join(saida, arquivo))
    from estructo_ui.navegador import produtos_da_pasta
    secoes = {s.titulo: s.produtos for s in produtos_da_pasta(("grupo", edificio.id, pav.id, "grelha"), j._rotulos)}
    for k, prod in enumerate(secoes["Grelha"]):
        janela = j.abrir_grelha_do_pavimento(prod.alvo)
        esperar(3.0)
        if janela is not None:       # o visualizador de esforços é VTK: a captura é a da tela, não `grab()`
            janela.screen().grabWindow(janela.winId()).save(os.path.join(saida, f"PV1-{prod.titulo.replace(' ', '-').lower()}.png"))
            janela.close()
    rel = j.mostrar_relatorios(f"materiais/{pav.id}")
    esperar(1.5)
    if rel is not None:
        rel.resize(1300, 900)
        esperar(0.5)
        rel.grab().save(os.path.join(saida, "PV1-quantitativos.png"))
    print("ok", flush=True)
    os._exit(0)
