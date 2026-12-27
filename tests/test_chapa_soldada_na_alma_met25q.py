"""MET.25q: a viga na alma do pilar por chapa de topo soldada nela em volta, sem parafusos (D-4005): a alma, a chapa entre a mesa e os filetes, e os filetes junto da mesa que puxa, com as
contas à mão.

As peças da MET.25p: pilar HP 250 × 62,0 (224,6 mm de alma entre as mesas, tw 10,5) e viga W 310 × 38,7 (d 310, bf 165, tf 9,7 mm), de 345 MPa. Chapa de topo de A36, 250 MPa,
180 × 340 × 16 mm: 15 mm além de cada mesa da viga e 7,5 de cada lado.
"""
from __future__ import annotations

import copy
import math

import numpy as np
import pytest
from test_alma_do_pilar_met25f import W
from test_chapa_de_topo_na_alma_met25p import NOS_PARAFUSOS, _chapas, _momento, _topo
from test_misula_na_alma_met25n import ALMA, FLEXAO, FY, MP, NA_ALMA, NA_MESA, PUNCAO, TW, VAO, _no, _solda
from test_soldas_do_modelo_met25b import _verificador_falso
from test_topo_e_misula_met25i import _conta

from estructo.aco import alma_fora_do_plano as af
from estructo.aco import conjuntos_soldados as cs
from estructo.aco.materiais import aco
from estructo.aplicacoes import misula_na_alma as na
from estructo.aplicacoes import soldas_do_modelo as sm
from estructo.geometria import ligacoes_metalicas as gl
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cm
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import pecas_soldadas as ps

NA_CHAPA, CORTA, FILETE = "Chapa de topo, à flexão entre a mesa e as soldas", "Chapa de topo, ao corte em volta da mesa", "Metal da solda"
SOLDADA = {"uniao": lgm.SOLDADA, "perna_apoio": 8.0}
BRACO = 300.3                                                             # mm, entre os meios das mesas
MC = 250 * 16 ** 2 / 4 / 1000                                             # 16,0 kN·mm/mm, o da chapa


def _junta(giro=(0.0, 1.0, 0.0), **v):
    return _topo(giro, **{**SOLDADA, **v})


def _no_pilar(g, forcas) -> sm.SoldaVerificada:
    return _solda(_verificador_falso(g, forcas), g, "P", "CH")


# --- a conta da chapa ---------------------------------------------------------------------------------------------------
def _chapa_a_mao(fora: float, largura=180.0, b=165.0, c=9.7) -> float:
    """kN: a = (B − b)/2 e x = √(B·a) para dentro da viga, com a linha de lá; `fora`, mm, até a borda presa só pelo filete, sem linha nela."""
    a = (largura - b) / 2
    x = math.sqrt(largura * a)
    return (2 * c / a + 2 * x / a + 2 * largura / x + min(2 * x / a + 2 * largura / x, 2 * fora / a + largura / fora)) * MC / 1.1


def test_borda_presa_so_pelo_filete():
    """a = 7,5 e x = 36,7 mm: 2·9,7/7,5 + 2·36,7/7,5 + 2·180/36,7 = 22,2; e do lado de fora, a 15 mm, 2·15/7,5 + 180/15 = 16."""
    flexao, corte = af.conferir_a_chapa_soldada(-100.0, 0.18, 0.016, 0.165, 0.0097, aco("ASTM A36"), ((af.SOLTO, 0.015),), ((af.SOLTO, 0.29),))
    assert flexao.rd == pytest.approx(_chapa_a_mao(15.0)) == pytest.approx((22.18 + 16) * MC / 1.1, rel=1e-3)
    assert corte.rd == pytest.approx(0.6 * 250 / 1.1 * 16 * 2 * (165 + 9.7) / 1000) and flexao.sd == corte.sd == 100.0


def test_borda_longe_e_como_se_nao_estivesse_la():
    livre = af.flexao_da_alma(0.18, 0.016, 0.1, 0.01, 250.0)
    assert af.flexao_da_alma(0.18, 0.016, 0.1, 0.01, 250.0, ((af.SOLTO, 0.5),)) == pytest.approx(livre)
    assert af.flexao_da_alma(0.18, 0.016, 0.1, 0.01, 250.0, ((af.SOLTO, 0.05),)) < livre


