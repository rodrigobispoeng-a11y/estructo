"""AS.9k: armadura negativa do balanço e barras sobre a viga paralela às nervuras. Oráculos: contas à mão com a NBR 6118:2023 e a NBR 8800:2024."""
import math

import pytest

from estructo.aco import armadura_laje_mista as al
from estructo.aco import balanco_deck as bd
from estructo.modelo import cargas_steel_deck as csd
from estructo.modelo import produtos_fechamento as pr
from tests.test_prancha_steel_deck_as9j import _doc, _textos
from tests.test_viga_mista_as9g import _area, _em_areas


def _mf75():
    return pr.PRODUTOS["MF-75"]


def test_balanco_de_60_cm_a_mao():
    """MF-75, 15 cm, C25: qd = 1,25·0,109 + 1,35·2,8125 + 1,5·(1 + 2,5) = 9,183 kN/m², vezes γn = 1,95 − 0,05·15 = 1,20 (NBR 6118,
    13.2.4.1): Md = 11,020·0,6²/2 = 1,984 kN·m/m; Vd = 6,612 kN/m."""
    q = csd.PorArea(2.8125, 0.109, 1.0, 2.5)
    b = bd.dimensionar(_mf75(), 0.15, 25, 0.025, 0.3, "Q75", 0.6, 3.0, q)
    assert b.md == pytest.approx(1.984, abs=1e-3) and b.vd == pytest.approx(6.612, abs=1e-3)
    # mínima de 0,15 % na altura média de 11,25 cm: 1,6875 cm²/m; a fissura pede 2,306 − 0,756 = 1,550; ø6,3 a cada 17,5 cm dá 1,781
    assert b.necessaria == pytest.approx(1.6875) and (b.phi, b.passo) == (6.3, 0.175) and b.ok
    # d = 150 − 25 − 2·3,8 − 3,15 = 114,25 mm; nervura de 119 mm a cada 274; bloco = 77,4/(0,85·17857·0,4343) = 11,75 mm
    forca = math.pi / 4 * 0.63 ** 2 / 0.175 / 1e4 * 500e3 / 1.15
    bloco = forca / (0.85 * 25e3 / 1.4 * 119 / 274)
    assert b.mrd == pytest.approx(forca * (0.11425 - bloco / 2), rel=1e-3) and b.mrd == pytest.approx(8.39, abs=0.02)
    # negativo acaba em 2·1,984/(2,9215·3) = 0,453 m; + 1,5·0,114 + 10ø = 0,687; 1/4 do vão manda: 0,75 m
    assert b.dentro == pytest.approx(0.75)


def test_ancoragem():
    """C25, boa aderência: fbd = 2,25·0,7·0,3·25^(2/3)/1,4 = 2,886 MPa; lb = ø/4·434,8/2,886 = 37,67 ø."""
    assert bd.ancoragem(10, 25, 0.15) == pytest.approx(0.3767, abs=2e-4)


def test_flecha_do_balanco_a_mao():
    """Sobrecarga de 2,5 kN/m² em 0,6 m, com o giro do vão de 3 m: 2,5·0,6⁴/(8 EI) + 2,5·0,18·3/(3 EI)·0,6."""
    b = bd.dimensionar(_mf75(), 0.15, 25, 0.025, 0.3, "Q75", 0.6, 3.0, csd.PorArea(2.8125, 0.109, 1.0, 2.5))
    n = 2 * 210000 / (0.8625 * 5600 * 5)                                     # Ecs = (0,8 + 0,2·25/80)·28000 = 24150 MPa
    as_, d, w = 1.7813e-4, 0.11425, 119 / 274 / n
    x = d / 2
    for _ in range(60):                                                      # w·x²/2 = As·(d − x)
        x = math.sqrt(2 * as_ * (d - x) / w) * 0.5 + x * 0.5
    ei = 210e6 * (w * x ** 3 / 3 + as_ * (d - x) ** 2)
    assert b.flecha == pytest.approx(2.5 * 0.6 ** 4 / (8 * ei) + 2.5 * 0.18 * 3 / (3 * ei) * 0.6, rel=1e-3) and b.limite == pytest.approx(1.2 / 350)


def test_balanco_que_nao_atende():
    """2 m de balanço num vão de 1,5 m: o peso próprio do vão não segura."""
    b = bd.dimensionar(_mf75(), 0.15, 25, 0.025, 0.3, "Q75", 2.0, 1.5, csd.PorArea(2.8125, 0.109, 1.0, 5.0))
    assert not b.ok and any("não segura" in a for a in b.avisos)


def test_laje_fina_em_balanco():
    """MF-50 de 10 cm, γn = 1,45: qd = 1,45·(1,25·0,1 + 1,35·1,875 + 1,5·13,5) = 33,215 kN/m² e Md = 33,215·0,55²/2 = 5,024 kN·m/m. Sem γn passaria."""
    q = csd.PorArea(1.875, 0.1, 12.0, 1.5)
    b = bd.dimensionar(pr.PRODUTOS["MF-50"], 0.10, 25, 0.025, 0.3, "Q61", 0.55, 2.0, q)
    assert b.md == pytest.approx(1.45 * (0.125 + 2.53125 + 20.25) * 0.55 ** 2 / 2)
    assert bd.gama_n(0.19) == pytest.approx(1.0) and bd.gama_n(0.25) == 1.0
    fina = bd.dimensionar(pr.PRODUTOS["MF-50"], 0.095, 25, 0.02, 0.3, "Q61", 0.55, 2.0, csd.PorArea(1.75, 0.1, 1.0, 1.5))
    assert any("menos de 10 cm" in a for a in fina.falhas)


