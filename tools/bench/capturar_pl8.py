"""PL.7/PL.8: relatório de pilares e listagens da obra do TQS importada, para pôr ao lado do Pilar.rep e dos .LST dela.

capturar_pl8.py <pasta do edifício no TQS> <pasta de saída> [pilar] [combinação] [lance] [global guardado .pkl]

Importa a obra, processa o global (~1 a 3 min), grava SELEC, CARPIL e LISPIL e as capturas da lista, do pilar, do lance
escolhido e de uma combinação. Saída com dados do TQS: pasta privada, nunca o repositório. Com QT_QPA_PLATFORM=offscreen."""
import os
import sys
import time

if __name__ == "__main__":
    raiz = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    sys.path.insert(0, raiz)
    pasta, saida = sys.argv[1:3]
    pilar_nome = sys.argv[3] if len(sys.argv) > 3 else "P1"
    comb = sys.argv[4] if len(sys.argv) > 4 else ""
    numero = int(sys.argv[5]) if len(sys.argv) > 5 else 1
    guardado = sys.argv[6] if len(sys.argv) > 6 else ""
    os.makedirs(saida, exist_ok=True)
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from estructo import execucao_global as eg
    from estructo import relatorios_pilares_tqs as rpt
    from estructo import relatorios_resultados as rr
    from estructo.modelo import Obra, Projeto
    from estructo.tqs import edificio_pasta as ep
    from estructo_ui.janelas.relatorio_global import JanelaRelatorioGlobal
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app)
    import pickle
    sys.setrecursionlimit(20000)
    if guardado and os.path.exists(guardado):               # para refazer só as capturas (segundos)
        with open(guardado, "rb") as f:
            proj, r = pickle.load(f)
        edificio = proj.edificios[0]
    else:
        edificio, _av = ep.importar(ep.ler_pasta(pasta), 25.0, semente_ids="PL7")
        proj = Projeto(obra=Obra("obra-padrão", autores=["Eng. Rodrigo"]), edificios=[edificio])
        t = time.perf_counter()
        r = eg.executar(proj, edificio, ("formas", "grelhas", "portico", "pilares"), processos=4)
        print("global", round(time.perf_counter() - t, 1), r.erros, flush=True)
        if guardado:
            with open(guardado, "wb") as f:
                pickle.dump((proj, r), f)
    ctx = rr.Contexto(edificio, r, projeto=proj)
    for nome, (funcao, arquivo) in rpt.LISTAGENS.items():
        t = time.perf_counter()
        with open(os.path.join(saida, arquivo), "w", encoding="latin-1", errors="replace", newline="") as f:
            f.write(funcao(ctx))
        print(nome, round(time.perf_counter() - t, 2), flush=True)
    pid = next(p.id for p in edificio.pilares if p.nome == pilar_nome)
    la = next(x for x in ctx.lances(pid) if x.numero == numero)
    nomes = list(rpt._secoes_por_combinacao(la))
    k = next((i for i, c in enumerate(nomes, 1) if rpt._rotulo_da_combinacao(ctx, c)[0] == comb), 1)
    print(len(nomes), "combinações de", len(rpt._combinacoes(ctx)), flush=True)
    j = JanelaRelatorioGlobal([], contexto=ctx, inicio="tqs/pilares")
    j.resize(1200, 860)
    j.show()
    for arq, pag in (("1-lista", "tqs/pilares"), ("2-pilar", f"tqs/pilar/{pid}"), ("3-lance", f"tqs/lance/{pid}/{numero}"),
                     ("7-combinacao", f"tqs/comb/{pid}/{numero}/{k}"),
                     ("8-cisalhamento", f"tqs/corte/{pid}/{numero}")):
        j.ir(pag)
        for _ in range(20):
            app.processEvents()
            time.sleep(0.02)
        j.grab().save(os.path.join(saida, f"{arq}.png"))
    j.ir(f"tqs/lance/{pid}/{numero}")
    nav = getattr(j, "navegador", None)
    if nav is not None:
        nav.verticalScrollBar().setValue(560)
        app.processEvents()
        j.grab().save(os.path.join(saida, "4-lance-analise.png"))
    j.ir(f"tqs/comb/{pid}/{numero}/{k}")
    if nav is not None:
        nav.verticalScrollBar().setValue(nav.verticalScrollBar().maximum())
        app.processEvents()
        j.grab().save(os.path.join(saida, "9-combinacao-fim.png"))
    os._exit(0)
