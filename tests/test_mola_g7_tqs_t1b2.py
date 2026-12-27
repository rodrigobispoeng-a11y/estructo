"""T.1b2 (D-794): molas G7 como o TQS V22 as lista no GREFOR.LST (Leqv, Lapo, Capo, KRX, KRY por apoio) de um edifício
real (OBRA-5, números na pasta privada; 31 de 45 apoios do térreo já batiam a 2 %). Os outros 14 seguem três
regras, todas conferidas apoio a apoio com a listagem:
1. viga inclinada em pilar retangular: Capo e Lapo são as cordas do pilar pelo centroide, na direção da viga e na
   perpendicular, também quando a reta sai por lados vizinhos (P13 19 × 30, viga a 33,44°: Capo 0,228 = 0,19/cos φ,
   Lapo 0,345 = 0,19/sen φ, KRX 1159,6 e KRY 278,67 tf·m pelas fórmulas da D-183 com essas cordas);
2. pilar circular: o retângulo Capo × Lapo, Capo a corda ao longo do eixo da viga (fora do centro quando o eixo passa
   afastado: P6 Ø 40, Capo 0,386 e 0,332), Lapo o diâmetro; torção 4·E·Capo·Lapo³/12·Σ/REDMOL (não a inércia do
   círculo);
3. Σ(1/Lᵢ) pelos pés-direitos das plantas (o GREFOR.LST lista «pé direito do piso inferior/superior»), não pelo
   comprimento do lance: o pilar com a altura da fundação (HFUN) mais longo embaixo tem a mesma mola.
Contas à mão (C30 granito, Ecs da NBR 6118:2023 8.2.8, LEPMOL 1, REDMOL 4, bw 0,20, pé-direito 3,00 m).
"""
import math

import pytest
from test_grelha_pavimento import _caso, _gerar
from test_mola_g7_s2b2b4 import ECS, _molas, _vinculo

from estructo.modelo import Criterio
from estructo.modelo import elementos as el

pytestmark = pytest.mark.usefixtures("vigas_sem_trecho_rigido")    # D-1078: barra da viga no nó do pilar


def _sem_laje(vigas=()):
    proj, ed, cob, _laje = _caso(plastifica=False, vigas=vigas)
    cob.lajes.clear()
    return proj, ed, cob


def test_viga_inclinada_saindo_pelo_lado_vizinho():
    """P1 20 (X) × 40 (Y), VD a φ = atan(2,5/4) ≈ 32,0°: d_t = mín(0,20/cos φ; 0,40/sen φ) = 0,20/cos φ;
    d_n = mín(0,40/cos φ; 0,20/sen φ) = 0,20/sen φ (a corda sai pelo lado vizinho, como o P13 do GREFOR)."""
    proj, ed, cob = _sem_laje()
    cob.vigas.append(el.Viga("VD", b=0.20, h=0.50, pontos=[(0.0, 0.0), (4.0, 2.5)]))
    for lc in ed.pilares[0].lances:
        lc.b, lc.h = 0.20, 0.40
    s = _gerar(proj, ed, cob)
    assert not any(d.codigo == "K3-G7-INCLINADA" for d in s.diagnosticos)
    (v,) = [v for v in s.vinculos if v.origem[0].elemento_id == ed.pilares[0].id]
    k = _molas(s, v)
    phi = math.atan2(2.5, 4.0)
    c, s_ = math.cos(phi), math.sin(phi)
    d_t, d_n = 0.20 / c, 0.20 / s_
    assert d_t < 0.40 / s_ and d_n < 0.40 / c                      # as menores cordas, conferidas
    k_t = 4 * ECS * (d_t * d_n ** 3 / 12) / 3.0 / 4
    k_n = 4 * ECS * (1.0 * 0.20) * d_t ** 3 / 12 / 3.0 / 4             # Leqv = mín(1,0·0,20; d_n) = 0,20
    assert k[("RX", "RX")] == pytest.approx(k_t * c * c + k_n * s_ * s_, rel=1e-9)
    assert k[("RY", "RY")] == pytest.approx(k_t * s_ * s_ + k_n * c * c, rel=1e-9)
    assert k[("RX", "RY")] == pytest.approx((k_t - k_n) * c * s_, rel=1e-9)
    assert k[("UZ", "UZ")] == pytest.approx(ECS * 0.20 * 0.40 / 3.0, rel=1e-9)


