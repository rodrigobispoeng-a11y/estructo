"""MET.4c: dupla cantoneira na barra carregada. Oráculos: contas à mão com as medidas do catálogo e a NBR 8800:2024."""
from __future__ import annotations

import math

import pytest

from estructo.aco import barra_carregada as bc
from estructo.aco import barras as ba
from estructo.aco.materiais import aco

NOME = '2L 3" × 1/4"'
SEM = bc.Carga()


def _d(**k):
    return bc.DadosBarra(**{"perfil": NOME, "aco": "ASTM A36", "vao": 3.0, "travamentos": 0, "permanente": SEM, "variavel": SEM} | k)


def _v(r, nome):
    return next(v for v in r.verificacoes if v.nome == nome)


def test_catalogo_dobra_a_cantoneira():
    um, dois = bc.perfil('L 3" × 1/4"'), bc.perfil(NOME)
    assert (dois.massa, dois.area, dois.b) == (2 * um.massa, 2 * um.area, 2 * um.b)
    s = bc.secao_da_barra(NOME, 0.008)
    assert s.area == pytest.approx(2 * um.area * 1e-4) and s.b == pytest.approx(2 * um.b / 1000 + 0.008)
    assert len(bc.perfis_da_familia(bc.DUPLA_CANTONEIRA)) == len(bc.perfis_da_familia(bc.pf.CANTONEIRA)) > 20


def test_cortante_conta_as_duas_abas():
    """5.4.3.4: Aw = 2·b·t e kv = 1,2; b/t = 12 fica abaixo de λp = 1,10·√(1,2·E/fy) = 34: V = 0,60·Aw·fy/1,10."""
    s = bc.secao_da_barra(NOME)
    assert ba.cortante_y(s, aco("ASTM A36")).rd == pytest.approx(0.60 * 2 * s.h * s.tf * 250e3 / 1.10)


def test_ligacoes_automaticas_sao_o_menor_numero_que_atende():
    for vao in (1.0, 3.0, 6.0):
        r = bc.calcular(_d(vao=vao, variavel=bc.Carga(n=20)))
        s, n = r.secao, r.ligacoes
        limite = min(0.75 * vao / min(s.rx, s.ry), 300)
        assert n >= 2 and vao / (n + 1) / s.rmin_componente <= limite + 1e-6
        assert n == 2 or vao / n / s.rmin_componente > limite


def test_poucas_ligacoes_na_compressao_nao_dao_numero():
    with pytest.raises(ba.NaoPrevisto, match="duas ligações"):
        bc.calcular(_d(vao=2.5, kx=2.0, variavel=bc.Carga(n=5), ligacoes=1))
    with pytest.raises(ba.NaoPrevisto, match="3/4"):
        bc.calcular(_d(variavel=bc.Carga(n=20), ligacoes=1))
    # na tração, uma ligação ou nenhuma só muda a esbeltez da cantoneira: 3,00/rmín
    r = bc.calcular(_d(variavel=bc.Carga(n=-20), ligacoes=0))
    assert _v(r, "Esbeltez entre ligações").solicitante == pytest.approx(3.0 / r.secao.rmin_componente)


def test_aperto_normal_nunca_resiste_mais():
    solda, normal = (_v(bc.calcular(_d(variavel=bc.Carga(n=20), kx=0.4, aperto_normal=a)), "Compressão").resistente for a in (False, True))
    assert normal < solda


def test_o_sinal_do_momento_escolhe_a_ponta_comprimida():
    """Para baixo a mesa comprime; para cima, as abas costa a costa. Sem peso próprio, o solicitante é q·L²/8 nos dois."""
    baixo, cima = (_v(bc.calcular(_d(peso_proprio=False, variavel=bc.Carga(q=q))), bc.MX) for q in (1.0, -1.0))
    assert baixo.solicitante == pytest.approx(1.5 * 9 / 8, rel=1e-6) == cima.solicitante
    a36, s = aco("ASTM A36"), bc.secao_da_barra(NOME, 0.008)
    assert baixo.resistente == pytest.approx(ba.flexao_x(s, a36, 3.0, 1.0, True).rd)
    assert cima.resistente == pytest.approx(ba.flexao_x(s, a36, 3.0, 1.0, False).rd) and cima.resistente < baixo.resistente


def test_mais_leve_na_familia():
    d = _d(variavel=bc.Carga(n=60))
    r = bc.mais_leve(d, (bc.DUPLA_CANTONEIRA,))
    assert r.ok and r.secao.forma == "2L"
    for p in bc.perfis_da_familia(bc.DUPLA_CANTONEIRA):
        if p.massa < bc.massa(r.secao):
            assert not bc.calcular(_d(variavel=bc.Carga(n=60), perfil=p.nome)).ok


def test_carga_lateral_recusa_com_motivo():
    with pytest.raises(ba.NaoPrevisto):
        bc.calcular(_d(variavel=bc.Carga(q=1, qx=1)))
    assert math.isclose(bc.massa(bc.secao_da_barra(NOME)), bc.perfil(NOME).massa)
