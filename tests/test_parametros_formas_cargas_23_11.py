"""Pedido do Eng. Rodrigo (23/11/2026 10h26): nos parâmetros de visualização, as fôrmas não mostram hachuras nem cargas
por padrão; no modelo, as cargas ficam ligadas por padrão e podem ser marcadas ou desmarcadas."""
from __future__ import annotations

from estructo.desenho import esquema_plotagem as ep
from estructo.desenho import parametros_visualizacao as pv
from estructo.vistas import modelos_iniciais


def test_formas_sem_hachuras_nem_cargas_e_modelo_com_cargas():
    esquema = ep.padrao()
    formas = pv.do_estado(esquema, "formas")
    modelo = pv.do_estado(esquema, "modelador")
    assert formas["outros.cargas"] is False
    # Eng. Rodrigo, 09/12/2026 (folha 012 da OBRA-3 R02): «adicione a hachura cinza de lajes e vigas com desnível»,
    # com 70 % de transparência, como a entrega (antes, 23/11/2026, as fôrmas saíam sem a hachura de desnível)
    for item in ("viga.desniveis", "laje.desniveis"):
        assert formas[item] is True, item
    assert modelo["outros.cargas"] is True
    assert pv.ITENS["outros.cargas"][0] == "Cargas"
    forma = next(m for m in modelos_iniciais() if m.nome == "Fôrmas")
    assert "Cargas" not in forma.elementos and forma.hachuras is False
    modelagem = next(m for m in modelos_iniciais() if m.nome == "Modelagem")
    assert "Cargas" in modelagem.elementos


def test_item_cargas_liga_e_desliga_as_cargas_da_planta(qtbot):
    from tests.test_cortes_edicao import _janela
    janela, planta, ed, tipo = _janela(qtbot)
    assert planta.estado_plotagem == "modelador" and planta._cargas_visiveis()
    base = pv.do_estado(planta.esquema(), "modelador")
    planta.parametros_visualizacao = {**base, "outros.cargas": False}
    assert not planta._cargas_visiveis()
    planta.parametros_visualizacao = None
    planta.definir_plotagem(True)
    assert not planta._cargas_visiveis()                  # fôrmas: oculta por padrão
    planta.parametros_visualizacao = {**pv.do_estado(planta.esquema(), "formas"), "outros.cargas": True}
    assert planta._cargas_visiveis()                       # e pode ser marcada
    if janela.vista_principal.vista3d is not None:
        janela.vista_principal.vista3d.fechar()