def test_balanco_de_traves_avisa():
    """A área passa 1,5 m da última viga paralela às nervuras: lá as chapas não têm apoio."""
    p, e = _em_areas()
    _area(e, 0.0, 12.0, -1.5, 5.0)
    assert any("1,50 m" in a and "través" in a for a in al.do_edificio(e)[0].avisos)


def test_vigas_paralelas_proximas_nao_sobrepoem_barras():
    from dataclasses import replace
    _p, e = _em_areas((0.0, 12.0, {}))
    c = e.pavimentos[-1]
    v3 = next(v for v in c.vigas if v.nome == "V3")
    c.vigas += [replace(v3, id=f"p{y}", nome=f"P{y}", pontos=[(0.0, y), (12.0, y)]) for y in (2.0, 2.6)]
    a, b = [y for y in al.do_edificio(e)[0].apoios if y.paralela]
    assert (a.antes, a.depois, b.antes, b.depois) == pytest.approx((0.75, 0.30, 0.30, 0.75))


def test_balanco_na_area():
    p, e = _em_areas((0.0, 3.6, {}))
    x, = al.do_edificio(e)
    a = next(a for a in x.apoios if a.balanco)
    assert a.nome == "V5" and a.balanco == pytest.approx(0.6) and a.depois == pytest.approx(0.57) and a.antes == pytest.approx(0.75)
    assert a.quantos == math.floor(5 / 0.175) + 1 and x.avisos == []
    t = _textos(_doc(e, p, "Laje de steel deck - PN1"))
    assert "N1 ø6,3 c/17,5 C=132" in t and any("guarda-corpo" in k for k in t)
    assert "N1 ø6,3 c/17,5 C=132" in _textos(_doc(e, p, "Cortes da laje de steel deck"))


def test_balanco_na_verificacao_da_laje():
    from estructo.aco import laje_mista as lm
    _p, e = _em_areas((0.0, 3.6, {}))
    r, = lm.do_edificio(e)
    nomes = [i.nome for i in r.itens]
    assert "Momento negativo no balanço" in nomes and "Flecha do balanço" in nomes and not any("balanço" in x for x in r.sem_verificar)
    _p, e = _em_areas((0.0, 3.6, {"barras_apoio": "Nenhuma"}))
    r, = lm.do_edificio(e)
    assert any("balanço" in x for x in r.sem_verificar)


def _duas_ao_lado(**segunda):
    """Duas áreas de 12 × 5 m com a viga V4 (ou V3) no meio, ao longo das nervuras."""
    p, e = _em_areas((0.0, 12.0, {}))
    from dataclasses import replace
    c = e.pavimentos[-1]
    for v in list(c.vigas):
        ys = {q[1] for q in v.pontos}
        if v.nome != "V3" and ys != {5.0}:
            c.vigas.append(replace(v, id=v.id + "b", nome=v.nome + "b", pontos=[(x, y + 5.0) for x, y in v.pontos]))
    _area(e, 0.0, 12.0, 5.0, 10.0, **segunda)
    return p, e


def test_viga_paralela_as_nervuras():
    """V4, entre as duas áreas: as barras da primeira, 1/4 do vão de 3 m para cada lado, em 12 m menos as faixas de (5 + 5)/4/8 = 0,3125 m
    junto dos pilares, com as barras ao longo de V1 e V2 (AS.9l5): 11,375 / 0,20 dá 57; as vigas de borda ficam sem."""
    p, e = _duas_ao_lado()
    a, b = al.do_edificio(e)
    k, = [y for y in a.apoios if y.paralela]
    assert k.nome == "V4" and (k.antes, k.depois) == (0.75, 0.75) and k.quantos == 57 and (k.t0, k.t1) == (0.3125, 11.6875) and (k.phi, k.passo) == (6.3, 0.20)
    assert not [y for y in b.apoios if y.paralela]
    assert "D" in _textos(_doc(e, p, "Laje de steel deck - PN1"))
    assert "CORTE D - VIGA AO LONGO DAS CHAPAS" in _textos(_doc(e, p, "Cortes da laje de steel deck"))


def test_viga_paralela_com_chapas_atravessadas_do_outro_lado():
    """Do outro lado as chapas chegam na viga: uma só das áreas arma cada trecho dela, menos as faixas de 0,3125 m junto dos pilares, com as barras de V1 e V2 (AS.9l5)."""
    _p, e = _duas_ao_lado(sentido="Na vertical da vista")
    a, b = al.do_edificio(e)
    na_v4 = sorted((y.t0, y.t1) for x in (a, b) for y in x.apoios if y.nome == "V4")
    assert na_v4 and all(p[1] <= q[0] + 0.06 for p, q in zip(na_v4, na_v4[1:]))
    assert sum(q - p for p, q in na_v4) + 2 * 0.3125 == pytest.approx(12.0, abs=0.2)
    # nas faixas, as de V1 e V2: 3 ø8, com 1,25 m para cada lado, mais que os 0,75 m de ø6,3 a cada 20 cm
    faixas = [y.barra for y in a.nas_vigas if y.barra.nome in ("V1", "V2") and y.barra.s == pytest.approx(5.0)]
    assert [(y.quantos, y.phi, y.antes, y.depois) for y in faixas] == [(3, 8.0, 1.25, 1.25)] * 2