def test_mesa_da_largura_da_chapa_so_corta():
    assert [c.titulo for c in af.conferir_a_chapa_soldada(100.0, 0.165, 0.016, 0.165, 0.0097, aco("ASTM A36"), (), ())] == [CORTA]


# --- a macro ------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("sobe", [0.0, 0.8, -0.8])
@pytest.mark.parametrize("giro", [(0.0, 1.0, 0.0), NA_MESA])
def test_a_macro_solda_a_chapa_no_pilar(giro, sobe):
    g, p, (b,) = _junta(giro, sobe=sobe)
    assert cs.sem_contato(g.e) == [] and g.e.parafusos_metalicos == []
    chapa = _chapas(g)["CH"]
    de = {frozenset((s.principal, *s.secundarias)): s for s in g.e.soldas_metalicas}
    na_viga, no_pilar = de[frozenset((b.id, chapa.id))], de[frozenset((p.id, chapa.id))]
    assert (na_viga.uniao, na_viga.perna, no_pilar.uniao, no_pilar.perna, no_pilar.lados) == (ps.FABRICA, 8.0, ps.OBRA, 8.0, ps.CONTORNO)


def test_a_chapa_que_nao_cabe_entre_as_mesas_do_pilar():
    with pytest.raises(cm.ComandoRecusado, match="não cabe"):
        _junta(largura=230.0)


def test_a_macro_parafusada_continua_como_era():
    """A ligação gravada antes não tem a opção: vale o padrão."""
    g, *_ = _topo()
    assert g.e.parafusos_metalicos and lgm.conferir(lgm.TOPO, {"espessura": 16.0})["uniao"] == lgm.PARAFUSADA
    assert "diametro" not in lgm.valendo(lgm.TOPO, lgm.conferir(lgm.TOPO, SOLDADA)) and "perna_apoio" not in lgm.valendo(lgm.TOPO, lgm.padroes(lgm.TOPO))


# --- a viga na chapa ----------------------------------------------------------------------------------------------------
def test_momento_na_alma_na_chapa_e_nos_filetes():
    """30 kN·m entre os meios das mesas: 99,9 kN em cada uma."""
    g, _p, (b,) = _junta()
    x = _no_pilar(g, {b.id: _momento(30.0)})
    P = 30 / 0.3003
    assert x.situacao == sm.ATENDE, x.motivo
    for titulo in (ALMA, PUNCAO, NA_CHAPA, CORTA):
        assert _conta(x, titulo).sd == pytest.approx(P, rel=1e-3), titulo
    # a mesa que puxa, sem espalhar na chapa: a que governa; a outra, a 300,3 mm, faz a alma entre as duas girar em bloco só se perto
    a = (VAO - 165) / 2
    xx = math.sqrt(VAO * a)
    assert _conta(x, ALMA).rd == pytest.approx((2 * 9.7 / a + 4 * xx / a + 4 * VAO / xx) * MP / 1.1, rel=1e-3)
    assert _conta(x, NA_CHAPA).rd == pytest.approx(_chapa_a_mao(15.0), rel=1e-3)
    assert na.SEM_A_NORMAL in "; ".join(x.avisos)


def test_os_filetes_junto_da_mesa_levam_a_forca_dela():
    """O filete de cima, de 180 mm, e os dos lados: 15 mm acima da mesa, os 9,7 dela e, para dentro, o maior entre x = 36,7 e 2,5·16 = 40. A força entra 19,85 mm abaixo da borda."""
    g, _p, (b,) = _junta()
    h = 15 + 9.7 + 40.0
    L = 180 + 2 * h
    ys = 2 * h * h / 2 / L                                                 # o centro, abaixo da borda
    inercia = 180 * ys ** 2 + 2 * (h ** 3 / 12 + h * (h / 2 - ys) ** 2)
    P, m = 30e3 / 300.3, 15 + 9.7 / 2 - ys
    # a força no plano da normal: f = P/L + M·y/I, e o pior ponto é o de baixo dos lados ou a borda
    pior = max(abs(P / L + P * m * (y - ys) / inercia) for y in (0.0, h))
    assert _conta(_no_pilar(g, {b.id: _momento(30.0)}), FILETE).sd == pytest.approx(1000 * pior / 1000 * 1000, rel=5e-3)


