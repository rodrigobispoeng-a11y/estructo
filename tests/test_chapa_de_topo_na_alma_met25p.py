"""MET.25p: a viga ligada na alma do pilar por chapa de topo (D-4004): a alma puxada pelos parafusos e empurrada pela mesa através da chapa, com as contas à mão.

As peças da MET.25n: pilar HP 250 × 62,0 (224,6 mm de alma entre as mesas, tw 10,5) e viga W 310 × 38,7 (d 310, bf 165, tf 9,7 mm), de 345 MPa. Chapa de topo de 16 mm e
parafusos de 3/4" (19,05 mm) a 100 mm de gabarito, pela macro «Chapa de topo».
"""
from __future__ import annotations

import copy
import math

import numpy as np
import pytest
from test_alma_do_pilar_met25f import HP, W
from test_joelho_e_cumeeira_as4h import portico
from test_misula_na_alma_met25n import ALMA, CORTE, FLEXAO, FY, MP, NA_ALMA, NA_MESA, NAS_MESAS, NO_EIXO, PUNCAO, TW, VAO, _chapas, _no, _solda
from test_soldas_do_modelo_met25b import _verificador_falso
from test_topo_e_misula_met25i import _conta

from estructo.aco import alma_fora_do_plano as af
from estructo.aplicacoes import misula_na_alma as na
from estructo.aplicacoes import soldas_do_modelo as sm
from estructo.geometria import ligacoes_metalicas as gl
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cm
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import pecas_soldadas as ps

NOS_PARAFUSOS, FURA = "Alma do pilar, à flexão nos parafusos", "Alma do pilar, à punção dos parafusos"
D = 19.05
DM = 1.6 * D * (1 + 2 / math.sqrt(3)) / 2                                 # 32,8 mm, entre faces e entre quinas da cabeça
BRACO = 300.3                                                             # mm, entre os meios das mesas
EXTENDIDA = {"sobra_cima": 80.0, "sobra_baixo": 80.0}


def _topo(giro=NO_EIXO, outra: bool = False, sobe: float = 0.0, topo: float = 6.0, **v):
    """O nó a 3,50 m, com a chapa de topo da viga para +x e, com `outra`, a de uma igual para −x, nos mesmos parafusos."""
    g = portico()
    for nome in ("barras_metalicas", "chapas_metalicas", "soldas_metalicas", "parafusos_metalicos", "ligacoes_metalicas"):
        getattr(g.e, nome).clear()
    p = bm.BarraMetalica("P", inicio=(0.0, 50.0, 0.0), fim=(0.0, 50.0, topo), perfil=HP, funcao=bm.PILAR)
    p.angulo = bm.giro_para(p.inicio, p.fim, giro)
    vigas = [bm.BarraMetalica(f"V{k}", inicio=(0.0, 50.0, 3.5), fim=(4.0 * s, 50.0, 3.5 + sobe), perfil=W, funcao="Viga") for k, s in enumerate((1, -1)[:1 + outra])]
    g.e.barras_metalicas += [p, *vigas]
    h = cm.Historico(g.projeto)
    for x in vigas:
        h.executar(lgm.lancar(g.e, gl.candidatas(g.e, lgm.TOPO, [p.id, x.id], {"espessura": 16.0, "perna": 8.0, **v})))
    return g, p, vigas


def _da_viga(g, forcas) -> sm.SoldaVerificada:
    return _solda(_verificador_falso(g, forcas), g, "CH", "V0")


def _momento(M: float, N: float = 0.0, V: float = 0.0):
    return [N, 0.0, V], [0.0, M, 0.0]


# --- a conta da alma nos parafusos --------------------------------------------------------------------------------------
def _placa_a_mao(b: float, c: float, ao_lado: float = 0.0) -> float:
    """kN: a placa apoiada nas mesas, com a = (L − b)/2 e x = √(L·a). `ao_lado`: mm até o enrijecedor de um dos lados."""
    a = (VAO - b) / 2
    x = math.sqrt(VAO * a)
    y = min(ao_lado, x) if ao_lado else x
    return (2 * c / a + 2 * x / a + 2 * VAO / x + 2 * y / a + 2 * VAO / y) * MP / 1.1


def test_cabeca_do_parafuso():
    assert 1000 * af.diametro_da_cabeca(D / 1000) == pytest.approx(DM) == pytest.approx(32.84, abs=0.01)


