"""VI.11d2q (D-2562, 22/12/2026): no ponto em que o pilar nasce, a viga de transição é a que PASSA; a que termina nela
apoia ali.

Oráculo (EST-OP-TRANS-5, Transição; TQS V25): P2 e P4 nascem na V1, no ponto em que a V6 e a V8 terminam. A leitura na
janela de ±L/24 (D-2336) vale na V1 e na V5, que recebem os pilares, e não na V6 e na V8 (D-2562: V8, vão 1, ponto 11,
−164,1 kN·m no TQS; −167 no ponto e −189 na janela com o pórtico do Estructo). No dimensionamento a V6 e a V8 têm três
apoios (V1, P7 ou P9, P12 ou P14), não um balanço de 6 m.
"""
from __future__ import annotations

import pytest

from estructo.vigas import entrada as en
from estructo.vigas import processamento as pr
from tools.obra_padrao_trans_tqs import projeto_transicao


@pytest.fixture(scope="module")
def obra():
    proj = projeto_transicao(5)
    e = proj.edificios[0]
    return proj, e, next(p for p in e.pavimentos if p.nome == "Transição")


def _entrada(e, pav, nome):
    v = next(v for v in pav.vigas if v.nome == nome)
    return v, en.entrada_da_viga(e, pav.id, v.id)


def test_janela_so_na_viga_que_passa_sob_o_pilar(obra):
    proj, e, pav = obra
    ligada = {}
    for v in pav.vigas:
        ligada[v.nome] = pr.parametros_da_viga(proj, e, pav, v, en.entrada_da_viga(e, pav.id, v.id)).envoltoria_janela
    assert {n for n, lig in ligada.items() if lig} == {"V1", "V5"}


@pytest.mark.parametrize("nome, apoios", [("V6", ["V1", "P7", "P12"]), ("V8", ["V1", "P9", "P14"])])
def test_viga_que_termina_no_nascimento_apoia_na_que_passa(obra, nome, apoios):
    _proj, e, pav = obra
    _v, ent = _entrada(e, pav, nome)
    assert [a.nome for a in ent.apoios] == apoios
    assert not any(vao.balanco for vao in ent.vaos)
    # a V1 (30 cm) no começo do eixo da viga: faces a 15 cm do eixo
    assert (ent.apoios[0].s0, ent.apoios[0].s1) == pytest.approx((-0.15, 0.15))


def test_viga_que_recebe_o_pilar_nao_apoia_nas_que_chegam(obra):
    _proj, e, pav = obra
    _v, ent = _entrada(e, pav, "V1")
    assert [a.nome for a in ent.apoios] == ["P1", "P3", "P5"]


def test_apoio_declarado_ao_contrario_nao_inverte(obra):
    """A V1 declarada apoiada na V6: a V6 não passa a apoiar nela."""
    _proj, e, pav = obra
    v1 = next(v for v in pav.vigas if v.nome == "V1")
    v6, _ = _entrada(e, pav, "V6")
    antes = list(v1.apoios)
    try:
        v1.apoios = [v6.id]
        assert "V1" not in [a.nome for a in en.entrada_da_viga(e, pav.id, v6.id).apoios]
    finally:
        v1.apoios = antes
