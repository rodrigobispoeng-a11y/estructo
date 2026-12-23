"""S.11c2: FAVt e γz por combinação de ELU com vento, e a árvore de explicação (D-370). Oráculo à mão.

Pilar em balanço 20 × 60 de 3 m (fixture `_pilar_isolado`, engastado na base), flexão em X pela dimensão de 0,20:
I = 0,60·0,20³/12 = 4,0e-4 m⁴, E do pórtico = 1,1·Ecs (D-261), redutor dos pilares 0,8 (15.7.3) nos dois conjuntos.
No nó do topo:
- caso Permanente (vertical): força P para baixo e momento M em torno de +Y, que desloca o topo em +X;
- caso «Vento 0°» (vento, conjunto ELU_horizontal): força F em +X.
Deslocamentos do topo do balanço (Timoshenko e Gere, Mechanics of Materials): força na ponta u = F·L³/(3·E·I);
momento na ponta u = M·L²/(2·E·I).
- Caso simples (PORALF): M1 = F·L; M2 = P·u_F (só o deslocamento do vento); γz = 1/(1 − (1,4/1,1)·M2/M1) (15.3.1).
- Combinação 1,4·Permanente + 0,84·Vento (γf = 1,4, ψ0 = 0,6): ψ = 0,84/1,4 = 0,6; característicos M1c = ψ·F·L,
  M2c = P·(ψ·u_F + 0,75·u_M) (fração do permanente 0,75, critério); FAVt = máx(γz do caso; 1/(1 − 1,27·M2c/M1c)).
- γz de dimensionamento (15.5.3): M1d = 0,84·F·L; ΔMd = 1,4·P·(0,84·u_F + 1,4·u_M); γz = 1/(1 − ΔMd/M1d).
"""
from dataclasses import replace

import pytest

from estructo.analitico import combinacoes as cm
from estructo.analitico import contrato as ct
from estructo.analitico import desaprumo as dp
from estructo.analitico import estabilidade as es
from estructo.fundacoes.blocos import cargas as cb
from test_solver_snapshot import E_POR, _pilar_isolado

pytestmark = pytest.mark.usefixtures("segunda_ordem_modulo_norma_antes_d2600")          # D-2600

L = 3.0
EI = E_POR * 0.8 * (0.60 * 0.20 ** 3 / 12)
G = 1.4 / 1.1


def _modelo(P=400.0, M=5.0, F=10.0, consistente=False, gama_f3=1.0):
    """Os oráculos à mão destes testes são os da matriz «corda» (ADR-0015) com o N de cálculo cheio na KG; a
    consistente (D-1053) e o N/γf3 (D-1961) têm os seus em `test_p_delta`, por isso o snapshot leva os critérios
    explícitos."""
    s = _pilar_isolado()
    s = replace(s, parametros=tuple(x for x in s.parametros if x.chave not in ("p_delta_matriz_consistente",
                                                                             "p_delta_gama_f3"))
                + (ct.Parametro("p_delta_matriz_consistente", 1.0 if consistente else 0.0, "teste"),
                   ct.Parametro("p_delta_gama_f3", gama_f3, "teste")))
    topo = max(s.nos, key=lambda n: n.z).id
    casos = (ct.CasoAnalise("Permanente", "ELU_vertical", "teste"),
             ct.CasoAnalise("Vento 0°", "ELU_horizontal", "teste", tipo=cb.VENTO))
    nodais = (ct.CargaNodal("P", "Permanente", topo, (0.0, 0.0, -P), (0.0, M, 0.0), ()),
              ct.CargaNodal("F", "Vento 0°", topo, (F, 0.0, 0.0), (0.0, 0.0, 0.0), ()))
    s = ct.com_hash(replace(s, casos=casos, cargas=(), cargas_concentradas=(), cargas_nodais=nodais))
    return s, cm.resolver_casos(s)


COMB = cm.CombinacaoAnalise("ELU1", cb.ELU, (("Permanente", 1.4), ("Vento 0°", 0.84)))


def _a_mao(P, M, F):
    u_f, u_m = F * L ** 3 / (3 * EI), M * L ** 2 / (2 * EI)
    gz_caso = 1 / (1 - G * P * u_f / (F * L))
    m1c, m2c = 0.6 * F * L, P * (0.6 * u_f + 0.75 * u_m)
    favt = max(gz_caso, 1 / (1 - G * m2c / m1c))
    m1d, dmd = 0.84 * F * L, 1.4 * P * (0.84 * u_f + 1.4 * u_m)
    return u_f, u_m, gz_caso, m1c, m2c, favt, 1 / (1 - dmd / m1d)


