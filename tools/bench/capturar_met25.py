"""Capturas da MET.25 (soldar peças, conjuntos de fábrica) com um galpão de exemplo: python tools/bench/capturar_met25.py <pasta>.

`capturar_met25.py <pasta> 3d` (com `xvfb-run -a -s "-screen 0 1760x1000x24"`): a janela principal com o conjunto no 3D."""
from __future__ import annotations

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]


def montar():
    """O galpão dos testes com chapas soldadas no pilar, parafusos e as soldas: (projeto, edifício, histórico, vista do alinhamento)."""
    from test_vistas_de_trabalho_met20c import _galpao

    from estructo.aplicacoes import lancar_pecas as lp
    from estructo.modelo import comandos as cm
    from estructo.modelo import vistas_trabalho as vt
    p, e = _galpao()
    h = cm.Historico(p)
    v = next(x for x in vt.prontas(e) if x.grupo == vt.ALINHAMENTO)
    for x in (0.0, 6.0, 12.0):
        h.executar(lp.chapa(e, v, lp.retangulo((x - 0.11, 1.5), (x + 0.11, 1.9)), lp.ValoresDaChapa(12.5, onde=lp.FACE_DA_FRENTE)).diferenca)
        h.executar(lp.parafusos(e, v, (x, 1.7), lp.ValoresDosParafusos(linhas=3, passo_v=0.1, passo_h=0.13, onde=lp.FACE_DA_FRENTE)).diferenca)
    h.executar(lp.chapa(e, v, [(0.005, 3.2), (0.28, 3.2), (0.28, 3.3), (0.12, 3.5), (0.005, 3.5)], lp.ValoresDaChapa(9.5)).diferenca)
    h.executar(lp.chapa(e, v, lp.retangulo((2.0, 0.5), (2.3, 0.8)), lp.ValoresDaChapa(9.5)).diferenca)
    return p, e, h, v


def pranchas(saida: Path) -> None:
    """As folhas da fabricação com os conjuntos soldados e um conjunto só de chapas."""
    import tempfile

    sys.path.insert(0, str(RAIZ / "tools" / "bench"))
    from capturar_pre11d import png

    from estructo.aplicacoes import lancar_pecas as lp
    from estructo.desenho import etapas_detalhamento as ed
    from estructo.desenho import gerar_folhas as gf
    from estructo.desenho import saida_folha
    from estructo.modelo import comandos as cm
    from estructo.modelo import vistas_trabalho as vt
    p, e, h, v = montar()
    lado = vt.VistaTrabalho("", (3.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
    h.executar(lp.chapa(e, v, lp.retangulo((3.0, 0.5), (3.25, 0.7)), lp.ValoresDaChapa(12.5)).diferenca)
    h.executar(lp.chapa(e, lado, lp.retangulo((-0.1, 0.5), (0.1, 0.7)), lp.ValoresDaChapa(12.5, onde=lp.FACE_DE_TRAS)).diferenca)
    r = ed.estrutura_metalica(p, e)
    print("\n".join(r.avisos))
    cm.aplicar(e, r.diferenca)
    g = gf.gerar(e, (gf.METALICAS,), None, p.criterios_pranchas)
    e.folhas += g.novas
    cm.aplicar(e, g.diferenca)
    tmp = Path(tempfile.mkdtemp()) / "f.pdf"
    for k, f in enumerate(e.folhas, 1):
        saida_folha.exportar_pdf(p, e, f, tmp, p.criterios_pranchas)
        print(k, f.titulo, f.formato)
        png(tmp, saida / f"met25-folha-{k:02d}.png", 100)


def main(pasta: str) -> None:
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from estructo_ui.janelas.pecas_soldadas import JanelaPecasEConjuntos, JanelaSoldar
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista_trabalho import quadro as qd
    from estructo_ui.vista_trabalho.janela import JanelaVistaTrabalho
    aplicar_tema(app)
    saida = Path(pasta)
    saida.mkdir(parents=True, exist_ok=True)
    pranchas(saida)
    p, e, h, v = montar()

    def gravar(w, nome: str) -> None:
        for _ in range(4):
            app.processEvents()
        w.grab().save(str(saida / f"{nome}.png"))
    j = JanelaVistaTrabalho(p, e, lambda d: (h.executar(d), True)[1])
    j.resize(1500, 860)
    j.show()
    j.abrir_vista(v)
    j.usar(qd.CHAPA)
    app.processEvents()
    q = j.quadro
    q._ajustar = False
    q._centro, q._escala = (0.55, 2.4), 290.0
    q.marcar(v.no_espaco(0.123, 2.3))
    q.apontar(q.na_tela((0.423, 2.6)))
    gravar(j, "met25-1-chapa")
    j.usar(qd.PARAFUSOS)
    q._centro, q._escala = (0.3, 2.4), 290.0
    q.apontar(q.na_tela((0.2, 3.27)))
    j.usar(qd.SELECIONAR)
    j.definir_selecao({e.pilares[0].id, e.chapas_metalicas[0].id})
    gravar(j, "met25-2-selecao")
    s = JanelaSoldar(e, [e.pilares[0].id, e.chapas_metalicas[-1].id, e.chapas_metalicas[-2].id], lambda d: False)
    s.show()
    gravar(s, "met25-3-soldar")
    c = JanelaPecasEConjuntos(p, e, lambda d: False)
    c.show()
    c.arvore.topLevelItem(0).child(0).setExpanded(True)
    gravar(c, "met25-4-pecas-e-conjuntos")
    c.abas.setCurrentIndex(1)
    gravar(c, "met25-5-soldas")


def principal(pasta: str) -> None:
    import os

    from PySide6.QtWidgets import QApplication, QSplitter

    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista3d.widget import Vista3D
    app = QApplication([])
    aplicar_tema(app)
    p, e, _h, _v = montar()
    j = JanelaPrincipal()
    j.resize(1760, 1000)
    j.show()
    j.definir_projeto(p)

    def girar(n=60):
        for _ in range(n):
            app.processEvents()
    j.trocar_etapa(2)
    j.selecionar_na_arvore(j.nos["Edifícios"].child(0).data())
    j.abrir_editor(j.vista_principal.alvo)
    j.definir_arranjo("Planta e 3D")
    girar()
    (v3,) = [v for v in j.findChildren(Vista3D) if v.isVisible()]
    divisor = v3.parentWidget()
    while not isinstance(divisor, QSplitter):
        divisor = divisor.parentWidget()
    divisor.setSizes([300, 1100])
    v3.definir_modo("edificio")
    girar()
    chapas = [c.id for c in e.chapas_metalicas]
    v3.enquadrar({chapas[0], chapas[3]})
    j._selecionar_do_3d([chapas[3]])
    girar()
    os.makedirs(pasta, exist_ok=True)
    j.screen().grabWindow(j.winId()).save(os.path.join(pasta, "met25-6-principal-3d.png"))
    os._exit(0)


if __name__ == "__main__":
    principal(sys.argv[1]) if "3d" in sys.argv[2:] else main(sys.argv[1])
