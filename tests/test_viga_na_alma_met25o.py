"""MET.25o: a viga sem mísula soldada direto na alma do pilar (D-4003): a flexão e a punção da alma, a largura efetiva da mesa e o enrijecedor por trás, com as contas à mão.

As peças da MET.25n: pilar HP 250 × 62,0 (224,6 mm de alma entre as mesas, tw 10,5) e viga W 310 × 38,7 (d 310, bf 165, tf 9,7, tw 5,8 mm), de 345 e 450 MPa.
Filete de 5 mm, E70. Com 30 kN·m, cada mesa leva 30/0,3003 = 99,9 kN.
"""
from __future__ import annotations

import math

import numpy as np
import pytest
from test_misula_na_alma_met25n import (
    ALMA,
    CORTE,
    FLEXAO,
    MP,
    NA_ALMA,
    NA_MESA,
    NAS_MESAS,
    PUNCAO,
    TW,
    VAO,
    _chapas,
    _no,
    _solda,
)
from test_reforco_da_alma_met25g import FILETE
from test_soldas_do_modelo_met25b import _ret, _verificador_falso
from test_topo_e_misula_met25i import _conta

from estructo.aplicacoes import misula_na_alma as na
from estructo.aplicacoes import soldas_do_modelo as sm
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import pecas_soldadas as ps

BRACO = 0.3003                                                            # m, entre os meios das mesas: 310 − 9,7
EFETIVA = 10 * TW / 245.6 * (345 * TW) / (345 * 9.7) * 165                # mm: 10·tw/b0·fy·tw/(fy·tf)·b (CIDECT, guia 3), b0 = 224,6 + 2·10,5
MESA, METAL = "Mesa da viga, na largura efetiva", "Metal da solda"


def _reta(giro=(0.0, 1.0, 0.0), **v):
    return _no(giro, misula=lgm.SEM_MISULA, **v)


def _da_viga(g, forcas) -> sm.SoldaVerificada:
    return _solda(_verificador_falso(g, forcas), g, "P", "V0")


def _momento(M: float, N: float = 0.0, V: float = 0.0):
    return [N, 0.0, V], [0.0, M, 0.0]


def _alma_a_mao(c: float = 9.7) -> float:
    a = (VAO - 165) / 2
    x = math.sqrt(VAO * a)
    return (2 * c / a + 4 * x / a + 4 * VAO / x) * MP / 1.1


def test_a_alma_do_pilar_na_solda_da_viga():
    g, _p, (b,) = _reta()
    x = _da_viga(g, {b.id: _momento(30.0)})
    P = 30 / BRACO
    assert P == pytest.approx(99.9, abs=0.01) and x.situacao == sm.ATENDE
    assert (_conta(x, ALMA).sd, _conta(x, ALMA).rd) == (pytest.approx(P, rel=1e-3), pytest.approx(_alma_a_mao(), rel=1e-3))
    puncao = 0.6 * 345 / 1.1 * TW * (2 * 9.7 + 2 * 10 * TW / 245.6 * 165) / 1000
    assert (_conta(x, PUNCAO).sd, _conta(x, PUNCAO).rd) == (pytest.approx(P, rel=1e-3), pytest.approx(puncao, rel=1e-3))
    assert na.SEM_A_NORMAL in "; ".join(x.avisos)


def test_so_a_largura_efetiva_da_mesa_leva_a_forca():
    """46,3 % dos 165 mm: 76,4 mm da mesa, com um filete em cima e outro embaixo."""
    g, _p, (b,) = _reta()
    x = _da_viga(g, {b.id: _momento(30.0)})
    P = 30 / BRACO
    assert pytest.approx(76.36, abs=0.02) == EFETIVA
    assert (_conta(x, METAL).sd, _conta(x, METAL).rd) == (pytest.approx(P / (2 * EFETIVA / 1000), rel=2e-3), pytest.approx(5 * FILETE, rel=2e-3))
    assert (_conta(x, MESA).sd, _conta(x, MESA).rd) == (pytest.approx(P, rel=1e-3), pytest.approx(EFETIVA * 9.7 * 345 / 1.1 / 1000, rel=1e-3))
    assert "só 46 % da largura delas" in "; ".join(x.avisos)