@pytest.mark.parametrize("N, puxa", [(120.0, True), (-120.0, False)])
def test_so_a_normal(N, puxa):
    g, _p, (b,) = _junta()
    x = _no_pilar(g, {b.id: _momento(0.0, N=N)})
    titulos = {c.titulo for c in x.conferencias}
    assert _conta(x, ALMA).sd == pytest.approx(60.0, rel=1e-3) and ({NA_CHAPA, CORTA} <= titulos) is puxa
    # empurrando, a chapa espalha a 45°, mas só até a borda: 15 mm de cada lado
    a, c = (VAO - 165) / 2, 9.7 if puxa else 9.7 + 2 * 15.0
    d, xx = BRACO, math.sqrt(VAO * a)
    juntas = min(2 * xx / a + 2 * VAO / xx, d / a)
    assert _conta(x, ALMA).rd == pytest.approx((2 * c / a + 2 * xx / a + 2 * VAO / xx + juntas) * MP / 1.1, rel=2e-3)


def test_momento_com_normal():
    g, _p, (b,) = _junta()
    x = _no_pilar(g, {b.id: _momento(30.0, N=40.0)})
    assert _conta(x, NA_CHAPA).sd == pytest.approx(30 / 0.3003 + 20, rel=1e-3)


def test_chapa_fina_nao_atende():
    """Antes o nó saía «Atende» só pelos filetes. Chapa de 5 mm e 210 de largura: a mesa de 165 puxa o meio dela."""
    g, _p, (b,) = _junta(espessura=5.0, largura=195.0, sobra_cima=60.0, sobra_baixo=60.0)
    x = _no_pilar(g, {b.id: _momento(55.0)})
    assert x.situacao == sm.NAO_ATENDE and _conta(x, NA_CHAPA).aproveitamento > 1


def test_alma_fraca_nao_atende():
    g, _p, (b,) = _junta(perna_apoio=12.0)
    x = _no_pilar(g, {b.id: _momento(65.0)})
    assert x.situacao == sm.NAO_ATENDE and x.conferencias[0].titulo == ALMA


def test_na_mesa_do_pilar_nada_muda():
    g, _p, (b,) = _junta(NA_MESA, atras=True)
    x = _no_pilar(g, {b.id: _momento(30.0)})
    assert not {ALMA, PUNCAO, NA_CHAPA, CORTA} & {c.titulo for c in x.conferencias}


@pytest.mark.parametrize("sobe", [0.8, -0.8])
@pytest.mark.parametrize("M", [30.0, -30.0])
def test_na_viga_inclinada(sobe, M):
    g, _p, (b,) = _junta(sobe=sobe)
    x = _no_pilar(g, {b.id: _momento(M)})
    assert _conta(x, NA_CHAPA).sd == pytest.approx(30 / 0.3003 * math.cos(math.atan(0.2)), rel=0.02)


@pytest.mark.parametrize("giro", [(0.0, -1.0, 0.0), (0.0, 1.0, 0.0)])
@pytest.mark.parametrize("troca", [False, True])
def test_o_giro_e_a_ordem_das_pecas_nao_mudam_a_conta(giro, troca):
    g, p, (b,) = _junta(giro)
    if troca:
        s = next(s for s in g.e.soldas_metalicas if p.id in s.ids)
        s.principal, s.secundarias = s.secundarias[0], [s.principal]
    x = _no_pilar(g, {b.id: _momento(30.0, N=40.0)})
    outro, _p, (c,) = _junta()
    y = _no_pilar(outro, {c.id: _momento(30.0, N=40.0)})
    assert {q.titulo: (round(q.sd, 4), round(q.rd, 4)) for q in x.conferencias} == {q.titulo: (round(q.sd, 4), round(q.rd, 4)) for q in y.conferencias}


