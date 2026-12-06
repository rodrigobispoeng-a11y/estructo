"""FR.6: regras do procedimento França 9452 sobre o modelo de dois banzos dos furos em vigas (D-1067 mantém o modelo;
hipóteses e padrões na D-1241).

Oráculos à mão (NBR 6118:2023; fywd = 500/1,15 = 434,78 MPa = 43,478 kN/cm², 17.4.2.2; fcd = 2,5/1,4 = 1,7857 kN/cm²;
αv2 = 1 − 25/250 = 0,9):

A) `furos.dimensionar` puro, banzo de cima sem altura para estribo: bw = 20, h = 50, a = 30, hs = 12, hi = 23, c = 2,5,
   φt = 5, φℓ = 10 (rec = 2,5 + 0,5 + 0,5 = 3,5 cm), Md = +5000 kN·cm (traciona embaixo), Vd = 40 kN, altura interna
   mínima 8 cm:
   - hs − 2c = 7 < 8: o banzo de cima não leva estribo; hi − 2c = 18 ≥ 8 leva. V_inf = 40, V_sup = 0;
   - Mb,inf = 40·30/2 = 600 kN·cm; z = 50 − 6 − 11,5 = 32,5 cm; N = 5000/32,5 = 153,846 kN;
     zt = 23 − 2·3,5 = 16 cm; camada = 153,846/2 + 600/16 = 114,423 kN; As = 2·114,423/43,478 = 5,2635 cm²;
   - banzo de baixo tracionado (Vc = 0), d = 23 − 3,5 = 19,5: Asw = 40/(0,9·19,5·43,478)·100 = 5,2424 cm²/m
     (> mínima 0,2·2,565/500·20·100 = 2,052 cm²/m); VRd2 = 0,27·0,9·1,7857·20·19,5 = 169,23 kN;
   - sem a regra (mínimo 0): repartição por h³, V_sup = 40·1728/(1728 + 12167) = 4,9744 kN.
B) os dois banzos sem altura (h = 40, hs = hi = 10, 10 − 5 = 5 < 8): aviso para rever o furo e a seção não atende.
C) viga do V.6c4b2 (biapoiada de 5 m, 20 × 50, c = 2,5, φt 5, φℓ 12,5, q = 20; furo 30 × 25 com topo a 12 cm, hs = 12,
   hi = 13): 12 − 5 = 7 < 8 → sem estribo em cima, Vd = 23 kN todo embaixo; d = 13 − (2,5 + 0,5 + 0,625) = 9,375;
   Asw = 23/(0,9·9,375·43,478)·100 = 6,2697 cm²/m; o detalhe não tem estribo no banzo de cima.
D) contagem pela largura (furo 30 × 15 do V.6c4b2): a + 2c = 35 > 26 → mínimo 1 estribo por banzo; Asw calculado do
   banzo de baixo 2,118 cm²/m × 0,30 m = 0,635 cm² ≥ 0,4 → ⌈0,635/(2·0,19635)⌉ = 2; o de cima não precisa de
   estribo pela cortante (Asw calc = 0 < 0,4, dispensa) → 1.
E) ancoragem 50φ: φ10 embaixo → 50·1,0 = 50 cm (múltiplo de 5, ≥ 40; ℓb,nec = 38); φ8 em cima → 40 cm, mas o ℓb,nec
   da má aderência é 44 cm (V.6c4b2) e vale o maior: 44.
F) bw = 40 > 35: suspensão de 4 ramos, Asw,susp = 0,529 cm² → ⌈0,529/(4·0,19635)⌉ = 1 posição de cada lado, 2
   estribos entrelaçados por posição → 4 peças; largura de cada um (D-406) ⌈(35 − 0,5)·2/3 + 0,5⌉ = 24 cm.
"""
from __future__ import annotations

from dataclasses import replace

import pytest

from estructo import criterios as cr
from estructo.vigas import armacao as am
from estructo.vigas import dimensionamento as dm
from estructo.vigas import furos as fur
from estructo.vigas.entrada import FuroNaViga
from estructo.vigas.esforcos import DIGITADO, EsforcoViga

from tests.test_vigas_v6_armacao import _biapoiada, _par, _viga