def test_mecanismo_local_a_mao():
    """Uma linha a 100 mm num vão de 224,6: b = 129,6 e c = 29,6; a = 95,0; (b + c)/L = 0,709, k = 1. bm = L·(1 − 0,82·tw²/c²·(1 + √(1 + 2,8·c²/(tw·L)))²) = 65,9 < b, e a
    punção entra: x0 = 21,1 e x = 6,67."""
    b, c, a = 100 + 0.9 * DM, 0.9 * DM, VAO - 100 - 0.9 * DM
    bm_ = VAO * (1 - 0.82 * TW ** 2 / c ** 2 * (1 + math.sqrt(1 + 2.8 * c ** 2 / (TW * VAO))) ** 2)
    x0 = VAO * ((TW / VAO) ** (2 / 3) + 0.23 * c / VAO * (TW / VAO) ** (1 / 3)) * (b - bm_) / (VAO - bm_)
    x = -a + math.sqrt(a ** 2 - 1.5 * a * c + math.sqrt(3) / 2 * TW * (math.pi * math.sqrt(VAO * (a + x0)) + 4 * c))
    n = TW ** 2 * FY * ((math.pi * math.sqrt(VAO * (a + x)) + 2 * c) / (a + x) + (1.5 * c * x + x ** 2) / (math.sqrt(3) * TW * (a + x))) / 1.1 / 1000
    assert af.mecanismo_local(VAO / 1000, TW / 1000, b / 1000, c / 1000, FY) == pytest.approx(n, rel=1e-6)


def test_mecanismo_local_so_a_flexao_nas_pecas_estreitas():
    """Com b < bm só há flexão: k·4π·mp·(√(1 − b/L) + 2·c/(π·L))/(1 − b/L), a forma da conta no artigo, com k = 0,7 + 0,6·(b + c)/L."""
    b, c = 20.0, 80.0
    k = 0.7 + 0.6 * 100 / VAO
    n = k * 4 * math.pi * MP * (math.sqrt(1 - b / VAO) + 2 * c / (math.pi * VAO)) / (1 - b / VAO) / 1.1
    assert af.mecanismo_local(VAO / 1000, TW / 1000, b / 1000, c / 1000, FY) == pytest.approx(n, rel=1e-6)


@pytest.mark.parametrize("linhas", [1, 2])
@pytest.mark.parametrize("z", [0.12, 0.15, 0.20, 0.30, 0.40])
def test_o_mecanismo_global_do_artigo_nunca_governa(linhas, z):
    """Local/2 + mp·(2·b/z + π + 2·ρ), ρ = z/(L − b) entre 1 e 10: a placa que gira entre as duas mesas (`OPOSTA`) dá menos."""
    L, tw, dm = VAO / 1000, TW / 1000, DM / 1000
    furos = [(0.1 * k, y) for k in range(linhas) for y in (-0.05, 0.05)]
    b, c, meio = 0.1 + 0.9 * dm, 0.1 * (linhas - 1) + 0.9 * dm, 0.05 * (linhas - 1)
    rho = min(max(z / (L - b), 1.0), 10.0)
    do_artigo = af.mecanismo_local(L, tw, b, c, FY) / 2 + MP * (2 * b / z + math.pi + 2 * rho) / 1.1
    assert af.flexao_nos_parafusos(L, tw, furos, dm, FY, ((af.OPOSTA, meio - z),))[0] < do_artigo


def test_linhas_afastadas_saem_uma_a_uma():
    """A 300 mm uma da outra, cada linha sai sozinha: o dobro de uma; a 100 mm, saem juntas."""
    def rd(*alturas):
        return af.flexao_nos_parafusos(VAO / 1000, TW / 1000, [(s, y) for s in alturas for y in (-0.05, 0.05)], DM / 1000, FY)[0]
    so_uma = rd(0.0)
    assert so_uma == pytest.approx(_placa_a_mao(100 + 0.9 * DM, 0.9 * DM), rel=1e-6)
    assert rd(0.0, 0.1) == pytest.approx(_placa_a_mao(100 + 0.9 * DM, 100 + 0.9 * DM), rel=1e-6)
    assert rd(0.0, 0.3) < 2 * so_uma + 1e-9 and rd(0.0, 1.0) == pytest.approx(2 * so_uma)


def test_junto_do_enrijecedor_a_alma_resiste_mais():
    """A 50 mm da face dele, a linha de plastificação de fora para nele: 50 − 0,45·dm = 35,2 mm da borda do trecho."""
    furos = [(0.0, -0.05), (0.0, 0.05)]
    rd = af.flexao_nos_parafusos(VAO / 1000, TW / 1000, furos, DM / 1000, FY, ((af.APOIO, -0.05),))[0]
    assert rd == pytest.approx(_placa_a_mao(100 + 0.9 * DM, 0.9 * DM, 50 - 0.45 * DM), rel=1e-6)
    # longe, é como se ele não estivesse lá, e o que há além dele não conta
    livre = af.flexao_nos_parafusos(VAO / 1000, TW / 1000, furos, DM / 1000, FY)[0]
    assert af.flexao_nos_parafusos(VAO / 1000, TW / 1000, furos, DM / 1000, FY, ((af.APOIO, -0.5), (af.PONTA, -0.6)))[0] == pytest.approx(livre)


