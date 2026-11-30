"""Revisão PS.3b, B6: o fundo com abas sob o aterro tem a face superior em contato com o solo nas abas; a face tem um
cobrimento só e vale o maior, o do solo (NBR 6118, tab. 7.2; d menor, a favor da segurança). Sem abas, a face
superior do fundo fica toda sob a água e usa o cobrimento das faces com água."""
import sys

import pytest

sys.path.insert(0, "tests")
from test_piscina_ps1_analise import _piscina

from estructo.piscinas import analise as an
from estructo.piscinas import dimensionamento as dp


def _cobrimentos_do_fundo(aba, monkeypatch):
    usados = []
    original = dp.escolher_barra

    def espia(h, cob, *args, **kw):
        usados.append((h, cob))
        return original(h, cob, *args, **kw)
    monkeypatch.setattr(dp, "escolher_barra", espia)
    r = an.analisar(_piscina(L=4.0, B=2.0, H=1.2, malha=0.4, terreno=1.2, aba=aba))
    crit = dp.CriteriosDimensionamento(cobrimento=0.045, cobrimento_solo=0.05)
    usados.clear()
    d = dp.dimensionar(r, crit)
    return {round(c, 4) for h, c in usados if h == pytest.approx(0.25)}, d


def test_fundo_com_abas_usa_o_cobrimento_do_solo_nas_duas_faces(monkeypatch):
    cobs, _d = _cobrimentos_do_fundo(0.30, monkeypatch)
    assert cobs == {0.05}


def test_fundo_sem_abas_mantem_o_cobrimento_da_agua_em_cima(monkeypatch):
    cobs, _d = _cobrimentos_do_fundo(0.0, monkeypatch)
    assert cobs == {0.045, 0.05}


def test_dobra_do_fundo_com_abas_a_mao():
    """Piscina do modelador com abas de 0,30 m: dobra do U do fundo = ⌈(0,25 − 0,05 − 0,05)·100⌉ = 15 cm (sem abas,
    0,25 − 0,045 − 0,05 = 0,155 → 16 cm)."""
    from test_piscina_ps3_modelo import _edificio

    from estructo.piscinas import armacao as ar
    from estructo.piscinas import processamento as pp
    e, pav, pis = _edificio(aba=0.3)
    arm = ar.armar(pp.calcular(None, e, pav, pis))
    assert arm.cobrimento_sup("LF1") == pytest.approx(0.05)
    assert {p.pernas[0] for p in arm.posicoes if p.parte == "fundo"} == {15}


def test_escada_da_piscina_nao_vira_escada_lisa():
    """B9: a escada da piscina é carga no fundo (degraus maciços, D-819); o detalhamento de escadas lisas não a
    detalha de novo. Uma escada fora da piscina no mesmo pavimento continua sendo detalhada."""
    import copy

    from test_piscina_ps3_modelo import _edificio

    from estructo.aplicacoes import escada_lisa as el
    e, pav, pis = _edificio(escada=True)
    docs, _avisos = el.documentos(e, pav)
    assert docs == []
    outra = copy.deepcopy(pav.escadas[0])
    outra.id, outra.nome = "fora", "E9"
    pav.escadas.append(outra)
    docs, avisos = el.documentos(e, pav)
    assert len(docs) + len(avisos) == 1          # a de fora entra (detalhada ou com o motivo de estar fora do arranjo)


def test_apagar_elemento_tira_a_referencia_da_piscina_e_desfaz():
    """B9: apagar a escada e o banco da piscina tira os ids da piscina (ela fica); o desfazer devolve as referências."""
    from test_piscina_ps3_modelo import _edificio

    from estructo.modelo import comandos as cm
    e, pav, pis = _edificio(banco=True, escada=True)
    esc, banco = pis.escadas[0], pis.enchimentos[0]
    dif = cm.apagar(e, [esc, banco])
    cm.aplicar(e, dif)
    pis_agora = pav.piscinas[0]
    assert pis_agora.escadas == [] and pis_agora.enchimentos == [] and pis_agora.paredes and pis_agora.lajes
    cm.reverter(e, dif)
    assert pav.piscinas[0].escadas == [esc] and pav.piscinas[0].enchimentos == [banco]