def test_pilar_circular_corda_pelo_eixo_da_viga():
    """P1 circular Ø 0,40 em (0; 0); V1 em X com o eixo em y = 0,05: d_t = 2·√(0,20² − 0,05²) = 0,387298;
    d_n = 0,40. Torção 4·E·(d_t·d_n³/12)/3/4; flexão 4·E·0,20·d_t³/12/3/4. É a corda do círculo, a regra de `grelha_pilar_circular_poligono`
    = 0; a do polígono de 16 lados, de fábrica, tem os números do .GRE em `test_grelha_viga_passa_pilar_d1526` (D-4083)."""
    proj, ed, cob = _sem_laje()
    proj.criterios.append(Criterio("grelha_pilar_circular_poligono", 0.0, "edifício", ed.id))
    p1 = ed.pilares[0]
    p1.forma = "Circular"
    for lc in p1.lances:
        lc.b = lc.h = 0.40
    cob.vigas.append(el.Viga("V1", b=0.20, h=0.50, pontos=[(-0.5, 0.05), (4.0, 0.05)]))
    s = _gerar(proj, ed, cob)
    assert not any(d.codigo.startswith("K3-G7") for d in s.diagnosticos if d.elemento_id == p1.id)
    k = _molas(s, _vinculo(s, 0.0, 0.05, True))
    d_t, d_n = 2 * math.sqrt(0.20 ** 2 - 0.05 ** 2), 0.40
    assert d_t == pytest.approx(0.387298, abs=1e-6)
    assert k[("RX", "RX")] == pytest.approx(4 * ECS * (d_t * d_n ** 3 / 12) / 3.0 / 4, rel=1e-9)
    assert k[("RY", "RY")] == pytest.approx(4 * ECS * 0.20 * d_t ** 3 / 12 / 3.0 / 4, rel=1e-9)
    assert k[("UZ", "UZ")] == pytest.approx(ECS * math.pi * 0.20 ** 2 / 3.0, rel=1e-2)    # área do polígono


def test_sigma_pelo_pe_direito_com_a_hfun():
    """P1 20 × 40 com a altura da fundação de 0,40 m: o lance de baixo tem 3,40 m, a planta 3,00 m; a mola usa 3,00
    (no GREFOR.LST os pilares em sapata com HFUN têm a mola dos demais)."""
    proj, ed, cob, _laje = _caso(plastifica=False)
    p1 = ed.pilares[0]
    p1.altura_fundacao = 0.40
    for lc in p1.lances:
        lc.b, lc.h = 0.20, 0.40
    s = _gerar(proj, ed, cob)
    k1 = _molas(s, _vinculo(s, 0.0, 0.0, True))
    assert k1[("RX", "RX")] == pytest.approx(4 * ECS * (0.20 * 0.40 ** 3 / 12) / 3.0 / 4, rel=1e-9)
    assert k1[("RY", "RY")] == pytest.approx(4 * ECS * (1.0 * 0.20) * 0.20 ** 3 / 12 / 3.0 / 4, rel=1e-9)


def test_pilar_vinculado_no_solo_em_planta_elevada():
    """T.1b3 (D-794 item 4, GREFOR.LST: P19 19 × 30 nascendo no solo numa planta de pé-direito 1,60, KRX 287,63 e
    KRY 717,09 tf·m dão Σ = 1/1,60, sem o lance de cima): o lance fictício abaixo é o pé-direito da planta.
    Caso: Fundação (0), Térreo (3,0), Cobertura (6,0); PX 20 (X) × 40 (Y) vinculado no solo no Térreo até a Cobertura;
    VX em X pelo PX no Térreo: Σ = 1/3,0; giro em torno da viga 4·E·(0,20·0,40³/12)/3/4; flexão 4·E·0,20·0,20³/12/3/4."""
    from test_grelha_pavimento import _pilar

    from estructo.modelo import Edificio, Pavimento, Projeto
    ed = Edificio("Subsolo", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                        Pavimento("Térreo", 3.0, 3.0, "Térreo"),
                                                        Pavimento("Cobertura", 6.0, 3.0, "Cobertura")])
    proj = Projeto(edificios=[ed])
    fund, ter, cob = ed.pavimentos
    for i, x in enumerate((0.0, 4.0), start=1):
        _pilar(ed, f"P{i}", x, 0.0, fund, cob)
    px = _pilar(ed, "PX", 2.0, 0.0, ter, cob, b=0.20, h=0.40)
    px.nasce_em = el.APOIOS_PILAR[0]
    ter.vigas.append(el.Viga("VX", b=0.20, h=0.50, pontos=[(0.0, 0.0), (4.0, 0.0)]))
    s = _gerar(proj, ed, ter)
    assert not any(d.codigo == "K3-G7-SEM-LANCE" for d in s.diagnosticos)
    v = next(v for v in s.vinculos if v.origem[0].elemento_id == px.id)
    k = _molas(s, v)
    assert k[("RX", "RX")] == pytest.approx(4 * ECS * (0.20 * 0.40 ** 3 / 12) / 3.0 / 4, rel=1e-9)
    assert k[("RY", "RY")] == pytest.approx(4 * ECS * 0.20 * 0.20 ** 3 / 12 / 3.0 / 4, rel=1e-9)


