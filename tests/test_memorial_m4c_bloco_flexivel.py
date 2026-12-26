"""U.15k (28/11/2026): o bloco flexível (D-211) no memorial pelo modelo sólido (`flexivel.Envoltoria` do processamento),
antes só um aviso. A memória escreve o resultado do sólido; os oráculos do sólido estão em
`test_blocos_flexivel_processamento.py` (superposição, equilíbrio, Md,mín, ancoragem sólido × treliça à mão).

Aqui, à mão: a área efetiva da malha = n·π·Ø²/4 da armação e a comparação com a As da envoltória; a punção em MPa =
kPa/1000; a cortante em tf = kN/9,80665.
"""
from __future__ import annotations

import math

import pytest
from test_blocos_flexivel_processamento import H_FLEX, _edificio

from estructo import memoria as me
from estructo.fundacoes.blocos import memoria_bloco as mb

KN_TF = 9.80665


@pytest.fixture(scope="module")
def flexivel():
    from estructo.fundacoes.blocos import processamento as pb
    proj, ed, _b = _edificio(H_FLEX)
    item = pb.processar(proj, ed).ordenados()[0]
    return ed, item, mb.memoria_do_bloco(ed, item)


def test_secao_do_solido(flexivel):
    _ed, item, m = flexivel
    titulos = [s.titulo for s in m.secoes]
    assert titulos[2] == "Modelo sólido do bloco flexível (D-211)"
    sec = m.secoes[2]
    pecas = {p.familia: p for p in item.armacao.pecas}
    for eixo in "xy":
        v = next(b for b in sec.blocos if isinstance(b, me.Verificacao) and b.nome == f"Armadura inferior em {eixo} (sólido)")
        malha = pecas[f"malha {eixo}"]
        assert v.resistente == pytest.approx(malha.quantidade * math.pi * (malha.bitola / 10) ** 2 / 4)
        assert v.solicitante == pytest.approx(item.flexivel.as_inferior(eixo)[0] * 1e4)
        assert v.situacao == me.ATENDE and v.unidade == "cm²"
    pun = next(b for b in sec.blocos if isinstance(b, me.Verificacao) and b.nome.startswith("Punção"))
    pior = max((p for r in item.flexivel.resultados for p in r.puncao), key=lambda p: p.tau / p.limite)
    assert pun.solicitante == pytest.approx(pior.tau / 1000) and pun.unidade == "MPa"
    cort = next(b for b in sec.blocos if isinstance(b, me.Verificacao) and b.nome.startswith("Cortante na faixa"))
    c = max((c for r in item.flexivel.resultados for c in r.cortantes), key=lambda c: c.V / min(c.Tm, c.VRd1))
    assert cort.solicitante == pytest.approx(c.V / KN_TF) and cort.resistente == pytest.approx(min(c.Tm, c.VRd1) / KN_TF)
    ancs = [b for b in sec.blocos if isinstance(b, me.Verificacao) and b.nome.startswith("Ancoragem da malha")]
    assert ancs and sum(not a.detalhe for a in ancs) == 1          # no Intermediário, só a mais exigente


def test_trelica_vira_comparacao_no_flexivel(flexivel):
    """Como a Central (BLO-04/05 rebaixados no flexível, D-650): a biela da treliça que não atende vira RESSALVA."""
    _ed, _item, m = flexivel
    biela = next(b for s in m.secoes if s.titulo.startswith("Bielas") for b in s.blocos
                 if isinstance(b, me.Verificacao) and b.nome.startswith("Inclinação"))
    assert biela.situacao == me.RESSALVA and "modelo sólido" in biela.observacao
    assert not [v for _k, _t, v in m.falhas() if "sólido" not in v.nome and v.nome.startswith(("Inclinação", "Nó"))]


def test_bloco_rigido_nao_tem_a_secao():
    from estructo.fundacoes.blocos import processamento as pb
    proj, ed, _b = _edificio(1.00)
    m = mb.memoria_do_bloco(ed, pb.processar(proj, ed).ordenados()[0])
    assert not any(s.titulo.startswith("Modelo sólido") for s in m.secoes)
