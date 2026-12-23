"""P.12e2: calculadora de furo em viga, pelo mesmo motor das vigas do edifício (V.6c4).

Oráculo à mão: o do V.6c4b1 e do V.6c4b2 (`test_vigas_v6c4b1_furos_banzos`, `test_vigas_v6c4b2_furos_pecas`), refeito
aqui com os esforços digitados. Viga 20 × 50, C25, CA-50, c = 2,5 cm, φt 5, φ12,5; furo 30 × 15 cm com o topo a
17,5 cm (banzos de 17,5 cm); Md = 55,275 kN·m e Vd = 23 kN:
- z = 50 − 17,5 = 32,5 cm; N = 5527,5/32,5 = 170,08 kN; banzos iguais, 11,5 kN cada; Mb = 11,5·30/2 = 172,5 kN·cm;
- zt = 17,5 − 2·3,625 = 10,25 cm; As = 2·(170,08/2 + 172,5/10,25)/43,478 = 4,686 cm², 2,343 cm² por camada;
- σ = 170,08/350 + 6·172,5/(20·17,5²) = 0,6549 kN/cm² = 6,549 MPa ≤ 0,85·25/1,4 = 15,18 MPa;
- suspensão 23/43,478 = 0,529 cm² de cada lado; barras: 3 φ10 embaixo (38 cm além do furo, C = 106), 2 φ8 em cima
  (44 cm, C = 118); 3 estribos φ5 em cada banzo; 2 φ5 de suspensão de cada lado.
"""
from __future__ import annotations

import math
from dataclasses import replace

import pytest

from estructo.vigas import calculadora_furo as cf
from estructo.vigas import furos as fur

BASE = cf.DadosFuro(cobrimento=0.025, md_max=55.275, vd=23.0)


def test_dois_banzos_e_pecas_do_oraculo():
    r = cf.calcular(BASE)
    a = r.armadura
    assert not r.dispensa and r.ok
    assert (a.hs, a.hi, a.z) == pytest.approx((17.5, 17.5, 32.5))
    assert a.n == pytest.approx(170.08, abs=0.01)
    assert a.as_tracionado == pytest.approx(4.686, abs=0.002)
    assert a.sigma_comprimido == pytest.approx(6.549, abs=0.002) and a.sigma_lim == pytest.approx(15.18, abs=0.01)
    assert a.asw_suspensao == pytest.approx(0.529, abs=0.001)
    pecas = {(p.papel, p.tipo): (p.qtd, p.phi, p.comprimento) for p in r.reforco.pecas}
    assert pecas[("inf", "barra")] == (3, 10.0, 106) and pecas[("sup", "barra")] == (2, 8.0, 118)
    assert pecas[("sup", "estribo")][:2] == (3, 5.0) == pecas[("inf", "estribo")][:2]
    assert pecas[("suspensao", "estribo")][:2] == (4, 5.0)


def test_furo_pequeno_dispensa_e_cada_condicao_tira_a_dispensa():
    """13.2.5.1 em viga 20 × 50 (h/3 = 16,7 cm): tubo ø10 com o topo a 20 cm, a 1,00 m = 2h da face do apoio. Em cima e embaixo
    do furo sobram 20 cm ≥ máx(5; 2·2,5). Linha neutra com Md = 30 kN·m: d = 45,9 cm; βx pequeno, x ≈ 7 cm < 20 cm."""
    tubo = replace(BASE, circular=True, largura=0.10, topo=0.20, dist_apoio=1.0, md_max=30.0)
    r = cf.calcular(tubo)
    assert r.dispensa and r.ok and r.armadura is None and r.reforco is not None
    assert cf.calcular(replace(tubo, dist_furo=1.0)).dispensa
    casos = {"dist_apoio": 0.99, "dist_furo": 0.99, "largura": 0.13, "md_max": 0.0}
    for campo, valor in casos.items():
        assert not cf.calcular(replace(tubo, **{campo: valor})).dispensa, campo


def test_distancias_medidas_da_borda_do_furo():
    v = cf.calcular(replace(BASE, dist_apoio=0.80, dist_furo=0.65)).verificacao
    assert v.dist_apoio == pytest.approx(80.0) and v.dist_furo == pytest.approx(65.0)


def test_perto_da_face_nao_atende_nem_detalha():
    from estructo.aplicacoes import calculadoras_detalhe as cdet
    r = cf.calcular(replace(BASE, topo=0.04))            # 4 cm < máx(5; 5)
    assert not r.ok and r.reforco is None and "perto demais" in r.situacao
    with pytest.raises(cdet.SemDetalhe):
        cdet.documento_furo_viga(r)


def test_banzo_comprimido_nao_resiste():
    """Esforços × 3: σ = 3·6,549 = 19,65 MPa > 15,18 MPa."""
    r = cf.calcular(replace(BASE, md_max=3 * 55.275, vd=69.0))
    assert r.armadura.sigma_comprimido == pytest.approx(19.65, abs=0.01)
    assert not r.ok and r.reforco is None