def test_a_normal_soma_metade_em_cada_mesa():
    g, _p, (b,) = _reta()
    x = _da_viga(g, {b.id: _momento(30.0, N=40.0)})
    assert _conta(x, ALMA).sd == pytest.approx(30 / BRACO + 20, rel=1e-3)


def test_alma_fraca_nao_atende():
    """Antes, só a solda por igual: o nó saía «Atende» com a alma a 153 %."""
    g, _p, (b,) = _reta(perna=12.5)
    x = _da_viga(g, {b.id: _momento(90.0)})
    assert _conta(x, ALMA).aproveitamento == pytest.approx(90 / BRACO / _alma_a_mao(), rel=2e-3) and x.situacao == sm.NAO_ATENDE


def test_com_enrijecedor_por_tras_a_mesa_conta_inteira():
    g, _p, (b,) = _reta(atras=True, t_enrijecedor=16.0, perna_enrijecedor=8.0)
    v = _verificador_falso(g, {b.id: _momento(90.0)})
    x = _solda(v, g, "P", "V0")
    P, titulos = 90 / BRACO, [c.titulo for c in x.conferencias]
    assert ALMA not in titulos and MESA not in titulos and na.AS_DUAS in x.avisos[-1]
    assert _conta(x, FLEXAO).sd == pytest.approx(P * (2 * 0.2246 - 0.165) / 8, rel=2e-3)
    assert _conta(x, CORTE).sd == _conta(x, NAS_MESAS).sd == pytest.approx(P / 2, rel=2e-3)
    assert _conta(x, NA_ALMA).sd == pytest.approx(P, rel=2e-3)
    # um filete em toda a face de fora, e o de dentro só fora da alma: entre 165 + 100 e 2 × 165 mm
    assert P / 0.330 < _conta(x, METAL).sd < P / 0.265
    for nome in (n for n in _chapas(g) if n.startswith("EN")):
        dele = _solda(v, g, "P", nome)
        assert (dele.situacao, dele.motivo) == (sm.SEM_ESFORCO, na.NA_VIGA)


def test_enrijecedor_so_numa_das_mesas():
    """Tirado o de cima, a mesa de cima volta à largura efetiva e à alma; a de baixo continua com o dela."""
    g, _p, (b,) = _reta(atras=True, t_enrijecedor=16.0, perna_enrijecedor=8.0)
    alto = max((c for n, c in _chapas(g).items() if n.startswith("EN")), key=lambda c: c.origem[2])
    alto.origem = (alto.origem[0], alto.origem[1], alto.origem[2] - 0.080)
    x = _da_viga(g, {b.id: _momento(30.0)})
    titulos, avisos = [c.titulo for c in x.conferencias], "; ".join(x.avisos)
    assert {ALMA, FLEXAO, MESA} <= set(titulos)
    assert na.ENRIJECEDOR.format(na.DE_BAIXO) in avisos and na.SO_A_EFETIVA.format(na.DE_CIMA, 100 * EFETIVA / 165) in avisos


def test_enrijecedor_esbelto_fica_nao_verificado():
    g, _p, (b,) = _reta(atras=True, t_enrijecedor=5.0)
    x = _da_viga(g, {b.id: _momento(90.0)})
    assert (x.situacao, x.motivo) == (sm.SEM_CONTA, na.ESBELTO)


def test_na_mesa_do_pilar_nada_muda():
    g, _p, (b,) = _reta(NA_MESA)
    titulos = [c.titulo for c in _da_viga(g, {b.id: _momento(30.0)}).conferencias]
    assert not {ALMA, PUNCAO, MESA, FLEXAO} & set(titulos)


def test_viga_apoiada_sem_forca_nas_mesas():
    """Só cortante na face: as mesas não puxam a alma, e a solda leva o cortante."""
    g, _p, (b,) = _reta()
    x = _da_viga(g, {b.id: _momento(0.0, V=-40.0)})
    # o cortante por igual em 1251 mm de cordão
    assert ALMA not in [c.titulo for c in x.conferencias] and _conta(x, METAL).sd == pytest.approx(40 / 1.251, rel=1e-3) and x.situacao == sm.ATENDE


