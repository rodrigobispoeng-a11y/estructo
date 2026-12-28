"""MET.9j: chapa do suporte da terça. Oráculo: contas à mão, passo a passo, nas docstrings (resistência dos materiais e fórmulas da NBR 8800:2024 e
da NBR 14762:2010), e o equilíbrio dos cordões de solda integrado ponto a ponto."""
from __future__ import annotations

import math
from dataclasses import replace

import numpy as np
import pytest

from estructo.aco import suporte_terca as st
from estructo.aco.barras import NaoPrevisto
from estructo.aco.materiais import aco
from estructo.aco.secoes import secao

A36, D = aco("ASTM A36"), 0.0127
UE = secao("Ue 200 × 75 × 25 × 2,65")
PONTA = st.Ponta((UE,), D, "ASTM A307", 2, 0.08)
FLAT = st.Suporte(A36, 0.0063, 0.12, 0.18, folga=0.010, perna=0.005)
DUPLA = tuple(replace(PONTA, x=x) for x in (-0.04, 0.04))


def _um(s=FLAT, pontas=(PONTA,), p=0.0, t=0.0, a=0.0, **k):
    return st.verificar(s, pontas, [[p] * len(pontas)], [[t] * len(pontas)], [[a] * len(pontas)], ["C1"], **k)


def _passos(v):
    return {q.simbolo: q.valor for q in v.passos}


def test_forca_ao_longo_da_viga_dobra_a_chapa():
    """t = 0,5 kN na mesa de cima, a 10 + 200 = 210 mm da solda: M = 0,105 kN·m. Z = 120·6,3²/4 = 1190,7 mm³; Mrd = 1190,7·250/1,1 =
    0,27061 kN·m. Sem axial: 0,3880. Cortante: 0,6·120·6,3·250/1,1 = 103,1 kN."""
    v = _um(t=0.5)
    assert v[st.CHAPA].aproveitamento == pytest.approx(0.105 / 0.27061, abs=2e-4)
    assert v["Cortante na chapa do suporte"].resistente == pytest.approx(103.09, abs=0.01)
    assert v["Cortante na chapa do suporte"].solicitante == pytest.approx(0.5)


def test_carga_para_baixo_com_flambagem_e_excentricidade():
    """p = 5 kN. Excentricidade (6,3 + 2,65)/2 = 4,475 mm: M = 0,022375 kN·m. Vão livre até o 1º parafuso: 10 + 100 − 40 = 70 mm; K·L = 147 mm.
    I = 120·6,3³/12 = 2500,47 mm⁴; Ne = π²·200000·2500,47/147² = 228,41 kN; A·fy = 189 kN; λ0² = 0,82745; χ = 0,658^0,82745 = 0,70732;
    Nc,rd = 121,53 kN. B1 = 1/(1 − 5/228,41) = 1,02238. N/Nrd = 0,04114 < 0,2: 0,02057 + 1,02238·0,022375/0,27061 = 0,10510."""
    v = _um(p=5.0)[st.CHAPA]
    assert _passos(v)["Nc,rd"] == pytest.approx(121.53, abs=0.03)
    assert v.aproveitamento == pytest.approx(0.10510, abs=2e-4)


def test_forca_ao_longo_da_terca_fica_no_plano_da_chapa():
    """a = 4 kN a 110 mm da solda: 0,44 kN·m; W = 6,3·120²/6 = 15120 mm³, Mrd = 3,4364 kN·m; razão 0,12804."""
    assert _um(a=4.0)[st.CHAPA].aproveitamento == pytest.approx(0.44 / 3.43636, abs=2e-4)


def test_solda_da_chapa_sem_nervura():
    """Dois cordões de 120 mm afastados 6,3 mm. t = 0,5: M = 0,105 kN·m → 0,105/(0,12·0,0063) = 138,89 kN/m; cortante 0,5/0,24 = 2,08 kN/m;
    soma 138,90. Filete de 5 mm E70: 0,6·485·3,5355/1,35 = 762,1 kN/m."""
    v = _um(t=0.5)[st.SOLDA]
    assert v.solicitante == pytest.approx(138.90, abs=0.02)
    assert v.resistente == pytest.approx(762.1, abs=0.1)


