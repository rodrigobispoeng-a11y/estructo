"""V.6c4b2: a armadura de pele para no furo e o reforço repõe a área cortada (D-2701).

Oráculo à mão (biapoiada de 6 m, pilares de 20 cm, 20 × 80, C25, c = 2,5 cm, φt 5; pele φ8, A1 = 0,5027 cm²):
- pele (17.3.5.2.3): 0,10 % · 20 · 80 = 1,60 cm² por face → ⌈1,60/0,5027⌉ = 4 φ8 por face (3 bastam ao espaçamento de
  20 cm); alturas, entre as camadas (c + φt = 3 cm): 3 + 74·i/5 = 17,8; 32,6; 47,4; 62,2 cm;
- furo de 40 × 20 cm no meio (s = 3,0 m), topo a 30 cm: de 30 a 50 cm da face de baixo. Ficam a menos de c + φ/2 = 2,9 cm
  do furo os níveis de 27,1 a 52,9: 32,6 e 47,4. Os de 17,8 e 62,2 passam inteiros;
- os níveis cortados param a c das bordas: em 3,0 − 0,20 − 0,025 = 2,775 e 3,225 m;
- área cortada: 2 níveis × 2 faces × 0,5027 = 2,011 cm², metade (1,005) em cada banzo, somada à do modelo de dois banzos.
"""
from __future__ import annotations

import math
from dataclasses import replace

import pytest

from estructo.vigas import armacao as am
from estructo.vigas import dimensionamento as dm
from estructo.vigas.entrada import FuroNaViga
from estructo.vigas.esforcos import DIGITADO, EsforcoViga

from tests.test_vigas_v6_armacao import _biapoiada, _par, _viga

A8 = math.pi * 0.8 ** 2 / 4
FURO = FuroNaViga("F1", 3.0, 0.40, 0.20, 0.30)


def _caso(*furos, q=20.0):
    v = replace(_viga([0.0, 6.0], h=0.80), furos=tuple(furos))
    res = dm.dimensionar_viga(v, EsforcoViga("V1", DIGITADO, (_biapoiada(q, 6.0),)), _par())
    return res, am.armar_viga(res)


def _pele(arm):
    return sorted((b for b in arm.barras if b.face == am.PELE), key=lambda b: (b.s0, b.s1))


def test_sem_furo_a_pele_nao_muda():
    _res, arm = _caso()
    [b] = _pele(arm)
    assert b.qtd == 8 and b.alturas == ()
    assert am.alturas_da_pele(b, 80.0, 3.0) == pytest.approx([17.8, 32.6, 47.4, 62.2])


def test_niveis_do_furo_param_a_c_das_bordas():
    _res, arm = _caso(FURO)
    [inteira] = [b for b in _pele(arm) if b.s0 < 2.0 and b.s1 > 4.0]
    cortadas = [b for b in _pele(arm) if b is not inteira]
    assert inteira.qtd == 4 and inteira.alturas == pytest.approx((17.8, 62.2))
    assert [b.qtd for b in cortadas] == [4, 4]
    assert all(b.alturas == pytest.approx((32.6, 47.4)) for b in cortadas)
    assert cortadas[0].s1 == pytest.approx(2.775) and cortadas[1].s0 == pytest.approx(3.225)
    # os dois pedaços são iguais (o furo está no meio) e dividem a posição; a inteira tem a dela
    assert arm.marca(cortadas[0]) == arm.marca(cortadas[1]) != arm.marca(inteira)
    [p] = [p for p in arm.posicoes() if p.marca == arm.marca(cortadas[0])]
    assert p.quantidade * p.grupos == 8 and p.comprimento_cm == cortadas[0].comprimento


def test_reforco_repoe_a_area_cortada():
    res, arm = _caso(FURO)
    [f] = arm.furos
    as_long = am.conferir_furos(res, arm, am.ParametrosArmacao()).furos[0].armadura.as_long
    for papel, minimo in (("sup", 2 * A8), ("inf", 2 * A8 + as_long)):
        b = f.peca(papel, "barra")
        assert b.qtd * math.pi * (b.phi / 10) ** 2 / 4 >= minimo - 1e-9