# --- a solda da viga na chapa -------------------------------------------------------------------------------------------
def test_so_parte_da_mesa_conta_sobre_a_chapa_fina():
    """Alma e chapa soltas uma na outra valem uma de √(10,5² + 6,3²·250/345) = 11,79 mm: 10·11,79/245,6·(345·11,79)/(345·9,7) = 58 % da mesa da viga."""
    g, _p, (b,) = _junta(espessura=6.3)
    x = _solda(_verificador_falso(g, {b.id: _momento(30.0)}), g, "CH", "V0")
    te = math.sqrt(TW ** 2 + 6.3 ** 2 * 250 / FY)
    parte = 10 * te / (VAO + 2 * te) * te / 9.7
    assert f"{100 * parte:.0f} %" in "; ".join(x.avisos) and na.NA_CHAPA_SOLDADA in "; ".join(x.avisos)
    assert _conta(x, "Mesa da viga, na largura efetiva").rd == pytest.approx(parte * 165 * 9.7 * FY / 1.1 / 1000, rel=1e-3)


# --- o enrijecedor por trás e a outra viga ------------------------------------------------------------------------------
def test_com_enrijecedor_a_alma_leva_so_o_filete_da_borda():
    """O filete de cima, 180 dos 309,4 mm em volta da mesa, a 19,85 mm do meio do enrijecedor de 16 mm."""
    g, _p, (b,) = _junta(atras=True, t_enrijecedor=16.0, perna_enrijecedor=8.0)
    v = _verificador_falso(g, {b.id: _momento(30.0)})
    x = _solda(v, g, "P", "CH")
    P = 30 / 0.3003
    assert ALMA not in {c.titulo for c in x.conferencias} and _conta(x, NA_ALMA).sd == pytest.approx(P, rel=1e-3) == _conta(x, FLEXAO).sd * 8000 / (2 * VAO - 165)
    c = _conta(x, na.SAI_NA_BORDA)
    a, d = (VAO - 180) / 2, 19.85 - 8
    xx = math.sqrt(VAO * a)
    assert c.sd == pytest.approx(P * 180 / (180 + 2 * 64.7), rel=1e-3)
    assert c.rd == pytest.approx((2 * xx / a + 2 * VAO / xx + 2 * d / a + 2 * VAO / d) * MP / 1.1, rel=5e-3)
    for nome in (n for n in _chapas(g) if n.startswith("EN")):
        dele = _solda(v, g, "P", nome)
        assert (dele.situacao, dele.motivo) == (sm.SEM_ESFORCO, na.NA_CHAPA_SOLDADA)


def test_duas_vigas_com_chapas_iguais():
    g, _p, vigas = _junta(outra=True)
    b, c = vigas

    def de(forcas):
        v = _verificador_falso(g, forcas)
        return next(x for x in v.todas_as_soldas() if {"P", "CT1.CH"} == {q.nome for q in (*g.e.barras_metalicas, *g.e.chapas_metalicas) if q.id in x.pecas})
    # em equilíbrio, a alma não dobra; a girar para o mesmo lado, soma; e a que não está no pórtico não some
    assert ALMA not in {q.titulo for q in de({b.id: _momento(30.0), c.id: _momento(-30.0)}).conferencias}
    assert _conta(de({b.id: _momento(30.0), c.id: _momento(30.0)}), ALMA).sd == pytest.approx(2 * 30 / 0.3003, rel=1e-3)
    assert _conta(de({b.id: _momento(30.0), c.id: _momento(30.0)}), NA_CHAPA).sd == pytest.approx(30 / 0.3003, rel=1e-3)          # a chapa só leva a viga dela
    x = de({b.id: _momento(30.0)})
    assert x.situacao == sm.SEM_CONTA and "outro lado da alma" in x.motivo


@pytest.mark.parametrize("tipo, v", [(lgm.VIGA_SOLDADA, {"enrijecer": False}), (lgm.TOPO, {"espessura": 16.0, "perna": 8.0}), (lgm.TOPO, {**SOLDADA, "sobra_cima": 60.0})])
def test_o_que_puxa_noutro_lugar_da_alma_nao_se_desconta(tipo, v):
    """Do outro lado a viga soldada, a parafusada ou uma chapa mais alta: a força que se oporia entra noutra altura da alma."""
    g, p, (b,) = _junta()
    c = bm.BarraMetalica("V1", inicio=(0.0, 50.0, 3.5), fim=(-4.0, 50.0, 3.5), perfil=W, funcao="Viga")
    g.e.barras_metalicas.append(c)
    chapa = _chapas(g)["CH"].id
    cm.Historico(g.projeto).executar(lgm.lancar(g.e, gl.candidatas(g.e, tipo, [p.id, c.id], v)))
    x = next(x for x in _verificador_falso(g, {b.id: _momento(30.0), c.id: _momento(-30.0)}).todas_as_soldas() if set(x.pecas) == {p.id, chapa})
    assert _conta(x, ALMA).sd == pytest.approx(30 / 0.3003, rel=1e-3)