@pytest.mark.norma("NBR 6118", "15.5.3")
def test_gama_z_do_caso_simples():
    s, r = _modelo()
    u_f, _u_m, gz_caso, *_ = _a_mao(400.0, 5.0, 10.0)
    assert EI == pytest.approx(9447.1, rel=1e-4)                     # 2,952224e7·0,8·4e-4
    g, valor, _av = es.gama_z_do_caso(s, r, "Vento 0°", ["Permanente"])
    assert g.m1 == pytest.approx(10.0 * L, rel=1e-9)
    assert g.delta_m == pytest.approx(400.0 * u_f, rel=1e-9)        # o momento M não entra no caso simples
    assert valor == pytest.approx(gz_caso, rel=1e-9)
    # u_F = 10·27/(3·9447,1) = 0,0095267 m; 1,27273·400·0,0095267/30 = 0,16167; γz = 1/0,83833 = 1,1928
    assert valor == pytest.approx(1.1928, abs=1e-4)


@pytest.mark.norma("NBR 6118", "15.5.3")
@pytest.mark.parametrize("M", [5.0, -5.0])
def test_favt_e_gama_z_da_combinacao(M):
    s, r = _modelo(M=M)
    _u_f, _u_m, gz_caso, m1c, m2c, favt, gz_d = _a_mao(400.0, M, 10.0)
    [ln] = es.relatorio_combinacoes(s, r, [COMB], gama_q=1.4)
    assert (ln.combinacao, ln.caso_vento) == ("ELU1", "Vento 0°")
    assert ln.psi_vento == pytest.approx(0.6)
    assert ln.ctot == pytest.approx(400.0, rel=1e-9)
    assert ln.chor == pytest.approx(6.0, rel=1e-9)
    assert ln.m1 == pytest.approx(m1c, rel=1e-9)
    assert ln.m2 == pytest.approx(m2c, rel=1e-9)
    assert ln.gama_z_caso == pytest.approx(gz_caso, rel=1e-9)
    assert ln.favt == pytest.approx(favt, rel=1e-9)
    if M < 0:                       # o deslocamento das verticais alivia: fica o γz do caso (D-370)
        assert ln.favt == pytest.approx(gz_caso, rel=1e-12)
    else:
        assert ln.favt > gz_caso
    assert ln.gama_z == pytest.approx(gz_d, rel=1e-9)
    # 15.7.2: M = +5 dá γz de cálculo 1,337 > 1,3 (sem majoração simplificada: None); M = −5 dá 1,116, entre 1,1 e
    # 1,3: horizontais × 0,95·γz = 1,060
    if M > 0:
        assert gz_d == pytest.approx(1.337, abs=1e-3) and ln.fator is None
    else:
        assert gz_d == pytest.approx(1.116, abs=1e-3) and ln.fator == pytest.approx(0.95 * gz_d, rel=1e-12)


def test_fracoes_do_deslocamento_e_combinacoes_sem_vento():
    s, r = _modelo()
    u_f, u_m, *_ = _a_mao(400.0, 5.0, 10.0)
    so_vertical = cm.CombinacaoAnalise("ELU2", cb.ELU, (("Permanente", 1.4),))
    els = cm.CombinacaoAnalise("ELS1", cb.CARACTERISTICA, (("Permanente", 1.0), ("Vento 0°", 1.0)))
    [ln] = es.relatorio_combinacoes(s, r, [so_vertical, els, COMB], gama_q=1.4,
                                    fracoes={"PP": 0.5, "Permanente": 1.0, "Variável": 1.0})
    assert ln.m2 == pytest.approx(400.0 * (0.6 * u_f + 1.0 * u_m), rel=1e-9)


def test_arvore_de_explicacao():
    s, r = _modelo()
    [ln] = es.relatorio_combinacoes(s, r, [COMB], gama_q=1.4)
    raiz = es.explicar_combinacao(ln)
    textos = [n.texto for n in raiz.percorrer()]
    assert raiz.texto.startswith("FAVt da ELU1")
    assert any("ELU1 = 1,4·Permanente + 0,84·Vento 0°" in t for t in textos)     # combinação governante
    assert any("ψ = 0,84/1,4 = 0,6" in t for t in textos)
    assert any("15.5.3" in t for t in textos) and any("D-370" in t for t in textos)
    assert any(t.startswith("M2") for t in textos) and any(t.startswith("FAVt =") for t in textos)
    assert len(raiz.filhos) >= 4