def test_furo_longe_dos_niveis_nao_corta():
    """Tubo ø8 com o eixo a 40 cm: de 36 a 44; com c + φ/2, de 33,1 a 46,9: entre os níveis 32,6 e 47,4."""
    _res, arm = _caso(FuroNaViga("F1", 3.0, 0.08, 0.08, 0.36, circular=True))
    assert len(_pele(arm)) == 1 and _pele(arm)[0].alturas == pytest.approx((17.8, 32.6, 47.4, 62.2))


def test_pedaco_curto_ao_lado_do_furo_nao_sai():
    """Pele de 0,00 a 1,00 e furo de 0,15 a 0,35: o pedaço da esquerda teria 12,5 cm (< 20) e não sai."""
    v = replace(_viga([0.0, 6.0], h=0.80), furos=(FuroNaViga("F1", 0.25, 0.20, 0.20, 0.30),))
    b = am.BarraViga(am.PELE, 8, 8.0, 0.0, 1.0, 0.0, 0.0, "pele", papel=am.PELE)
    novas, cortada = am.interromper_pele([b], v, 2.5, 5.0)
    assert [(round(x.s0, 3), round(x.s1, 3), x.qtd) for x in novas] == [(0.0, 1.0, 4), (0.375, 1.0, 4)]
    assert cortada["F1"] == pytest.approx(4 * A8)


def test_dois_furos_no_mesmo_nivel_e_idempotente():
    f2 = FuroNaViga("F2", 1.5, 0.40, 0.20, 0.30)
    _res, arm = _caso(FURO, f2)
    pecas = [b for b in _pele(arm) if b.alturas == pytest.approx((32.6, 47.4))]
    assert [(round(b.s0, 3), round(b.s1, 3)) for b in pecas][1:] == [(1.725, 2.775), (3.225, round(pecas[-1].s1, 3))]
    de_novo, cortada = am.interromper_pele(arm.barras, _res.entrada, 2.5, 5.0)
    assert de_novo == arm.barras and cortada == {}


def test_nenhuma_pele_do_3d_passa_pelo_furo():
    from estructo.colisao import viga_3d
    res, arm = _caso(FURO)
    m = viga_3d.modelo(res, arm)
    peles = [p for p in m["pecas"] if ":pele:" in str(p["id"])]
    assert len(peles) == 4 + 8
    for p in peles:
        (xa, _y, z), (xb, _y2, _z2) = p["pontos"][0], p["pontos"][-1]
        x0 = m["origem_s"]                     # o zero do 3D é a ponta da viga
        assert not (30.0 < z < 50.0 and xa + x0 < 320.0 and xb + x0 > 280.0)


def test_filas_da_pele_no_desenho():
    """Duas filas (níveis inteiros e cortados), uma só tracejada «costela», e a quantidade «2x2» em cada chamada."""
    from estructo.aplicacoes import viga_desenho as vd
    from estructo.desenho import saida_folha as sf
    res, arm = _caso(FURO)
    msp = sf.dxf_da_vista(vd.documento(res, arm)).modelspace()
    textos = [e.dxf.text for e in msp.query("TEXT")]
    assert textos.count("(costela)") == 3 and textos.count("2x2") == 3
    v = vd._Viga(res, arm)
    v.rebatidas()
    ys = {round(y, 6) for b, y, _c in v._pontas if b.face == am.PELE}
    assert len(ys) == 2 and len(v._sem_tracejada) == 2