# --- a viga na chapa ----------------------------------------------------------------------------------------------------
def test_chapa_rente_os_parafusos_de_dentro_puxam():
    """Três linhas a 105 mm: puxa a de cima, a 105 mm do eixo, com o braço até a mesa de baixo, 105 + 150,15 mm. A alma recebe 30/0,25515 = 117,6 kN em cada uma."""
    g, _p, (b,) = _topo()
    x = _da_viga(g, {b.id: _momento(30.0)})
    P = 30 / (0.105 + BRACO / 2000)
    assert P == pytest.approx(117.58, abs=0.01) and x.situacao == sm.ATENDE
    for titulo in (NOS_PARAFUSOS, FURA, ALMA, PUNCAO):
        assert _conta(x, titulo).sd == pytest.approx(P, rel=1e-3), titulo
    assert _conta(x, FURA).rd == pytest.approx(2 * math.pi * DM * TW * 0.6 * FY / 1.1 / 1000, rel=1e-6)
    # a mesa de baixo, a 255 mm: a placa entre as duas gira em bloco
    bb, c = 100 + 0.9 * DM, 0.9 * DM
    a = (VAO - bb) / 2
    xx, d = math.sqrt(VAO * a), 1000 * (0.105 + BRACO / 2000)
    girando = (2 * c / a + 2 * xx / a + 2 * VAO / xx + d / a + 2 * VAO / d) * MP / 1.1
    assert _conta(x, NOS_PARAFUSOS).rd == pytest.approx(girando, rel=1e-4)
    assert na.SEM_A_NORMAL in "; ".join(x.avisos) and na.SO_A_ALMA in "; ".join(x.avisos)
    assert "; ".join(x.avisos).count(na.SEM_A_NORMAL) == 1


def test_chapa_estendida_puxa_dos_dois_lados_da_mesa():
    """Linhas a 105 e 195 mm do eixo: o meio delas é o da mesa, a 150 mm, e o braço, 150 + 150,15."""
    g, _p, (b,) = _topo(**EXTENDIDA)
    x = _da_viga(g, {b.id: _momento(30.0)})
    assert _conta(x, NOS_PARAFUSOS).sd == pytest.approx(30 / 0.30015, rel=1e-3)
    assert dict((p.simbolo, p.valor) for p in _conta(x, NOS_PARAFUSOS).passos)["Parafusos"] == 4
    # a mesa comprimida espalha a força a 45° na chapa: 9,7 + 2·16 mm
    a = (VAO - 165) / 2
    xx = math.sqrt(VAO * a)
    assert _conta(x, ALMA).rd == pytest.approx((2 * 41.7 / a + 4 * xx / a + 4 * VAO / xx) * MP / 1.1, rel=1e-3)


def test_a_chapa_rente_espalha_so_ate_a_borda():
    """Na chapa rente sobram 15 mm além da mesa. Os parafusos que puxam, a 255 mm, fazem a placa entre os dois girar em bloco."""
    g, _p, (b,) = _topo()
    a, d = (VAO - 165) / 2, 255.15
    xx = math.sqrt(VAO * a)
    assert _conta(_da_viga(g, {b.id: _momento(30.0)}), ALMA).rd == pytest.approx((2 * 39.7 / a + 2 * xx / a + 2 * VAO / xx + d / a + 2 * VAO / d) * MP / 1.1, rel=1e-3)


def test_so_a_tracao_vai_toda_pelos_parafusos():
    g, _p, (b,) = _topo(**EXTENDIDA)
    x = _da_viga(g, {b.id: _momento(0.0, N=120.0)})
    assert _conta(x, NOS_PARAFUSOS).sd == pytest.approx(60.0, rel=1e-3) and ALMA not in [c.titulo for c in x.conferencias]
    y = _da_viga(g, {b.id: _momento(0.0, N=-120.0)})
    assert _conta(y, ALMA).sd == pytest.approx(60.0, rel=1e-3) and NOS_PARAFUSOS not in [c.titulo for c in y.conferencias]


