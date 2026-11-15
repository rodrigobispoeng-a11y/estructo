"""P.6c8c: β do aterro, solo à frente, passivo e drenagem no muro do modelo, levados ao motor do MuroCalc.

Oráculos [C] à mão do MuroCalc, refeitos com o T1 do `test_muro_p6c8a` (H = 3; B = 2; a = 0,3; t = 0,2; h_solo = 3;
γ = 18; φ' = 30°; q = 10; drenagem eficaz):
- β = 10° (`test_muro_motor_empuxo`, Rankine com terrapleno inclinado, Das cap. 7): plano virtual em x = B, H' = 3 +
  1,5·tg 10° = 3,264490 m; Ka = 0,349520; E = ½·18·H'²·Ka + 10·H'·Ka = 33,52318 + 11,41004 = 44,93322 kN/m;
  Eh = E·cos 10° = 44,25058 kN/m.
- passivo com solo à frente de 1,0 m (`test_muro_motor_estabilidade_verif.test_passivo_ligado`, Das cap. 8):
  Kp = tg²(45° + 15°) = 3; Pp = ½·18·1,0²·3 = 27 kN/m, reduzido por 2,0 (D-31 do app) = 13,5;
  FS_desl = (101,4·tg 20° + 13,5)/37 = 1,362340; o tombamento não muda (2,655357).
"""
import json
import math

import pytest

from estructo.fundacoes.muros import estabilidade as es
from estructo.fundacoes.muros.motor import estabilidade as me
from estructo.modelo import arquivo_provisorio as provisorio
from estructo.modelo import muros as mu

from test_muro_p6c1 import _com_muro, _erros
from tests.test_muro_p6c8a import _caso


def test_padroes_mantem_o_calculo_de_antes():
    m = mu.Muro()
    # D-279 (Eng. Rodrigo, 15/11/2026): drenagem eficaz é o padrão do escritório
    assert (m.inclinacao_aterro, m.solo_frente, m.passivo, m.drenagem_eficaz) == (0.0, 0.0, False, True)
    ed, m = _caso()
    s = es.trecho_do_muro(ed, m, mu.etapas_efetivas(ed, m)[0])
    assert (s["soil"]["beta"], s["soil"]["h_front"], s["soil"]["passive"]) == (0.0, 0.0, False)
    assert s["drainage"]["back_drain"]["enabled"]                         # D-279: drenagem eficaz por padrão
    m.drenagem_eficaz = False
    s = es.trecho_do_muro(ed, m, mu.etapas_efetivas(ed, m)[0])
    assert not s["drainage"]["back_drain"]["enabled"]


@pytest.mark.parametrize("campos, caminho", [
    (dict(inclinacao_aterro=-0.01), "inclinacao_aterro"),
    (dict(inclinacao_aterro=math.radians(50.0)), "inclinacao_aterro"),
    (dict(solo_frente=-0.01), "solo_frente"),
    (dict(solo_frente=50.0), "solo_frente"),                               # acima da altura do muro
    (dict(passivo=1), "passivo"),
    (dict(drenagem_eficaz="sim"), "drenagem_eficaz"),
])
def test_validacao(campos, caminho):
    proj, _ed, _tipo, _m = _com_muro(**campos)
    assert [p.caminho.rsplit(".", 1)[1] for p in _erros(proj)] == [caminho]


def test_limites_aceitos():
    proj, _ed, _tipo, m = _com_muro(inclinacao_aterro=math.radians(30.0), passivo=True, drenagem_eficaz=True)
    m.solo_frente = m.altura
    assert not _erros(proj)


def test_beta_maior_que_phi_e_recusado_no_calculo():
    """β ≤ φ' do aterro (a regra do app): β = 35° com φ' = 30° sai como erro do cálculo, sem exceção."""
    ed, m = _caso(inclinacao_aterro=math.radians(35.0))
    r = es.verificar_muro(ed, m)
    assert r.erro and "β" in r.erro


def test_beta_10_graus():
    ed, m = _caso(inclinacao_aterro=math.radians(10.0), drenagem_eficaz=True)
    s = es.trecho_do_muro(ed, m, mu.etapas_efetivas(ed, m)[0])
    assert s["soil"]["beta"] == pytest.approx(10.0)
    d = me.verificar_tombamento_deslizamento(s, phi_base=30.0)["deslizamento"]
    assert d["Eh"] == pytest.approx(44.93322 * math.cos(math.radians(10.0)), rel=1e-6)
    assert d["Eh"] == pytest.approx(44.25058, rel=1e-6)
    assert "β = 10,0°" in " ".join(es.verificar_muro(ed, m).hipoteses)


