"""RR.6: tempo de cada perspectiva do «Gerar detalhamento» (as figuras das folhas, como renderizar_perspectivas).

    python tools/bench/render_perspectivas.py <obra.estr> <pasta de saída> [rótulo]

Variáveis: ESTILO=nome troca o estilo (ex. «Ray tracing»); AMOSTRAS=n troca as amostras do ray tracing do estilo; SO=i,j renderiza só essas figuras (contadas de 0).
Grava <rótulo>-<i>.png e imprime estilo, pixels, amostras e segundos por figura."""
import os
import sys
import time

if __name__ == "__main__":
    obra, saida = sys.argv[1:3]
    rotulo = sys.argv[3] if len(sys.argv) > 3 else "r"
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    os.makedirs(saida, exist_ok=True)
    from dataclasses import replace

    import estructo_ui.vista3d.perspectiva  # noqa: F401 — registra o renderizador
    from estructo import perspectiva as pv
    from estructo.desenho import folha as fl
    from estructo.desenho import perspectivas_folha as pf
    from estructo.modelo import arquivo as arq
    projeto = arq.abrir(obra)
    edificio = projeto.edificios[0]
    docs = {d.id: d for d in edificio.documentos}
    pedidos = []
    for folha in edificio.folhas:
        for v in fl.vistas_impressas(edificio, folha, None):
            doc = docs.get(v.documento_id)
            if doc is None or not pf.e_perspectiva(doc):
                continue
            estilo = pf.estilo_do_documento(doc, None)
            for f in pf.figuras(doc):
                x0, y0, x1, y1 = f.caixa
                pedidos.append((f, estilo, (x1 - x0) * 1000.0 / v.escala, (y1 - y0) * 1000.0 / v.escala))
    so = {int(x) for x in os.environ["SO"].split(",")} if os.environ.get("SO") else None
    funcao = pv.renderizador()
    memo = {"prismas": pv.prismas_do_edificio(edificio)}
    total = 0.0
    for i, (f, estilo, lmm, amm) in enumerate(pedidos):
        if so is not None and i not in so:
            continue
        if os.environ.get("ESTILO"):
            estilo = replace(estilo, estilo=os.environ["ESTILO"])
        if os.environ.get("AMOSTRAS"):
            estilo = replace(estilo, amostras_raytracing=int(os.environ["AMOSTRAS"]))
        prismas = pv.prismas_da_perspectiva(edificio, f.pavimentos, memo["prismas"])
        lw, la = pv.pixels(lmm, estilo.dpi), pv.pixels(amm, estilo.dpi)
        ext = pv.extensao_projetada(pv.vertices_dos_prismas(prismas), f.vista, f.elevacao)
        t = time.perf_counter()
        dados = funcao(prismas, f.vista, estilo, lw, la, f.elevacao, ext)
        dt = time.perf_counter() - t
        total += dt
        with open(os.path.join(saida, f"{rotulo}-{i}.png"), "wb") as arq_png:
            arq_png.write(dados)
        print(f"{i} {estilo.estilo} {f.vista} {lw}x{la} dpi={estilo.dpi} amostras={estilo.amostras_raytracing} "
              f"preset={estilo.preset_raytracing} {dt:.1f} s", flush=True)
    print(f"total {total:.1f} s", flush=True)