@pytest.mark.parametrize("N", [40.0, -40.0])
def test_momento_com_normal(N):
    """Em volta do meio da mesa comprimida: (30 + N·0,15015)/0,30015 nos parafusos."""
    g, _p, (b,) = _topo(**EXTENDIDA)
    x = _da_viga(g, {b.id: _momento(30.0, N=N)})
    puxa = (30 + N * 0.15015) / 0.30015
    assert _conta(x, NOS_PARAFUSOS).sd == pytest.approx(puxa, rel=1e-3)
    assert _conta(x, ALMA).sd == pytest.approx(puxa - N, rel=1e-3)


def test_o_cortante_soma_o_momento_da_espessura_da_chapa():
    """O pórtico dá a ação na ponta da viga, a 16 mm da alma: 100 kN fazem mais 1,6 kN·m."""
    g, _p, (b,) = _topo(**EXTENDIDA)
    x = _da_viga(g, {b.id: _momento(30.0, V=100.0)})
    assert {round(_conta(x, NOS_PARAFUSOS).sd, 1)} <= {round(28.4 / 0.30015, 1), round(31.6 / 0.30015, 1)}


def test_alma_fraca_nao_atende():
    """Antes só a solda se conferia, e o nó saía «Atende»."""
    g, _p, (b,) = _topo(**EXTENDIDA)
    x = _da_viga(g, {b.id: _momento(75.0)})
    assert x.situacao == sm.NAO_ATENDE and x.conferencias[0].titulo == NOS_PARAFUSOS


def test_na_mesa_do_pilar_nada_muda():
    g, _p, (b,) = _topo(NA_MESA)
    x = _da_viga(g, {b.id: _momento(30.0)})
    assert not {ALMA, PUNCAO, NOS_PARAFUSOS, FURA} & {c.titulo for c in x.conferencias} and na.SO_A_ALMA not in "; ".join(x.avisos)


def test_a_ordem_das_pecas_na_solda_nao_muda_a_conta():
    g, _p, (b,) = _topo(**EXTENDIDA)
    forcas = {b.id: _momento(30.0, 20.0, -30.0)}
    antes = _da_viga(g, forcas)
    s = next(s for s in g.e.soldas_metalicas if b.id in s.ids)
    s.principal, s.secundarias = s.secundarias[0], [s.principal]
    depois = _da_viga(g, forcas)
    assert sorted((c.titulo, round(c.sd, 6), round(c.rd, 6)) for c in depois.conferencias) == sorted((c.titulo, round(c.sd, 6), round(c.rd, 6)) for c in antes.conferencias)


# --- o enrijecedor por trás ---------------------------------------------------------------------------------------------
def test_com_enrijecedor_a_alma_leva_os_parafusos_ate_ele():
    """Metade dos parafusos de cada lado do enrijecedor de 16 mm: a linha mais perto está a 45 mm da mesa, 37 da face dele."""
    g, _p, (b,) = _topo(atras=True, t_enrijecedor=16.0, perna_enrijecedor=8.0, **EXTENDIDA)
    v = _verificador_falso(g, {b.id: _momento(60.0)})
    x = _solda(v, g, "CH", "V0")
    P = 60 / 0.30015
    assert not {ALMA, NOS_PARAFUSOS} & {c.titulo for c in x.conferencias}
    ate_ele = _conta(x, na.SAI_ENTRE)
    assert ate_ele.sd == pytest.approx(P / 2, rel=1e-3)
    # linhas a 195 e 105 mm do eixo, e o meio do enrijecedor a 150,15: 44,85 e 45,15 até ele; a mais longe resiste menos
    assert ate_ele.rd == pytest.approx(_placa_a_mao(100 + 0.9 * DM, 0.9 * DM, 45.15 - 8 - 0.45 * DM), rel=2e-3)
    assert na.AS_DUAS in "; ".join(x.avisos)
    # o enrijecedor leva tudo, com a força em 100 + 0,9·dm nos parafusos, pior que nos 165 mm da mesa
    assert _conta(x, FLEXAO).sd == pytest.approx(P * (2 * VAO - 100 - 0.9 * DM) / 8000, rel=2e-3)
    assert _conta(x, NA_ALMA).sd == pytest.approx(P, rel=1e-3) and _conta(x, CORTE).sd == _conta(x, NAS_MESAS).sd == pytest.approx(P / 2, rel=1e-3)
    for nome in (n for n in _chapas(g) if n.startswith("EN")):
        dele = _solda(v, g, "P", nome)
        assert (dele.situacao, dele.motivo) == (sm.SEM_ESFORCO, na.NA_CHAPA)


def test_enrijecedor_fora_da_altura_da_mesa_nao_conta():
    g, _p, (b,) = _topo(atras=True, t_enrijecedor=16.0, perna_enrijecedor=8.0, **EXTENDIDA)
    for c in _chapas(g).values():
        if c.nome.rsplit(".", 1)[-1].startswith("EN"):
            c.origem = (c.origem[0], c.origem[1], c.origem[2] - 0.020)
    assert {ALMA, NOS_PARAFUSOS} <= {c.titulo for c in _da_viga(g, {b.id: _momento(30.0)}).conferencias}


