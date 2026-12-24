"""PDF e DXF de cada folha de planta (fôrmas, locação, cortes), uma a uma num processo só, com o tempo por etapa
(montar a folha, gravar o DXF, gravar o PDF). Sem janela e sem refazer os desenhos: mede só a gravação.

Uso: PYTHONHASHSEED=0 python tools/bench/pdf_por_folha.py <raiz do repo> <arq.estr> <pasta de saída> [voltas]
Variáveis: SO=texto só as folhas com o texto no título; TODAS=1 também as folhas de armação; SEM_DXF=1 não grava DXF;
PERFIL=arquivo grava o cProfile do PDF (infla ~2×). O tempo é o menor das voltas. Comparar duas saídas de raízes
diferentes com `comparar_saida.py`. A obra e as saídas ficam só no material privado."""
import json
import os
import sys
import time

if __name__ == "__main__":
    raiz, arq, saida = sys.argv[1:4]
    voltas = int(sys.argv[4]) if len(sys.argv) > 4 else 1
    sys.path.insert(0, raiz); os.chdir(raiz)
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    os.makedirs(saida, exist_ok=True)
    from estructo.desenho import emitir as em
    from estructo.desenho import saida_folha as sf
    from estructo.modelo import arquivo
    p = arquivo.abrir(arq); e = p.edificios[0]
    com_vista = {v.folha_id for v in e.vistas_folha}
    folhas = [f for f in e.folhas if f.id in com_vista
              and (os.environ.get("TODAS") or f.conteudo in em.CONTEUDOS_DE_PLANTA + ("Cortes",))
              and os.environ.get("SO", "").lower() in f.titulo.lower()]
    perfil = None
    if os.environ.get("PERFIL"):
        import cProfile
        perfil = cProfile.Profile()
    total = dict.fromkeys(("montar", "dxf", "pdf"), 0.0)
    for k, f in enumerate(folhas):
        melhor = {}
        for _ in range(voltas):
            t0 = time.perf_counter()
            montada = sf.dxf_da_folha(p, e, f)
            t1 = time.perf_counter()
            base = os.path.join(saida, f"{k:03d}")
            if not os.environ.get("SEM_DXF"):
                sf.exportar_dxf(p, e, f, base + ".dxf", montada=montada)
            t2 = time.perf_counter()
            if perfil:
                perfil.enable()
            sf.exportar_pdf(p, e, f, base + ".pdf", montada=montada)
            if perfil:
                perfil.disable()
            t3 = time.perf_counter()
            for nome, dt in (("montar", t1 - t0), ("dxf", t2 - t1), ("pdf", t3 - t2)):
                melhor[nome] = min(dt, melhor.get(nome, dt))
        for nome, dt in melhor.items():
            total[nome] += dt
        print(f"{k:03d} {f.conteudo:<10.10} {f.titulo:<46.46}", *(f"{n} {dt:5.2f}" for n, dt in melhor.items()),
              f"{os.path.getsize(base + '.pdf') / 2**20:.1f} MB", flush=True)
    print(json.dumps({"folhas": len(folhas), **{n: round(dt, 2) for n, dt in total.items()}}))
    if perfil:
        perfil.dump_stats(os.environ["PERFIL"])