def test_parafusos_a_tracao_e_corte():
    """2 parafusos de 1/2" A307 a 80 mm: Ab = 126,68 mm². t = 1 kN na mesa de cima: 1/2 em cada e o giro 1·100/80 = 1,25; tração 1,75 kN.
    Ft,rd = 0,75·126,68·415/1,35 = 29,21 kN; p = 6 e a = 8: corte 10/2 = 5 kN; Fv,rd = 15,58. (5/15,58)² + (1,75/29,21)² = 0,10661."""
    v = _um(p=6.0, t=1.0, a=8.0)[st.PARAFUSOS]
    assert _passos(v)["Tração no parafuso"] == pytest.approx(1.75)
    assert v.aproveitamento == pytest.approx(0.10661, abs=2e-4)


def test_furos_da_chapa_e_da_terca():
    """Chapa de 6,3 mm com terça de 2,65 mm (a mais fina manda na norma, 14762): e = 180 − (110 + 40) = 30 mm em cima do último furo.
    Rasgamento 6,3·30·400/1,45 = 52,14 kN; esmagamento com t limitado a 4,75 no αe: (0,183·4,75 + 1,53)·12,7·6,3·400/1,55 = 49,54 kN.
    Na terça (fu 400): αe = 2,01495; 2,01495·12,7·2,65·400/1,55 = 17,50 kN."""
    v = _um(pontas=(replace(PONTA, aco=aco("NBR 6649/6650 CF-26")),), p=8.0)
    assert v[st.FUROS].resistente == pytest.approx(49.54, abs=0.02)
    assert v[st.FUROS_DA_TERCA].resistente == pytest.approx(17.50, abs=0.01)
    assert v[st.FUROS_DA_TERCA].solicitante == pytest.approx(4.0)


def test_nervura_tira_o_momento_da_chapa():
    """Nervura de 6,3 × 60 na solda e 180 de altura, com duas terças a 40 mm do meio e t = 0,5 kN em cada. T de 120 × 6,3 com 6,3 × 60: A = 1134 mm²; yg = 378·33,15/1134 = 11,05 mm; Ix = 2500,47 + 756·11,05² + 6,3·60³/12 + 378·22,1² =
    392.827 mm⁴; ponta da nervura a 63,15 − 11,05 = 52,1 mm: 0,21·10⁶·52,1/392827 = 27,85 MPa."""
    com = replace(FLAT, nervura=st.Nervura(0.0063, 0.060, 0.180))
    v = _um(com, pontas=DUPLA, t=0.5)
    assert v[st.CHAPA].solicitante == pytest.approx(27.85, abs=0.02)
    assert v[st.CHAPA].resistente == pytest.approx(250 / 1.1)
    # 0,21/(2·0,06/3) = 5,25 kN em dois cordões de 180 mm; na nervura, 0,6·6,3·250/1,1 = 859,1 kN/m
    assert v[st.SOLDA_NERVURA].solicitante == pytest.approx(14.583, abs=0.01)
    assert (v[st.NERVURA].solicitante, v[st.NERVURA].resistente) == pytest.approx((29.167, 859.09), abs=0.01)
    # cordões de 120, 2 × 56,85 e 2 × 60 mm: yg = 3958,2/353,7 = 11,19; I = 125.895 mm³; 0,21·10⁶·51,96/125895 = 86,67 e o cortante 1/353,7
    assert v[st.SOLDA].solicitante == pytest.approx(math.hypot(86.67, 2.83), abs=0.05)


def test_chapa_da_nervura_ao_parafuso():
    """Terças a 40 mm do meio, t = 2 kN em cada: no parafuso de cima 2·(1/2 + 100/80) = 3,5 kN, a 40 − 3,15 = 36,85 mm da nervura: 0,12898 kN·m.
    Faixa: em cima 180 − 150 = 30 mm e embaixo 36,85 (menos que 80/2): 66,85 mm; Mrd = 66,85·6,3²/4·250/1,1 = 0,15075 kN·m."""
    v = _um(replace(FLAT, nervura=st.Nervura(0.0063, 0.060, 0.180)), pontas=DUPLA, t=2.0)[st.ATE_O_PARAFUSO]
    assert v.solicitante == pytest.approx(0.12898, abs=1e-5) and v.resistente == pytest.approx(0.15075, abs=1e-5)


DUAS = st.Nervura(0.0063, 0.060, 0.180, x=0.045)