# --- as duas vigas, a mísula e o que não se conhece ---------------------------------------------------------------------
def test_duas_vigas_nos_mesmos_parafusos():
    g, _p, (b, c) = _topo(outra=True, **EXTENDIDA)
    # a se equilibrar, um lado puxa o outro pelos parafusos e a alma não dobra
    x = _da_viga(g, {b.id: _momento(30.0), c.id: _momento(-30.0)})
    assert not {ALMA, NOS_PARAFUSOS} & {q.titulo for q in x.conferencias}
    # a girar para o mesmo lado, uma puxa e a outra empurra na mesma altura
    x = _da_viga(g, {b.id: _momento(30.0), c.id: _momento(30.0)})
    assert _conta(x, NOS_PARAFUSOS).sd == _conta(x, ALMA).sd == pytest.approx(2 * 30 / 0.30015, rel=1e-3)
    x = _da_viga(g, {b.id: _momento(30.0)})
    assert x.situacao == sm.SEM_CONTA and "outro lado da alma" in x.motivo


def test_viga_soldada_do_outro_lado_nao_alivia_os_parafusos():
    """A mesa dela puxa para lá a 45 mm dos parafusos que puxam para cá: nada se desconta. A girar para o mesmo lado, soma."""
    g, p, (b,) = _topo(**EXTENDIDA)
    c = bm.BarraMetalica("V1", inicio=(0.0, 50.0, 3.5), fim=(-4.0, 50.0, 3.5), perfil=W, funcao="Viga")
    g.e.barras_metalicas.append(c)
    cm.Historico(g.projeto).executar(lgm.lancar(g.e, gl.candidatas(g.e, lgm.VIGA_SOLDADA, [p.id, c.id], {"enrijecer": False})))
    x = _da_viga(g, {b.id: _momento(30.0), c.id: _momento(-30.0)})
    assert _conta(x, NOS_PARAFUSOS).sd == pytest.approx(30 / 0.30015, rel=1e-3)
    x = _da_viga(g, {b.id: _momento(30.0), c.id: _momento(30.0)})
    assert _conta(x, NOS_PARAFUSOS).sd == pytest.approx(30 / 0.30015 + 30 / 0.3003, rel=1e-3)
    # e na solda dela a chapa daqui também conta
    y = _solda(_verificador_falso(g, {b.id: _momento(30.0), c.id: _momento(30.0)}), g, "P", "V1")
    assert _conta(y, ALMA).sd == pytest.approx(30 / 0.30015 + 30 / 0.3003, rel=1e-3)


def _com_misula(**v):
    """A mísula da MET.25n, de 200 mm, andada 16 mm e soldada na chapa de topo."""
    g, p, (b,) = _topo(sobra_cima=80.0, sobra_baixo=290.0, **v)
    outro, _p, _b = _no(misula=lgm.MISULA_EMBAIXO)
    chapa = _chapas(g)["CH"]
    for nome, c in _chapas(outro).items():
        c = copy.deepcopy(c)
        c.origem = (c.origem[0] + 0.016, *c.origem[1:])
        g.e.chapas_metalicas.append(c)
    novas = _chapas(g)
    mesa, alma = next(c for n, c in novas.items() if n.startswith("MM")), next(c for n, c in novas.items() if n.startswith("MA"))
    for principal, dela in ((chapa, mesa), (chapa, alma), (b, mesa), (b, alma), (alma, mesa)):
        g.e.soldas_metalicas.append(ps.SoldaMetalica(principal=principal.id, secundarias=[dela.id], tipo=ps.FILETE, perna=8.0, lados=ps.CONTORNO))
    return g, b, mesa


@pytest.mark.parametrize("M", [60.0, -60.0])
def test_com_misula_a_mesa_dela_e_a_de_fora(M):
    """O braço vai até a mesa da mísula: com ela comprimida, dos parafusos de cima (150 mm acima do eixo) ao meio dela na face da alma."""
    g, b, mesa = _com_misula()
    v = _verificador_falso(g, {b.id: _momento(M)})
    x = _solda(v, g, "CH", "V0")
    assert x.situacao != sm.SEM_CONTA, x.motivo
    [mm] = na.dm.mesas(v, v.prismas[b.id][0])
    u = mm.ao_longo
    na_face = 1000 * (mm.fundo[2] - 3.5 - u[2] / u[0] * (mm.fundo[0] - TW / 2000))
    assert -370 < na_face < -340
    puxa, empurra = _conta(x, NOS_PARAFUSOS).sd, _conta(x, ALMA).sd
    assert puxa == pytest.approx(empurra, rel=1e-6)
    if M > 0:
        assert puxa == pytest.approx(60 / (0.150 - na_face / 1000), rel=2e-3)
    else:                                                                  # a mísula puxa pelos parafusos em volta da mesa dela
        assert 60 / 0.60 < puxa < 60 / 0.42
    # a solda da mesa da mísula continua com a conta dela
    assert _solda(v, g, "CH", mesa.nome.rsplit(".", 1)[-1]).situacao != sm.SEM_CONTA


