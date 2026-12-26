"""D-2451 (VI.11d3c, 22/12/2026): o empuxo de terra fica fora das ações horizontais da 2ª ordem global, como no TQS.

Medido no EST-OP-CARGAS-16B (TQS V25/V26, 21/12/2026): o PORALF conta só o vento no CHor e no M1 (215,9 tf e
7230 tf·m no caso simples a 90°, com 470 tf de empuxo no mesmo sentido) e a transferência às vigas (PRJ-0005.TEV)
multiplica só os casos de vento pelo MultH = 0,95·FAVt; o FAVt a 90° (1,175) passa do γz do caso simples (1,165) e o
de 270° cai nele (obs. D), o que só o deslocamento do empuxo, no ΔM das verticais, explica (o prédio é simétrico em y).
Antes, o Estructo tomava o empuxo (só horizontal) como horizontal: sem FAVt (combinação com outra horizontal), M1 com
o empuxo, γz 1,157 a 90° e ≤ 1,1 a 270° (fator 1), e o empuxo × 0,95·γz.

Oráculo à mão no pilar em balanço de `test_estabilidade_favt` (L = 3 m, EI): no topo, Permanente P = 400 kN com
M = −5 kN·m, Vento 0° F = 10 kN em +X e Empuxo H em X (±5 kN). Deslocamentos (Timoshenko e Gere): u = F·L³/(3·EI),
u_M = M·L²/(2·EI).
- Caso simples: o mesmo de sempre (o empuxo não entra: M1 = F·L, M2 = P·u_F).
- Combinação 1,4·Permanente + 1,4·Empuxo + 0,84·Vento: ψ = 0,6; M1c = ψ·F·L (sem o empuxo); M2c = P·(ψ·u_F + 0,75·u_M
  + 0,75·u_H) (o empuxo é permanente: fração 0,75 do deslocamento das verticais, hipótese da D-2451);
  FAVt = máx(γz do caso; 1/(1 − (1,4/1,1)·M2c/M1c)). Com H = −5 o deslocamento do empuxo alivia e fica o γz do caso.
- O vento sai × máx(1; 0,95·FAVt) e o empuxo fica com 1,4.
"""
from dataclasses import replace

import pytest
from test_estabilidade_favt import EI, G, L, _a_mao, _modelo

from estructo.analitico import combinacoes as cm
from estructo.analitico import contrato as ct
from estructo.analitico import desaprumo as dp
from estructo.analitico import estabilidade as es
from estructo.fundacoes.blocos import cargas as cb

pytestmark = pytest.mark.usefixtures("segunda_ordem_modulo_norma_antes_d2600")          # D-2600

COMB = cm.CombinacaoAnalise("ELU1", cb.ELU, (("Permanente", 1.4), ("Empuxo", 1.4), ("Vento 0°", 0.84)))


def _com_empuxo(H, nome="Empuxo", origem=()):
    s, _r = _modelo(M=-5.0)
    topo = max(s.nos, key=lambda n: n.z).id
    s = ct.com_hash(replace(
        s, casos=s.casos + (ct.CasoAnalise(nome, "ELU_vertical", "teste", tipo=cb.PERMANENTE),),
        cargas_nodais=s.cargas_nodais + (ct.CargaNodal("H", nome, topo, (H, 0.0, 0.0), (0.0, 0.0, 0.0), origem),)))
    return s, cm.resolver_casos(s)


FRACAO_D2451 = {"Empuxo": 0.75}      # a hipótese da D-2451, em que se fez a conta à mão; o padrão é 1 desde a D-2458


def _favt(s, r):
    def f(c):
        x = es.favt_da_combinacao(s, r, c, 1.4, FRACAO_D2451)
        return None if x is None else (x[7], tuple(x[8]))
    return f


