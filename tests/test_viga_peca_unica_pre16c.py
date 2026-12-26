"""PRE.16c (24/12/2026, D-2821): armadura da viga pré-moldada por peça.

Oráculo à mão. Peça 20 × 70 de 5,55 m, fck 40, cobrimento 2,5, carga de cálculo 40 kN/m em 5,55 m de vão:
M = 40 × 5,55²/8 = 154,01 kN·m; V = 111 kN.
"""
from dataclasses import replace

import pytest

from estructo.geometria import secoes_pecas as sp
from estructo.vigas import peca_unica as pv
from estructo.vigas.esforcos import ELU, DiagramaViga


def _uniforme(q, vao, ma=0.0, mb=0.0, n=20):
    xs = [vao * k / n for k in range(n + 1)]
    r = q * vao / 2 + (mb - ma) / vao
    return DiagramaViga("C1", ELU, tuple(xs), tuple(ma + r * x - q * x * x / 2 for x in xs), tuple(r - q * x for x in xs))


def _dados(secao=None, q=40.0, vao=5.55, dentes=((0.25, 0.35), (0.25, 0.35)), **outros):
    s = secao or pv.secao_da_peca(((0.0, 0.0), (0.2, 0.0), (0.2, 0.7), (0.0, 0.7)), "")
    elu = pv.biapoiados([_uniforme(q, vao)], 0.0, 0.0, vao)
    freq = pv.biapoiados([_uniforme(q / 1.8, vao)], 0.0, 0.0, vao)
    base = dict(larguras=((s.bw, s.bw), (s.bw, s.bw)), engrossada=(0.0, 0.0), elu=elu, freq=freq, vao=vao, peso=3.5, alca=1.11, fck=40.0, fck_saque=15.0, cobrimento=0.025)
    return pv.DadosViga(s, vao, dentes, **{**base, **outros})


def test_viga_continua_vira_biapoiada():
    """Momentos de −80 e −50 nos apoios: o biapoiado tem q·L²/8 no meio e q·L/2 nas pontas, seja qual for a continuidade."""
    (xs, ms, vs), = pv.biapoiados([_uniforme(40.0, 6.0, -80.0, -50.0)], 0.3, 0.0, 6.0)
    assert max(ms) == pytest.approx(40 * 36 / 8)
    assert (ms[0], ms[-1]) == pytest.approx((0.0, 0.0), abs=1e-9)
    assert (vs[0], vs[-1]) == pytest.approx((120.0, -120.0))
    assert xs[0] == pytest.approx(-0.3)
    assert pv.cortante_maximo([(xs, ms, vs)], 0.7, 1.7) == pytest.approx(120.0 - 40.0)


def test_retangular_com_dentes():
    """Bloco retangular: As ≈ 154,01/(0,95 × 0,66 × 43,48) = 5,65 cm² no mínimo teórico com z ≤ 0,95·d."""
    r = pv.armar(_dados())
    assert r.msd == pytest.approx(40 * 5.55 ** 2 / 8)
    assert r.mrd >= r.msd
    assert 5.6 <= r.baixo.area <= 7.5
    # conferência independente do MRd: As′ desprezada, z = d − 0,4·x
    d, fyd, fcd = r.d * 100, 50 / 1.15, 0.85 * 4.0 / 1.4
    x = r.baixo.area * fyd / (fcd * 20 * 0.8)
    assert r.mrd == pytest.approx(r.baixo.area * fyd * (d - 0.4 * x) / 100, rel=0.03)
    assert x <= 0.45 * d
    assert r.wk <= 0.3
    assert r.pele is not None and r.pele.s <= 20.0 and r.pele.area_adotada >= 0.001 * 20 * 70
    assert not r.mesas and not r.construtivas


