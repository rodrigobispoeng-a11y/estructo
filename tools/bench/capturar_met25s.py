"""Capturas da MET.25s: o pórtico da MET.25n com a viga por chapa parafusada num pilar TR (P1) e soldada num pilar TC (P2), na aba «Soldas», no 3D e na prancha.

xvfb-run -a -s "-screen 0 1760x1000x24" python tools/bench/capturar_met25s.py <pasta> [soldas|recorte|prancha]"""
from __future__ import annotations

import sys
from pathlib import Path

import capturar_met25n as base

CARGA = 6.0                      # kN/m na viga


def montar():
    from estructo.geometria import ligacoes_metalicas as gl
    from estructo.modelo import comandos as cm
    from estructo.modelo import ligacoes_modelo as lgm
    g = base.montar(False)
    for nome in ("chapas_metalicas", "soldas_metalicas", "parafusos_metalicos", "ligacoes_metalicas"):
        getattr(g.e, nome).clear()
    p1, p2, viga = g.e.barras_metalicas
    viga.carga_permanente = CARGA
    h = cm.Historico(g.projeto)
    p1.perfil, p2.perfil = "TQ 250 × 12,50", "TC 273,00 × 12,50"
    h.executar(lgm.lancar(g.e, gl.candidatas(g.e, lgm.TOPO, [p1.id, viga.id], {"espessura": 16.0, "perna": 8.0, "sobra_cima": 80.0, "sobra_baixo": 80.0})))
    h.executar(lgm.lancar(g.e, gl.candidatas(g.e, lgm.VIGA_SOLDADA, [p2.id, viga.id], {"misula": lgm.SEM_MISULA, "perna": 8.0})))
    return g


def soldas(pasta: Path) -> None:
    from PySide6.QtWidgets import QApplication

    from estructo_ui.janelas.pecas_soldadas import JanelaPecasEConjuntos
    from estructo_ui.tema.qt import aplicar_tema
    app = QApplication.instance() or QApplication([])
    aplicar_tema(app)
    g = montar()
    j = JanelaPecasEConjuntos(g.projeto, g.e, lambda d: False)
    j.abas.setCurrentIndex(1)
    assert j.verificar(), j.nota.text()
    j.resize(1500, 900)
    j.show()
    t = j.tabela
    for r in range(t.rowCount()):
        texto = " ".join(t.item(r, c).text() for c in range(t.columnCount()) if t.item(r, c))
        print(texto)
        t.selectRow(r)
        for _ in range(8):
            app.processEvents()
        j.grab().save(str(pasta / f"met25s-soldas-{r + 1}.png"))


def de_perto():
    """O nó do tubo redondo num pedaço curto e, ao lado, o mesmo com o pilar afastado, para se ver a ponta da viga."""
    from estructo.geometria import ligacoes_metalicas as gl
    from estructo.modelo import barras_metalicas as bm
    from estructo.modelo import comandos as cm
    from estructo.modelo import ligacoes_modelo as lgm
    g = base.montar(False)
    for nome in ("barras_metalicas", "chapas_metalicas", "soldas_metalicas", "parafusos_metalicos", "ligacoes_metalicas"):
        getattr(g.e, nome).clear()
    h, novas = cm.Historico(g.projeto), []
    for k, y in enumerate((50.0, 50.9)):
        p = bm.BarraMetalica(f"P{k + 1}", inicio=(0.0, y, 3.15), fim=(0.0, y, 3.85), perfil="TC 273,00 × 12,50", funcao=bm.PILAR)
        v = bm.BarraMetalica(f"V{k + 1}", inicio=(0.0, y, 3.5), fim=(-0.7, y, 3.5), perfil="W 310 × 38,7", funcao="Viga")
        g.e.barras_metalicas += [p, v]
        h.executar(lgm.lancar(g.e, gl.candidatas(g.e, lgm.VIGA_SOLDADA, [p.id, v.id], {"misula": lgm.SEM_MISULA, "perna": 8.0})))
        novas += [p, v]
    novas[2].inicio, novas[2].fim = ((0.45, 50.9, z) for z in (3.15, 3.85))
    return g, {b.id for b in novas}


def recorte(pasta: Path) -> None:
    """A ponta da viga na curva do tubo, no 3D da janela principal. Pede uma tela: xvfb-run, sem o offscreen."""
    from PySide6.QtWidgets import QApplication, QSplitter

    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista3d.widget import Vista3D
    app = QApplication.instance() or QApplication([])
    aplicar_tema(app)
    g, perto = de_perto()
    j = JanelaPrincipal()
    j.resize(1760, 1000)
    j.show()
    j.definir_projeto(g.projeto)

    def girar(n=60):
        for _ in range(n):
            app.processEvents()
    j.trocar_etapa(2)
    j.selecionar_na_arvore(j.nos["Edifícios"].child(0).data())
    j.abrir_editor(j.vista_principal.alvo)
    j.definir_arranjo("Planta e 3D")
    girar()
    (v3,) = [w for w in j.findChildren(Vista3D) if w.isVisible()]
    divisor = v3.parentWidget()
    while not isinstance(divisor, QSplitter):
        divisor = divisor.parentWidget()
    divisor.setSizes([300, 1100])
    v3.definir_modo("edificio")
    girar()
    v3.enquadrar(perto)
    girar()
    j.screen().grabWindow(j.winId()).save(str(pasta / "met25s-recorte-3d.png"))


def prancha(pasta: Path) -> None:
    """A viga na folha dos conjuntos, com o raio e o fundo do recorte."""
    import tempfile

    from capturar_pre11d import png

    from estructo.aplicacoes import metalica_desenho as md
    from estructo.desenho import etapas_detalhamento as ed
    from estructo.desenho import gerar_folhas as gf
    from estructo.desenho import saida_folha
    from estructo.modelo import comandos as cm
    g = montar()
    p, e, viga = g.projeto, g.e, g.e.barras_metalicas[2]
    itens = [i.nome for i in md.inventario(md.montar(e)) if i.grupo == md.GRUPO_CONJUNTOS and viga.id in i.elementos]
    cm.aplicar(e, ed.estrutura_metalica(p, e, md.Escolha(desenhos=frozenset(itens))).diferenca)
    x = gf.gerar(e, (gf.METALICAS,), None, p.criterios_pranchas)
    e.folhas += x.novas
    cm.aplicar(e, x.diferenca)
    pdf = Path(tempfile.mkdtemp()) / "f.pdf"
    saida_folha.exportar_pdf(p, e, e.folhas[0], pdf, p.criterios_pranchas)
    png(pdf, pasta / "met25s-recorte-prancha.png", 200)


if __name__ == "__main__":
    saida = Path(sys.argv[1])
    saida.mkdir(parents=True, exist_ok=True)
    {"soldas": soldas, "recorte": recorte, "prancha": prancha}[sys.argv[2] if len(sys.argv) > 2 else "soldas"](saida)
