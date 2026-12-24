"""SE.4b: capturas do radier pelo processamento global: a janela de resultados (um PNG por mapa), as folhas em PDF e a memória em texto.

Uso: python tools/bench/capturar_radier.py <saída> [h em m] [multiplicador das cargas dos pisos] [bordo]"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def projeto(h: float = 0.60, multiplicador: float = 1.6, bordo: bool = False, admissivel: float = 150.0):
    from tools.obra_padrao_radier_tqs import projeto_radier, projeto_radier_bordo
    proj = projeto_radier_bordo() if bordo else projeto_radier(h=h)
    fund, *pisos = proj.edificios[0].pavimentos
    laje = fund.lajes[0]
    laje.nome, laje.espessura, laje.base_elastica_tensao_admissivel = "R1", h, admissivel
    for carga in (c for pav in pisos for z in pav.lajes for c in z.cargas):
        carga.valor *= multiplicador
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
    proj = projeto(float(args[1]) if len(args) > 1 else 0.60, float(args[2]) if len(args) > 2 else 1.6, "bordo" in args)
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
    folhas = gf.gerar(ed, ("fundacoes",))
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