@pytest.mark.parametrize("sinal, esperado", [(1, 199.8), (-1, None)])
def test_as_duas_vigas_da_alma(sinal, esperado):
    """Iguais e a girar para o mesmo lado, 99,9 + 99,9 kN em cada mesa; a se equilibrar, a alma não se dobra. A solda leva só a força da viga dela."""
    g, _p, (b, c) = _reta(outra=True)
    x = _da_viga(g, {b.id: _momento(30.0), c.id: _momento(sinal * 30.0)})
    if esperado is None:
        assert ALMA not in [q.titulo for q in x.conferencias]
    else:
        assert _conta(x, ALMA).sd == pytest.approx(esperado, rel=1e-3)
        assert _conta(x, METAL).sd == pytest.approx(99.9 / (2 * EFETIVA / 1000), rel=2e-3)


def test_sem_a_outra_viga_no_portico_nao_verifica():
    g, _p, (b, _c) = _reta(outra=True)
    x = _da_viga(g, {b.id: _momento(30.0)})
    assert x.situacao == sm.SEM_CONTA and "outro lado da alma" in x.motivo


def test_com_misula_a_mesa_de_cima_da_viga_conta_a_largura_efetiva():
    """A de baixo é a da mísula. A alma se confere na solda dela, e não se repete aqui."""
    g, _p, (b,) = _no()
    v = _verificador_falso(g, {b.id: _momento(60.0)})
    x, da_misula = _solda(v, g, "P", "V0"), _solda(v, g, "P", "MM1")
    assert ALMA not in [c.titulo for c in x.conferencias] and _conta(x, MESA).sd == pytest.approx(_conta(da_misula, ALMA).sd, rel=1e-3)
    assert na.DE_CIMA in "; ".join(x.avisos) and na.DE_BAIXO not in "; ".join(x.avisos)


@pytest.mark.parametrize("sobe", [0.8, -0.8])
@pytest.mark.parametrize("atras", [False, True])
def test_na_viga_inclinada(sobe, atras):
    g, _p, (b,) = _reta(sobe=sobe, atras=atras, t_enrijecedor=16.0, perna_enrijecedor=8.0)
    x = _da_viga(g, {b.id: _momento(30.0)})
    titulos = [c.titulo for c in x.conferencias]
    assert x.situacao != sm.SEM_CONTA, x.motivo
    assert (ALMA in titulos) is not atras and (FLEXAO in titulos) is atras


def test_a_ordem_das_pecas_na_solda_nao_muda_a_conta():
    g, _p, (b,) = _reta()
    forcas = {b.id: _momento(30.0, 20.0, -30.0)}
    antes = _da_viga(g, forcas)
    s = g.e.soldas_metalicas[0]
    s.principal, s.secundarias = s.secundarias[0], [s.principal]
    depois = _da_viga(g, forcas)
    assert sorted((c.titulo, round(c.sd, 6), round(c.rd, 6)) for c in depois.conferencias) == sorted((c.titulo, round(c.sd, 6), round(c.rd, 6)) for c in antes.conferencias)


def test_penetracao_total_ainda_confere_a_alma_e_a_mesa():
    """Antes saía «vale o metal-base, verificado com a barra», com a alma do pilar por conferir."""
    g, _p, (b,) = _reta()
    g.e.soldas_metalicas[0].tipo = ps.TOTAL
    x = _da_viga(g, {b.id: _momento(90.0)})
    assert x.situacao == sm.NAO_ATENDE and {ALMA, MESA} <= {c.titulo for c in x.conferencias}


def test_os_cordoes_que_contam_ficam_nas_pontas_da_mesa():
    g, p, (b,) = _reta()
    v = _verificador_falso(g, {b.id: _momento(30.0)})
    [(u, x, y, rs, feito)] = next(iter(v.das_soldas.values()))
    achada = na.da_viga(v, u, x, y, rs)
    viga, inteiro, conta = achada.viga, feito[0], na.grupo_que_conta(achada, feito[0])
    de_cima = [c for c in conta.cordoes if na._da_mesa(viga, c, 1)]
    ys = np.array([[1000 * abs(viga.local(q)[1]) for q in (c.a, c.b)] for c in de_cima])
    assert ys.min() == pytest.approx((165 - EFETIVA) / 2, abs=0.1) and ys.max() == pytest.approx(82.5, abs=0.1)
    na_alma = [sum(c.comprimento for c in q.cordoes if not (na._da_mesa(viga, c, 1) or na._da_mesa(viga, c, -1))) for q in (inteiro, conta)]
    assert na_alma[0] == pytest.approx(na_alma[1]) and na_alma[0] > 0.4
    assert p.id != b.id