# --- o que não se conhece -----------------------------------------------------------------------------------------------
def test_a_chapa_soldada_so_em_dois_lados():
    """Não se sabe se são os de cima e de baixo ou os outros dois: vale o pior."""
    g, p, (b,) = _junta()
    todos = _conta(_no_pilar(g, {b.id: _momento(30.0)}), FILETE).sd
    next(s for s in g.e.soldas_metalicas if p.id in s.ids).lados = ps.DOIS_LADOS
    assert _conta(_no_pilar(g, {b.id: _momento(30.0)}), FILETE).sd > 1.2 * todos


def test_a_chapa_que_nao_passa_da_mesa_sai_nao_verificada():
    """A chapa mais baixa que a viga acaba antes da mesa que puxa: nenhum filete junto dela."""
    g, _p, (b,) = _junta()
    chapa = _chapas(g)["CH"]
    chapa.contorno = [(x, min(max(y, -0.09), 0.09)) for x, y in chapa.contorno]
    x = _no_pilar(g, {b.id: _momento(30.0)})
    assert (x.situacao, x.motivo.split(' puxa')[1]) == (sm.SEM_CONTA, na.SEM_FILETE.split(' puxa')[1])


def test_emenda_do_pilar_na_chapa():
    g, p, (b,) = _junta()
    q = copy.deepcopy(p)
    q.id, q.nome = "outro", "P_"
    p.fim, q.inicio = (0.0, 50.0, 3.5), (0.0, 50.0, 3.5)
    g.e.barras_metalicas.append(q)
    s = next(s for s in g.e.soldas_metalicas if p.id in s.ids)
    g.e.soldas_metalicas.append(ps.SoldaMetalica(principal=q.id, secundarias=list(s.secundarias), tipo=ps.FILETE, perna=8.0, lados=ps.CONTORNO))
    x = _no_pilar(g, {b.id: _momento(30.0)})
    assert x.situacao == sm.SEM_CONTA and x.motivo == na.NA_EMENDA_SOLDADA


def test_viga_que_nao_e_i_nem_u_avisa():
    g, _p, (b,) = _junta()
    b.perfil = "TR 300 × 150 × 9,50"
    x = _no_pilar(g, {b.id: _momento(30.0)})
    assert na.SO_I_OU_U in "; ".join((*x.avisos, x.motivo))


def test_outra_peca_entre_a_viga_e_o_pilar_nao_esconde_a_alma():
    """Uma chapa que também une a viga ao pilar é outro caminho: a chapa de topo se confere com a força inteira, e a aba avisa."""
    g, p, (b,) = _junta()
    c = ps.ChapaMetalica(nome="GU", contorno=[(-0.1, -0.1), (0.1, -0.1), (0.1, 0.1), (-0.1, 0.1)], espessura=9.5, origem=(TW / 2000 + 0.1, 50.0, 3.755), u=(1.0, 0.0, 0.0), v=(0.0, 0.0, 1.0))
    g.e.chapas_metalicas.append(c)
    for i in (p.id, b.id):
        g.e.soldas_metalicas.append(ps.SoldaMetalica(principal=i, secundarias=[c.id], tipo=ps.FILETE, perna=6.0, lados=ps.DOIS_LADOS))
    x = _no_pilar(g, {b.id: _momento(30.0)})
    assert _conta(x, ALMA).sd == pytest.approx(30 / 0.3003, rel=1e-3) and sm.FORCA_INTEIRA in "; ".join(x.avisos) and na.OUTRA_BARRA not in x.motivo


