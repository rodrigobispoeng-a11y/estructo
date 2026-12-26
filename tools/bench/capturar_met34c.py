"""MET.34c: capturas do gabarito da ponta do tubo em tamanho real: a folha, a janela «Exportar para CNC» e a árvore do «Gerar detalhamento».

`QT_SCALE_FACTOR=2 QT_QPA_PLATFORM=offscreen python tools/bench/capturar_met34c.py <pasta>`. O nó de tubos é o do `capturar_met34b.py`."""
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests"), str(RAIZ / "tools" / "bench")]


def main(pasta: str) -> None:
    from capturar_met34b import montar, recortar
    from capturar_pre11d import png
    from PySide6.QtWidgets import QApplication

    from estructo.aplicacoes import metalica_desenho as md
    from estructo.desenho import etapas_detalhamento as ed
    from estructo.desenho import gerar_folhas as gf
    from estructo.desenho import saida_folha
    from estructo.modelo import comandos as cm
    from estructo_ui.janelas.exportar_cnc import JanelaExportarCNC
    from estructo_ui.janelas.gerar_metalica import EscolhaMetalica
    from estructo_ui.tema.qt import aplicar_tema
    app = QApplication([])
    aplicar_tema(app)
    saida = Path(pasta)
    p, e, x = montar()
    recortar(e, [x["banzo"].id, *(b.id for b in x["tubos"])])
    escolha = EscolhaMetalica(e, md.montar(e), p.criterios)
    escolha.resize(760, 640)
    escolha.arvore.topLevelItem(0).setExpanded(False)
    for k in range(escolha.arvore.topLevelItemCount()):
        pai = escolha.arvore.topLevelItem(k)
        pai.setExpanded(pai.text(0) == md.GRUPO_GABARITOS)
    escolha.show()
    app.processEvents()
    escolha.grab().save(str(saida / "MET.34c-3-gerar-detalhamento.png"))
    j = JanelaExportarCNC(p, e, "C:\\Obras\\Exemplo\\CNC")
    j.show()
    j.marcar(lambda x: bool(x.gabaritos))
    j.tabela.setCurrentCell(next(r for r, x in enumerate(j.linhas) if x.gabaritos and "88,90" in x.descricao and x.gabaritos[0].altura > 80), 0)
    app.processEvents()
    j.grab().save(str(saida / "MET.34c-2-exportar.png"))
    nomes = frozenset(i.nome for i in md.inventario(md.montar(e)) if i.grupo == md.GRUPO_GABARITOS)
    cm.aplicar(e, ed.estrutura_metalica(p, e, md.Escolha(desenhos=nomes)).diferenca)
    g = gf.gerar(e, (gf.METALICAS,), None, p.criterios_pranchas)
    e.folhas += g.novas
    cm.aplicar(e, g.diferenca)
    tmp = Path(tempfile.mkdtemp()) / "f.pdf"
    for k, f in enumerate(e.folhas, 1):
        saida_folha.exportar_pdf(p, e, f, tmp, p.criterios_pranchas)
        print(k, f.titulo, f.formato, g.nao_couberam)
        png(tmp, saida / f"MET.34c-1-folha-{k}.png", 110)


if __name__ == "__main__":
    main(sys.argv[1])
