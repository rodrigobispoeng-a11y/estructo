"""Capturas da MET.32 (posição do perfil): xvfb-run -a -s "-screen 0 1760x1000x24" python tools/bench/capturar_met32.py <pasta>."""
from __future__ import annotations

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests"), str(RAIZ / "tools" / "bench")]


def cobertura(e) -> tuple[list, list]:
    """Três vigas inclinadas a 20 % e quatro terças lançadas no eixo delas."""
    from estructo.modelo import barras_metalicas as bm
    vigas, tercas = [], []
    for x in (0.0, 6.0, 12.0):
        vigas.append(bm.BarraMetalica(bm.proximo_nome(e), inicio=(x, 0.0, 7.0), fim=(x, 5.0, 8.0), perfil="W 250 × 32,7", funcao="Viga de cobertura"))
        e.barras_metalicas.append(vigas[-1])
    for y in (0.3, 1.75, 3.25, 4.7):
        a, b = (0.0, y, 7.0 + y / 5), (12.0, y, 7.0 + y / 5)
        tercas.append(bm.BarraMetalica(bm.proximo_nome(e), inicio=a, fim=b, perfil="W 150 × 13,0", funcao="Terça", angulo=bm.giro_para(a, b, (0.0, -1.0, 5.0))))
        e.barras_metalicas.append(tercas[-1])
    return vigas, tercas


def main(pasta: str) -> None:
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    from test_vistas_de_trabalho_met20c import _galpao
    app = QApplication.instance() or QApplication([])
    from estructo.modelo import posicao_perfis as pp
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista_trabalho import quadro as qd
    aplicar_tema(app)
    saida = Path(pasta)
    saida.mkdir(parents=True, exist_ok=True)
    p, e = _galpao()
    vigas, tercas = cobertura(e)
    j = JanelaPrincipal()
    j.definir_projeto(p)
    e = j.projeto.edificios[0]
    vista = j.abrir_vista_de_trabalho()
    vista.move(0, 0)
    vista.resize(1740, 980)
    vista.usar(qd.SELECIONAR)
    vista.abrir_3d()
    janela = vista.abrir_posicao()
    janela.move(1000, 470)
    ids = frozenset(t.id for t in tercas)

    def foto(nome: str) -> None:
        QTest.qWait(1200)
        app.primaryScreen().grabWindow(0).save(str(saida / f"met32-{nome}.png"))
    vista.definir_selecao(ids)
    vista.elementoClicado.emit("", True)
    foto("1-tercas-no-eixo")
    corte = next(v for v in vista.vistas if "P2" in v.nome and "P5" in v.nome)

    def de_perto(nome: str) -> None:
        """O corte pelo pórtico do meio, com a terça vista de ponta."""
        vista.abrir_vista(corte)
        vista.quadro.enquadrar()
        QTest.qWait(400)
        vista.quadro._escala, vista.quadro._centro = 900.0, (corte.no_plano((6.0, 1.75, 7.38))[0] + 0.15, corte.no_plano((6.0, 1.75, 7.38))[1])  # noqa: SLF001
        vista.quadro.update()
        foto(nome)
        vista.abrir_3d()
    de_perto("2-corte-antes")
    janela.lado.definir_valor(pp.EM_CIMA)
    janela.botao_apoio.click()
    foto("3-escolher-apoio")
    vista._peca_clicada_3d(vigas[1].id, False)  # noqa: SLF001
    foto("4-tercas-encostadas")
    de_perto("5-corte-depois")
    vista._peca_clicada_3d(e.pilares[1].id, False)  # noqa: SLF001
    janela.aplicar(pos_plano="Direita", pos_altura="Acima")
    foto("6-pilar-no-canto")
    janela.close()
    vista.close()
    j.resize(1740, 980)
    j.show()
    j._selecionar_do_3d(frozenset({tercas[0].id}))  # noqa: SLF001
    j.posicionar_perfis().move(1040, 460)
    foto("7-janela-principal")


if __name__ == "__main__":
    main(sys.argv[1])
