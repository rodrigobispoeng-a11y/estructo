"""T.10f (OBRA-2, 01-TÉRREO, FOR0003): «EXC e» depois da seção do trecho no DIMENSOES do LDF («V36 S1 50.0/30.0 EXC
-10.00 S2 50.0/30.0 EXC -10.00 S3 30.0/30.0 …»), que a importação ignorava; a fôrma do Estructo desenhava a V36 50/30
centrada no eixo e o TQS a desloca. Nada do TQS no repositório: medidas lidas na FOR0003 e no LDF reais.

Oráculo (faces na FOR0003, cm): V36 sobe em y (eixo x = 1453,4); S1 50 EXC −10 → faces 1418,4 e 1468,4, centro
1443,4 = eixo − 10: o deslocamento negativo vai para −x, a DIREITA de quem sobe em y é +x, logo EXC positivo = à
direita do sentido. Confere na V20 (sentido +x, eixo y = 1141,7, S4 19 EXC 2,5 → faces 1129,7 e 1148,7, centro
1139,2 = eixo − 2,5, a direita de +x é −y) e na V40 (sobe em y, eixo x ≈ 2117, S5 30 EXC 5,5 → faces 2108,3 e
2138,3). No Estructo o deslocamento positivo é à ESQUERDA (`faixa_viga`): "exc" = −EXC."""
import pytest

from estructo.geometria.solidos import solidos_da_viga
from estructo.tqs.importar_ldf import PlantaTQS, edificio_de_ldf
from estructo.tqs.ldf import ler_ldf

FATOR = 9.80665
GEO = ("GEOMETRIA\n 1 0.0, 0.0\n 2 0.0, 200.0\n 3 0.0, 500.0\n"
       "  VA EIXO    1 N    2 N    3 N\nFIM\n")


def _importar(dims: str):
    planta = ler_ldf(GEO + "DIMENSOES\n" + dims + "FIM\n", FATOR)
    e, avisos = edificio_de_ldf("T", [PlantaTQS("Tipo", "Tipo", 3.0, 3.0, planta)], 25.0)
    return planta, e, e.pavimentos[0].vigas[0]


def test_exc_do_trecho_lido_e_levado_a_viga():
    planta, e, v = _importar("  VA S1 50.0/30.0 EXC -10.00 S2 30.0/30.0 VOL 1.0 2.0\n")
    assert planta.vigas[0].exc_secoes == [pytest.approx(-0.10), 0.0]
    assert "EXC" not in planta.vigas[0].extras
    # S2 (3 m) predomina: 30/30 na viga; o S1 guarda a seção e o deslocamento (+0,10 à esquerda no Estructo)
    assert (v.b, v.h) == (0.30, 0.30)
    assert v.secoes_trecho == [{"trecho": 0, "b": 0.50, "h": 0.30, "exc": pytest.approx(0.10)}]
    pav = e.pavimentos[0]
    s1, s2 = solidos_da_viga(e, v, pav.id)
    xs1 = sorted({round(x, 6) for x, _y in s1.contorno})
    xs2 = sorted({round(x, 6) for x, _y in s2.contorno})
    assert xs1 == [pytest.approx(-0.35), pytest.approx(0.15)]          # eixo 0 − 0,10 ± 0,25
    assert xs2 == [pytest.approx(-0.15), pytest.approx(0.15)]


def test_exc_com_a_mesma_secao_da_viga_tambem_fica_no_trecho():
    _p, e, v = _importar("  VA S1 19.0/50.0 S2 19.0/50.0 EXC 2.50\n")
    assert (v.b, v.h) == (0.19, 0.50)
    assert v.secoes_trecho == [{"trecho": 1, "b": 0.19, "h": 0.50, "exc": pytest.approx(-0.025)}]
    _s1, s2 = solidos_da_viga(e, v, e.pavimentos[0].id)
    assert sorted({round(x, 6) for x, _y in s2.contorno}) == [pytest.approx(-0.07), pytest.approx(0.12)]