def test_estribos_em_tres_faixas():
    """Trecho entre as suspensões: 5,55 − 2 × (0,25 + d/4); pontas de 20 %. Cortante no começo dele: 40 × (2,775 − s0)."""
    r = pv.armar(_dados())
    s0 = 0.25 + r.d / 4
    a, b, c = r.faixas
    assert (a.s0, c.s1) == pytest.approx((s0, 5.55 - s0))
    assert a.s1 - a.s0 == pytest.approx(0.2 * (5.55 - 2 * s0)) == pytest.approx(c.s1 - c.s0)
    assert a.vsd == pytest.approx(40 * (2.775 - s0), rel=1e-3)
    assert (a.quantidade, a.espacamento_cm) == (c.quantidade, c.espacamento_cm)
    fctd = 0.7 * 0.3 * 40 ** (2 / 3) / 1.4 / 10                             # kN/cm²
    vc = 0.6 * fctd * 20 * r.d * 100
    asw = max((a.vsd - vc) / (0.9 * r.d * 100 * 43.48), 0.2 * 0.3 * 40 ** (2 / 3) / 500 * 20) * 100
    assert a.asw == pytest.approx(asw, rel=1e-3)
    assert 2 * 0.19635 * 100 / a.espacamento_cm >= asw


def test_saque_manda_na_armadura_de_cima():
    """Peça pesada com as alças para dentro: q·a²/2 × 1,5 × 1,3 = 12 × 3²/2 × 1,95 = 105,3 kN·m em cima."""
    leve = pv.armar(_dados(q=10.0, vao=8.0))
    r = pv.armar(_dados(q=10.0, vao=8.0, peso=12.0, alca=3.0))
    assert r.m_saque[0] == pytest.approx(105.3)
    assert r.mrd_saque[0] >= 105.3 and r.cima.area > leve.cima.area


def test_secao_i_lida_do_contorno():
    s = pv.secao_da_peca(sp.contorno(sp.SecaoPeca("I"), 0.40, 0.80), "I")
    assert (s.b, s.h, s.bw) == pytest.approx((0.40, 0.80, 0.12))
    assert (s.h_cima, s.h_baixo, s.misula_cima, s.misula_baixo) == pytest.approx((0.10, 0.10, 0.05, 0.05))
    assert s.alma == pytest.approx((0.14, 0.26)) and s.cima == pytest.approx((0.0, 0.40)) == s.baixo
    t = pv.secao_da_peca(sp.contorno(sp.SecaoPeca("T"), 0.60, 0.60), "T")
    assert t.h_baixo == pytest.approx(0.60) and t.baixo == pytest.approx((0.24, 0.36))
    with pytest.raises(pv.PecaNaoCoberta):
        pv.secao_da_peca(sp.contorno(sp.SecaoPeca("Calha"), 0.50, 0.60), "Calha")


def test_secao_i_flexao_com_a_linha_neutra_na_alma():
    """I 40 × 80 com compressão até y = 0,20 m: mesa 0,040 + mísula (0,40 + 0,12)/2 × 0,05 = 0,013 + alma 0,12 × 0,05 = 0,006 m²."""
    s = pv.secao_da_peca(sp.contorno(sp.SecaoPeca("I"), 0.40, 0.80), "I")
    area, centro = pv._comprimido(s.contorno, s.h, True)(0.20)
    assert area == pytest.approx(0.059)
    trapezio = 0.10 + 0.05 / 3 * (0.40 + 2 * 0.12) / 0.52
    assert centro == pytest.approx((0.04 * 0.05 + 0.013 * trapezio + 0.006 * 0.175) / 0.059)


def test_secao_i_armada():
    s = pv.secao_da_peca(sp.contorno(sp.SecaoPeca("I"), 0.40, 0.80), "I")
    r = pv.armar(_dados(s, q=40.0, vao=8.0, dentes=(None, None), peso=4.15))
    assert {m.onde for m in r.mesas} == {"cima", "baixo"}
    assert r.baixo.n >= 4 and r.cima.n >= 4
    assert all(p.tirante.largura_cm <= 7 for p in r.pontas)
    assert max(b.prof for b in r.baixo.barras) / 100 <= s.h_baixo


