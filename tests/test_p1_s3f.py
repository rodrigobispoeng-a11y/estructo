"""S.3f (P1, D-188): trecho flexível de 0,10 m na ponta da viga do pórtico, com a inércia medida no CT-D1 (TQS V26.8.42,
rodadas D1-0 e D1-1): I = 0,75·Leqv·Capo³/12·Σ(1/Lᵢ)/REDMOL·(E_grelha/E_pórtico), Leqv = mín(LEPMOV·bw; Lapo).

Oráculos independentes (conta à mão no próprio teste):
- solver: barra em balanço com um trecho de comprimento a e inércia I_f na ponta engastada (ou na livre) e o resto com
  a inércia I da seção; carga uniforme q. Flecha pelo princípio dos trabalhos virtuais (Timoshenko & Gere, *Mecânica
  dos Sólidos*, carga unitária na ponta, m(x) = L − x, M(x) = q·(L − x)²/2):
  δ = ∫ M·m/(E·I(x)) dx = q/(2E)·∫ (L − x)³/I(x) dx;
  com o trecho flexível de 0 a a: δ = q/(8E)·[(L⁴ − (L − a)⁴)/I_f + (L − a)⁴/I];
  com o trecho de L − a a L: δ = q/(8E)·[(L⁴ − a⁴)/I + a⁴/I_f].
- gerador: pilares 0,20 × 0,20 nos cantos, vigas 0,20 × 0,50, um lance de 3,00 m abaixo da Cobertura (Σ = 1/3),
  LEPMOV 1,5 → Leqv = mín(0,30; 0,20) = 0,20; Capo = 0,20; REDMOL 1; E_pórtico/E_grelha = 1,1:
  I = 0,75 × 0,20 × 0,20³/12 × (1/3) / 1 / 1,1 = 3,0303·10⁻⁵ m⁴.
"""
from dataclasses import replace

import pytest

from estructo.analitico import cargas, portico
from estructo.analitico import contrato as ct
from estructo.analitico.solver import snapshot as ss
from estructo.modelo import Criterio
from test_grelha_pavimento import _caso
from test_solver_snapshot import E_POR, _com_carga_lateral, _pilar_isolado

L, A_P1, Q = 3.0, 0.10, 2.0
I_FORTE = 0.20 * 0.60 ** 3 / 12          # pilar 20 × 60: carga em Y flete pela dimensão de 0,60 (iy local)
I_FRACO = 0.60 * 0.20 ** 3 / 12


def _com_p1(s, ponta, inercia):
    mola = ct.MolaLigacao("teste", 1.5, 1.0, True, comprimento=A_P1, inercia=inercia)
    b = replace(s.barras[0], **{f"mola_{ponta}": mola})
    return ct.com_hash(replace(s, barras=(b,)))


@pytest.mark.parametrize("ponta", ["i", "j"])
def test_balanco_com_trecho_flexivel(ponta):
    i_f = I_FORTE / 50
    s = _com_carga_lateral(_com_p1(_pilar_isolado(), ponta, i_f), (0.0, Q, 0.0))
    r = ss.resolver_snapshot(s, "Lateral")
    topo = next(n.id for n in s.nos if abs(n.z - L) < 1e-9)
    base = next(n.id for n in s.nos if abs(n.z) < 1e-9)
    if ponta == "i":
        esperado = Q / (8 * E_POR) * ((L ** 4 - (L - A_P1) ** 4) / i_f + (L - A_P1) ** 4 / I_FORTE)
    else:
        esperado = Q / (8 * E_POR) * ((L ** 4 - A_P1 ** 4) / I_FORTE + A_P1 ** 4 / i_f)
    assert r.deslocamentos[topo][1] == pytest.approx(esperado, rel=1e-9)
    assert r.reacoes[base][1] == pytest.approx(-Q * L, rel=1e-9)
    assert abs(r.reacoes[base][3]) == pytest.approx(Q * L ** 2 / 2, rel=1e-9)
    # a outra flexão (iz) não muda: δ = qL⁴/(8EI)
    s2 = _com_carga_lateral(_com_p1(_pilar_isolado(), ponta, i_f), (Q, 0.0, 0.0))
    r2 = ss.resolver_snapshot(s2, "Lateral")
    assert r2.deslocamentos[topo][0] == pytest.approx(Q * L ** 4 / (8 * E_POR * I_FRACO), rel=1e-9)
    # esforços da barra nas pontas do trecho deformável: cortante q·L na base, zero no topo
    esf = r.esforcos[s.barras[0].id]
    assert max(abs(esf[1]), abs(esf[2])) == pytest.approx(Q * L, rel=1e-9)
    assert max(abs(v) for v in esf[6:]) == pytest.approx(0.0, abs=1e-6)


def test_trecho_maior_que_a_barra_bloqueia():
    s = _com_carga_lateral(_pilar_isolado(), (0.0, Q, 0.0))
    mola = ct.MolaLigacao("teste", 1.5, 1.0, True, comprimento=1.6, inercia=1e-4)
    s = ct.com_hash(replace(s, barras=(replace(s.barras[0], mola_i=mola, mola_j=mola),)))
    erros, _avisos = ss.capacidades(s, "Lateral")
    assert any(e.codigo == "S2-MOLA-LIGACAO" for e in erros)