def test_mesa_que_puxa_sem_parafuso_junto():
    g, _p, (b,) = _topo()
    grupo = g.e.parafusos_metalicos[0]
    grupo.lugares = [q for q in grupo.lugares if q[2] < 3.55]
    x = _da_viga(g, {b.id: _momento(30.0)})
    y = _da_viga(g, {b.id: _momento(-30.0)})
    # uma das duas puxa a mesa de cima
    assert {(sm.SEM_CONTA, na.SEM_PARAFUSO.format(na.DE_CIMA)), (sm.ATENDE, "")} == {(x.situacao, x.motivo), (y.situacao, y.motivo)}


def test_a_diagonal_presa_na_viga_entra_uma_vez():
    """200 kN de normal na barra soldada em cima da viga, além da chapa: 100 em cada mesa mais o momento dela na face da alma."""
    g, _p, (b,) = _topo(**EXTENDIDA)
    d = bm.BarraMetalica("D", inicio=(0.15, 50.0, 3.655), fim=(2.15, 50.0, 5.655), perfil="W 150 × 13,0", funcao="Viga")
    g.e.barras_metalicas.append(d)
    g.e.soldas_metalicas.append(ps.SoldaMetalica(principal=b.id, secundarias=[d.id], tipo=ps.FILETE, perna=8.0, lados=ps.CONTORNO))
    x = _da_viga(g, {b.id: _momento(0.0), d.id: ([200.0, 0.0, 200.0], [0.0, 0.0, 0.0])})
    momento = 200 * 0.155 - 200 * (0.15 - TW / 2000)
    assert _conta(x, NOS_PARAFUSOS).sd == pytest.approx(100 + abs(momento) / 0.30015, rel=5e-3)
    assert na.OUTRA_BARRA not in "; ".join(x.avisos)


@pytest.mark.parametrize("sobe", [0.8, -0.8])
@pytest.mark.parametrize("atras", [False, True])
def test_na_viga_inclinada(sobe, atras):
    g, _p, (b,) = _topo(sobe=sobe, atras=atras, t_enrijecedor=16.0, perna_enrijecedor=8.0, **EXTENDIDA)
    x = _da_viga(g, {b.id: _momento(30.0)})
    titulos = [c.titulo for c in x.conferencias]
    assert x.situacao != sm.SEM_CONTA, x.motivo
    assert (NOS_PARAFUSOS in titulos) is not atras and (na.SAI_ENTRE in titulos) is atras


def test_perto_do_topo_do_pilar():
    """A alma que acaba solta logo acima dos parafusos resiste menos."""
    longe, perto = (_conta(_da_viga(g, {b.id: _momento(30.0)}), NOS_PARAFUSOS).rd for g, _p, (b,) in (_topo(**EXTENDIDA), _topo(topo=3.72, **EXTENDIDA)))
    assert perto < 0.95 * longe


def test_viga_que_nao_e_i_avisa():
    g, p, (b,) = _topo(**EXTENDIDA)
    b.perfil = "TC 219,10 × 8,00"                                       # a de tubo retangular se confere desde a MET.25s
    x = _da_viga(g, {b.id: _momento(30.0)})
    assert na.SO_I_OU_U in "; ".join((*x.avisos, x.motivo)) and p.id != b.id


def test_as_forcas_equilibram_a_chapa():
    """Em cada combinação, uma faixa só por mesa; a soma é a normal, e o momento em volta da mesa de baixo, o da viga."""
    g, p, (b,) = _topo(**EXTENDIDA)
    v = _verificador_falso(g, {b.id: _momento(30.0, 15.0)})
    no = next(n for n in v.de if n[0] == b.id and n[-1] == 0)
    pilar = v.prismas[p.id][0]
    _nomes, faixas = na._com_chapa(v, pilar, no, v.prismas[b.id][0], na._placa_na_alma(v, pilar, no))
    ys = np.array([f.forca[0] for f in faixas]) * float(pilar.R[:, 1] @ np.array([1.0, 0.0, 0.0]))
    alturas = np.array([(pilar.origem + pilar.R @ np.array([f.s, 0.0, 0.0]))[2] - 3.5 for f in faixas])
    assert sorted(np.abs(ys) > 0) == [False, False, True, True]
    assert ys.sum() == pytest.approx(15.0) and abs(ys @ alturas) == pytest.approx(30.0, rel=1e-6)


