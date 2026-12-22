"""IU.F90 (14/12/2026, Eng. Rodrigo: «abrir os parâmetros de visualização trava a tela por alguns segundos»): mudar um
item dos parâmetros de visualização refaz só as figuras que leem as partes dele; as demais ficam na cena.

Oráculo (o mesmo do MS.2): a planta desenhada inteira numa vista nova, com os mesmos parâmetros, na mesma escala. A
vista que recebeu a mudança fica igual item a item, na mesma ordem de empilhamento. Item por item dos 42 do TQS,
ligando e desligando, no pavimento mais cheio do edifício-modelo.
"""
from __future__ import annotations

from estructo.desenho import parametros_visualizacao as pv
from tests.test_planta_por_partes_ms2 import _pavimento_cheio, _retrato, obra  # noqa: F401 (fixture)


def _inteira(vista):
    from estructo_ui.planta import VistaPlanta
    nova = VistaPlanta(None)
    nova.resize(vista.width(), vista.height())
    nova._aplicar_escala(vista._escala)
    nova.selecao = frozenset(vista.selecao)
    nova.parametros_visualizacao = dict(vista.parametros_visualizacao)
    nova.carregar(vista.edificio, vista.pavimento_ativo, enquadrar=False)
    return nova


def test_cada_item_dos_parametros_deixa_a_planta_igual_a_desenhada_inteira(qtbot, obra):  # noqa: F811
    from estructo_ui.planta import VistaPlanta
    ed = obra.edificios[0]
    pav = _pavimento_cheio(ed)
    vista = VistaPlanta(None)
    qtbot.addWidget(vista)
    vista.resize(1200, 800)
    vista.show()
    vista.carregar(ed, pav.id)
    base = vista.parametros_efetivos()
    ficaram = 0
    for nome, itens in pv.ABAS.items():
        for chave, _rotulo, _partes in itens:
            for valor in (not base[chave], base[chave]):
                antes = {id(i) for i in vista.cena.items()}
                vista.definir_parametros_visualizacao({**base, chave: valor})
                assert vista._partes is not None, chave           # pelo caminho por partes
                ficaram += len(antes & {id(i) for i in vista.cena.items()})
                inteira = _inteira(vista)
                qtbot.addWidget(inteira)
                assert _retrato(vista) == _retrato(inteira), f"{nome} › {chave} = {valor}"
                inteira.deleteLater()
    assert ficaram > 0                                            # figuras mantidas de fato


def test_figura_guarda_as_partes_que_leu(qtbot, obra):  # noqa: F811
    from estructo_ui.planta import VistaPlanta
    ed = obra.edificios[0]
    vista = VistaPlanta(None)
    qtbot.addWidget(vista)
    vista.carregar(ed, _pavimento_cheio(ed).id)
    assert vista._partes_lidas is None                            # fora do desenho de uma figura
    pilares = [seg for seg in vista._partes["figuras"] if seg[0][2] == "Pilar" and seg[0][1] == "ativo"]
    assert pilares and all(("pilar", "secao") in {k[:2] for k in seg[5]} or seg[5] for seg in pilares)
    for seg in pilares:
        for (objeto, parte), propriedades in seg[5].items():
            assert vista.parte(objeto, parte) == propriedades
