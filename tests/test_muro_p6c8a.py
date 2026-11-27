"""P.6c8a: estabilidade do muro lançado no modelo pelo motor do MuroCalc.

Oráculo [C] à mão do MuroCalc (trecho T1 do exemplo do app, `tests/test_muro_motor_estabilidade_verif.py` e
`..._tensoes.py`, refeito aqui com o muro do modelo): H = 3,0; t = 0,20; h = 0,30; B = 2,0; a = 0,30; γc = 25;
aterro γ = 18, φ' = 30°, c' = 0, q = 10 kPa, sem água e com drenagem eficaz (opção explícita, D-279); φ' da base
= 30°; σadm = 200 kPa; sem solo à frente.
- Forças verticais: base 2·0,3·25 = 15 (x = 1,0); fuste 0,2·2,7·25 = 13,5 (x = 0,4); solo sobre o talão
  1,5·2,7·18 = 72,9 (x = 1,25): ΣV = 101,4; M_estab = 15 + 5,4 + 91,125 = 111,525 kN·m/m.
- Empuxo (Rankine, Ka = 1/3) no plano x = B de 3,0 m: solo ½·(1/3)·18·9 = 27 a 1,0 m; sobrecarga (1/3)·10·3 = 10
  a 1,5 m: ΣEh = 37; M_tomb = 27 + 15 = 42.
- FS tombamento = 111,525/42 = 2,655 ≥ 2,0; FS deslizamento = 101,4·tg(20°)/37 = 0,997 < 1,5 (não atende).
- Tensões: com a sobrecarga (15 kN/m em x = 1,25): N = 116,4; e = 1 − 88,275/116,4 = 0,241624;
  σmáx = 58,2·(1 + 6·0,241624/2) = 100,3875 ≤ 200; e/B pior sem a sobrecarga: (1 − 69,525/101,4)/2 = 0,157175.
Sem drenagem (desmarcada no muro; padrão com drenagem, D-279): o aterro satura (NA = h_solo = 3,0); oráculo [C] do MuroCalc
(`test_na_no_topo_com_subpressao`), γsat = 20, γw = 10: V = 109,5; M_estab = 121,65; ΣEh = 70; M_tomb = 75;
subpressão U = 30 em x = 4/3 (M_U = 40); FS_tomb = min(121,65/115; 81,65/75) = 1,057826;
FS_desl = (109,5 − 30)·tg 20°/70 = 0,413366.
NA: cota do fundo da base = cota do piso (0) − DFS (0) − H (3) = −3,0; NA na cota −1,5 vira 1,5 m acima do fundo.
"""
import math

import pytest

from estructo.fundacoes.muros import estabilidade as es
from estructo.modelo import Edificio, Pavimento
from estructo.modelo import muros as mu
from estructo.modelo.empuxo import Empuxo


def _caso(gama_sat=None, **muro):
    ed = Edificio("M", pavimentos=[Pavimento("Térreo", 0.0, 3.0, "Térreo")])
    ed.empuxo = Empuxo(gama=18.0, gama_sat=gama_sat, phi=math.radians(30.0), coesao=0.0, delta=math.radians(20.0),
                       sobrecarga=10.0)
    # o cálculo isolado do P.6c8 (o muro integrado, padrão do campo, vai pelo modelo global desde o P.6c9b)
    dados = dict(tensao_admissivel=200.0, atrito_base=math.radians(30.0), integrado=False) | muro
    m = mu.Muro("M1", pontos=[(0.0, 0.0), (10.0, 0.0)], **dados)
    ed.pavimentos[0].muros.append(m)
    return ed, m


def test_t1_do_murocalc():
    ed, m = _caso()
    r = es.verificar_muro(ed, m, drenagem_eficaz=True)
    assert r.erro is None and len(r.etapas) == 1 and r.hipoteses[0] == es.COM_DRENAGEM
    tomb, desl, exc, ten = r.etapas[0].checks
    assert tomb["valor"] == pytest.approx(111.525 / 42.0, rel=1e-9) and tomb["estado"] == es.ATENDE
    assert desl["valor"] == pytest.approx(101.4 * math.tan(math.radians(20.0)) / 37.0, rel=1e-9)
    assert desl["estado"] == es.NAO_ATENDE and r.estado == es.NAO_ATENDE
    assert exc["valor"] == pytest.approx((1 - 69.525 / 101.4) / 2, rel=1e-9)
    eq = 1.0 - (111.525 + 18.75 - 42.0) / 116.4
    assert ten["valor"] == pytest.approx(116.4 / 2.0 * (1.0 + 6.0 * eq / 2.0), rel=1e-9)
    assert (tomb["limite"], desl["limite"], ten["limite"]) == (2.0, 1.5, 200.0)