def test_a_macro_nao_liga_o_topo_do_pilar_na_viga():
    """O pilar que passa 0,7 m da viga dava duas ligações, e a segunda recusava as duas."""
    g, p, (b,) = _topo(topo=4.2, **EXTENDIDA)
    assert [x.pecas for x in g.e.ligacoes_metalicas] == [[b.id, p.id]]


# --- os casos da revisão ------------------------------------------------------------------------------------------------
def test_chapas_de_alturas_diferentes_nao_se_descontam():
    """A linha que só uma das chapas prende puxa a alma sozinha, e a força não se desconta. Antes sobravam 6 kN de 494."""
    g, p, (b,) = _topo(**EXTENDIDA)
    c = bm.BarraMetalica("V1", inicio=(0.0, 50.0, 3.5), fim=(-4.0, 50.0, 3.5), perfil=W, funcao="Viga")
    g.e.barras_metalicas.append(c)
    alta = {"espessura": 16.0, "perna": 8.0, "sobra_cima": 180.0, "sobra_baixo": 180.0, "linhas": 7}
    cm.Historico(g.projeto).executar(lgm.lancar(g.e, gl.candidatas(g.e, lgm.TOPO, [p.id, c.id], alta)))
    v = _verificador_falso(g, {b.id: _momento(150.0), c.id: _momento(-172.0)})
    for viga in ("V0", "V1"):
        x = next(x for x in v.todas_as_soldas() if (b if viga == "V0" else c).id in x.pecas)
        assert x.situacao == sm.NAO_ATENDE and _conta(x, NOS_PARAFUSOS).sd > 400


def test_a_diagonal_na_viga_com_misula_entra_na_conta():
    """60 kN·m e a diagonal a 0,15 m, com −250 e −625 kN, em volta do meio da mesa da mísula, 0,355 m abaixo do eixo."""
    g, b, _mesa = _com_misula()
    d = bm.BarraMetalica("D", inicio=(0.15, 50.0, 3.655), fim=(0.95, 50.0, 5.655), perfil="W 150 × 13,0", funcao="Viga")
    g.e.barras_metalicas.append(d)
    g.e.soldas_metalicas.append(ps.SoldaMetalica(principal=b.id, secundarias=[d.id], tipo=ps.FILETE, perna=8.0, lados=ps.CONTORNO))
    x = _da_viga(g, {b.id: _momento(60.0), d.id: ([-250.0, 0.0, -625.0], [0.0, 0.0, 0.0])})
    # na face da alma, em volta dos parafusos de cima (0,150): o da viga, o do cortante da diagonal e o da normal dela, 5 mm acima
    momento = 60 + 625 * (0.15 - TW / 2000) - 250 * 0.005
    assert _conta(x, ALMA).sd == pytest.approx(momento / 0.505, rel=0.01) and x.situacao == sm.NAO_ATENDE
    assert na.OUTRA_BARRA not in "; ".join(x.avisos)
    sem, b2, _m = _com_misula()
    assert na.OUTRA_BARRA not in "; ".join(_da_viga(sem, {b2.id: _momento(60.0)}).avisos)


def test_as_linhas_de_dentro_saem_juntas_entre_os_enrijecedores():
    """Chapa rente numa viga baixa, puxada: as duas linhas saem juntas, 480,3 kN, com os enrijecedores dos dois lados."""
    g = _baixa()
    b = next(x for x in g.e.barras_metalicas if x.nome == "V0")
    x = _da_viga(g, {b.id: _momento(0.0, N=500.0)})
    c = _conta(x, na.SAI_ENTRE)
    linhas = sorted({round(q[2] - 3.5, 4) for q in g.e.parafusos_metalicos[0].lugares})
    [en] = {round(abs(c.origem[2] - 3.5), 5) for n, c in _chapas(g).items() if n.startswith("EN")}
    livre = 1000 * (en - linhas[-1]) - 11 - 0.45 * DM
    gabarito = 1000 * np.ptp([q[1] for q in g.e.parafusos_metalicos[0].lugares])                 # 95 mm nesta viga, de alma fina
    a = (VAO - gabarito - 0.9 * DM) / 2
    juntas = (2 * (1000 * (linhas[-1] - linhas[0]) + 0.9 * DM) / a + 2 * (2 * livre / a + 2 * VAO / livre)) * MP / 1.1
    assert c.sd == pytest.approx(250.0, rel=1e-3) and c.rd == pytest.approx(juntas / 2, rel=5e-3) and x.situacao == sm.NAO_ATENDE