def test_duas_nervuras_dos_lados():
    """Terça contínua, com os furos no meio, e nervuras de 6,3 × 60 a 45 mm do meio; t = 0,5 kN: M = 0,105 kN·m. A = 756 + 2·378 = 1512 mm²;
    yg = 756·33,15/1512 = 16,575 mm; Ix = 2500,47 + 2·756·16,575² + 2·6,3·60³/12 = 644.693 mm⁴; na ponta, a 46,575 mm: 7,586 MPa.
    Força de 0,105/0,04 = 2,625 kN: em quatro cordões de 180 mm, 3,646 kN/m; em duas nervuras, 7,292 kN/m."""
    v = _um(replace(FLAT, nervura=DUAS), t=0.5)
    assert v[st.CHAPA].solicitante == pytest.approx(7.586, abs=0.003)
    assert v[st.SOLDA_NERVURA].solicitante == pytest.approx(3.646, abs=0.001)
    assert v[st.NERVURA].solicitante == pytest.approx(7.292, abs=0.001)


def test_no_plano_da_chapa_as_duas_nervuras_ajudam():
    """a = 4 kN a 110 mm: 0,44 kN·m. Iy = 6,3·120³/12 + 2·60·6,3³/12 + 756·45² = 907.200 + 2.500 + 1.530.900 = 2.440.600 mm⁴;
    0,44·10⁶·60/2440600 = 10,817 MPa."""
    assert _um(replace(FLAT, nervura=DUAS), a=4.0)[st.CHAPA].solicitante == pytest.approx(10.817, abs=0.003)


def test_chapa_entre_as_duas_nervuras():
    """Parafuso no meio de 90 − 6,3 = 83,7 mm, com 0,5·1,75 = 0,875 kN: F·l/4 = 0,018309 kN·m. Faixa: 30 mm em cima (180 − 150) e 40 embaixo
    (80/2, menos que 41,85): 70 mm; 70·6,3²/4·250/1,1 = 0,15786 kN·m."""
    v = _um(replace(FLAT, nervura=DUAS), t=0.5)[st.ATE_O_PARAFUSO]
    assert v.solicitante == pytest.approx(0.018309, abs=1e-6) and v.resistente == pytest.approx(0.15786, abs=1e-5)


def test_duas_nervuras_nao_espalham_a_forca_na_alma():
    """W 200 × 26,6: a alma recebe a força só pela chapa e os filetes, 6,3 + 2·5 mm, também com as nervuras fora dela."""
    viga = secao("W 200 × 26,6")
    rd = [_um(replace(FLAT, largura=0.12, nervura=n), p=5.0, viga=viga, aco_da_viga=aco("ASTM A572 Gr. 50"))[st.ALMA].resistente for n in (None, DUAS)]
    assert rd[0] == pytest.approx(rd[1])


@pytest.mark.parametrize("nervura", [st.Nervura(0.0063, 0.060, 0.100), replace(DUAS, altura=0.100)])
def test_solda_com_nervura_equilibra_os_esforcos(nervura):
    """A força por metro em cada ponto dos cordões, integrada, devolve N e M; o maior valor é o da verificação."""
    s = replace(FLAT, nervura=nervura)
    m = 0.3
    pts, ds = [], []
    for x0, y0, x1, y1 in st._filetes(s):
        k = (np.arange(2000) + 0.5) / 2000
        pts.append(np.stack([x0 + k * (x1 - x0), y0 + k * (y1 - y0)], axis=1))
        ds.append(np.full(2000, math.hypot(x1 - x0, y1 - y0) / 2000))
    pts, ds = np.concatenate(pts), np.concatenate(ds)
    yg = (pts[:, 1] * ds).sum() / ds.sum()
    q = pts[:, 1] - yg
    q *= m / (q ** 2 * ds).sum()
    assert (q * ds).sum() == pytest.approx(0.0, abs=1e-9)
    assert (q * pts[:, 1] * ds).sum() == pytest.approx(m)
    assert float(st._na_solda(s, 0.0, m, 0.0, 0.0, 0.0)) == pytest.approx(np.abs(q).max(), rel=2e-3)