def test_aba_que_recebe_a_laje():
    """L invertido 50 × 60, alma 12, aba 38 × 10: carga 40 × 1,2 = 48 kN/m; tirante e suspensão de 48/43,5 = 1,103 cm²/m."""
    s = pv.secao_da_peca(sp.contorno(sp.SecaoPeca("L invertido", hi=0.20), 0.30, 0.60), "L invertido")
    d = _dados(s, q=40.0, vao=6.0, dentes=(None, None))
    r = pv.aba_de_apoio(d)
    assert r.carga == pytest.approx(48.0) and r.suspensao == pytest.approx(48 / 43.5)
    a, util = 2 / 3 * 0.18 + 0.0275, 0.17
    assert (r.a, r.d) == pytest.approx((a, util))
    assert r.tirante == pytest.approx(max((0.1 + a / util + 0.165) * 48 / 43.5, 0.0015 * 2000))
    armada = pv.armar(d)
    m, = armada.mesas
    assert m.onde == "baixo" and pv.pt.area(m.phi) * 100 / m.espacamento_cm >= r.tirante
    forte, sem = _dados(s, q=60.0, vao=6.0, dentes=(None, None)), replace(s, forma="")
    com, livre = pv.armar(forte).faixas[0], pv.armar(replace(forte, secao=sem)).faixas[0]
    assert com.asw == pytest.approx(livre.asw + 2 * 72 / 43.5, rel=0.03)
    # por ramo: metade do cortante e, no do lado da aba, a suspensão inteira
    um_ramo = pv.pt.area(pv.armar(forte).estribo_mm) * 100 / com.espacamento_cm
    assert um_ramo >= livre.asw / 2 + 72 / 43.5 - 0.02


def test_nao_cabe():
    with pytest.raises(pv.PecaNaoAtende):
        pv.armar(_dados(q=400.0))
    with pytest.raises(pv.PecaNaoCoberta, match="curta"):
        pv.armar(_dados(q=40.0, vao=1.0))


def test_lacos_que_passam_da_parte_engrossada_cabem_na_alma():
    """I 40 × 80, alma 12, dente cheio de 40 × 40. Com a alma engrossada até 3 m, o estribo do trecho cheio passa a ø 6,3 e os laços
    têm 40 − 5 − 1,26 = 33,7 → 33 cm; só no dente
    (0,25 m), eles entram na alma: 12 − 5 − 2 × 0,63 (a suspensão) = 5,74 → 5 cm, e a biela é a dos 12 cm."""
    s = pv.secao_da_peca(sp.contorno(sp.SecaoPeca("I"), 0.40, 0.80), "I")
    base = dict(q=10.0, vao=8.0, dentes=((0.25, 0.40), (0.25, 0.40)), larguras=((0.40, 0.40), (0.40, 0.40)))
    cheia = pv.armar(_dados(s, engrossada=(3.0, 3.0), **base)).pontas[0]
    curta = pv.armar(_dados(s, engrossada=(0.25, 0.25), **base)).pontas[0]
    assert (cheia.tirante.largura_cm, curta.tirante.largura_cm, curta.costura.largura_cm) == (33, 5, 5)
    assert curta.larguras_dos_estribos == (0.40, 0.40) and curta.estribos.area >= 0.0015 * 40 * 40     # o dente inteiro
    assert curta.tau_wd == pytest.approx(curta.vd / (0.12 * curta.d) / 1000)
    with pytest.raises(pv.PecaNaoAtende, match="engrosse a alma"):
        pv.armar(_dados(s, engrossada=(0.25, 0.25), **{**base, "q": 50.0}))
    pv.armar(_dados(s, engrossada=(3.0, 3.0), **{**base, "q": 50.0}))


def test_torcao_da_laje_num_lado_da_aba_avisa():
    """L invertido, aba de 18 e alma 12: 40 kN/m a 6 + 12 = 18 cm do eixo da alma, em 6 m: 40 × 0,18 × 3 = 21,6 kN·m."""
    s = pv.secao_da_peca(sp.contorno(sp.SecaoPeca("L invertido", hi=0.20), 0.30, 0.60), "L invertido")
    r = pv.armar(_dados(s, q=40.0, vao=6.0, dentes=(None, None)))
    assert any("22 kN·m" in a and "num lado só da aba" in a and "maior que o TRd2" in a for a in r.avisos)
    assert not any("torção" in a for a in pv.armar(_dados()).avisos)