def test_com_misula_na_chapa():
    """A mísula de 200 mm da MET.25n, soldada na chapa: a mesa dela é a de baixo."""
    g, p, (b,) = _junta(sobra_baixo=290.0)
    outro, _p, _b = _no(misula=lgm.MISULA_EMBAIXO)
    chapa = _chapas(g)["CH"]
    for c in map(copy.deepcopy, _chapas(outro).values()):
        c.origem = (c.origem[0] + 0.016, *c.origem[1:])
        g.e.chapas_metalicas.append(c)
    novas = _chapas(g)
    mesa, alma = (next(c for n, c in novas.items() if n.startswith(k)) for k in ("MM", "MA"))
    for principal, dela in ((chapa, mesa), (chapa, alma), (b, mesa), (b, alma), (alma, mesa)):
        g.e.soldas_metalicas.append(ps.SoldaMetalica(principal=principal.id, secundarias=[dela.id], tipo=ps.FILETE, perna=8.0, lados=ps.CONTORNO))
    for M in (60.0, -60.0):
        v = _verificador_falso(g, {b.id: _momento(M)})
        x = _solda(v, g, "P", "CH")
        assert x.situacao != sm.SEM_CONTA, x.motivo
        assert 60 / 0.52 < _conta(x, ALMA).sd < 60 / 0.48 and _conta(x, NA_CHAPA).sd == pytest.approx(_conta(x, ALMA).sd, rel=1e-3)
        assert _solda(v, g, "CH", "V0").situacao != sm.SEM_CONTA and np.isfinite(_conta(x, ALMA).rd)
    assert NOS_PARAFUSOS not in {c.titulo for c in x.conferencias} and p.id in x.pecas


# --- os casos da revisão ------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("v", [SOLDADA, {}])
def test_chapa_mais_estreita_que_a_mesa(v):
    """Chapa de 100 mm sob a mesa de 165, só empurrando: a = 62,3 mm. Antes contavam os 165, e 190 kN «atendiam» com 118 de resistência."""
    if v:
        g, _p, (b,) = _topo(**v, largura=100.0)
        x = _no_pilar(g, {b.id: _momento(0.0, N=-380.0)})
    else:
        g, _p, (b,) = _topo(largura=130.0, gabarito=70.0, diametro='5/8"')
        x = _solda(_verificador_falso(g, {b.id: _momento(0.0, N=-380.0)}), g, "CH", "V0")
    largura = 100.0 if v else 130.0
    a = (VAO - largura) / 2
    xx = math.sqrt(VAO * a)
    rd = (2 * 39.7 / a + 2 * xx / a + 2 * VAO / xx + min(2 * xx / a + 2 * VAO / xx, BRACO / a)) * MP / 1.1
    assert x.situacao == sm.NAO_ATENDE and _conta(x, ALMA).rd == pytest.approx(rd, rel=2e-3) and _conta(x, ALMA).sd == pytest.approx(190.0, rel=1e-3)


def _com_diagonal(perfil: str, ident: str, N: float):
    g, _p, (b,) = _junta(sobra_baixo=250.0)
    d = bm.BarraMetalica("D", inicio=(TW / 2000 + 0.016, 50.0, 3.25), fim=(2.0, 50.0, 3.25), perfil=perfil, funcao="Viga")
    d.id = ident
    g.e.barras_metalicas.append(d)
    g.e.soldas_metalicas.append(ps.SoldaMetalica(principal=_chapas(g)["CH"].id, secundarias=[d.id], tipo=ps.FILETE, perna=5.0, lados=ps.CONTORNO))
    return _no_pilar(g, {b.id: _momento(80.0), ident: _momento(0.0, N=N)})


def test_a_diagonal_na_mesma_chapa_nao_esconde_a_viga():
    x, y = (_com_diagonal("TR 100 × 50 × 4,75", i, 20.0) for i in ("0000", "zzzz"))
    assert x.situacao == y.situacao == sm.NAO_ATENDE and _conta(x, ALMA) == _conta(y, ALMA) and _conta(x, ALMA).sd > 80 / 0.3003 - 20
    z = _com_diagonal("W 150 × 13,0", "0000", 20.0)
    assert (z.situacao, z.motivo) == (sm.SEM_CONTA, na.DUAS_NA_CHAPA)


