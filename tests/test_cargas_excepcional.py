"""Fatia 4b da frente de cargas (22/11/2026, D-471): combinação última excepcional para o impacto em pilar (D-465).

Oráculo, à mão, pela NBR 8681:2003, 5.1.3.3, e NBR 6118:2023, 11.8.2.4 e tabela 11.1 (excepcionais: γg = 1,2
desfavorável, 1,0 favorável; γq = 1,0):
    Fd = γg·ΣFgk + Fq,exc + γq·Σ ψ0j,ef·Fqjk
com ψ0,ef = ψ0 (hipótese conservadora, padrão) ou ψ2 (ação excepcional de curtíssima duração, NBR 8681 5.1.3.3).
Casos PP, Permanente, Variável (ψ = 0,5/0,4/0,3) e Impacto X, Impacto Y (não simultâneos, D-465), com os dois sentidos
da força (o veículo pode bater de qualquer lado; hipótese conservadora). Por impacto: 2 sentidos × 2 γg × (com e sem a
variável, a variável favorável não entra, NBR 8681 5.1.3.1) = 8 combinações; 16 no total.
    EXC1 = 1,2·PP + 1,2·Permanente + 1,0·0,5·Variável + 1,0·Impacto X
    EXC2 = 1,2·PP + 1,2·Permanente + 1,0·Impacto X
    EXC3 = 1,0·PP + 1,0·Permanente + 0,5·Variável + 1,0·Impacto X
    EXC5 = o EXC1 com −1,0·Impacto X;  EXC9..EXC16: o mesmo com o Impacto Y.
Com ψ2: a parcela da variável é 1,0·0,3 = 0,3.
"""
import pytest

from estructo import criterios as cr
from estructo.analitico import cargas as cg
from estructo.analitico import combinacoes as cm
from estructo.analitico import contrato as ct
from estructo.analitico import portico
from estructo.fundacoes.blocos import cargas as cb
from estructo.modelo import elementos as el

from test_cargas_k4a import _caso, _pilares

COEF = cb.Coeficientes(1.4, 1.0, 1.4)
PSI = (0.5, 0.4, 0.3)
EXC = (1.2, 1.0, "ψ0")


def _casos():
    return [ct.CasoAnalise("PP", "c"), ct.CasoAnalise("Permanente", "c"), ct.CasoAnalise("Variável", "c"),
            ct.CasoAnalise("Impacto X", "c", "", cm.EXCEPCIONAL), ct.CasoAnalise("Impacto Y", "c", "", cm.EXCEPCIONAL)]


def test_combinacoes_excepcionais_a_mao():
    combs, _av = cm.combinacoes(_casos(), COEF, PSI, excepcional=EXC)
    exc = [c for c in combs if c.nome.startswith("EXC")]
    assert [c.nome for c in exc] == [f"EXC{i}" for i in range(1, 17)]
    assert {c.finalidade for c in exc} == {cb.ELU}
    d = {c.nome: dict(c.parcelas) for c in exc}
    assert d["EXC1"] == pytest.approx({"PP": 1.2, "Permanente": 1.2, "Variável": 0.5, "Impacto X": 1.0})
    assert d["EXC2"] == pytest.approx({"PP": 1.2, "Permanente": 1.2, "Impacto X": 1.0})
    assert d["EXC3"] == pytest.approx({"PP": 1.0, "Permanente": 1.0, "Variável": 0.5, "Impacto X": 1.0})
    assert d["EXC4"] == pytest.approx({"PP": 1.0, "Permanente": 1.0, "Impacto X": 1.0})
    assert d["EXC5"] == pytest.approx({"PP": 1.2, "Permanente": 1.2, "Variável": 0.5, "Impacto X": -1.0})
    assert d["EXC9"] == pytest.approx({"PP": 1.2, "Permanente": 1.2, "Variável": 0.5, "Impacto Y": 1.0})
    assert d["EXC16"] == pytest.approx({"PP": 1.0, "Permanente": 1.0, "Impacto Y": -1.0})
    # o impacto nunca entra nas combinações normais nem nas de serviço
    assert not [c for c in combs if not c.nome.startswith("EXC") and {"Impacto X", "Impacto Y"} & dict(c.parcelas).keys()]


def test_normais_iguais_sem_impacto():
    com, _ = cm.combinacoes(_casos(), COEF, PSI, excepcional=EXC)
    sem, _ = cm.combinacoes(_casos()[:3], COEF, PSI, excepcional=EXC)
    assert [c for c in com if not c.nome.startswith("EXC")] == sem


def test_psi2_e_caso_do_usuario():
    casos = _casos() + [ct.CasoAnalise("Garagem", "c", "", cb.VARIAVEL, (0.8, 0.7, 0.6))]
    combs, _ = cm.combinacoes(casos, COEF, PSI, excepcional=(1.2, 1.0, "ψ2"))
    exc1 = dict(next(c for c in combs if c.nome == "EXC1").parcelas)
    assert exc1 == pytest.approx({"PP": 1.2, "Permanente": 1.2, "Variável": 0.3, "Garagem": 0.6, "Impacto X": 1.0})


def test_criterios_padrao():
    padrao = {d.chave: d.padrao for d in cr.CATALOGO}
    assert padrao["gama_g_excepcional"] == 1.2
    assert padrao["gama_q_excepcional"] == 1.0
    assert padrao["psi_excepcional"] == "ψ0"
    proj, ed, _tipo, _laje = _caso()
    assert cm.excepcionais_do_projeto(proj, ed) == (1.2, 1.0, "ψ0")


def test_portico_traz_o_impacto_como_caso_excepcional():
    """Sem proteção a d = 2,5 m: Fx = 150, Fy = 75 kN (Tabela 14, fator 0,75), no caso de cada um."""
    proj, ed, _tipo, _laje = _caso()
    _pilares(ed)
    p0 = cg.carregar_portico(proj, ed, portico.gerar(proj, ed))
    assert not [c for c in p0.casos if c.id.startswith("Impacto")]
    ed.pavimentos[0].impactos_pilar.append(el.ImpactoPilar(ed.pilares[0].id, protecao="Sem proteção", distancia=2.5))
    p = cg.carregar_portico(proj, ed, portico.gerar(proj, ed))
    casos = {c.id: c for c in p.casos}
    assert casos["Impacto X"].tipo == casos["Impacto Y"].tipo == cm.EXCEPCIONAL
    im = sorted((c.caso, c.forca) for c in p.cargas_concentradas if c.origem[0].motivo == "impacto_pilar")
    assert im == [("Impacto X", (150.0, 0.0, 0.0)), ("Impacto Y", (0.0, 75.0, 0.0))]
    combs, _ = cm.combinacoes(p.casos, COEF, PSI, excepcional=EXC)
    assert sum(c.nome.startswith("EXC") for c in combs) == 16
