"""Capturas da MET.32b (encostar a viga do pavimento): xvfb-run -a -s "-screen 0 1760x1000x24" python tools/bench/capturar_met32b.py <pasta>."""
from __future__ import annotations

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests"), str(RAIZ / "tools" / "bench")]


def main(pasta: str) -> None:
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    from test_vistas_de_trabalho_met20c import _galpao
    app = QApplication.instance() or QApplication([])
    from estructo.modelo import elementos as el
    from estructo.modelo import posicao_perfis as pp
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista_trabalho import quadro as qd
    aplicar_tema(app)
    saida = Path(pasta)
    saida.mkdir(parents=True, exist_ok=True)
    p, e = _galpao()
    mezanino = e.pavimentos[1]
    for x in (0.0, 1.5, 3.0, 4.5, 6.0, 7.5, 9.0, 10.5, 12.0):
        mezanino.vigas.append(el.Viga(nome=f"V{len(mezanino.vigas) + 1}", pontos=[(x, -0.6), (x, 5.6)], perfil="W 200 × 15,0"))
    j = JanelaPrincipal()
    j.definir_projeto(p)
    e = j.projeto.edificios[0]
    apoio, *resto = e.pavimentos[1].vigas
    outra, secundarias = resto[0], [v for v in resto[1:] if v.pontos[0][0] not in (0.0, 6.0, 12.0)]
    for v in [v for v in resto[1:] if v not in secundarias]:
        e.pavimentos[1].vigas.remove(v)
    vista = j.abrir_vista_de_trabalho()
    vista.move(0, 0)
    vista.resize(1740, 980)
    vista.usar(qd.SELECIONAR)
    vista.abrir_3d()
    janela = vista.abrir_posicao()
    QTest.qWait(300)
    janela.move(1750 - janela.width(), 960 - janela.height())

    def foto(nome: str) -> None:
        QTest.qWait(1200)
        app.primaryScreen().grabWindow(0).save(str(saida / f"met32b-{nome}.png"))

    def escolher(ids) -> None:
        vista.definir_selecao(frozenset(ids))
        vista.elementoClicado.emit("", True)

    frente = next(v for v in vista.vistas if "P1" in v.nome and "P2" in v.nome)

    def de_perto(nome: str, x: float) -> None:
        vista.abrir_vista(frente)
        vista.quadro.enquadrar()
        QTest.qWait(400)
        a, b, _d = frente.no_plano((x, 0.0, 3.95))
        vista.quadro._escala, vista.quadro._centro = 420.0, (a + 0.6, b - 0.1)
        vista.quadro.update()
        foto(nome)
        vista.abrir_3d()
    escolher(v.id for v in secundarias)
    foto("1-vigas-no-nivel")
    de_perto("2-elevacao-antes", 3.0)
    janela.lado.definir_valor(pp.EM_CIMA)
    janela.botao_apoio.click()
    vista._peca_clicada_3d(apoio.id, False)
    foto("3-vigas-em-cima")
    de_perto("4-elevacao-depois", 3.0)
    for viga, lado, pilar in ((apoio, pp.A_DIREITA, "P2"), (outra, pp.A_ESQUERDA, "P5")):
        escolher([viga.id])
        janela.lado.definir_valor(lado)
        janela.botao_apoio.click()
        vista._peca_clicada_3d(next(q.id for q in e.pilares if q.nome == pilar), False)
        QTest.qWait(300)
    foto("5-vigas-por-fora-dos-pilares")


if __name__ == "__main__":
    main(sys.argv[1])
