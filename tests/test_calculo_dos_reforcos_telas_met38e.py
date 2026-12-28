"""MET.38e: as nervuras da base, a placa de cisalhamento em cruz e os reforços no apoio da chapa simples nos campos da calculadora. O cálculo é conferido em
test_calculo_dos_reforcos_met38e.py."""
from __future__ import annotations

import pytest

from estructo.aco import base_pilar as bp
from estructo.aco import ligacao_guardada as gd
from estructo.aco import ligacao_reforcos as rf
from estructo.aco import ligacao_tipos as lt
from estructo_ui.janelas import calculadora_ligacao_metalica as cj
from estructo_ui.janelas import calculadora_ligacao_reforcos as cr


@pytest.fixture
def calc(qapp):
    c = cj.CalculadoraLigacaoMetalica(calcular_ao_abrir=False)
    yield c
    c.close()


def _por(caixa, dado) -> None:
    assert caixa.findData(dado) >= 0
    caixa.setCurrentIndex(caixa.findData(dado))


def _visivel(c, secao, w) -> bool:
    return c.secoes[secao].layout_conteudo.itemAt(0).layout().isRowVisible(w)


def _conta(c, *comecos) -> int:
    assert c.atualizar_previa(), c.erro.text()
    return sum(q.nome.startswith(comecos) for q in c._malha[0].pecas)


def _abre_igual(c) -> dict:
    d = gd.guardar(c.dados())
    outra = cj.CalculadoraLigacaoMetalica(calcular_ao_abrir=False)
    try:
        outra.abrir_dados(gd.ler(d), 5.0, 5.0)
        assert gd.guardar(outra.dados()) == d
    finally:
        outra.close()
    return d


def test_nervuras_da_base_nos_campos(calc):
    """Sem nervura, só a escolha aparece; cada arranjo monta com as suas chapas, e a placa cresce para os chumbadores ficarem por fora delas."""
    c, r = calc, calc.reforcos
    _por(c.tipo, lt.BASE)
    assert cr.NERVURAS in c._itens and cr.NO_APOIO not in c._itens and not _visivel(c, cr.NERVURAS, r.altura)
    assert c.dados().reforcos is None and _conta(c, rf.NERVURA, rf.TRAVESSA) == 0
    for como, nervuras, travessas in ((rf.NAS_MESAS, 2, 0), (rf.NA_ALMA, 2, 0), (rf.NAS_DUAS, 4, 0), (rf.TRAVESSAS, 0, 2)):
        _por(r.como, como)
        assert _visivel(c, cr.NERVURAS, r.altura) and (_conta(c, rf.NERVURA), _conta(c, rf.TRAVESSA)) == (nervuras, travessas), como
    r.altura.setValue(260)
    r.espessura.setValue(16)
    d = _abre_igual(c)
    assert (d["reforcos"]["nervuras"], d["reforcos"]["h_nervura"], d["reforcos"]["t_nervura"]) == (rf.TRAVESSAS, 260.0, 16.0)
    _por(r.como, "")
    assert c.dados().reforcos is None and not _visivel(c, cr.NERVURAS, r.altura)


def test_placa_de_cisalhamento_em_cruz(calc):
    """A cruz só vale com a placa de cisalhamento levando o cortante; com atrito, a marca não vai aos dados."""
    c = calc
    _por(c.tipo, lt.BASE)
    c.chave_cruz.setChecked(True)
    assert c.dados().chave_cruz is False
    _por(c.cortante, bp.CHAVE)
    assert c.dados().chave_cruz is True and c.atualizar_previa(), c.erro.text()
    assert _abre_igual(c)["chave_cruz"] is True


def test_reforcos_na_viga_de_apoio(calc):
    """Viga em viga: a chapa vai de mesa a mesa e o enrijecedor entra atrás; travas são só do pilar. Com viga dos dois lados não há lugar para o enrijecedor."""
    c, r = calc, calc.reforcos
    _por(c.tipo, lt.CHAPA_SIMPLES)
    _por(c.apoio, lt.VIGA)
    assert cr.NO_APOIO in c._itens and _visivel(c, cr.NO_APOIO, r.atras) and not _visivel(c, cr.NO_APOIO, r.travas)
    r.de_mesa_a_mesa.setChecked(True)
    r.atras.setValue(9.5)
    assert _conta(c, rf.ATRAS) == 1 and _visivel(c, cr.NO_APOIO, r.perna_no_apoio)
    d = _abre_igual(c)
    assert (d["reforcos"]["mesa_a_mesa"], d["reforcos"]["atras"], d["reforcos"]["travas"]) == (True, 9.5, 0.0)
    assert c.reforcos.descrever(c.dados()) == "Chapa simples de uma mesa à outra do apoio. Enrijecedor de 9,5 mm atrás da alma."
    c.dois_lados.setChecked(True)
    assert not _visivel(c, cr.NO_APOIO, r.atras) and _conta(c, rf.ATRAS) == 0
    assert c.dados().reforcos.mesa_a_mesa and c.dados().outra.reforcos.mesa_a_mesa


def test_travas_no_pilar(calc):
    c, r = calc, calc.reforcos
    _por(c.tipo, lt.CHAPA_SIMPLES)
    _por(c.apoio, lt.MESA)
    assert cr.NO_APOIO not in c._itens
    _por(c.apoio, lt.ALMA)
    if c._entra():
        c.dentro.setChecked(False)
    assert cr.NO_APOIO in c._itens and _visivel(c, cr.NO_APOIO, r.travas) and not _visivel(c, cr.NO_APOIO, r.de_mesa_a_mesa)
    r.travas.setValue(9.5)
    assert _conta(c, rf.TRAVA) == 2 and _abre_igual(c)["reforcos"]["travas"] == 9.5


def test_clique_no_3d_abre_o_item_da_peca():
    da = cr.ReforcosDaLigacao.da_peca
    assert [da(x) for x in (rf.NERVURA + " direita", rf.TRAVESSA, rf.ATRAS, rf.TRAVA + " superior")] == [cr.NERVURAS, cr.NERVURAS, cr.NO_APOIO, cr.NO_APOIO]
    assert da("Chapa simples") == da("Enrijecedor superior direito") == ""
