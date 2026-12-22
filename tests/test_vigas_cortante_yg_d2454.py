"""VI.11d3c9 (D-2454): d = h − yg no cortante, o yg de cada faixa pelos momentos dela, como o RELDTVeT do TQS.

Oráculo: o yg impresso pelo TQS V26 (tf·cm; cm). As seções de `CONFERENCIA` são do 2.º lote: a regressão feita só com o 1.º já dava as de c = 3 cm
a 0,02 cm até o ø25; a final junta os dois lotes (por isso não são prova independente). Os yg da V3 do Tipo 1 da obra-padrão
de cargas não entraram em nenhuma regressão.
"""
import math

import pytest

from estructo.vigas import yg_tqs as yt

CONFERENCIA = {
    (14, 50, 3.0): ((473, 4.25), (531, 4.30), (743, 4.43), (1053, 4.63), (1178, 4.86), (1846, 5.87), (4110, 11.15)),
    (17, 50, 3.0): ((649, 4.25), (726, 4.39), (1012, 4.44), (1433, 4.66), (1798, 4.88), (2511, 6.01), (4987, 10.17)),
    (25, 50, 3.0): ((1073, 4.25), (1190, 4.39), (1675, 4.48), (2374, 4.70), (2931, 4.88), (4617, 6.49), (7335, 9.10)),
    (40, 50, 3.0): ((1906, 4.25), (1960, 4.30), (3009, 4.56), (4226, 4.77), (4859, 4.88), (7314, 6.10), (11735, 8.47)),
    (15, 60, 3.0): ((692, 4.25), (973, 4.43), (1090, 4.55), (1531, 4.76), (1895, 4.88), (3340, 7.31), (6655, 12.92)),
    (20, 40, 3.0): ((647, 4.25), (712, 4.42), (1017, 4.53), (1429, 4.74), (1762, 4.89), (2474, 6.09), (3515, 7.84)),
    (15, 50, 2.5): ((569, 3.75), (639, 3.86), (896, 3.93), (1260, 4.13), (1582, 4.38), (2787, 6.58), (4400, 9.70)),
    (20, 60, 4.0): ((874, 5.25), (980, 5.33), (1443, 5.50), (2029, 5.71), (2550, 5.90), (4833, 8.60), (8873, 13.37)),
}


@pytest.mark.parametrize("secao", list(CONFERENCIA))
def test_yg_impresso_pelo_tqs(secao):
    for m, y in CONFERENCIA[secao]:
        assert yt.yg(m, *secao) == pytest.approx(y, abs=0.03)


def test_momento_da_bitola_pela_conta_a_mao():
    # 20 × 60, c = 3, ø16: n = (20 − 3 − 3,66 + 2,28)/(1,6 + 2,28) = 15,62/3,88 = 4,026; As = 4,026·2,0106 = 8,094 cm²;
    # d = 60 − 3 − 0,63 − 0,8 = 55,57; M = 1,084·8,094·4,3478·55,57/1,4 = 1514 tf·cm (o TQS sai do patamar entre 1513 e 1554)
    assert yt.momentos_das_bitolas(20, 60, 3.0)[1] == pytest.approx(1514, abs=2)


# EST-OP-CARGAS-16B, Tipo 1, 15 × 50: vão efetivo, faces, M− e M+ nos 13 pontos (RELDTFNG/RELDTFPS) e yg das 3 faixas
V3_2 = (5.95, (0.35, 5.80), (2948, 2369, 1804, 1265, 754, 279, 0, 157, 628, 1134, 1672, 2235, 2812),
        (2217, 1954, 1678, 1376, 1045, 678, 279, 568, 939, 1274, 1578, 1856, 2121), (7.75, 4.78, 7.47))
V3_1 = (5.95, (0.15, 5.60), (2784, 2195, 1633, 1098, 601, 138, 0, 280, 769, 1291, 1843, 2431, 3043),
        (2149, 1896, 1617, 1310, 966, 587, 288, 677, 1030, 1350, 1638, 1893, 2122), (7.41, 4.85, 7.94))


@pytest.mark.parametrize("vao", (V3_1, V3_2))
def test_yg_das_faixas_da_obra_de_cargas(vao):
    ell, (f0, f1), neg, pos, tqs = vao
    xs = [ell * i / 12 for i in range(13)]
    ygs = [max(yt.yg(a, 15, 50, 3.0), yt.yg(b, 15, 50, 3.0)) for a, b in zip(neg, pos)]
    divisas = [f0 + (f1 - f0) * k / 3 for k in range(4)]
    assert yt.yg_nas_faixas(xs, ygs, divisas, 0.46) == pytest.approx(tqs, abs=0.03)


def _viga(ligado, md_apoio, b=0.15, vsd=150.0):
    from estructo.vigas import dimensionamento as dm
    from estructo.vigas.entrada import PILAR, ApoioViga, VaoViga, VigaEntrada
    from estructo.vigas.esforcos import DIGITADO, ELU, DiagramaViga, EsforcoViga
    a, c = ApoioViga("P1", PILAR, -0.2, 0.2), ApoioViga("P2", PILAR, 5.8, 6.2)
    ent = VigaEntrada("V1", "V1", b, 0.50, 6.0, (a, c), (VaoViga(1, 0.2, 5.8, a, c),))
    xs = tuple(6.0 * i / 48 for i in range(49))
    q = 2 * vsd / 6.0
    ms = tuple(-md_apoio + vsd * x - q * x ** 2 / 2 for x in xs)
    esf = EsforcoViga("V1", DIGITADO, (DiagramaViga("ELU1", ELU, xs, ms, tuple(vsd - q * x for x in xs)),))
    return dm.dimensionar_viga(ent, esf, dm.ParametrosViga(fck=30.0, cobrimento=0.03, cortante_pontos_leitura=13,
                                                           cortante_yg_tqs=ligado))


def test_asw_da_viga_com_yg_pela_conta_a_mao():
    # Md de 250 kN·m no apoio: Mk = 250/1,4/0,0980665 = 1821 tf·cm na 15 × 50; M(ø25) = 1562 → yg = 4,88 + 0,166·3,214 = 5,41
    res = _viga(True, 250.0).cortante[0].cortante
    y = 50.0 - res.d
    assert y == pytest.approx(5.41, abs=0.03)
    # modelo I (17.4.2.2): Vc = 0,6·fctd·bw·d, fctd = 0,7·0,3·30^(2/3)/1,4 = 1,448 MPa; Asw = (VSd − Vc)/(0,9·d·43,48)
    vc = 0.6 * 0.1448 * 15 * res.d
    assert res.asw_calc == pytest.approx((150.0 - vc) / (0.9 * res.d * 50 / 1.15), rel=0.005)


def test_yg_nao_muda_decalagem_nem_largura_fora_do_medido():
    sem, com = _viga(False, 250.0).cortante[0], _viga(True, 250.0).cortante[0]
    assert com.a_l == sem.a_l and com.cortante.d_banzo == sem.cortante.d and com.cortante.s_max == sem.cortante.s_max
    assert com.cortante.asw_calc > sem.cortante.asw_calc
    assert math.isclose(_viga(True, 100.0, b=0.12, vsd=60.0).cortante[0].cortante.asw_calc,
                        _viga(False, 100.0, b=0.12, vsd=60.0).cortante[0].cortante.asw_calc)


def test_criterio_padrao():
    from estructo.criterios.catalogo.vigas import CRITERIOS
    assert next(c for c in CRITERIOS if c.chave == "vigas_cortante_yg_tqs").padrao is True
