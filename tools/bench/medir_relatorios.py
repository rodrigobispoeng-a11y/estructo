"""RE.1: grava os memoriais e os relatórios completos do edifício e conta as folhas (antes e depois de enxugar).

medir_relatorios.py <projeto .estr> <pasta de saída> [resultado.pkl] [nível ...]

Processa o global uma vez e guarda (projeto, resultado, processamentos) em `resultado.pkl`; as rodadas seguintes leem o
guardado e levam segundos. Sem níveis: Básico e Intermediário. Rodar com QT_QPA_PLATFORM=offscreen."""
import os
import pickle
import sys
import time

if __name__ == "__main__":
    estr, saida = sys.argv[1:3]
    guardado = sys.argv[3] if len(sys.argv) > 3 else ""
    niveis = sys.argv[4:] or ["Básico", "Intermediário"]
    sys.path.insert(0, os.getcwd())
    os.makedirs(saida, exist_ok=True)
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from pypdf import PdfReader

    from estructo import processamento as pr
    from estructo import relatorio_completo as rc
    from estructo import relatorios_resultados as rr
    from estructo.aplicacoes import memorias as mm
    from estructo.desenho import memorial_pdf as mp
    from estructo.modelo import arquivo as arq
    from estructo.modelo import emissao as em
    from estructo_ui.janelas.relatorio_global import imagem_do_recurso
    from estructo_ui.relatorio_pdf import exportar_relatorio_completo
    sys.setrecursionlimit(20000)
    if guardado and os.path.exists(guardado):
        with open(guardado, "rb") as f:
            projeto, resultado, procs = pickle.load(f)
        edificio = projeto.edificios[0]
    else:
        from tools import emitir_obra as eo
        projeto = arq.abrir(estr)
        edificio = projeto.edificios[0]
        j = eo.janela_sem_dialogos(projeto, edificio)
        resultado = j.processar_global(tuple(g[0] for g in pr.GRUPOS), edificio=edificio, detalhar=True)
        procs = j._processamentos_do_memorial(edificio)
        procs["corte"] = procs["corte"]()          # o DXF pronto: a função não se guarda no pickle
        if guardado:
            with open(guardado, "wb") as f:
                pickle.dump((projeto, resultado, procs), f)
    memorias, avisos = mm.memorias_do_edificio(edificio, "", procs, projeto)
    print(len(memorias), "memórias", len(avisos), "avisos", flush=True)
    ctx = rr.Contexto(edificio, resultado, projeto=projeto)
    for nivel in niveis:
        t = time.time()
        a = os.path.join(saida, f"memorial-{nivel}.pdf")
        mp.gerar_pdf(projeto, edificio, em.Folha("Memorial de cálculo", em.CONTEUDO_MEMORIAL, "A4"), memorias, a, nivel,
                     avisos=avisos, estabilidade=procs.get("estabilidade"),
                     corte=procs.get("corte"))
        print(nivel, "memorial", len(PdfReader(a).pages), "folhas", f"{time.time() - t:.0f} s", flush=True)
        t = time.time()
        b = os.path.join(saida, f"relatorio-{nivel}.pdf")
        r = exportar_relatorio_completo(b, ctx, rc.Opcoes(nivel=nivel), data="24/12/2026", recurso=imagem_do_recurso)
        print(nivel, "relatório", r.folhas, "folhas", f"{time.time() - t:.0f} s", flush=True)
        for s, folha in r.secoes:
            print("   ", s, folha)
    os._exit(0)
