"""VI.10b7 (achado C1b das obras reais, D-1227): reação da viga lida pela soma dos saltos do cortante DENTRO do apoio.

No pórtico, a viga transversal alinhada pela face do pilar encontra a viga dentro do pilar, fora do centro, e com o
trecho rígido nulo (meia dimensão do pilar ≤ 0,3·h: pilar de 30 e baldrame de h = 50 → 0,15 − 0,15 = 0) as duas barras
terminam a parte deformável em pontos diferentes (uma no encontro, outra no centro). O salto do cortante fica entre
estações diferentes, nunca repetidas no eixo, e a leitura V(c⁺) − V(c⁻) interpolava através dele: R ≈ 0 em 43 apoios
das três obras (térreos, ático), com o salto certo no diagrama.

Oráculo à mão (equilíbrio do trecho da viga sobre o apoio: R = soma dos saltos ΔV; os ΔV menores que 25 % do maior
salto do apoio são carga distribuída no trecho e não entram; V = 0 do lado de fora da ponta da viga), γf = 1,4. As
geometrias são as medidas nas obras (diagnóstico VI.10b7), sem nome de obra.
"""
from types import SimpleNamespace

import pytest

from estructo.tqs import comparar_vigas as cv
from estructo.vigas import diagramas as dg
from estructo.vigas.esforcos import ELU, SOLVER, DiagramaViga, EsforcoViga, reacao_dentro_do_apoio

G = 1.4


def _r(apoio, xs, vs, continua=True):
    """`continua`: a viga segue dos dois lados (estações longe do apoio, as do recorte medido ficam no meio)."""
    if continua:
        xs, vs = (xs[0] - 3.0, *xs, xs[-1] + 3.0), (vs[0], *vs, vs[-1])
    d = DiagramaViga("ELU1", ELU, tuple(xs), (0.0,) * len(xs), tuple(vs))
    vp = SimpleNamespace(entrada=SimpleNamespace(apoios=[apoio]), esforco=EsforcoViga("v", SOLVER, (d,)))
    return cv._reacoes_estructo(vp, G)[apoio.nome][0]


def _ap(nome, s0, s1):
    return SimpleNamespace(nome=nome, s0=s0, s1=s1)


def test_a1_estacao_so_no_centro_e_ponta_da_outra_barra_no_encontro():
    """Apoio 4,85–5,15 (eixo 5,00). Estações dentro: 4,92 (−40,0), 5,00 (+35,0), 5,10 (+34,8). Saltos: 4,92→5,00 =
    +75,0; 5,00→5,10 = −0,2 (< 25 % de 75: carga no trecho). R = 75,0 ÷ 1,4 = 53,571 kN. Antes: 0,001."""
    r = _r(_ap("P2", 4.85, 5.15), (4.80, 4.92, 5.00, 5.10), (-39.7, -40.0, 35.0, 34.8))
    assert r == pytest.approx((75.0 / G, 75.0 / G))


def test_a1_espelhado():
    """Mesmo apoio; estações 4,90 (−39,8), 5,00 (−40,0), 5,08 (+35,0) dentro. Saltos −0,2 e +75,0 → 53,571 kN."""
    r = _r(_ap("P2", 4.85, 5.15), (4.90, 5.00, 5.08, 5.20), (-39.8, -40.0, 35.0, 34.7))
    assert r == pytest.approx((75.0 / G, 75.0 / G))


def test_a2_salto_repetido_fora_do_eixo():
    """Apoio 4,976–5,166 (eixo 5,071), salto em 5,096 (estação repetida): −37,807 → +34,891 = 72,698 → 51,927 kN.
    Antes o ramo VI.10b pegava o lado esquerdo do salto: −0,34."""
    r = _r(_ap("P7", 4.976, 5.166), (4.928, 5.096, 5.096, 5.215), (-37.328, -37.807, 34.891, 34.551))
    assert r == pytest.approx((72.698 / G, 72.698 / G))


def test_a3_as_duas_pontas_do_mesmo_lado_do_eixo():
    """Apoio 15,08–15,38 (eixo 15,23): 15,15 (−25,021) → 15,185 (+72,736) = 97,757; 15,185 → 15,342 = −0,45
    (carga). R = 97,757 ÷ 1,4 = 69,826 kN. Antes: −0,32."""
    r = _r(_ap("P16", 15.08, 15.38), (14.89, 15.15, 15.185, 15.342), (-24.297, -25.021, 72.736, 72.286))
    assert r == pytest.approx((97.757 / G, 97.757 / G))


def test_ponta_da_viga_dentro_do_pilar_com_no_intermediario():
    """Apoio 7,13–7,63; a viga acaba em 7,372, dentro dele, e há um nó em 7,21. Saltos: 7,21 = +178,997; 7,21→7,372 =
    −0,979 (carga, < 25 %); fora da ponta, 86,342 → 0 = −86,342 (≥ 25 % de 179). R = (178,997 − 86,342) ÷ 1,4 =
    66,182 kN. Antes: −61,67."""
    r = _r(_ap("P2", 7.13, 7.63), (6.995, 7.21, 7.21, 7.372), (-91.028, -91.676, 87.321, 86.342), continua=False)
    assert r == pytest.approx(((178.997 - 86.342) / G,) * 2)


def test_grelha_com_salto_no_eixo_nao_muda():
    """Grelha: estação repetida no eixo 12,20 (−16,8 → +37,1 = 53,9); os vizinhos −0,2 são carga. 53,9 ÷ 1,4 = 38,5."""
    r = _r(_ap("P4", 12.05, 12.35), (12.114, 12.20, 12.20, 12.286), (-16.6, -16.8, 37.1, 36.9))
    assert r == pytest.approx((38.5, 38.5))


def test_apoio_extremo_le_a_ponta_da_viga():
    """Apoio −0,07–0,23, a viga começa em 0,00 (dentro). Saltos: 0 → +4,366 na ponta; 4,366 → 3,766 = −0,6 (< 25 %).
    R = 4,366 ÷ 1,4 = 3,119 kN: a força da ponta da barra entregue ao pilar."""
    r = _r(_ap("P1", -0.07, 0.23), (0.0, 0.169, 0.277), (4.366, 3.766, 3.379), continua=False)
    assert r == pytest.approx((4.366 / G, 4.366 / G))


def test_menos_de_duas_estacoes_no_apoio_fica_com_a_leitura_no_eixo():
    assert reacao_dentro_do_apoio((0.045, 0.379), (172.0, 170.0), -0.07, 0.33) is None
    assert reacao_dentro_do_apoio((), (), 0.0, 1.0) is None


def test_tela_dos_diagramas_le_igual():
    """A tela «Diagramas da viga» (`DiagramasViga.reacoes`) usa a mesma regra: caso A1 → 53,571 kN × γf = 75,0."""
    curva = dg.Curva("ELU1", ELU, (0.0, 4.80, 4.92, 5.00, 5.10, 10.0), (40.0, -39.7, -40.0, 35.0, 34.8, -40.0))
    g = {k: dg.Grandeza(k) for k in dg.ORDEM}
    g["V"].curvas.append(curva)
    d = dg.DiagramasViga("v", "V1", 10.0, 0.14, 0.5, [dg.Apoio("P2", "PILAR", 4.85, 5.15)], [("ELU1", ELU)], g, [], [])
    (_a, mx, _mn), = d.reacoes()
    assert mx.valor == pytest.approx(75.0)
