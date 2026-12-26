"""P.6h8d: armação da longarina e quantitativo dos tirantes (pedido do Eng. Rodrigo, 28/11/2026).

Caso C12 (`tests.test_cortina_p6h8._caso_com_lajes`): trecho de 6,00 m, estacas D 0,60 a s = 0,60 m, linhas a 2,00 e
5,00 m (s_t 2,50 m, livre 8,00 m, bulbo 6,00 m, A_s 804 mm², furo 0,15 m), C30, CA-50, γc 1,4, γs 1,15; longarina
padrão do motor b = D = 0,60 m, h = 0,60 m, c = 0,06 m (CA3D.3, D-782, decisão do Eng. Rodrigo de 11/12/2026: o
maior entre o da viga, 0,05 m, e o que afasta o estribo da espiral da estaca, `longarina.cobrimento_junto_da_espiral`;
até 11/12/2026 era 0,05). Oráculos à mão abaixo; os esforços (P_d, Md, Vd)
são os do motor, conferidos com o texto da verificação dele.
"""
import math

import pytest

from estructo.fundacoes.cortinas import dimensionamento as dc
from estructo.fundacoes.cortinas import longarina as lg

from tests.test_cortina_p6h8 import _caso_com_lajes


@pytest.fixture(scope="module")
def c12():
    proj, ed, c = _caso_com_lajes()
    r = dc.dimensionar_cortina(ed, c, proj)
    assert r.erro is None
    return r.trechos[0], r.projeto_app["segments"][0], r


def test_longarina_da_linha_2_a_mao(c12):
    t, seg, r = c12
    arms = lg.armaduras(t, seg)
    assert [a.linha for a in arms] == [1, 2]
    a = arms[1]
    # os esforços são os da verificação do motor («P_d = 370,5 kN … Md = 45,6 kN·m», «VSd = 370,9 kN»)
    vs = {x["verificacao"]: x for x in t.analise["estrutura"]["checks"]}
    assert a.Md == pytest.approx(vs["Longarina da linha 2: flexão horizontal"]["valor"], rel=1e-12)
    assert a.Vd == pytest.approx(vs["Longarina da linha 2: cortante"]["valor"], rel=1e-12)
    # flexão (17.2.2, bloco retangular 0,85·fcd·0,8x): seção girada bw = h = 0,60, d = 0,60 − 0,06 − 0,02 = 0,52
    fcd, fyd, bw, d = 30e3 / 1.4, 500e3 / 1.15, 0.60, 0.52
    y = d - math.sqrt(d * d - 2 * a.Md / (0.85 * fcd * bw))
    assert a.d == pytest.approx(d) and a.As_nec == pytest.approx(a.Md / (fyd * (d - y / 2)), rel=1e-9)
    assert a.As_nec * 1e4 == pytest.approx(2.03, abs=0.01)
    # As,mín por face (17.3.5.2.1, Tab. 17.3, C30: 0,150 %): 0,0015·0,60·0,60 = 5,40 cm² > 2,00: o mínimo governa;
    # 7 ø10 = 5,50 cm² (ø12,5: 5 = 6,14; ø16: 4 = 8,04 pelo espaçamento ≤ 20 cm nos 45,4 cm entre as de canto)
    assert a.As_min * 1e4 == pytest.approx(5.40)
    assert (a.n_face, a.phi) == (7, 10.0) and a.As_face * 1e4 == pytest.approx(5.4978, abs=1e-4)
    # cortante (17.4.1.1.1): ρsw,mín = 0,2·fctm/fywk, fctm = 0,3·30^(2/3) = 2,896 MPa; bw = 0,60:
    # (Asw/s)mín = 0,2·2,896/500·0,60 = 6,95 cm²/m > 4,91 necessários; ø8 2 ramos = 1,005 cm² → s ≤ 14,46
    # → 14 cm (ø6,3 daria 8 cm < 10 cm); 0,6d = 31,2 cm → 30 cm não governa
    # necessários (17.4.2.2, modelo I, Vc = 0,6·fctd·bw·d, fctd = 0,7·fctm/γc): VSd/(0,9·d·fywd) − 0,6·fctd·bw/(0,9·fywd)
    # = 370,95/(0,9·0,52·434 783) − 0,6·1 448,3·0,60/(0,9·434 783) = 18,230 − 13,324 = 4,906 cm²/m
    assert a.Asw_min * 1e4 == pytest.approx(0.2 * 0.3 * 30 ** (2 / 3) / 500 * 0.60 * 1e4, rel=1e-9)
    fywd, fctd = 500e3 / 1.15, 0.7 * 0.3 * 30 ** (2 / 3) / 1.4 * 1e3
    assert a.Asw_nec == pytest.approx(a.Vd / (0.9 * d * fywd) - 0.6 * fctd * bw / (0.9 * fywd), rel=1e-6)
    assert a.Asw_nec * 1e4 == pytest.approx(4.91, abs=0.01)
    assert (a.phi_t, a.s) == (8.0, 0.14)
    # estribos de cobrimento a cobrimento: ⌊(6,00 − 0,12)/0,14⌋ + 1 = 43
    assert a.n_estribos == 43