@pytest.mark.parametrize("v", [SOLDADA, {}])
def test_a_emenda_na_chapa_nao_derruba_as_outras_soldas(v):
    g, p, (b,) = _topo(**v)
    q = copy.deepcopy(p)
    q.id, q.nome = "outro", "P_"
    p.fim, q.inicio = (0.0, 50.0, 3.55), (0.0, 50.0, 3.55)
    g.e.barras_metalicas.append(q)
    c = ps.ChapaMetalica(nome="GU", contorno=[(-0.1, -0.1), (0.1, -0.1), (0.1, 0.1), (-0.1, 0.1)], espessura=9.5, origem=(TW / 2000 + 0.1, 50.0, 3.755), u=(1.0, 0.0, 0.0), v=(0.0, 0.0, 1.0))
    g.e.chapas_metalicas.append(c)
    if v:
        g.e.soldas_metalicas.append(ps.SoldaMetalica(principal=q.id, secundarias=[_chapas(g)["CH"].id], tipo=ps.FILETE, perna=8.0, lados=ps.CONTORNO))
    for i in (q.id, b.id):
        g.e.soldas_metalicas.append(ps.SoldaMetalica(principal=i, secundarias=[c.id], tipo=ps.FILETE, perna=6.0, lados=ps.DOIS_LADOS))
    todas = _verificador_falso(g, {b.id: _momento(30.0)}).todas_as_soldas()
    assert len(todas) == len(g.e.soldas_metalicas)


@pytest.mark.parametrize("apoio", ["W 610 × 174,0", "TR 300 × 200 × 9,50"])
@pytest.mark.parametrize("sobe", [0.0, 0.4])
def test_a_macro_na_viga_de_apoio(apoio, sobe):
    g, p, (b,) = _topo()
    for nome in ("chapas_metalicas", "soldas_metalicas", "parafusos_metalicos", "ligacoes_metalicas"):
        getattr(g.e, nome).clear()
    p.inicio, p.fim, p.perfil, p.funcao, p.angulo = (0.0, 47.0, 3.5), (0.0, 53.0, 3.5), apoio, "Viga", 0.0
    b.perfil, b.fim = "W 150 × 13,0", (4.0, 50.0, 3.5 + sobe)
    cm.Historico(g.projeto).executar(lgm.lancar(g.e, gl.candidatas(g.e, lgm.TOPO, [p.id, b.id], {**SOLDADA, "espessura": 12.5})))
    assert cs.sem_contato(g.e) == [] and not g.e.parafusos_metalicos and len(g.e.soldas_metalicas) == 2


def test_a_chapa_do_u_cobre_as_mesas_dele():
    g, p, (b,) = _topo()
    for nome in ("chapas_metalicas", "soldas_metalicas", "parafusos_metalicos", "ligacoes_metalicas"):
        getattr(g.e, nome).clear()
    p.perfil, b.perfil = "W 610 × 174,0", "U 200 × 75 × 4,75"
    cm.Historico(g.projeto).executar(lgm.lancar(g.e, gl.candidatas(g.e, lgm.TOPO, [p.id, b.id], {**SOLDADA, "espessura": 12.5})))
    ys = [1000 * (_chapas(g)["CH"].ponto(x, y)[1] - 50.0) for x, y in _chapas(g)["CH"].contorno]
    assert min(ys) <= -37.5 - 10 and max(ys) >= 37.5 + 10


@pytest.mark.parametrize("perfil", ["Ue 300 × 85 × 25 × 2,00"])                      # o tubo retangular se confere desde a MET.25r
def test_a_parede_que_nao_se_confere_avisa(perfil):
    g, p, (b,) = _topo()
    for nome in ("chapas_metalicas", "soldas_metalicas", "parafusos_metalicos", "ligacoes_metalicas"):
        getattr(g.e, nome).clear()
    p.perfil = perfil
    cm.Historico(g.projeto).executar(lgm.lancar(g.e, gl.candidatas(g.e, lgm.TOPO, [p.id, b.id], {**SOLDADA, "largura": 170.0})))
    assert na.SO_NO_I in "; ".join(_no_pilar(g, {b.id: _momento(5.0)}).avisos)
