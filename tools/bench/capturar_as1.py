"""Capturas da AS.1 (conferir o modelo de aço): xvfb-run -a -s "-screen 0 1760x1000x24" python tools/bench/capturar_as1.py <pasta>.

O galpão da MET.28 com as ligações criadas e alguns erros postos de propósito."""
from __future__ import annotations

import sys
from dataclasses import replace
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]


def modelo():
    from test_macros_de_ligacao_met28 import fazer, galpao

    from estructo.modelo import barras_metalicas as bm
    from estructo.modelo import comandos as cm
    from estructo.modelo import ligacoes_modelo as lgm
    from estructo.modelo import pecas_soldadas as ps
    g = galpao()
    e = g.e
    fazer(g, lgm.BASE, *e.pilares)
    for pv in e.pavimentos[1:3]:
        for v in pv.vigas[:2]:
            fazer(g, lgm.TOPO, v, *e.pilares)
    fazer(g, lgm.SIMPLES, g.v3, g.v1)
    fazer(g, lgm.SIMPLES, g.v3, g.v2)
    fazer(g, lgm.NO, g.p1, g.d1)
    g.h.executar(cm.criar(e, replace(g.d1, id=bm.BarraMetalica().id, nome="D2")))                              # a diagonal lançada duas vezes
    g.h.executar(cm.criar(e, bm.BarraMetalica("B1", inicio=(4.5, -1.0, 3.85), fim=(4.5, 1.0, 3.85), perfil="TQ 80 × 3,00")))      # atravessa a V1
    g.h.executar(cm.criar(e, ps.ChapaMetalica("C1", origem=(8.0, 2.0, 0.5))))                                                      # esquecida no ar
    g.h.executar(cm.criar(e, ps.ParafusosMetalicos("PF90", lugares=[(9.0, -0.01, 3.8)], direcao=(0.0, 1.0, 0.0))))                 # só na alma da V1
    return g.projeto


def main(pasta: str) -> None:
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app)
    saida = Path(pasta)
    saida.mkdir(parents=True, exist_ok=True)
    j = JanelaPrincipal()
    j.definir_projeto(modelo())
    vista = j.abrir_vista_de_trabalho()
    vista.resize(1740, 960)
    vista.move(0, 0)
    vista.acao_rotulos.setChecked(False)
    janela = vista.abrir_conferencia()

    def foto(nome: str) -> None:
        QTest.qWait(900)
        app.primaryScreen().grabWindow(0).save(str(saida / f"as1-{nome}.png"))

    print(janela.resumo.text())
    for c in janela.casos:
        print(c.tipo, "|", ", ".join(c.nomes), "|", c.texto)
    vistos: dict[str, int] = {}
    a = janela.arvore
    for i in range(a.topLevelItemCount()):
        for k in range(a.topLevelItem(i).childCount()):
            no = a.topLevelItem(i).child(k)
            tipo = a.topLevelItem(i).text(0).split(" (")[0]
            vistos[tipo] = vistos.get(tipo, 0) + 1
            if vistos[tipo] <= 2:
                a.setCurrentItem(no)
                foto(f"{len(vistos)}{vistos[tipo]}-{tipo.lower().replace(' ', '-')}")
    a.setCurrentItem(a.topLevelItem(0).child(0))
    janela.ignorar()
    janela.com_ignorados.setChecked(True)
    foto("90-ignorado")


if __name__ == "__main__":
    main(sys.argv[1])