def test_momento_que_muda_de_sinal_cobre_os_dois_lados():
    """+55,275 e −55,275 kN·m com os banzos iguais: a camada tracionada pede os mesmos 2,343 cm² em cima e embaixo; em
    cima a aderência é má (32,5 cm do fundo): 3 φ10, ℓb,nec = 37,46/0,7 = 53,5 → 54 cm, C = 30 + 108 = 138."""
    r = cf.calcular(replace(BASE, md_min=-55.275))
    assert r.verificacao.zona == fur.ALTERNA and r.oposto is not None and r.ok
    sup, inf = r.reforco.peca("sup", "barra"), r.reforco.peca("inf", "barra")
    assert (sup.qtd, sup.phi, sup.comprimento) == (3, 10.0, 138)
    assert (inf.qtd, inf.phi) == (3, 10.0) and inf.comprimento >= 106


def test_sinal_menor_tambem_reprova():
    """Furo de 15 cm com o topo a 25 cm: hs = 25, hi = 10, z = 32,5 cm. O banzo de baixo tem 10 − 2·2,5 = 5 cm < 8 cm por
    dentro: não leva estribo e a cortante vai toda para o de cima (FR.6a, D-1241), Mb = 23·15 = 345 kN·cm.
    M+ = 101 kN·m comprime o banzo de cima: σ = 310,77/500 + 6·345/(20·625) = 0,7871 kN/cm² (passa). M− = −100 kN·m,
    menor, comprime o de baixo: σ = 307,69/200 = 1,5385 kN/cm² = 15,385 MPa > 15,18 (não passa)."""
    r = cf.calcular(replace(BASE, topo=0.25, altura=0.15, md_max=101.0, md_min=-100.0))
    assert r.armadura.ok and r.armadura.sigma_comprimido == pytest.approx(7.871, abs=0.001)
    assert r.oposto.armadura.sigma_comprimido == pytest.approx(15.385, abs=0.001)
    assert not r.oposto.ok and not r.ok and r.reforco is None


def test_furo_pequeno_em_zona_alterna_nao_dispensa_o_outro_sinal():
    """ø10 no meio de 20 × 50, +90/−85 kN·m: cada sinal sozinho dispensaria (zona tracionada, ø ≤ 12,5 cm), mas a zona é
    alterna. Banzos de 20 cm, z = 30 cm, N = 85/0,30 = 283,3 kN: só a parcela direta na camada junto ao furo é
    283,3/43,48/2 = 3,26 cm² em cima (o construtivo 2 φ8 tem 1,0)."""
    r = cf.calcular(cf.DadosFuro(circular=True, largura=0.10, topo=0.20, dist_apoio=2.0, md_max=90.0, md_min=-85.0,
                                 vd=60.0))
    assert r.ok and not r.oposto.dispensa and r.oposto.armadura.n == pytest.approx(283.3, abs=0.1)
    sup = r.reforco.peca("sup", "barra")
    assert sup.qtd * math.pi * (sup.phi / 10) ** 2 / 4 >= 3.26


def test_criterio_de_ancoragem_50phi_vale_na_calculadora():
    r = cf.calcular(BASE, {"vigas_furo_ancoragem_50phi": True})
    assert r.reforco.peca("inf", "barra").ancoragem == 50        # 50 · 1,0 cm


@pytest.mark.parametrize("campo, valor, msg", [
    ("bw", 0.0, "largura da viga"), ("altura", 0.0, "altura do furo"), ("topo", 0.40, "sai da altura"),
    ("dist_apoio", -0.1, "negativas"), ("md_min", 5.0, "negativo ≤ 0")])
def test_dados_invalidos(campo, valor, msg):
    with pytest.raises(ValueError, match=msg):
        cf.calcular(replace(BASE, **{campo: valor}))


def test_detalhe_tem_o_furo_o_corte_e_as_pecas(tmp_path):
    import ezdxf

    from estructo.aplicacoes import calculadoras_detalhe as cdet
    from estructo.desenho import dxf_documento as dx
    doc = cdet.documento_furo_viga(cf.calcular(BASE))
    textos = {o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.texto}
    assert {"Furo F1", "Det. F1", "Corte F1", "C=106", "C=118"} <= textos
    dx.exportar(doc, str(tmp_path / "f.dxf"))
    assert len(ezdxf.readfile(tmp_path / "f.dxf").modelspace()) > 0


def test_corte_mostra_todas_as_barras_do_banzo():
    """4 ø10 embaixo e 2 ø8 em cima: seis bolinhas no «Corte F1», iguais entre os cantos (antes só as dos cantos)."""
    from estructo.aplicacoes import calculadoras_detalhe as cdet
    from estructo.aplicacoes import viga_desenho as vd
    r = cf.calcular(cf.DadosFuro())
    n = sum(p.qtd for p in r.reforco.pecas if p.tipo == "barra")
    circulos = [o for o in cdet.documento_furo_viga(r).objetos if o.nivel == vd.N_PONTOS
                and (o.anotacao is None or o.anotacao.tipo != "Hachura")]
    assert n == 6 and len(circulos) == n