def test_quantitativo_dos_tirantes_a_mao(c12):
    """n = menor inteiro com L/n ≤ s_t: ⌈6,00/2,50⌉ = 3, a 2,00 m; comprimento = 3·(8,00 + 6,00) = 42,00 m; aço
    3·804 mm²·14,00 m·7850 kg/m³ = 265,08 kg (NBR 6118:2026, 8.3.2)."""
    t, seg, _r = c12
    q = lg.quantitativo_tirantes(t, seg)
    assert [(x.linha, x.n, x.espacamento, x.comprimento, x.carater) for x in q] == [
        (1, 3, 2.0, 42.0, "provisoria"), (2, 3, 2.0, 42.0, "permanente")]
    assert q[0].massa == pytest.approx(3 * 804e-6 * 14.0 * 7850.0)
    assert q[0].perfuracao == 42.0 and q[0].diametro_furo == 0.15


def test_massa_do_aco_da_longarina(c12):
    """14 ø10 de 5,88 m: 14·0,7854 cm²·5,88 m·7850 = 50,75 kg; 43 estribos ø8 de 2·(0,48 + 0,48) + 2·0,08 = 2,08 m:
    43·0,5027 cm²·2,08·7850 = 35,29 kg; total 86,04 kg (c = 0,06, D-782)."""
    t, seg, _r = c12
    a = lg.armaduras(t, seg)[1]
    assert a.massa_aco == pytest.approx(14 * math.pi * 0.01 ** 2 / 4 * 5.88 * 7850 + 43 * math.pi * 0.008 ** 2 / 4 * 2.08 * 7850)
    assert a.massa_aco == pytest.approx(86.04, abs=0.01)


def test_longarina_pelo_detalhador_de_vigas(c12):
    """Uma longarina por linha, como viga do detalhador: da face da 1ª à da 11ª estaca, 10·0,60 + 0,60 = 6,60 m, as
    estacas como apoios; 2 + 2 barras de canto e 2·(7 − 2) = 10 de face; ø8 c/14: ⌊6,50/0,14⌋ + 1 = 47 estribos."""
    from estructo.aplicacoes import cortina_desenho as cd
    from estructo.vigas import armacao as am
    t, seg, r = c12
    proj, ed, c = _caso_com_lajes()
    d = cd.dados_do_trecho(c, t, seg, 0.0)
    assert [x["linha"] for x in d["longarinas"]] == [1, 2]
    res, arm = cd.longarina(d, d["longarinas"][1], "CE1")
    ent = res.entrada
    assert ent.comprimento == pytest.approx(6.60) and len(ent.apoios) == 11
    assert (ent.apoios[0].s0, ent.apoios[0].s1) == pytest.approx((0.0, 0.60))
    assert (ent.apoios[-1].s0, ent.apoios[-1].s1) == pytest.approx((6.0, 6.60))
    assert sorted((b.face, b.qtd, b.phi) for b in arm.barras) == sorted(
        [(am.SUPERIOR, 2, 10.0), (am.INFERIOR, 2, 10.0), (am.PELE, 10, 10.0)])
    e = arm.estribos[0]
    assert (e.qtd, e.phi, e.ramos, e.s) == (47, 8.0, 2, pytest.approx(14.0))
    docs = cd.documentos(d, "CE1")
    assert [doc.aplicacao["parte"] for doc in docs] == ["estaca", "viga", "longarina", "longarina"]