@pytest.mark.norma("NBR 6118", "15.7.2")
@pytest.mark.parametrize("H", [5.0, -5.0])
def test_empuxo_fora_do_m1_e_da_majoracao(H):
    s, r = _com_empuxo(H)
    assert dp.horizontais(s, [k.id for k in s.casos]) == {"Vento 0°"}
    assert dp.empuxos(s, [k.id for k in s.casos]) == {"Empuxo"}
    u_f, u_m, gz_caso, m1c, _m2c, _favt0, _gz = _a_mao(400.0, -5.0, 10.0)
    u_h = H * L ** 3 / (3 * EI)
    m2c = 400.0 * (0.6 * u_f + 0.75 * u_m + 0.75 * u_h)
    favt = max(gz_caso, 1 / (1 - G * m2c / m1c))
    x = es.favt_da_combinacao(s, r, COMB, 1.4, FRACAO_D2451)
    assert x is not None                                   # antes: None (o empuxo era «outra horizontal»)
    gk = x[5]
    assert gk.m1 == pytest.approx(m1c, rel=1e-9)           # só o vento no M1
    assert gk.delta_m == pytest.approx(m2c, rel=1e-9)
    assert x[7] == pytest.approx(favt, rel=1e-9)
    if H < 0:
        assert x[7] == pytest.approx(gz_caso, rel=1e-12)    # alivia: fica o γz do caso simples (obs. D do PORALF)
    else:
        # u_F = 0,0095267, u_M = −0,0023817, u_H = 0,0047634 m; M2c = 400·0,0075020 = 3,0008; M1c = 18;
        # 1,27273·3,0008/18 = 0,21218 → 1/0,78782 = 1,2693 (> 1,1928, o γz do caso)
        assert x[7] > gz_caso and x[7] == pytest.approx(1.2693, abs=2e-4)
    [_g], mapa = dp.segunda_ordem_global(s, r, [COMB], 1.1, favt=_favt(s, r))
    comb, valor = mapa["ELU1"]
    assert valor == pytest.approx(favt, rel=1e-9) and favt <= 1.3
    p = dict(comb.parcelas)
    assert p["Vento 0°"] == pytest.approx(0.84 * max(1.0, 0.95 * favt), rel=1e-12)
    assert p["Empuxo"] == 1.4 and p["Permanente"] == 1.4


@pytest.mark.norma("NBR 6118", "15.5.3")
def test_gama_z_de_calculo_sem_o_empuxo_no_m1():
    s, r = _com_empuxo(5.0)
    u_f, u_m, *_ = _a_mao(400.0, -5.0, 10.0)
    u_h = 5.0 * L ** 3 / (3 * EI)
    g = dp.gama_z(s, r, COMB)
    assert g.m1 == pytest.approx(0.84 * 10.0 * L, rel=1e-9)
    assert g.delta_m == pytest.approx(1.4 * 400.0 * (0.84 * u_f + 1.4 * u_m + 1.4 * u_h), rel=1e-9)


def test_caso_de_empuxo_pela_origem_da_carga():
    """«Empuxo 2», «Empuxo 3»… (casos independentes da carga de empuxo solta): pela origem das cargas."""
    org = (ct.OrigemAnalitica("C1", 0, "carga", None, 0, 1, "empuxo"),)
    s, _r = _com_empuxo(5.0, "Empuxo 2", org)
    assert dp.empuxos(s, [k.id for k in s.casos]) == {"Empuxo 2"}
    assert dp.horizontais(s, [k.id for k in s.casos]) == {"Vento 0°"}
    s2, _r = _com_empuxo(5.0, "Frenagem")                    # outro caso só horizontal continua horizontal
    assert dp.horizontais(s2, [k.id for k in s2.casos]) == {"Vento 0°", "Frenagem"}


@pytest.mark.norma("NBR 6118", "15.5.3")
@pytest.mark.parametrize("nome,origem", [("Empuxo", ()),
                                         ("Empuxo 2", (ct.OrigemAnalitica("C1", 0, "carga", None, 0, 1, "empuxo"),))])
def test_deslocamento_do_empuxo_entra_inteiro_no_favt(nome, origem):
    """D-2458: com H = +2 kN, u_H = 2·27/(3·EI) = 0,00190534 m; M2c = 400·(0,6·0,0095267 − 0,75·0,0023817 + 0,00190534)
    = 2,33403 kN·m; M1c = 18; 1,27273·2,33403/18 = 0,165031; FAVt = 1/0,834969 = 1,19765 (> 1,1928, o γz do caso)."""
    s, r = _com_empuxo(2.0, nome, origem)
    comb = cm.CombinacaoAnalise("ELU1", cb.ELU, (("Permanente", 1.4), (nome, 1.4), ("Vento 0°", 0.84)))
    x = es.favt_da_combinacao(s, r, comb, 1.4)
    assert x[5].m1 == pytest.approx(18.0, rel=1e-9)
    assert x[5].delta_m == pytest.approx(2.33403, rel=1e-4)
    assert x[7] == pytest.approx(1.19765, abs=1e-4)


def test_fracao_do_empuxo_reproduz_o_poralf_do_tqs():
    """Oráculo do TQS (PORALF do EST-OP-CARGAS-16B, tf·m, 22/12/2026): vento a 90° e 270° com M2 = 805,60 no caso
    simples (M1 = 7230,2). O que passa do vento na combinação é o mesmo com ψ = 1 e 0,6 e troca de sinal com o vento:
    só o deslocamento de um caso permanente explica. O empuxo inteiro dá 406,22 kN·m no pórtico do Estructo; com 0,75,
    304,7 (31,1 tf·m), fora das quatro leituras."""
    alem = [847.66 - 805.60, 525.33 - 0.6 * 805.60, 805.60 - 763.53, 0.6 * 805.60 - 441.39]
    inteiro = 406.22 / 9.80665
    fr = es.FRACOES_PADRAO["Empuxo"]
    assert fr == 1.0
    assert all(fr * inteiro == pytest.approx(v, rel=0.02) for v in alem)