FURO = FuroNaViga("F1", 1.5, 0.30, 0.15, 0.175)
FURO_BAIXO_EM_CIMA = FuroNaViga("F1", 1.5, 0.30, 0.25, 0.12)


def _res(furo=FURO, b=0.20, **par):
    v = replace(_viga([0.0, 5.0]), furos=(furo,), b=b)
    return dm.dimensionar_viga(v, EsforcoViga("V1", DIGITADO, (_biapoiada(20.0, 5.0),)), _par(**par))


def _dim(h_min: float, hs=12.0, hi=23.0, h=50.0):
    return fur.dimensionar("F", hs, hi, 30.0, h, 20.0, 2.5, 25.0, 500.0, 500.0, 5000.0, 40.0, 5.0, 10.0,
                           h_estribo_min=h_min)


@pytest.mark.norma("NBR 6118", "17.4.2.2")
def test_banzo_sem_altura_passa_a_cortante_ao_outro():
    a = _dim(8.0)
    assert (a.estribo_sup, a.estribo_inf) == (False, True)
    assert (a.v_sup, a.v_inf) == (0.0, pytest.approx(40.0))
    assert a.mb_inf == pytest.approx(600.0)
    assert a.as_tracionado == pytest.approx(5.2635, abs=1e-3)
    assert a.asw_inf == pytest.approx(5.2424, abs=1e-3)
    assert a.asw_inf_calc == pytest.approx(5.2424, abs=1e-3)
    assert (a.asw_sup, a.asw_sup_calc) == (0.0, 0.0)
    assert a.vrd2_inf == pytest.approx(169.23, abs=0.01)
    assert a.ok


def test_regra_desligada_reparte_pela_rigidez():
    a = _dim(0.0)
    assert (a.estribo_sup, a.estribo_inf) == (True, True)
    assert a.v_sup == pytest.approx(4.9744, abs=1e-3)


def test_nenhum_banzo_comporta_estribo_pede_rever():
    a = _dim(8.0, hs=10.0, hi=10.0, h=40.0)
    assert (a.estribo_sup, a.estribo_inf) == (False, False)
    assert not a.ok
    assert any("nenhum banzo comporta estribo" in x for x in a.avisos)


def test_viga_com_banzo_de_cima_baixo():
    res = _res(FURO_BAIXO_EM_CIMA)
    vf = res.furos[0]
    a = vf.armadura
    assert not vf.dispensa and a is not None
    assert (a.estribo_sup, a.estribo_inf, a.v_sup) == (False, True, 0.0)
    assert a.v_inf == pytest.approx(a.vd)
    assert a.vd == pytest.approx(23.0)
    assert a.asw_inf == pytest.approx(6.2697, abs=1e-3)
    (fa,) = am.armar_viga(res).furos
    assert fa.peca("sup", "estribo") is None
    assert fa.peca("inf", "estribo") is not None
    ok, linhas = fur.relatorio(vf)
    assert any("Banzo de cima sem altura para estribo" in x for x in linhas)
    # com o critério em 0 a regra desliga: os dois banzos com estribo, como antes
    a0 = _res(FURO_BAIXO_EM_CIMA, furo_estribo_banzo_min=0.0).furos[0].armadura
    assert (a0.estribo_sup, a0.estribo_inf) == (True, True) and a0.v_sup > 0


def test_furo_grande_pela_quarta_parte_da_altura():
    vf = _res().furos[0]
    assert vf.grande                         # 30 > 50/4
    assert "furo grande" in fur.relatorio(vf)[1][0]


def test_estribos_dos_banzos_pela_largura_do_furo():
    res = _res()
    padrao = am.armar_viga(res).furos[0]
    assert (padrao.peca("sup", "estribo").qtd, padrao.peca("inf", "estribo").qtd) == (3, 3)    # D-416, igual
    fa = am.armar_viga(res, am.ParametrosArmacao(estribos_banzo_pela_largura=True)).furos[0]
    a = res.furos[0].armadura
    assert a.asw_inf_calc == pytest.approx(2.118, abs=1e-3) and a.asw_sup_calc == 0.0
    assert (fa.peca("sup", "estribo").qtd, fa.peca("inf", "estribo").qtd) == (1, 2)