def test_mola_sem_trecho_ainda_bloqueia():
    s = _com_carga_lateral(_pilar_isolado(), (0.0, Q, 0.0))
    s = ct.com_hash(replace(s, barras=(replace(s.barras[0], mola_i=ct.MolaLigacao("sem fórmula", 1.5, 1.0)),)))
    erros, _avisos = ss.capacidades(s, "Lateral")
    assert any(e.codigo == "S2-MOLA-LIGACAO" for e in erros)


def _portico():
    proj, ed, cob, _laje = _caso(plastifica=False)
    proj.criterios.append(Criterio("portico_secao_t", 0.0, "edifício", ed.id))
    return proj, ed, cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))


def test_inercia_do_trecho_p1_no_portico():
    _proj, _ed, p = _portico()
    esperado = 0.75 * 0.20 * 0.20 ** 3 / 12 * (1 / 3.0) / 1.0 / 1.1
    vigas = [b for b in p.barras if b.origem[0].motivo == "trecho_viga"]
    assert len(vigas) == 4
    for b in vigas:
        for m in (b.mola_i, b.mola_j):
            assert m.comprimento == pytest.approx(0.10)
            assert m.inercia == pytest.approx(esperado, rel=1e-6)


def test_portico_com_p1_resolve_e_fecha_o_equilibrio():
    """Com o P1 ligado (padrão) o pórtico resolve; a soma das reações verticais é o peso próprio: vigas entre as faces
    dos pilares, 2 × 3,80 + 2 × 2,30 = 12,20 m de 0,20 × 0,50, e pilares 4 × 0,20 × 0,20 × 3,00, γ = 25 kN/m³."""
    _proj, _ed, p = _portico()
    r = ss.resolver_snapshot(p, "PP")
    total = 25.0 * (12.20 * 0.20 * 0.50 + 4 * 0.20 * 0.20 * 3.00)
    assert sum(v[2] for v in r.reacoes.values()) == pytest.approx(total, rel=1e-6)
    # o P1 deixa a ligação menos rígida: o pilar recebe menos momento da viga, e a base, menos momento
    proj, ed, _p = _portico()
    proj.criterios.append(Criterio("portico_flexibilizar_ligacoes", 0.0, "edifício", ed.id))
    rigido = cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))
    r_rigido = ss.resolver_snapshot(rigido, "PP")

    def momentos(res):
        return sum(abs(v[3]) + abs(v[4]) for v in res.reacoes.values())
    assert 0.0 < momentos(r) < momentos(r_rigido)


def _integral(p, a, b):
    """∫ p(x) dx de a a b, pela primitiva do polinômio (numpy.polynomial)."""
    P = p.integ()
    return P(b) - P(a)


def test_carga_parcial_que_cruza_o_corte_do_p1_fica_exata():
    """Revisão do S.3f: q em Y de x = 0 a b = 1,0 (cruza o corte do P1 em a = 0,10) no balanço com o trecho flexível na
    base. Trabalhos virtuais: para x < b, M(x) = q·(b − x)²/2, m(x) = L − x; para x > b, M = 0. Então
    δ = q/(2E)·[∫₀ᵃ (b − x)²(L − x)/I_f dx + ∫ₐᵇ (b − x)²(L − x)/I dx], integrais de polinômio feitas no teste."""
    from numpy.polynomial import Polynomial as Pol
    b, i_f = 1.0, I_FORTE / 50
    s = _com_p1(_pilar_isolado(), "i", i_f)
    s = replace(s, casos=(ct.CasoAnalise("Lateral", "ELS", "teste"),),
                cargas=(ct.CargaBarra("Q1", "Lateral", s.barras[0].id, (0.0, Q, 0.0), (), (0.0, b)),))
    r = ss.resolver_snapshot(s, "Lateral")
    topo = next(n.id for n in s.nos if abs(n.z - L) < 1e-9)
    p = Pol([b, -1.0]) ** 2 * Pol([L, -1.0])
    esperado = Q / (2 * E_POR) * (_integral(p, 0.0, A_P1) / i_f + _integral(p, A_P1, b) / I_FORTE)
    assert r.deslocamentos[topo][1] == pytest.approx(esperado, rel=1e-9)


def test_concentrada_na_ponta_dentro_da_tolerancia_nao_se_perde():
    """Revisão do S.3f: carga de 10 kN em L + 5·10⁻¹⁰ (dentro da tolerância de 1e-9 da checagem) com P1 nas duas pontas:
    a base devolve os 10 kN."""
    s = _com_p1(_com_p1(_pilar_isolado(), "i", I_FORTE / 50), "j", I_FORTE / 50)
    s = replace(s, casos=(ct.CasoAnalise("Lateral", "ELS", "teste"),),
                cargas_concentradas=(ct.CargaConcentrada("C1", "Lateral", s.barras[0].id, L + 5e-10,
                                                         (0.0, 10.0, 0.0), (0.0, 0.0, 0.0), ()),))
    r = ss.resolver_snapshot(s, "Lateral")
    assert sum(v[1] for v in r.reacoes.values()) == pytest.approx(-10.0, rel=1e-9)
