"""Capturas da MET.25u: as chapas das mesas da viga recortadas na curva do pilar de tubo redondo, parafusadas (P1) e soldadas (P2), na biblioteca de ligações, no 3D, na aba «Soldas» e na prancha.
Com outro perfil de pilar no fim, sai a da MET.25w, no tubo retangular.

QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1760x1000x24" python tools/bench/capturar_met25u.py <pasta> 3d|solido|soldas|prancha [perfil]"""
from __future__ import annotations

import sys
from pathlib import Path

import capturar_met25n as base

PILAR = sys.argv[3] if len(sys.argv) > 3 else "TC 273,00 × 12,50"
NOME = "met25w" if PILAR.startswith("TR") else "met25u"
CARGA = 6.0                      # kN/m na viga


def montar():
    from estructo.aplicacoes import ligar_pecas as lp
    from estructo.modelo import comandos as cm
    from estructo.modelo import ligacoes_modelo as lgm
    g = base.montar(False)
    for nome in ("chapas_metalicas", "soldas_metalicas", "parafusos_metalicos", "ligacoes_metalicas"):
        getattr(g.e, nome).clear()
    p1, p2, viga = g.e.barras_metalicas
    p1.perfil = p2.perfil = PILAR
    viga.carga_permanente = CARGA
    h = cm.Historico(g.projeto)
    for p, prender in ((p1, lgm.PARAFUSADA), (p2, lgm.SOLDADA)):
        h.executar(lgm.lancar(g.e, lp.candidatas(g.e, lgm.MESAS, [p.id, viga.id], {"prender": prender, "perna_mesa": 10.0})))
    return g


def no_3d(pasta: Path) -> None:
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication

    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista_trabalho import quadro as qd
    app = QApplication.instance() or QApplication([])
    aplicar_tema(app)
    j = JanelaPrincipal()
    j.definir_projeto(montar().projeto)
    e = j.projeto.edificios[0]
    vista = j.abrir_vista_de_trabalho()
    vista.resize(1740, 960)
    vista.acao_rotulos.setChecked(False)
    vista.abrir_3d()
    vista.usar(qd.SELECIONAR)
    for k, (ponto, giro) in enumerate((((0.25, 50.0, 3.5), 300.0), ((7.75, 50.0, 3.5), 240.0))):
        q = vista.quadro_3d
        q.olhar(giro, 32.0)
        q.grab()
        q._ajustar = False  # noqa: SLF001
        q.camera.alvo, q.camera.escala = ponto, 900.0
        vista._mostrar_ligacao(e.ligacoes_metalicas[k])  # noqa: SLF001
        q.update()
        QTest.qWait(700)
        app.primaryScreen().grabWindow(vista.winId()).save(str(pasta / f"{NOME}-3d-{('parafusada', 'soldada')[k]}.png"))


def solido(pasta: Path) -> None:
    """As duas ligações no 3D da janela principal, uma ao lado da outra, a segunda com o pilar afastado."""
    from PySide6.QtWidgets import QApplication, QSplitter

    from estructo.aplicacoes import ligar_pecas as lp
    from estructo.modelo import barras_metalicas as bm
    from estructo.modelo import comandos as cm
    from estructo.modelo import ligacoes_modelo as lgm
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista3d.widget import Vista3D
    app = QApplication.instance() or QApplication([])
    aplicar_tema(app)
    g = base.montar(False)
    for nome in ("barras_metalicas", "chapas_metalicas", "soldas_metalicas", "parafusos_metalicos", "ligacoes_metalicas"):
        getattr(g.e, nome).clear()
    h, perto = cm.Historico(g.projeto), []
    for k, prender in enumerate((lgm.PARAFUSADA, lgm.SOLDADA)):
        y = 50.0 + 0.8 * k
        p = bm.BarraMetalica(f"P{k + 1}", inicio=(0.0, y, 3.1), fim=(0.0, y, 3.9), perfil=PILAR, funcao=bm.PILAR)
        v = bm.BarraMetalica(f"V{k + 1}", inicio=(0.0, y, 3.5), fim=(0.8, y, 3.5), perfil="W 310 × 38,7", funcao="Viga")
        g.e.barras_metalicas += [p, v]
        h.executar(lgm.lancar(g.e, lp.candidatas(g.e, lgm.MESAS, [p.id, v.id], {"prender": prender})))
        perto += [p.id, v.id]
    p.inicio, p.fim = ((-0.35, y, z) for z in (3.1, 3.9))           # o segundo pilar afastado: a borda das chapas à vista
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
    v3.enquadrar(set(perto))
    girar()
    j.screen().grabWindow(j.winId()).save(str(pasta / f"{NOME}-3d-solido.png"))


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
        print(r + 1, " ".join(t.item(r, c).text() for c in range(t.columnCount()) if t.item(r, c)))
        t.selectRow(r)
        for _ in range(8):
            app.processEvents()
        j.grab().save(str(pasta / f"{NOME}-soldas-{r + 1}.png"))


def prancha(pasta: Path) -> None:
    """A folha do pilar com as chapas soldadas nele e a das chapas, com o raio da borda."""
    import tempfile

    from capturar_pre11d import png

    from estructo.aplicacoes import metalica_desenho as md
    from estructo.desenho import etapas_detalhamento as ed
    from estructo.desenho import gerar_folhas as gf
    from estructo.desenho import saida_folha
    from estructo.modelo import comandos as cm
    g = montar()
    p, e = g.projeto, g.e
    minhas = {c.id for c in e.chapas_metalicas if ".CM1" in c.nome or ".CM2" in c.nome}
    itens = [i.nome for i in md.inventario(md.montar(e)) if minhas & set(i.elementos)]
    print(itens)
    cm.aplicar(e, ed.estrutura_metalica(p, e, md.Escolha(desenhos=frozenset(itens))).diferenca)
    x = gf.gerar(e, (gf.METALICAS,), None, p.criterios_pranchas)
    e.folhas += x.novas
    cm.aplicar(e, x.diferenca)
    for k, folha in enumerate(e.folhas):
        pdf = Path(tempfile.mkdtemp()) / "f.pdf"
        saida_folha.exportar_pdf(p, e, folha, pdf, p.criterios_pranchas)
        png(pdf, pasta / f"{NOME}-prancha-{k + 1}.png", 200)


if __name__ == "__main__":
    saida = Path(sys.argv[1])
    saida.mkdir(parents=True, exist_ok=True)
    {"3d": no_3d, "solido": solido, "soldas": soldas, "prancha": prancha}[sys.argv[2] if len(sys.argv) > 2 else "3d"](saida)