def _baixa():
    g = portico()
    for nome in ("barras_metalicas", "chapas_metalicas", "soldas_metalicas", "parafusos_metalicos", "ligacoes_metalicas"):
        getattr(g.e, nome).clear()
    p = bm.BarraMetalica("P", inicio=(0.0, 50.0, 0.0), fim=(0.0, 50.0, 6.0), perfil=HP, funcao=bm.PILAR)
    p.angulo = bm.giro_para(p.inicio, p.fim, NO_EIXO)
    b = bm.BarraMetalica("V0", inicio=(0.0, 50.0, 3.5), fim=(4.0, 50.0, 3.5), perfil="W 200 × 26,6", funcao="Viga")
    g.e.barras_metalicas += [p, b]
    dado = {"espessura": 16.0, "perna": 8.0, "atras": True, "t_enrijecedor": 22.0, "perna_enrijecedor": 10.0}
    cm.Historico(g.projeto).executar(lgm.lancar(g.e, gl.candidatas(g.e, lgm.TOPO, [p.id, b.id], dado)))
    return g


def test_emenda_do_pilar_nos_parafusos_nao_verifica():
    g, p, (b,) = _topo(**EXTENDIDA)
    q = copy.deepcopy(p)
    q.id, q.nome = "outro", "P_"
    p.fim, q.inicio = (0.0, 50.0, 3.65), (0.0, 50.0, 3.65)
    g.e.barras_metalicas.append(q)
    x = _da_viga(g, {b.id: _momento(30.0)})
    assert (x.situacao, x.motivo) == (sm.SEM_CONTA, na.NA_EMENDA)


def test_a_emenda_na_chapa_de_outra_viga_longe_nao_atrapalha():
    g, p, (_b,) = _topo(**EXTENDIDA)
    q = copy.deepcopy(p)
    q.id, q.nome = "outro", "P_"
    p.fim, q.inicio = (0.0, 50.0, 3.65), (0.0, 50.0, 3.65)
    c = bm.BarraMetalica("V2", inicio=(0.0, 50.0, 1.2), fim=(4.0, 50.0, 1.2), perfil=W, funcao="Viga")
    g.e.barras_metalicas += [q, c]
    cm.Historico(g.projeto).executar(lgm.lancar(g.e, gl.candidatas(g.e, lgm.VIGA_SOLDADA, [p.id, c.id], {"enrijecer": False, "perna": 8.0})))
    x = _solda(_verificador_falso(g, {_b.id: _momento(30.0), c.id: _momento(30.0)}), g, "P", "V2")
    assert x.situacao == sm.ATENDE and _conta(x, ALMA).sd == pytest.approx(99.9, abs=0.1)


def test_tubo_com_chapa_de_topo_do_outro_lado_nao_some():
    g, p, (b,) = _topo(**EXTENDIDA)
    d = bm.BarraMetalica("D", inicio=(0.0, 50.0, 3.5), fim=(-4.0, 50.0, 3.5), perfil="TC 219,10 × 8,00", funcao="Viga")
    g.e.barras_metalicas.append(d)
    chapa = copy.deepcopy(_chapas(g)["CH"])
    chapa.id, chapa.nome = "CHD", "CHD"
    chapa.origem = (-chapa.origem[0], *chapa.origem[1:])
    g.e.chapas_metalicas.append(chapa)
    d.inicio = (-TW / 2000 - 0.016, 50.0, 3.5)
    g.e.soldas_metalicas.append(ps.SoldaMetalica(principal=d.id, secundarias=[chapa.id], tipo=ps.FILETE, perna=8.0, lados=ps.CONTORNO))
    x = _da_viga(g, {b.id: _momento(30.0), d.id: _momento(0.0, N=-150.0)})
    assert x.situacao == sm.SEM_CONTA and "não é I, U, Ue nem tubo" in x.motivo and p.id != b.id


@pytest.mark.parametrize("giro", [(0.0, -1.0, 0.0), (0.0, 1.0, 0.0)])
def test_o_giro_do_pilar_nao_muda_a_conta(giro):
    g, _p, (b,) = _topo(giro, **EXTENDIDA)
    x = _da_viga(g, {b.id: _momento(30.0, N=40.0)})
    assert _conta(x, NOS_PARAFUSOS).sd == pytest.approx((30 + 40 * 0.15015) / 0.30015, rel=1e-3)