def test_criterios_mudam_os_limites():
    """FS ao tombamento 3,0 nos critérios: 2,655 deixa de atender; e/B máximo 0,15: 0,157 deixa de atender."""
    from estructo.modelo import Criterio, Projeto
    ed, m = _caso()
    pr = Projeto(edificios=[ed], criterios=[Criterio("muros_fs_tombamento", 3.0), Criterio("muros_e_max", 0.15)])
    tomb, _d, exc, _t = es.verificar_muro(ed, m, pr, drenagem_eficaz=True).etapas[0].checks
    assert (tomb["limite"], tomb["estado"]) == (3.0, es.NAO_ATENDE)
    assert (exc["limite"], exc["estado"]) == (0.15, es.NAO_ATENDE)


def test_na_e_alturas_da_etapa():
    """NA na cota −1,5 → 1,5 m acima do fundo; NA acima do aterro → no topo do aterro (3,0); abaixo do fundo, sem água.
    A etapa com 1,2 m de aterro: h_solo = 0,3 + 1,2 = 1,5."""
    ed, m = _caso()
    (et,) = mu.etapas_efetivas(ed, m)
    et.nivel_agua = -1.5
    s = es.trecho_do_muro(ed, m, et)
    assert s["soil"]["water_level"] == pytest.approx(1.5) and s["soil"]["h_soil"] == pytest.approx(3.0)
    et.nivel_agua = 5.0
    assert es.trecho_do_muro(ed, m, et)["soil"]["water_level"] == pytest.approx(3.0)
    et.nivel_agua = -4.0
    assert es.trecho_do_muro(ed, m, et)["soil"]["water_level"] is None
    et.altura_aterro = 1.2
    assert es.trecho_do_muro(ed, m, et)["soil"]["h_soil"] == pytest.approx(1.5)


def test_uma_verificacao_por_etapa():
    ed, m = _caso(etapas=[mu.EtapaMuro("Antes da laje", travado_pela_laje=False, altura_aterro=1.2, sobrecarga=0.0),
                          mu.EtapaMuro("Obra pronta", altura_aterro=2.7, sobrecarga=10.0)])
    r = es.verificar_muro(ed, m, drenagem_eficaz=True)
    assert [e.etapa for e in r.etapas] == ["Antes da laje", "Obra pronta"]
    assert r.etapas[0].trecho["soil"]["h_soil"] == pytest.approx(1.5) and r.etapas[0].trecho["soil"]["q"] == 0.0
    assert r.etapas[1].checks[0]["valor"] == pytest.approx(111.525 / 42.0, rel=1e-9)


def test_sem_dados_do_solo_de_fundacao():
    ed, m = _caso()
    m.atrito_base = None
    r = es.verificar_muro(ed, m)
    assert r.erro and "φ'" in r.erro and r.estado == es.NAO_VERIFICADO


def test_divisa_e_seção_invalida():
    """L-EXT exige a + t_base = B (regra do app): com a = 0,30 e B = 2,0 sai erro, sem exceção."""
    ed, m = _caso(tipologia="L-EXT")
    assert "L-EXT" in es.verificar_muro(ed, m).erro
    m.ponta = 1.80
    r = es.verificar_muro(ed, m)
    assert r.erro is None and r.etapas[0].trecho["typology"] == "L-EXT"


def test_sem_drenagem_satura_o_aterro():
    """D-279: com a drenagem desmarcada no muro o NA vai à superfície do aterro (oráculo no docstring)."""
    ed, m = _caso(gama_sat=20.0, drenagem_eficaz=False)
    r = es.verificar_muro(ed, m)
    assert r.erro is None and r.hipoteses[0] == es.SEM_DRENAGEM
    s = r.etapas[0].trecho
    assert not (s["drainage"]["back_drain"]["enabled"] or s["drainage"]["weep_holes"]["enabled"]
                or s["drainage"]["bottom_drain"]["enabled"])
    tomb, desl, _e, _t = r.etapas[0].checks
    assert tomb["valor"] == pytest.approx(1.057826, rel=1e-6) and tomb["estado"] == es.NAO_ATENDE
    assert desl["valor"] == pytest.approx((109.5 - 30.0) * math.tan(math.radians(20.0)) / 70.0, rel=1e-9)


def test_phi_da_base_entra_no_deslizamento():
    """[C] φ' da base = 36°: tg(2/3·36°) = tg 24°; FS_desl = 101,4·tg 24°/37 = 1,2202 (com drenagem eficaz)."""
    ed, m = _caso(atrito_base=math.radians(36.0))
    _t, desl, _e, _s = es.verificar_muro(ed, m, drenagem_eficaz=True).etapas[0].checks
    assert desl["valor"] == pytest.approx(101.4 * math.tan(math.radians(24.0)) / 37.0, rel=1e-9)
    assert desl["valor"] == pytest.approx(1.2202, abs=1e-4)
