"""IU.F105 (15/12/2026, cartão «Desenhar em duas etapas»): lançar, apagar, grip, propriedades e desfazer de pilares e
vigas mostram o elemento no quadro do clique e refazem o resto da planta logo depois do quadro.

- 1ª etapa: os itens antigos do elemento saem de vista, a figura nova dele vai para a cena; os demais itens da planta
  são os mesmos objetos de antes;
- 2ª etapa (depois do quadro): a planta é igual à desenhada inteira (oráculo: retrato do MS.2 de uma vista nova);
- a laje lançada (e a rampa) também entra sozinha na 1ª etapa (VI.10e7);
- as lajes que o comando ajusta ficam como estão até a 2ª etapa;
- dois comandos no mesmo quadro: a 2ª etapa do primeiro roda antes do segundo.
"""
from __future__ import annotations

from pathlib import Path

import pytest

EXEMPLO = Path(__file__).resolve().parents[1] / "exemplos" / "Edificio-exemplo-completo.estr"


@pytest.fixture()
def montado(qtbot, monkeypatch):
    if not EXEMPLO.exists():
        pytest.skip("edifício-modelo ausente")
    from estructo.modelo import arquivo
    from estructo.modelo import comandos as cm
    from estructo_ui.planta import VistaPlanta
    monkeypatch.setattr(VistaPlanta, "redesenho_em_duas_etapas", True)
    obra = arquivo.abrir(str(EXEMPLO))
    ed = obra.edificios[0]
    pav = max(ed.pavimentos, key=lambda p: len(p.vigas) + len(p.lajes))
    vista = VistaPlanta(None)
    qtbot.addWidget(vista)
    vista.resize(1100, 760)
    vista.show()
    qtbot.waitExposed(vista)
    pav.cortes = []                       # com cortes desenhados, o redesenho de sempre (eles dependem de tudo)
    ed.cortes = []
    vista.carregar(ed, pav.id)
    h = cm.Historico(obra)
    vista.enquadrar()
    return ed, pav, vista, h, cm


def _igual_a_inteira(vista) -> None:
    from tests.test_planta_por_partes_ms2 import _desenhada_inteira, _retrato
    inteira = _desenhada_inteira(vista)
    try:
        assert _retrato(vista) == _retrato(inteira)
    finally:
        inteira.deleteLater()


def _visiveis(vista) -> set:
    return {i for i in vista.cena.items() if i.isVisible()}


def test_viga_apagada_e_desfeita_em_duas_etapas(qtbot, montado):
    ed, pav, vista, h, cm = montado
    viga = pav.vigas[len(pav.vigas) // 2]
    antes = _visiveis(vista)
    from estructo.modelo.contorno_lajes import ajustar_lajes
    vista.aplicar(h.executar(ajustar_lajes(ed, cm.apagar(ed, [viga.id]))))    # como o programa (J.3c)
    assert vista._etapa2_pendente
    depois = _visiveis(vista)
    assert depois < antes                         # só saíram itens (os da viga); nenhum outro foi refeito
    qtbot.waitUntil(lambda: not vista._etapa2_pendente, timeout=2000)   # a 2ª etapa vem sozinha depois do quadro
    _igual_a_inteira(vista)
    depois = _visiveis(vista)
    vista.aplicar(h.desfazer())
    assert vista._etapa2_pendente
    novos = {i for i in _visiveis(vista) - depois if i.parentItem() is None}
    assert novos and novos <= set(vista._fantasmas)     # a viga de volta, desenhada sozinha; nada mais refeito
    assert _visiveis(vista) >= depois
    qtbot.waitUntil(lambda: not vista._etapa2_pendente, timeout=2000)
    assert not vista._fantasmas
    _igual_a_inteira(vista)


def test_pilar_movido_e_dois_comandos_no_mesmo_quadro(qtbot, montado):
    ed, pav, vista, h, cm = montado
    pilar = next(p for p in ed.pilares if p.id in vista.itens)
    vista.aplicar(h.executar(cm.mover(ed, [pilar.id], 0.05, 0.0)))
    assert vista._etapa2_pendente
    viga = pav.vigas[0]
    vista.aplicar(h.executar(cm.mover(ed, [viga.id], 0.0, 0.03)))   # antes do quadro: a 1ª 2ª etapa roda antes
    assert vista._etapa2_pendente
    vista._completar_etapa2()
    _igual_a_inteira(vista)
    vista.aplicar(h.desfazer())
    vista.aplicar(h.desfazer())
    vista._completar_etapa2()
    _igual_a_inteira(vista)


def test_laje_apagada_sai_na_1a_etapa(qtbot, montado):
    """IU.F106: a laje apagada (e as cubetas dela) sai de vista no quadro do clique; o resto, depois."""
    ed, pav, vista, h, cm = montado
    laje = pav.lajes[0]
    antes = _visiveis(vista)
    vista.aplicar(h.executar(cm.apagar(ed, [laje.id], propagar=True)))
    if any(e.tipo not in ("Laje",) for e in h.desfazer_pilha[-1].apagados):
        pytest.skip("a laje leva aberturas junto: redesenho de sempre")
    assert vista._etapa2_pendente
    assert _visiveis(vista) < antes
    vista._completar_etapa2()
    _igual_a_inteira(vista)
    depois = _visiveis(vista)
    vista.aplicar(h.desfazer())            # VI.10e7: a laje de volta, desenhada sozinha; o resto, depois
    assert vista._etapa2_pendente
    novos = {i for i in _visiveis(vista) - depois if i.parentItem() is None}
    assert novos and novos <= set(vista._fantasmas)
    vista._completar_etapa2()
    _igual_a_inteira(vista)


def test_laje_e_rampa_lancadas_na_1a_etapa(qtbot, montado):
    """VI.10e7: a laje e a rampa lançadas aparecem no quadro do clique; a planta final é a desenhada inteira."""
    from estructo.modelo import elementos as el
    ed, pav, vista, h, cm = montado
    velha = pav.lajes[0]
    contorno, y0 = [tuple(q) for q in velha.contorno], min(y for _x, y in velha.contorno)
    vista.aplicar(h.executar(cm.apagar(ed, [velha.id], propagar=True)))
    vista._completar_etapa2()
    for laje in (el.Laje("LX1", contorno=contorno, espessura=0.12),
                 el.Laje("LX2", contorno=contorno, espessura=0.12, rampa=[0.1 * (y - y0) for _x, y in contorno])):
        antes = _visiveis(vista)
        vista.aplicar(h.executar(cm.criar(ed, laje, pav.id)))
        assert vista._etapa2_pendente
        novos = {i for i in _visiveis(vista) - antes if i.parentItem() is None}
        assert novos and novos <= set(vista._fantasmas) and _visiveis(vista) >= antes
        vista._completar_etapa2()
        assert laje.id in {f.elemento_id for f in vista.figuras}
        _igual_a_inteira(vista)
        vista.aplicar(h.desfazer())
        vista._completar_etapa2()


def test_laje_movida_segue_o_redesenho_de_sempre(qtbot, montado):
    ed, pav, vista, h, cm = montado
    laje = pav.lajes[0]
    vista.aplicar(h.executar(cm.alterar(ed, laje.id, espessura=laje.espessura + 0.02)))
    assert not vista._etapa2_pendente
    _igual_a_inteira(vista)
