"""SE.4b: capturas do radier pelo processamento global: a janela de resultados (um PNG por mapa), as folhas em PDF e a memória em texto.

Uso: python tools/bench/capturar_radier.py <saída> [h em m] [multiplicador das cargas dos pisos] [bordo] [estacas] [furos] [recorte]

«estacas» (SE.5b): o radier com oito estacas de 40 cm e mola digitada; também a planta, a locação e a janela «Estacas do radier».
«furos» (SE.4d): um shaft de 1,50 × 1,20 m no meio, um poço de 80 cm e um furo de 70 × 60 cm junto da borda.
«recorte» (SE.4g): o radier em L, com o canto reentrante em (7; 4) e o P6 em (11; 3)."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def projeto(h: float = 0.60, multiplicador: float = 1.6, bordo: bool = False, estacas: bool = False, admissivel: float = 150.0, furos: bool = False,
            recorte: bool = False):
    from tools.obra_padrao_radier_tqs import PILARES, projeto_radier, projeto_radier_bordo
    pilares = [*PILARES[:5], (11.0, 3.0, *PILARES[5][2:])] if recorte else PILARES
    proj = projeto_radier_bordo() if bordo else projeto_radier(h=h, pilares=pilares)
    fund, *pisos = proj.edificios[0].pavimentos
    laje = fund.lajes[0]
    laje.nome, laje.espessura, laje.base_elastica_tensao_admissivel = "R1", h, admissivel
    for carga in (c for pav in pisos for z in pav.lajes for c in z.cargas):
        carga.valor *= multiplicador
    if recorte:
        laje.contorno = [(0.0, 0.0), (12.0, 0.0), (12.0, 4.0), (7.0, 4.0), (7.0, 7.0), (0.0, 7.0)]
    if furos:
        import math
        laje.furos = [[(3.0, 2.9), (4.5, 2.9), (4.5, 4.1), (3.0, 4.1)],
                      [(8.5 + 0.4 * math.cos(math.pi * k / 12), 3.5 + 0.4 * math.sin(math.pi * k / 12)) for k in range(24)],
                      [(11.0, 3.2), (11.7, 3.2), (11.7, 3.8), (11.0, 3.8)]]
    if estacas:
        from estructo.modelo import comandos_modelador as cmd
        from estructo.modelo.elementos import EstacaRadier
        pontos = cmd.malha_de_estacas(laje, 4, 3, 1.0, 0.40)
        pontos = [q for q in pontos if q not in ((1.0, 1.0), (11.0, 1.0), (1.0, 6.0), (11.0, 6.0))]        # os cantos têm pilar
        laje.estacas = [EstacaRadier(n, x=x, y=y, comprimento=12.0, mola_vertical=50000.0, carga_admissivel=500.0)
                        for n, (x, y) in zip(cmd.nomes_de_estacas(proj.edificios[0], len(pontos)), pontos)]
    return proj


def main(argv=None) -> int:
    args = list(argv or sys.argv[1:])
    saida = Path(args[0])
    saida.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("QT_SCALE_FACTOR", "2")
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from estructo import execucao_global as eg
    from estructo import relatorio_global as rg
    from estructo.aplicacoes import detalhar as dt
    from estructo.desenho import gerar_folhas as gf
    from estructo.desenho import saida_folha as sf
    from estructo.fundacoes import radier_resultados as rr
    from estructo.modelo import comandos as cm
    from estructo_ui import traducao_qt
    from estructo_ui.janelas.resultados_radier import JanelaResultadosRadier
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app)
    traducao_qt.instalar(app)
    proj = projeto(float(args[1]) if len(args) > 1 else 0.60, float(args[2]) if len(args) > 2 else 1.6, "bordo" in args, "estacas" in args, furos="furos" in args, recorte="recorte" in args)
    ed = proj.edificios[0]
    r = eg.executar(proj, ed, ("formas", "grelhas", "portico", "fundacoes", "lajes"), detalhar=True)
    print("passos:", *r.duracao, "erros:", r.erros)
    print(*rg.ocorrencias(ed, r), sep="\n")
    res = dt.detalhar(proj, ed, r.tipos_detalhados, docs=r.detalhes, avisos=r.avisos_detalhes)
    cm.aplicar(ed, res.diferenca)
    print(*(f"{d.tipo} {d.nome}" for d in ed.documentos), sep="\n")
    janela = JanelaResultadosRadier(r.radiers, ed)
    janela.show()
    for k, chave in enumerate(rr.MAPAS):
        janela.botoes.button(k).click()
        app.processEvents()
        janela.grab().save(str(saida / f"janela-{chave}.png"))
    if ed.pavimentos[0].lajes[0].estacas:
        janela.abas.setCurrentIndex(1)
        app.processEvents()
        janela.grab().save(str(saida / "janela-estacas.png"))
        from estructo_ui.janelas.estacas_radier import JanelaEstacasRadier
        dados = JanelaEstacasRadier(ed, ed.pavimentos[0].lajes[0], 12.0)
        dados.show()
        app.processEvents()
        dados.grab().save(str(saida / "janela-dados-estacas.png"))
        from estructo_ui.planta import VistaPlanta
        vista = VistaPlanta(None)
        vista.resize(1100, 760)
        vista.show()
        vista.carregar(ed, ed.pavimentos[0].id)
        app.processEvents()
        vista.enquadrar(margem=0.05)
        app.processEvents()
        vista.grab().save(str(saida / "planta.png"))
    from estructo_ui.principal import desenhos_da_folha as df
    folhas = gf.gerar(ed, ("fundacoes", "formas") if ed.pavimentos[0].lajes[0].estacas else ("fundacoes",), [ed.pavimentos[0].id], proj.criterios_pranchas,
                      planta=lambda pav, escala=None, locacao="": df.planta(proj, ed, pav, escala, locacao))
    print(*folhas.resumo, sep="\n")
    cm.aplicar(ed, folhas.diferenca)
    ed.folhas.extend(folhas.novas)
    for k, folha in enumerate(ed.folhas, 1):
        sf.exportar_pdf(proj, ed, folha, saida / f"folha-{k}.pdf")
        subprocess.run(["pdftoppm", "-png", "-r", "110", "-singlefile", str(saida / f"folha-{k}.pdf"), str(saida / f"folha-{k}")], check=True)
    for m in rr.memorias_do_processamento(r.radiers):
        for s in m.secoes:
            print("##", s.titulo)
            print(*s.blocos, sep="\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
