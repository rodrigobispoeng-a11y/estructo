"""Capturas da MET.22g e MET.22e (grupos, vistas e «Gerar detalhamento» da metálica):
QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1760x1000x24" python tools/bench/capturar_met22g.py <pasta>."""
from __future__ import annotations

import sys
from dataclasses import replace
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests"), str(RAIZ / "tools" / "bench")]


def main(pasta: str) -> None:
    from capturar_met21b import galpao
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from estructo.modelo import vistas_desenho as vd
    from estructo.modelo import vistas_trabalho as vt
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas.gerar_detalhamento import JanelaGerarDetalhamento
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app)
    saida = Path(pasta)
    saida.mkdir(parents=True, exist_ok=True)
    p, _e = galpao()
    j = JanelaPrincipal()
    j.resize(1680, 940)
    j.show()
    j.definir_projeto(p)
    e = j.projeto.edificios[0]
    j.definir_arranjo("Planta e 3D")
    j.selecionar_na_arvore(j.nos["Edifícios"].child(0).data())
    j.abrir_editor(j.vista_principal.alvo)

    def foto(janela, nome: str) -> None:
        QTest.qWait(1500)
        app.primaryScreen().grabWindow(janela.winId()).save(str(saida / f"met22g-{nome}.png"))
    QTest.qWait(2500)                       # o 3D monta depois da planta
    portico = {x.id for x in e.pilares if abs(x.y - e.pilares[0].y) < 0.01}
    vigas = [v for q in e.pavimentos for v in q.vigas]
    j._selecionar_do_3d(frozenset(portico | {v.id for v in vigas if all(abs(y - e.pilares[0].y) < 0.01 for _x, y in v.pontos)}))  # noqa: SLF001
    g = j.grupos.novo("Pórtico da frente")
    j._selecionar_do_3d(frozenset(v.id for v in vigas[-3:]))  # noqa: SLF001
    outro = j.grupos.novo("Vigas do fundo")
    j.grupos.bloquear(outro.id, True)
    j.grupos.selecionar(g.id)
    caixa = j.grupos.abrir_caixa()
    foto(j, "grupos")
    foto(caixa, "caixa-grupos")
    j.grupos.mostrar(g.id, False)
    foto(j, "grupo-oculto")
    j.grupos.mostrar(g.id, True)
    caixa.close()
    c = j.vistas_desenho
    c.nova_do_grupo(g.id)
    planos = [x for x in vt.prontas(e) if x.vertical]
    c.nova_do_eixo(planos[0])
    lugares = c.obra().lugares
    c.nova_da_ligacao(next(x for x in lugares if x.tipo == vd.BASE))
    c.nova_da_ligacao(next(x for x in lugares if x.tipo != vd.BASE))
    ident = c.nova_da_regiao((-1.0, -1.0), (7.0, 6.0), vd.PERSPECTIVA)
    c.janela.resize(1400, 860)
    foto(c.janela, "vistas-regiao-3d")
    corte = c.duplicar(ident)
    c.alterar(corte, replace(vd.com_tipo(c.vista(corte), vd.CORTE), nome="Corte A-A"))
    for nome, v in (("vistas-corte", corte), ("vistas-ligacao", e.vistas_desenho[3].id), ("vistas-grupo", e.vistas_desenho[0].id)):
        c.janela.atualizar(v)
        foto(c.janela, nome)
    c.janela.close()
    j._selecionar_do_3d(frozenset({e.pilares[0].id}))  # noqa: SLF001
    metalica = j._escolha_metalica(e)  # noqa: SLF001
    d = JanelaGerarDetalhamento(e, j, metalica)
    d.marcar({"metalicas"})
    d.show()
    foto(d, "gerar-inteira")
    metalica.marcar_selecao()
    metalica.formatos["met_chapas"].definir_valor("individual A4")
    foto(d, "gerar-selecao")
    d.close()
    folhas(p, e, saida)


def folhas(p, e, saida: Path) -> None:
    """Uma chapa e um conjunto em folha própria, e a folha das vistas criadas."""
    from capturar_pre11d import png

    from estructo.desenho import etapas_detalhamento as ed
    from estructo.desenho import gerar_folhas as gf
    from estructo.desenho import saida_folha
    from estructo.modelo import comandos as cm
    p.criterios_pranchas.arranjo_metalicas = {"met_chapas": ["individual", "A4"], "met_conjuntos": ["individual", "A3"]}
    cm.aplicar(e, ed.estrutura_metalica(p, e).diferenca)
    r = gf.gerar(e, {gf.METALICAS}, None, p.criterios_pranchas)
    e.folhas += r.novas
    cm.aplicar(e, r.diferenca)
    nomes = {d.id: d.nome for d in e.documentos}
    criadas = {v.nome for v in e.vistas_desenho}
    com_vistas = {v.folha_id for v in e.vistas_folha if nomes[v.documento_id] in criadas}
    escolhidas = [next(f for f in e.folhas if f.formato == x) for x in ("A4", "A3")] + [f for f in e.folhas if f.id in com_vistas][:2]
    for k, f in enumerate(escolhidas):
        saida_folha.exportar_pdf(p, e, f, saida / "f.pdf", p.criterios_pranchas)
        png(saida / "f.pdf", saida / f"met22g-folha-{k + 1}-{f.formato.lower()}.png", 110 if f.formato in ("A3", "A4") else 80)
    (saida / "f.pdf").unlink()


if __name__ == "__main__":
    main(sys.argv[1])