def test_alma_larga_pede_mais_ramos():
    """60 × 60 com V acima de 0,2·VRd2: ramos a até 0,6·d ≈ 33 cm; os 2 ramos ficariam a 54 cm."""
    s = pv.secao_da_peca(((0.0, 0.0), (0.6, 0.0), (0.6, 0.6), (0.0, 0.6)), "")
    with pytest.raises(pv.PecaNaoCoberta, match="mais de 2 ramos"):
        pv.armar(_dados(s, q=150.0, vao=8.0, dentes=(None, None)))


def test_estribos_junto_do_apoio_sem_recorte():
    """Os 20 cm da ponta levam pelo menos os estribos do cortante no eixo do apoio, V = 40 × 5,55/2 × 3 = 333 kN."""
    r = pv.armar(_dados(q=120.0, dentes=(None, None)))
    d = r.d * 100
    vc = 0.6 * 0.7 * 0.3 * 40 ** (2 / 3) / 1.4 / 10 * 20 * d
    asw = (333.0 - vc) / (0.9 * d * 43.48)                                  # cm²/cm
    assert r.pontas[0].estribos.area >= asw * 20 - 1e-6


def test_emendas_defasadas():
    """1491 cm com dobras de 12 e traspasse de 99: 1200 − 12 = 1188 e 1491 − 1188 + 99 = 402. As emendas ficam em 1089 a
    1188 e, na outra metade, em 303 a 402."""
    assert pv.pedacos(1176, 12, 99) == [1176]
    assert pv.pedacos(1491, 12, 99) == [1188, 402] and pv.pedacos(1250, 12, 99) == [999, 350]
    with pytest.raises(pv.PecaNaoCoberta, match="defasadas"):
        pv.pedacos(2280, 12, 99)


def test_trecho_engrossado_tem_estribo_da_largura_dele():
    """I 40 × 80 com a alma de 40 cm até 2 m: Asw,mín = 0,2 × 0,3 × 40^(2/3)/500 × 40 × 100 = 5,61 cm²/m; na alma, 1,68."""
    s = pv.secao_da_peca(sp.contorno(sp.SecaoPeca("I"), 0.40, 0.80), "I")
    r = pv.armar(_dados(s, q=10.0, vao=8.0, dentes=((0.25, 0.40), (0.25, 0.40)), larguras=((0.40, 0.40), (0.40, 0.40)),
                        engrossada=(2.0, 2.0)))
    assert [f.largura for f in r.faixas] == pytest.approx([0.40, 0.12, 0.12, 0.12, 0.40])
    assert (r.faixas[0].s1, r.faixas[-1].s0) == pytest.approx((2.0, 6.0))
    assert r.faixas[0].asw == pytest.approx(5.614, rel=2e-3)
    assert 2 * pv.pt.area(r.estribo_mm) * 100 / r.faixas[0].espacamento_cm >= 5.61


def test_torcao_do_portico_com_o_cortante():
    """20 × 70: TRd2 = 0,5 × 0,84 × 4,0/1,4 × (12 × 62) × 7,78 / 100 ≈ 69 kN·m; com T = 80 a biela não resiste, com 10 avisa."""
    with pytest.raises(pv.PecaNaoAtende, match="cortante com torção"):
        pv.armar(_dados(torcao=80.0))
    assert any("torção de cálculo de 10 kN·m" in a for a in pv.armar(_dados(torcao=10.0)).avisos)


def test_suspensao_do_dente_soma_a_da_aba():
    """L invertido 30 × 60 com dente de 15 × 40 e 35 kN/m em 6 m: V = 105, Vd = 126 kN → 2,90 cm²; a aba soma, no ramo do
    lado dela, 35 × 1,2 = 42 kN/m em d/4 → 2 × 42/43,5 × d/4."""
    s = pv.secao_da_peca(sp.contorno(sp.SecaoPeca("L invertido", hi=0.20), 0.30, 0.60), "L invertido")
    r = pv.armar(_dados(s, q=35.0, vao=6.0, dentes=((0.15, 0.40), (0.15, 0.40))))
    preciso = 126 / 43.5 + 2 * 42 / 43.5 * r.d / 4
    assert r.pontas[0].necessarias["suspensao"] == pytest.approx(preciso, rel=1e-3)
    assert r.pontas[0].suspensao.area >= preciso