def test_agrupar_fica_a_combinacao_governante():
    """γg desfavorável (1,4) e favorável (1,0) dão o mesmo FAVt (característico); fica a de maior γz de cálculo."""
    s, r = _modelo()
    fav = cm.CombinacaoAnalise("ELU2", cb.ELU, (("Permanente", 1.0), ("Vento 0°", 0.84)))
    soltas = es.relatorio_combinacoes(s, r, [fav, COMB], gama_q=1.4)
    assert [ln.favt for ln in soltas] == pytest.approx([soltas[1].favt] * 2)
    [ln] = es.relatorio_combinacoes(s, r, [fav, COMB], gama_q=1.4, agrupar=True)
    assert ln.combinacao == max(soltas, key=lambda x: x.gama_z).combinacao == "ELU1"


def test_combinacao_com_desaprumo_fica_de_fora():
    s, _r = _modelo()
    s, _mapa = dp.com_desaprumo(s, 0.005, casos_verticais=("Permanente",))
    r = cm.resolver_casos(s)
    com = cm.CombinacaoAnalise("ELU3", cb.ELU, (("Permanente", 1.4), ("Vento 0°", 0.84), ("Desaprumo 0°", 1.4)))
    assert [ln.combinacao for ln in es.relatorio_combinacoes(s, r, [com, COMB], gama_q=1.4)] == ["ELU1"]


def test_relatorio_do_edificio():
    """Pilar em balanço do S.11c1 (`test_estabilidade_alfa._balanco`): centrado, as verticais não deslocam o topo na
    horizontal, então FAVt = γz do caso em toda combinação; o α é o do caso."""
    from test_estabilidade_alfa import _balanco
    proj, ed = _balanco()
    rel = es.do_edificio(proj, ed)
    assert rel.no_dimensionamento and rel.limite_nos_fixos == pytest.approx(1.1)
    [caso] = rel.casos
    assert rel.combinacoes and {ln.caso_vento for ln in rel.combinacoes} == {"Vento 0°"}
    assert {round(ln.psi_vento, 9) for ln in rel.combinacoes} <= {0.6, 1.0}
    for ln in rel.combinacoes:
        assert ln.favt == pytest.approx(caso.gama_z, rel=1e-9)
        assert ln.gama_z_caso == pytest.approx(caso.gama_z, rel=1e-12)
        assert ln.alfa == caso.alfa and ln.ctot == pytest.approx(12.0, rel=1e-9)
        assert "Desaprumo" not in ln.regra
    assert rel.maior_gama_z[1] >= max(ln.gama_z for ln in rel.combinacoes)
    assert any(a.startswith("DESAPRUMO") for a in rel.avisos)


def test_pontos_polares_pior_por_angulo():
    itens = [(90.0, 1.10, "Vento 90° +e"), (90.0, 1.12, "Vento 90° -e"), (0.0, 1.05, "Vento 0° +e"),
             (360.0, 1.04, "Vento 0° -e"), (180.0, None, "Vento 180° +e"), (180.0, 1.2, "Vento 180° -e")]
    assert es.pontos_polares(itens) == [(0.0, 1.05, "Vento 0° +e"), (90.0, 1.12, "Vento 90° -e"),
                                        (180.0, None, "Vento 180° +e")]


