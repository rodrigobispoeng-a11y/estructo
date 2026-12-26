"""VI.10b3f (D-1850): 2ª ordem global no ELU das vigas pelo pórtico (horizontais × 0,95·γz, NBR 6118:2023 15.7.2).

Oráculos à mão:
1. Fator (15.5.3 e 15.7.2): γz ≤ 1,1 → 1; γz = 1,2 → 0,95 × 1,2 = 1,14; γz = 1,477 → 0,95 × 1,477 = 1,40315, sem
   corte em 1,3 e com aviso (o TQS transfere assim: «MultH» do PORALF = 0,95·FAVt, também acima de 1,3).
2. Pilar em balanço de `test_estabilidade_favt` (I = 0,60·0,20³/12, E do pórtico, redutor 0,8; Timoshenko e Gere,
   Mechanics of Materials: u = F·L³/(3EI) e u = M·L²/(2EI)): combinação 1,4·Permanente + 0,84·Vento 0°.
   γz de cálculo = 1/(1 − ΔMd/M1d), M1d = 0,84·F·L, ΔMd = 1,4·P·(0,84·u_F + 1,4·u_M).
   P = 200 kN, M = 5 kN·m, F = 10 kN: u_F = 0,0095267 m, u_M = 0,0023817 m; M1d = 25,2; ΔMd = 280·(0,0080024 +
   0,0033344) = 3,1743; γz = 1/(1 − 0,12597) = 1,14412 → fator 0,95·γz = 1,08691.
3. Superposição: o diagrama da viga na combinação majorada = Σ γf·(diagrama do caso), com o horizontal × fator.
"""
from dataclasses import replace

import pytest

from estructo.analitico import combinacoes as cm
from estructo.fundacoes.blocos import cargas as cb
from estructo.vigas import processamento as pv
from estructo.vigas import segunda_ordem as so

# AT.3 (D-2242): oráculos com o desaprumo no pórtico (padrão de antes da troca ao TQS)
pytestmark = pytest.mark.usefixtures("padroes_antes_da_d2240", "segunda_ordem_modulo_norma_antes_d2600")


@pytest.mark.norma("NBR 6118", "15.7.2")
def test_fator_pelo_gama_z():
    assert so.fator(1.05) == (1.0, None)
    assert so.fator(1.10) == (1.0, None)
    f, aviso = so.fator(1.2)
    assert f == pytest.approx(1.14, abs=1e-12) and aviso is None
    f, aviso = so.fator(1.477)                 # acima de 1,3: o TQS não corta (MultH 1,403 no PORALF)
    assert f == pytest.approx(1.40315, abs=1e-12) and "1,3" in aviso.replace("1.3", "1,3")
    f, aviso = so.fator(None)
    assert f == 1.0 and "não aplicável" in aviso
    assert so.fator(1.2, limite_nos_fixos=1.25) == (1.0, None)       # critério gama_z_nos_fixos


@pytest.mark.norma("NBR 6118", "15.7.2")
def test_fatores_do_pilar_em_balanco_a_mao():
    from test_estabilidade_favt import COMB, EI, L, _modelo
    P, M, F = 200.0, 5.0, 10.0
    s, r = _modelo(P=P, M=M, F=F)
    u_f, u_m = F * L ** 3 / (3 * EI), M * L ** 2 / (2 * EI)
    assert u_f == pytest.approx(0.0095267, abs=1e-6) and u_m == pytest.approx(0.0023817, abs=1e-6)
    m1d, dmd = 0.84 * F * L, 1.4 * P * (0.84 * u_f + 1.4 * u_m)
    gz = 1 / (1 - dmd / m1d)
    assert gz == pytest.approx(1.14412, abs=1e-4)
    mapa = so.fatores(s, r, [COMB], 1.1)
    assert set(mapa) == {"ELU1"}
    assert mapa["ELU1"].valor == pytest.approx(gz, rel=1e-9)
    assert mapa["ELU1"].fator == pytest.approx(0.95 * gz, rel=1e-9) and mapa["ELU1"].aviso is None
    # com o FAVt (D-1711) a função decide o valor, como no mapa dos pilares
    mapa = so.fatores(s, r, [COMB], 1.1, favt=lambda c: (1.477, ()))
    assert mapa["ELU1"].fator == pytest.approx(1.40315, rel=1e-12) and mapa["ELU1"].aviso
    # só as verticais: sem horizontal, fora do mapa
    so_vert = cm.CombinacaoAnalise("ELU2", cb.ELU, (("Permanente", 1.4),))
    assert so.fatores(s, r, [so_vert], 1.1) == {}
    # majorar: só a parcela horizontal muda
    [c] = so.majorar(s, [COMB], so.fatores(s, r, [COMB], 1.1))
    assert dict(c.parcelas) == pytest.approx({"Permanente": 1.4, "Vento 0°": 0.84 * 0.95 * gz}, rel=1e-12)
    assert "0,95·γz" in c.regra