def test_ancoragem_50phi_nunca_abaixo_do_lb_nec():
    res = _res()
    fa = am.armar_viga(res, am.ParametrosArmacao(ancoragem_furo_50phi=True)).furos[0]
    assert fa.peca("inf", "barra").ancoragem == 50
    assert fa.peca("sup", "barra").ancoragem == 44
    assert fa.peca("inf", "barra").comprimento == 30 + 2 * 50


def test_suspensao_de_quatro_ramos_em_viga_larga():
    res = _res(b=0.40)
    s = am.armar_viga(res).furos[0].peca("suspensao", "estribo")
    assert (s.ramos, s.qtd, s.por_posicao, s.b) == (4, 4, 2, 24)
    s2 = am.armar_viga(res, am.ParametrosArmacao(suspensao_quatro_ramos_bw=0.0)).furos[0].peca("suspensao", "estribo")
    assert (s2.ramos, s2.qtd, s2.b) == (2, 4, 35.0)        # ⌈0,529/0,3927⌉ = 2 por lado, largura toda
    # bw = 20 ≤ 35: 2 ramos como antes
    assert am.armar_viga(_res()).furos[0].peca("suspensao", "estribo").ramos == 2


def test_criterios_do_furo_no_catalogo():
    padroes = {k: cr.POR_CHAVE[k].padrao for k in (
        "vigas_furo_estribo_banzo_min", "vigas_furo_estribos_banzo_modo", "vigas_furo_dispensa_asw_banzo",
        "vigas_furo_suspensao_quatro_ramos_bw", "vigas_furo_ancoragem_50phi")}
    assert padroes == {"vigas_furo_estribo_banzo_min": 0.08, "vigas_furo_estribos_banzo_modo": "Espaçamento máximo",
                       "vigas_furo_dispensa_asw_banzo": 0.4, "vigas_furo_suspensao_quatro_ramos_bw": 0.35,
                       "vigas_furo_ancoragem_50phi": False}
    assert dm.ParametrosViga(fck=25.0).furo_estribo_banzo_min == 0.08
    p = am.ParametrosArmacao()
    assert (p.estribo_banzo_furo_min, p.suspensao_quatro_ramos_bw, p.estribos_banzo_pela_largura,
            p.ancoragem_furo_50phi) == (8.0, 35.0, False, False)


def test_armacao_segue_o_dimensionamento_do_furo():
    """Revisão FR.6 (1ª rodada): com o critério do banzo em 0 no dimensionamento, o banzo de cima tem cortante e Asw;
    a armação feita com os parâmetros padrão (8 cm, como na protensão e na VPRO) não pode tirar o estribo dele."""
    res = _res(FURO_BAIXO_EM_CIMA, furo_estribo_banzo_min=0.0)
    a = res.furos[0].armadura
    assert a.estribo_sup and a.v_sup > 0 and a.asw_sup > 0
    fa = am.armar_viga(res).furos[0]
    assert fa.peca("sup", "estribo") is not None


def test_suspensao_de_quatro_ramos_na_vista_3d():
    """4 ramos: 1 posição por lado com 2 estribos de 24 cm, um encostado em cada face (c = 2,5; bw = 40)."""
    from estructo.colisao import viga_3d as v3
    res = _res(b=0.40)
    arm = am.armar_viga(res)
    m = arm.marca(arm.furos[0].peca("suspensao", "estribo"))
    ps = [p for p in v3.modelo(res, arm)["pecas"] if p["marca"] == m]
    assert len(ps) == 4
    xs = sorted({round(p["pontos"][0][0], 3) for p in ps})
    assert len(xs) == 2                                    # uma posição de cada lado do furo
    larguras = sorted((round(p["pontos"][0][1], 3), round(p["pontos"][1][1], 3)) for p in ps)
    assert larguras[0] == (pytest.approx(2.75), pytest.approx(26.25))      # c + φt/2 a c + 24 − φt/2
    assert larguras[-1] == (pytest.approx(13.75), pytest.approx(37.25))    # bw − c − 24 + φt/2 a bw − c − φt/2
