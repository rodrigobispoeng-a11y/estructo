"""IU.F91 (14/12/2026, «Cortar os tempos do modelador»): os X dos vazios iguais ficam na cena no redesenho por partes.

Eles eram tirados e postos de novo a cada comando; os X grandes sujavam a planta quase toda (OBRA-7, TÉRREO: mover um
pilar repintava ~700 textos). Oráculo (o do MS.2): a planta desenhada inteira numa vista nova, na mesma escala; a vista
que recebeu os comandos fica igual item a item, na mesma ordem de empilhamento. O edifício-modelo não tem vazio: o
teste apaga lajes para abrir painéis sem laje (X) e então move, desfaz e refaz perto e longe deles.
"""
from __future__ import annotations

from tests.test_planta_por_partes_ms2 import _desenhada_inteira, _pavimento_cheio, _retrato, obra  # noqa: F401


def _xs(vista) -> list:
    return [i for i in vista.cena.items() if i.data(1) == "vazio"]


def test_x_dos_vazios_ficam_e_a_planta_sai_igual(qtbot, obra):  # noqa: F811
    from estructo.modelo import comandos as cm
    from estructo_ui.planta import VistaPlanta
    ed = obra.edificios[0]
    pav = _pavimento_cheio(ed)
    h = cm.Historico(obra)
    vista = VistaPlanta(None)
    qtbot.addWidget(vista)
    vista.resize(1200, 800)
    vista.show()
    vista.carregar(ed, pav.id)
    lajes = list(pav.lajes)
    vista.aplicar(h.executar(cm.apagar(ed, [lajes[0].id, lajes[-1].id])))
    assert vista._partes is not None
    antes = _xs(vista)
    assert antes, "apagar as lajes devia abrir painéis com X"

    def igual(passo: str) -> None:
        inteira = _desenhada_inteira(vista)
        qtbot.addWidget(inteira)
        assert _retrato(vista) == _retrato(inteira), passo

    # um comando que não mexe nos vazios: os mesmos itens dos X ficam na cena
    pilar = next(p for p in ed.pilares if any(f.elemento_id == p.id and f.camada == "ativo" for f in vista.figuras))
    vista.selecionar(frozenset([pilar.id]))
    vista.redesenhar()
    assert vista._partes is not None
    assert {id(i) for i in _xs(vista)} == {id(i) for i in antes}
    igual("redesenho sem mudança")
    for k, passo in enumerate([
        lambda: vista.aplicar(h.executar(cm.mover(ed, [pilar.id], 0.05, 0.0))),
        lambda: vista.aplicar(h.desfazer()),
        lambda: vista.aplicar(h.desfazer()),          # a laje volta: um X sai
        lambda: vista.aplicar(h.refazer()),           # e volta
        lambda: vista.aplicar(h.refazer()),
        lambda: (vista._aplicar_escala(vista._escala * 1.5), vista.redesenhar()),
        lambda: vista.aplicar(h.executar(cm.apagar(ed, [lajes[1].id]))),
    ]):
        passo()
        assert vista._partes is not None
        igual(f"passo {k}")


def test_vazios_contam_nos_itens_da_cena_guardada(qtbot, obra):  # noqa: F811
    from estructo.modelo import comandos as cm
    from estructo_ui.planta import VistaPlanta
    ed = obra.edificios[0]
    pav = _pavimento_cheio(ed)
    h = cm.Historico(obra)
    vista = VistaPlanta(None)
    qtbot.addWidget(vista)
    vista.resize(1200, 800)
    vista.carregar(ed, pav.id)
    vista.aplicar(h.executar(cm.apagar(ed, [pav.lajes[0].id])))
    n = vista._itens_da_cena(vista._partes)
    assert vista._partes["vazios"][1]
    assert n >= sum(len(seg[2]) for seg in vista._partes["figuras"]) + len(vista._partes["vazios"][1])
    h.desfazer()


def test_eixos_de_locacao_ficam_e_a_planta_sai_igual(qtbot, obra):  # noqa: F811
    """IU.F91b: os eixos de locação iguais ficam na cena (eram refeitos a cada comando); eixo mudado ou escondido refaz."""
    from estructo.modelo import comandos as cm
    from estructo_ui.planta import VistaPlanta
    ed = obra.edificios[0]
    assert ed.eixos, "o edifício-modelo tem eixos de locação"
    pav = _pavimento_cheio(ed)
    h = cm.Historico(obra)
    vista = VistaPlanta(None)
    qtbot.addWidget(vista)
    vista.resize(1200, 800)
    vista.show()
    vista.carregar(ed, pav.id)

    def raizes() -> set:
        return {id(i) for i in vista.cena.items() if i.data(1) == "eixo_locacao"}

    def igual(passo: str) -> None:
        inteira = _desenhada_inteira(vista)
        qtbot.addWidget(inteira)
        assert _retrato(vista) == _retrato(inteira), passo

    antes = raizes()
    assert antes
    pilar = next(p for p in ed.pilares if any(f.elemento_id == p.id and f.camada == "ativo" for f in vista.figuras))
    vista.aplicar(h.executar(cm.mover(ed, [pilar.id], 0.05, 0.0)))
    assert vista._partes is not None and raizes() == antes
    igual("mover pilar")
    eixo = ed.eixos[0]
    vista.selecionar(frozenset([eixo.id]))
    igual("eixo selecionado")
    vista.aplicar(h.executar(cm.mover(ed, [eixo.id], 0.2, 0.0)))
    assert vista._partes is not None and raizes() != antes
    igual("mover eixo")
    vista.aplicar(h.desfazer())
    igual("desfazer o eixo")
    vista.selecionar(frozenset())
    vista.aplicar(h.desfazer())
    igual("desfazer o pilar")