def test_armadura_lateral_do_editor_reposta_e_com_os_niveis_do_editor():
    """20 × 90, furo 40 × 20 com o topo a 30 (de 40 a 60 cm do fundo); lateral φ12,5 a cada 9 cm: zona = 45 − 3 − 2 = 40,
    ⌊40/9 + 0,5⌋ = 4 para cada lado do CG: 45 ± 4,5; 13,5; 22,5; 31,5. A c + φ/2 = 3,125 do furo (36,9 a 63,1) caem 40,5;
    49,5 e 58,5: 3 níveis × 2 faces × 1,227 = 7,363 cm², 3,68 em cada banzo."""
    from estructo.vigas import juncao
    v = replace(_viga([0.0, 6.0], h=0.90), furos=(FURO,))
    res = dm.dimensionar_viga(v, EsforcoViga("V1", DIGITADO, (_biapoiada(20.0, 6.0),)), _par())
    par = am.ParametrosArmacao()
    arm = juncao._armadura_lateral(am.armar_viga(res, par), res, 0.2, 5.8, 12.5, 9.0, 9.0, False, False)
    res2 = am.refazer_furos(res, arm, par)
    aqui = [b for b in _pele(arm) if b.phi == 12.5]
    [inteira] = [b for b in aqui if b.s1 - b.s0 > 5.0]
    assert inteira.alturas == pytest.approx((13.5, 22.5, 31.5, 67.5, 76.5))
    assert [b.alturas for b in aqui if b is not inteira] == [pytest.approx((40.5, 49.5, 58.5))] * 2
    assert arm.pele_cortada["F1"] == pytest.approx(7.363, abs=2e-3)
    [f] = arm.furos
    for papel in ("sup", "inf"):
        b = f.peca(papel, "barra")
        assert b.qtd * math.pi * (b.phi / 10) ** 2 / 4 >= 3.68
    assert res2.furos[0].armadura is not None


def test_barra_duplicada_que_tira_a_dispensa_refaz_o_reforco():
    """20 × 50, tubo 12 × 10 com o fundo a 8,5 cm. As de q = 20 kN/m (Md = 62,5 kN·m, As ≈ 3,3 cm² → 3 φ12,5) numa camada:
    8,5 − 4,25 = 4,25 ≥ c. Triplicada, 9 barras com 3 por camada: lado de dentro da 3ª a 10,75 cm no máximo, mais que
    8,5 − 2,5: não dispensa, e o reforço tem de cobrir As,long do modelo de dois banzos."""
    from estructo.vigas import juncao
    v = replace(_viga([0.0, 5.0]), b=0.20, furos=(FuroNaViga("F1", 2.5, 0.12, 0.10, 0.315, circular=True),))
    res = dm.dimensionar_viga(v, EsforcoViga("V1", DIGITADO, (_biapoiada(20.0, 5.0),)), _par())
    par = am.ParametrosArmacao()
    arm = am.armar_viga(res, par)
    assert am.conferir_furos(res, arm, par).furos[0].dispensa
    for _ in range(2):
        arm = juncao.duplicar(arm, next(b for b in arm.barras if b.face == am.INFERIOR))
    res2 = am.refazer_furos(res, arm, par)
    [vf], [f] = res2.furos, arm.furos
    b = f.peca("inf", "barra")
    assert not vf.dispensa
    assert b.qtd * math.pi * (b.phi / 10) ** 2 / 4 >= vf.armadura.as_long > 1.01
    # refazer de novo não muda nada
    peca = arm.furos, [(e.s0, e.s1, e.qtd) for e in arm.estribos]
    am.refazer_furos(res2, arm, par)
    assert peca == (arm.furos, [(e.s0, e.s1, e.qtd) for e in arm.estribos])


@pytest.mark.parametrize("h_esq, h_dir", [(0.7, 1.0), (1.0, 0.7)])
def test_altura_variavel_a_pele_desenhada_nao_passa_no_furo(h_esq, h_dir):
    """Topo alinhado, furo 40 × 20 em s = 4,5 de 30 a 50 cm abaixo do topo: nenhuma pele, medida do topo na seção do meio
    dela (como a elevação e o 3D a desenham), fica entre 27,1 e 52,9 cm no trecho do furo."""
    v = replace(_viga([0.0, 6.0], h=max(h_esq, h_dir)), secoes=((-1.0, 0.2, h_esq), (3.2, 0.2, h_dir)),
                furos=(FuroNaViga("F1", 4.5, 0.40, 0.20, 0.30),))
    b = am.BarraViga(am.PELE, 8, 8.0, 0.0, 6.0, 0.0, 0.0, "pele", papel=am.PELE)
    novas, _ = am.interromper_pele([b], v, 2.5, 5.0)
    passam = [x for x in novas if x.s0 < 4.7 and x.s1 > 4.3]
    assert passam and len(novas) > len(passam)
    for x in passam:
        h_meio = 100 * (h_esq if (x.s0 + x.s1) / 2 < 3.2 else h_dir)
        assert all(not 27.11 < h_meio - y < 52.89 for y in x.alturas)