def test_passivo_do_solo_a_frente():
    ed, m = _caso(solo_frente=1.0, passivo=True, drenagem_eficaz=True)
    r = es.verificar_muro(ed, m)
    tomb, desl, _e, _t = r.etapas[0].checks
    assert desl["valor"] == pytest.approx((101.4 * math.tan(math.radians(20.0)) + 13.5) / 37.0, rel=1e-6)
    assert desl["valor"] == pytest.approx(1.362340, rel=1e-6)
    assert tomb["valor"] == pytest.approx(111.525 / 42.0, rel=1e-9)
    assert any("passivo" in h for h in r.hipoteses)
    m.passivo = False                                                       # sem passivo, o solo à frente não ajuda
    desl0 = es.verificar_muro(ed, m).etapas[0].checks[1]
    assert desl0["valor"] == pytest.approx(101.4 * math.tan(math.radians(20.0)) / 37.0, rel=1e-9)


def test_drenagem_do_muro_e_a_da_chamada():
    """O campo do muro vale quando a chamada não diz nada; a chamada sobrepõe."""
    ed, m = _caso(gama_sat=20.0, drenagem_eficaz=True)
    seco = es.verificar_muro(ed, m).etapas[0].checks[0]["valor"]
    assert seco == pytest.approx(111.525 / 42.0, rel=1e-9)
    assert es.verificar_muro(ed, m, drenagem_eficaz=False).etapas[0].checks[0]["valor"] == \
        pytest.approx(1.057826, rel=1e-6)
    from estructo.fundacoes.muros import dimensionamento as dm
    assert dm.dimensionar_muro(ed, m).hipoteses[0] == es.COM_DRENAGEM


def test_arquivo_ida_e_volta_e_antigo():
    proj, _ed, _tipo, m = _com_muro(inclinacao_aterro=math.radians(12.0), solo_frente=0.8, passivo=True,
                                    drenagem_eficaz=True)
    bruto = provisorio.para_dicionario(proj)
    lido = provisorio.de_dicionario(json.loads(json.dumps(bruto)))
    (m1,) = lido.edificios[0].pavimentos[1].muros
    assert m1 == m
    (de,) = bruto["projeto"]["edificios"]
    (dmu,) = [x for p in de["pavimentos"] for x in p.get("muros", [])]
    for c in ("inclinacao_aterro", "solo_frente", "passivo", "drenagem_eficaz"):
        del dmu[c]
    (m2,) = provisorio.de_dicionario(json.loads(json.dumps(bruto))).edificios[0].pavimentos[1].muros
    assert (m2.inclinacao_aterro, m2.solo_frente, m2.passivo, m2.drenagem_eficaz) == (0.0, 0.0, False, True)


pytest.importorskip("PySide6")
from tests.test_lancamento import janela_planta  # noqa: E402,F401  (fixture: Tipo do exemplo)


def test_painel_do_muro(janela_planta):
    from estructo.modelo import comandos as cmd
    from estructo_ui.janelas import elementos as jel
    janela, _planta, ed, tipo = janela_planta
    m1 = mu.Muro(nome="M1", pontos=[(30.0, 40.0), (40.0, 40.0)])
    assert janela._executar_dominio(cmd.criar(ed, m1, tipo.id))
    grupos = {p.chave: p.grupo for p in jel.DESCRICAO_MURO.propriedades}
    assert {c for c, g in grupos.items() if g == "Aterro, frente e drenagem"} == {
        "inclinacao_aterro", "solo_frente", "passivo", "drenagem_eficaz", "camadas"}   # + camadas (P.6c8c2)
    janela._ao_clicar_no_3d(m1.id, False)
    janela._aplicar_propriedades({"inclinacao_aterro": math.radians(10.0), "passivo": True, "drenagem_eficaz": True,
                                  "solo_frente": 0.5})
    m = tipo.muros[0]
    assert (m.inclinacao_aterro, m.passivo, m.drenagem_eficaz, m.solo_frente) == (math.radians(10.0), True, True, 0.5)


def test_passivo_usa_o_menor_phi():
    """[C] φ' da fundação 20° < φ' do aterro 30°: Kp = tg²(45° + 10°) = 2,039607; Pp = ½·18·1,0²·Kp = 18,356462,
    reduzido por 2,0 = 9,178231; atrito tg(2/3·20°) = tg 13,333°: FS_desl = (101,4·tg 13,333° + 9,178231)/37."""
    ed, m = _caso(solo_frente=1.0, passivo=True, drenagem_eficaz=True, atrito_base=math.radians(20.0))
    kp = math.tan(math.radians(55.0)) ** 2
    assert kp == pytest.approx(2.039607, abs=1e-6)
    desl = es.verificar_muro(ed, m).etapas[0].checks[1]
    pp = 0.5 * 18.0 * kp / 2.0
    assert desl["valor"] == pytest.approx((101.4 * math.tan(math.radians(40.0 / 3.0)) + pp) / 37.0, rel=1e-6)


def test_passivo_sem_solo_a_frente_avisa_nas_hipoteses():
    ed, m = _caso(passivo=True)
    assert any("passivo sem efeito" in h for h in es.verificar_muro(ed, m).hipoteses)