@pytest.mark.norma("NBR 6118", "15.7.2")
@pytest.mark.parametrize("M", [5.0, -5.0])
def test_segunda_ordem_pelo_favt_d1711(M):
    """D-1711 (decisão do Eng. Rodrigo, 11/12/2026, como o TQS): nas combinações com um caso de vento, o 0,95·γz e o
    limite de 1,3 vêm do FAVt (oráculo `_a_mao`). M = +5: γz de cálculo 1,337 (recusado sem o FAVt); M = −5: o FAVt é
    o γz do caso simples, 1,1928, acima do γz de cálculo 1,116 (o deslocamento das verticais alivia e fica de fora)."""
    s, r = _modelo(M=M)
    *_x, gz_caso, _m1c, _m2c, favt, gz_d = _a_mao(400.0, M, 10.0)
    sem_g, sem = dp.segunda_ordem_global(s, r, [COMB], 1.1)
    assert sem_g[0].valor == pytest.approx(gz_d, rel=1e-9)

    def f(c):
        x = es.favt_da_combinacao(s, r, c, 1.4)
        return None if x is None else (x[7], tuple(x[8]))
    [g], mapa = dp.segunda_ordem_global(s, r, [COMB], 1.1, favt=f)
    assert g.valor == pytest.approx(favt, rel=1e-9)
    assert any(a.startswith("S11-FAVT") for a in g.avisos)
    comb, valor = mapa["ELU1"]
    assert valor == pytest.approx(favt, rel=1e-9) and favt <= 1.3
    fator = dict(comb.parcelas)["Vento 0°"] / 0.84
    assert fator == pytest.approx(max(1.0, 0.95 * favt), rel=1e-9)
    if M < 0:
        assert favt == pytest.approx(gz_caso, rel=1e-12) and favt > gz_d
        assert fator == pytest.approx(0.95 * 1.1928, abs=2e-4)
    else:
        assert sem["ELU1"][0] is None                   # sem o FAVt, 1,337 > 1,3 recusa


def test_combinacao_sem_vento_fica_com_o_gama_z_d1711():
    s, _r = _modelo()
    s, _mapa = dp.com_desaprumo(s, 0.005, casos_verticais=("Permanente",))
    r = cm.resolver_casos(s)
    so_desaprumo = cm.CombinacaoAnalise("ELU5", cb.ELU, (("Permanente", 1.4), ("Desaprumo 0°", 1.4)))
    assert es.favt_da_combinacao(s, r, so_desaprumo, 1.4) is None
    [g0], _ = dp.segunda_ordem_global(s, r, [so_desaprumo], 1.1)
    [g1], _ = dp.segunda_ordem_global(s, r, [so_desaprumo], 1.1,
                                      favt=lambda c: (lambda x: None if x is None else (x[7], ()))(
                                          es.favt_da_combinacao(s, r, c, 1.4)))
    assert g1 == g0


@pytest.mark.norma("NBR 6118", "15.5.3")
def test_variavel_reduzida_conta_inteira_no_m2_d2601():
    """D-2601: na combinação de pilares e fundações com a «Variável reduzida» (D-2079) o M2 do FAVt leva a «Variável»
    inteira, como o PORALF do TQS (EST-OP-CARGAS-16B: CTot 4441,7 tf nas combinações com 0,8·ACID_R = PP 2511,6 +
    permanentes 1085,1 + acidentais inteiras 842,7; com as reduzidas, 476,1, seriam 4072,8).
    À mão, no balanço: Q = 200 kN no topo (100 reduzida); M2c = (P + Q)·ψ·u_F + (P + Q)·0,75·u_M."""
    s, _r = _modelo(M=5.0)
    topo = max(s.nos, key=lambda n: n.z).id
    casos = s.casos + (ct.CasoAnalise("Variável", "ELU_vertical", "teste", tipo=cb.VARIAVEL),
                       ct.CasoAnalise("Variável reduzida", "ELU_vertical", "teste", tipo="variável reduzida"))
    nodais = s.cargas_nodais + tuple(ct.CargaNodal(n, n, topo, (0.0, 0.0, -q), (0.0, 0.0, 0.0), ())
                                     for n, q in (("Variável", 200.0), ("Variável reduzida", 100.0)))
    s = ct.com_hash(replace(s, casos=casos, cargas_nodais=nodais))
    r = cm.resolver_casos(s)
    u_f, u_m = 10.0 * L ** 3 / (3 * EI), 5.0 * L ** 2 / (2 * EI)
    m2 = 600.0 * (0.6 * u_f + 0.75 * u_m)
    favt = max(1 / (1 - G * 600.0 * u_f / (10.0 * L)), 1 / (1 - G * m2 / (0.6 * 10.0 * L)))
    for caso in ("Variável", "Variável reduzida"):
        c = cm.CombinacaoAnalise("ELU", cb.ELU, (("Permanente", 1.4), (caso, 1.12), ("Vento 0°", 0.84)))
        x = es.favt_da_combinacao(s, r, c, 1.4)
        assert x[5].delta_m == pytest.approx(m2, rel=1e-9)
        assert x[7] == pytest.approx(favt, rel=1e-9)