# --- os casos da revisão ------------------------------------------------------------------------------------------------
def _com_barra(inicio, fim, perfil: str, em: str = "P", topo: float = 6.0, **v):
    """O nó com mais uma barra «D», soldada em `em`."""
    g, p, (b,) = _reta(topo=topo, **v)
    d = bm.BarraMetalica("D", inicio=inicio, fim=fim, perfil=perfil, funcao="Viga")
    g.e.barras_metalicas.append(d)
    g.e.soldas_metalicas.append(ps.SoldaMetalica(principal=p.id if em == "P" else b.id, secundarias=[d.id], tipo=ps.FILETE, perna=8.0, lados=ps.CONTORNO))
    return g, p, b, d


def test_a_forca_da_diagonal_presa_na_viga_entra_na_das_mesas():
    """200 kN em x e em z a 155 mm acima do eixo da viga: 100 kN de N/2, e o momento na face da alma dos dois pares, 200·0,155 e 200·(0,15 − 0,00525) m, que se
    subtraem: 2,05 kN·m. Só entra uma vez, embora a ponta dela esteja a 150 mm da alma."""
    g, _p, b, d = _com_barra((0.15, 50.0, 3.655), (2.15, 50.0, 5.655), "W 150 × 13,0", em="V")
    v = _verificador_falso(g, {b.id: _momento(0.0), d.id: ([200.0, 0.0, 200.0], [0.0, 0.0, 0.0])})
    x = _solda(v, g, "P", "V0")
    esperada = 100 + 2.05 / BRACO
    assert _conta(x, ALMA).sd == pytest.approx(esperada, rel=1e-3) and _conta(x, MESA).sd == pytest.approx(esperada, rel=1e-3)


def test_a_viga_apoiada_no_topo_nao_esta_na_alma():
    g, p, (b,) = _reta()
    p.fim = (0.0, 50.0, 3.345)
    g.e.ligacoes_metalicas.clear()                                         # sem o corte da macro, a viga vai até o eixo
    g.e.soldas_metalicas[0].perna = 8.0
    x = _da_viga(g, {b.id: _momento(0.0, V=-30.0), p.id: ([0.0, 0.0, 30.0], [0.0, 0.0, 0.0])})
    assert x.situacao == sm.ATENDE and not {ALMA, PUNCAO, MESA} & {c.titulo for c in x.conferencias}


def test_a_viga_de_tubo_do_outro_lado_nao_some():
    g, _p, b, d = _com_barra((-0.00525, 50.0, 3.5), (-4.0, 50.0, 3.5), "TC 219,10 × 8,00")
    v = _verificador_falso(g, {b.id: _momento(35.0), d.id: _momento(35.0)})
    x, do_tubo = _solda(v, g, "P", "V0"), _solda(v, g, "P", "D")
    assert x.situacao == sm.SEM_CONTA and "não é I, U, Ue nem tubo" in x.motivo
    assert na.SO_I_OU_U in "; ".join(do_tubo.avisos)


def test_a_viga_longe_nao_atrapalha():
    g, _p, b, _d = _com_barra((0.00525, 50.0, 0.6), (4.0, 50.0, 0.6), "W 310 × 38,7")
    x = _da_viga(g, {b.id: _momento(30.0)})
    assert _conta(x, ALMA).sd == pytest.approx(99.9, abs=0.1)