def _caso_com_portico():
    import test_pilar_nascendo_carga as t
    from estructo.aplicacoes import pilares_do_modelo as pm
    proj, ed, piso, _cob, _p3, va, _vb = t._caso()
    return proj, ed, piso, va, pm.portico_resolvido(proj, ed, "teste")


def _diagrama(e, nome):
    return next(d for d in e.diagramas if d.nome == nome)


def test_viga_pelo_portico_superpoe_o_horizontal_majorado():
    proj, ed, piso, va, port = _caso_com_portico()
    snap, res, combs, av = port
    eixo = ((0.0, 0.0), (6.0, 0.0))
    elu3 = next(c for c in combs if c.nome == "ELU3")
    assert dict(elu3.parcelas) == {"PP": 1.4, "Permanente": 1.4, "Desaprumo 0°": 1.4}
    fat = {"ELU3": so.FatorViga("ELU3", 1.2, 1.2632)}
    # D-2310: com a transição do caso, o padrão (como o TQS) tira o elástico; o oráculo é o do elástico
    e = pv.esforco_do_portico(ed, piso.id, va.id, port, eixo=eixo, segunda_ordem=fat, elastico=True)
    d = _diagrama(e, "ELU3")
    # oráculo: cada caso sozinho (combinação de um caso × 1) e a soma à mão 1,4·PP + 1,4·Perm + 1,4·1,2·Desaprumo
    um = [cm.CombinacaoAnalise(k, cb.ELU, ((k, 1.0),)) for k in ("PP", "Permanente", "Desaprumo 0°")]
    sep = pv.esforco_do_portico(ed, piso.id, va.id, (snap, res, um, av), eixo=eixo)
    pp, pe, de = (_diagrama(sep, k) for k in ("PP", "Permanente", "Desaprumo 0°"))
    assert max(abs(x) for x in de.m) > 1e-3                    # o desaprumo flete a viga (o teste vale)
    for i in range(len(d.m)):
        assert d.m[i] == pytest.approx(1.4 * pp.m[i] + 1.4 * pe.m[i] + 1.4 * 1.2 * de.m[i], abs=1e-9)
        assert d.v[i] == pytest.approx(1.4 * pp.v[i] + 1.4 * pe.v[i] + 1.4 * 1.2 * de.v[i], abs=1e-9)
    # sem fator, a mesma combinação é a de 1ª ordem
    d1 = _diagrama(pv.esforco_do_portico(ed, piso.id, va.id, port, eixo=eixo, elastico=True), "ELU3")
    for i in range(len(d.m)):
        assert d1.m[i] == pytest.approx(1.4 * pp.m[i] + 1.4 * pe.m[i] + 1.4 * de.m[i], abs=1e-9)


def test_criterio_desliga_e_cache_no_portico():
    from estructo.modelo import Criterio
    proj, ed, _piso, _va, port = _caso_com_portico()
    mapa = so.do_projeto(proj, ed, port)
    assert getattr(port, so.ATRIBUTO) is mapa                   # uma conta por pórtico
    assert so.do_projeto(proj, ed, port) is mapa
    proj.criterios.append(Criterio("vigas_segunda_ordem_global", 0.0, "edifício", ed.id))
    outro = replace_portico(port)
    assert so.do_projeto(proj, ed, outro) == {}


def replace_portico(port):
    from estructo.aplicacoes.pilares_do_modelo import PorticoResolvido
    return PorticoResolvido(tuple(port))