def test_duas_tercas_biapoiadas_no_mesmo_suporte():
    """A 35 mm do meio, cada uma com 3 kN: a normal soma 6 e o momento no plano se anula; com 5 e 1 sobra (5 − 1)·0,035 = 0,14 kN·m."""
    dupla = tuple(replace(PONTA, x=x, borda=0.03) for x in (-0.035, 0.035))
    v = st.verificar(FLAT, dupla, [[3.0, 3.0], [5.0, 1.0]], np.zeros((2, 2)), np.zeros((2, 2)), ["iguais", "desiguais"])
    assert v[st.CHAPA].combinacao == "desiguais"
    assert _passos(v[st.CHAPA])["M no plano"] == pytest.approx(0.14)
    assert _passos(v[st.CHAPA])["Força perpendicular à viga"] == pytest.approx(6.0)
    assert _passos(v[st.PARAFUSOS])["Corte em cada parafuso"] == pytest.approx(2.5)


def test_mesa_e_alma_da_viga():
    """W 200 × 26,6: tf = 8,4 e tw = 5,8 mm. Arrancando 10 kN: 6,25·8,4²·345/1,1 = 138,3 kN, metade na ponta da viga. Alma: ln = 6,3 + 2·5;
    1,1·(5·8,4 + 16,3)·345·5,8/1,1 = 116,66 kN. Para baixo a mesa não se dobra."""
    viga = {"viga": secao("W 200 × 26,6"), "aco_da_viga": aco("ASTM A572 Gr. 50")}
    v = _um(p=-10.0, **viga)
    assert v[st.MESA].resistente == pytest.approx(138.3, abs=0.1)
    assert v[st.ALMA].resistente == pytest.approx(116.66, abs=0.05)
    assert _um(p=-10.0, na_ponta=True, **viga)[st.MESA].resistente == pytest.approx(69.16, abs=0.05)
    assert st.MESA not in _um(p=10.0, **viga)


def test_succao_traciona_a_linha_de_furos():
    """Furo de 12,7 + 1,5 + 2 = 16,2 mm: (120 − 16,2)·6,3·400/1,35 = 193,8 kN."""
    v = _um(p=-10.0)["Tração na linha de furos"]
    assert (v.solicitante, v.resistente) == (pytest.approx(10.0), pytest.approx(193.76, abs=0.02))


@pytest.mark.parametrize(("troca", "trecho"), [
    ({"altura": 0.165}, "19 mm dos furos"), ({"largura": 0.03}, "borda lateral"), ({"perna": 0.002}, "pelo menos 3 mm"),
    ({"espessura": 0.0}, "maiores que zero"), ({"nervura": st.Nervura(0.003, 0.06, 0.1)}, "esbelta")])
def test_medidas_que_a_norma_recusa(troca, trecho):
    with pytest.raises(NaoPrevisto, match=trecho):
        _um(replace(FLAT, **troca), p=1.0)


@pytest.mark.parametrize(("nervura", "pontas", "trecho"), [
    (st.Nervura(0.0063, 0.06, 0.18), (PONTA,), "lugar para a porca"),                        # a linha de furos da terça contínua, no meio
    (st.Nervura(0.0063, 0.06, 0.10), DUPLA, "último furo"),
    (replace(DUAS, x=0.020), (PONTA,), "lugar para a porca"),
    (replace(DUAS, x=0.058), (PONTA,), "passam da chapa"),
    (DUAS, DUPLA, "uma linha só"),
    (None, tuple(replace(PONTA, x=x) for x in (-0.02, 0.02)), "se cruzam"),
    (None, tuple(replace(PONTA, x=x) for x in (0.0, 0.04)), "se cruzam")])
def test_nervura_e_tercas_que_nao_cabem(nervura, pontas, trecho):
    with pytest.raises(NaoPrevisto, match=trecho):
        _um(replace(FLAT, nervura=nervura), pontas=pontas, p=1.0)


def test_altura_automatica_passa_na_conferencia():
    """10 + 100 + 40 + máx(25,4; 19) = 175,4 → 180 mm."""
    assert st.altura_automatica(PONTA, 0.010) == pytest.approx(0.180)
    for nome in ("Ue 100 × 50 × 17 × 2,00", "Ue 150 × 60 × 20 × 2,00", "Ue 300 × 85 × 25 × 3,00"):
        q = st.Ponta((secao(nome),), D, "ASTM A307")
        st.conferir(replace(FLAT, altura=st.altura_automatica(q, 0.010)), (q,))


def test_chapa_que_flamba_reprova():
    v = _um(replace(FLAT, espessura=0.001, perna=0.003), p=60.0)[st.CHAPA]
    assert math.isinf(v.aproveitamento)