def test_enrijecedor_com_a_viga_fora_do_meio_da_alma():
    """A 28 mm do meio, a mesa do pilar mais perto leva 1/2 + 28/224,6 = 62,5 % da força."""
    g, _p, (b,) = _reta(atras=True, t_enrijecedor=16.0, perna_enrijecedor=8.0)
    b.inicio, b.fim = (0.0, 50.028, 3.5), (4.0, 50.028, 3.5)
    x = _da_viga(g, {b.id: _momento(60.0)})
    assert _conta(x, CORTE).sd == _conta(x, NAS_MESAS).sd == pytest.approx(60 / BRACO * (0.5 + 28 / VAO), rel=2e-3)


def test_viga_de_vies_em_planta_nao_engrossa_a_mesa():
    """A 30° em planta, a mesa continua com 9,7 mm na altura do pilar."""
    g, p, (b,) = _reta()
    b.inicio, b.fim = (0.0, 50.0, 3.5), (4.0 * math.cos(math.radians(30)), 52.0, 3.5)
    v = _verificador_falso(g, {b.id: _momento(30.0)})
    no = next(n for n in v.de if n[0] == b.id and n[2] == 0)
    assert [f.c for f in na._sem_misula(v, v.prismas[p.id][0], no, v.prismas[b.id][0])[1]] == pytest.approx([0.0097, 0.0097])


def _diagonal_na_misula(M: float, F: float):
    g, p, (b,) = _no()
    d = bm.BarraMetalica("D", inicio=(0.15, 50.0, 3.655), fim=(2.15, 50.0, 5.655), perfil="W 150 × 13,0", funcao="Viga")
    g.e.barras_metalicas.append(d)
    g.e.soldas_metalicas.append(ps.SoldaMetalica(principal=b.id, secundarias=[d.id], tipo=ps.FILETE, perna=8.0, lados=ps.CONTORNO))
    v = _verificador_falso(g, {b.id: _momento(M), d.id: ([F, 0.0, F], [0.0, 0.0, 0.0])})
    return _solda(v, g, "P", "MM1"), _solda(v, g, "P", "V0")


def test_a_diagonal_na_viga_com_misula_nao_some_da_alma():
    """20 kN·m entre as mesas de fora, 40 kN, e a normal da diagonal, 400/2 em cada mesa dela: as duas se somam na de cima."""
    da_misula, da_viga = _diagonal_na_misula(20.0, 400.0)
    assert _conta(da_misula, ALMA).sd == pytest.approx(240.0, rel=2e-3) and da_misula.situacao == sm.NAO_ATENDE
    assert na.OUTRA_BARRA in "; ".join(da_misula.avisos) and na.OUTRA_BARRA in "; ".join(da_viga.avisos)
    assert na.OUTRA_BARRA not in "; ".join(_solda_sem_diagonal().avisos)


def _solda_sem_diagonal():
    g, _p, (b,) = _no()
    return _solda(_verificador_falso(g, {b.id: _momento(20.0)}), g, "P", "MM1")


def test_duas_vigas_unidas_por_chapa_contam_as_duas():
    """Um cobrejunta em pé ao lado das mesas de cima das duas: cada viga tem a própria solda na alma, e as forças das duas se somam."""
    g, _p, (b, c) = _reta(outra=True)
    chapa = _ret("CJ", (0.0, 50.0 + 0.0825 + 0.00625, 3.65), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), 0.5, 0.03, 12.5, ps.CENTRADA)
    g.e.chapas_metalicas.append(chapa)
    for x in (b, c):
        g.e.soldas_metalicas.append(ps.SoldaMetalica(principal=x.id, secundarias=[chapa.id], tipo=ps.FILETE, perna=6.0, lados=ps.DOIS_LADOS))
    x = _da_viga(g, {b.id: _momento(35.0), c.id: _momento(35.0)})
    assert _conta(x, ALMA).sd == pytest.approx(2 * 35 / BRACO, rel=1e-3) and x.situacao == sm.NAO_ATENDE


def test_a_normal_do_tubo_direto_na_alma_nao_some():
    g, _p, b, d = _com_barra((-0.00525, 50.0, 3.5), (-4.0, 50.0, 3.5), "TC 219,10 × 8,00")
    x = _da_viga(g, {b.id: _momento(35.0), d.id: _momento(0.0, N=-200.0)})
    assert x.situacao == sm.SEM_CONTA and "não é I, U, Ue nem tubo" in x.motivo