def test_p13_do_grefor_refeito_em_geometria_sintetica():
    """Revisão do T.1b2: o apoio da V208 no P13 como o GREFOR.LST do 02-TERREO o lista (pasta privada): pilar 19 (X) ×
    30 (Y), viga de bw 0,19 a Ang 146,56° (φ = 33,44° do lado de 0,19), pé-direito do piso inferior 1,80 e o pilar
    acabando na planta (o P206 nasce sobre ele, D-793): Σ = 1/1,80; E = 0,2684·10⁷ tf/m², REDMOL 4, LEPMOL 1.
    Listagem: Capo 0,228, Lapo 0,345, Leqv 0,19, KRX 0,11596·10⁴ e KRY 0,27867·10³ tf·m. Aqui o gerador dá os
    coeficientes por E; o teste os multiplica pelo E do TQS e desfaz o giro aos eixos globais
    (k_t + k_n = RX + RY; k_t − k_n = RXY/(cos·sen)). Tolerância 0,2 %: a listagem tem 5 algarismos e o ângulo, 0,01°."""
    from test_grelha_pavimento import _pilar

    from estructo.analitico import grelha
    from estructo.modelo import Edificio, Pavimento, Projeto
    ed = Edificio("G", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 1.8, "Fundação"),
                                                  Pavimento("Térreo", 1.8, 3.2, "Tipo")])
    proj = Projeto(edificios=[ed])
    fund, ter = ed.pavimentos
    phi = math.radians(180.0 - 146.56)
    x2, y2 = 4.0 * math.cos(phi), 4.0 * math.sin(phi)
    p13 = _pilar(ed, "P13", 0.0, 0.0, fund, fund, b=0.19, h=0.30)
    _pilar(ed, "P2", x2, y2, fund, fund, b=0.19, h=0.30)
    ter.vigas.append(el.Viga("V208", b=0.19, h=0.50, pontos=[(0.0, 0.0), (x2, y2)]))
    s = grelha.gerar(proj, ed, ter.id)
    (v,) = [v for v in s.vinculos if v.origem[0].elemento_id == p13.id]
    k = {(a, b): c * 0.2684e7 for a, b, c in v.mola_regra.coeficientes}
    c, s_ = math.cos(phi), math.sin(phi)
    soma, dif = k[("RX", "RX")] + k[("RY", "RY")], k[("RX", "RY")] / (c * s_)
    k_t, k_n = (soma + dif) / 2, (soma - dif) / 2
    assert k_t == pytest.approx(0.11596e4, rel=2e-3)          # KRX (giro em torno da viga)
    assert k_n == pytest.approx(0.27867e3, rel=2e-3)          # KRY (flexão)


def test_pilar_circular_com_o_eixo_fora_do_circulo_nao_apoia():
    """Revisão do T.1b2, trocada pela TR.3 (D-1433): Ø 0,40 e o eixo da V1 em y = 0,21 (fora do círculo; só a largura
    da viga, 0,20/2 = 0,10, encosta no pilar na ponta). Antes: apoio G7 sem fórmula, e o solver bloqueava a grelha. O
    TQS não dá apoio a essa viga (GREFOR.LST da OBRA-9: só a viga que corta o círculo do P26 aparece; a do eixo 2,2 cm
    fora, não; no Superior, «apoio nulo»). Agora o pilar circular não apoia a viga, sem aviso de mola sem fórmula."""
    proj, ed, cob = _sem_laje()
    p1 = ed.pilares[0]
    p1.forma = "Circular"
    for lc in p1.lances:
        lc.b = lc.h = 0.40
    cob.vigas.append(el.Viga("V1", b=0.20, h=0.50, pontos=[(0.0, 0.21), (4.0, 0.21)]))
    s = _gerar(proj, ed, cob)
    assert not any(d.codigo == "K3-G7-CIRCULAR-FORA" for d in s.diagnosticos)
    assert not any(v.origem[0].elemento_id == p1.id for v in s.vinculos)
