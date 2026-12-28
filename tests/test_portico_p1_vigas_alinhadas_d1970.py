"""D-1970 (11/12/2026, OBRA-9): duas vigas DIFERENTES alinhadas, uma de cada lado do pilar e no mesmo ponto, dividem a
ligação P1, como a viga contínua da D-997. D-1971: o nó de laje do Modelo VI acha a barra da viga pela cota do EIXO
(com o offset), não pela do nó analítico.

Medida no TQS (pórtico V22 da OBRA-9 original em Modelo VI, ESPACIAL/FOR0001.POR e .RSX, caso 6 «Todas permanentes e
acidentais dos pavimentos - VTN», pasta privada): no P12 do Térreo a V7 acaba e a V8 começa no mesmo eixo (y = 2,3824).
O .POR tem UMA barra P1 (127: nó 140 da V7 → nó 69 do pilar, 0,105 m, I = 4,185·10⁻⁵ m⁴, igual à do Estructo) e a V8
(barra 128) liga direto no nó do pilar. Pelos momentos e deslocamentos do .RSX, a ponta da V7 gira 0,943 mrad, o nó do
pilar 0,753, e a ponta da V8 também 0,943: as duas vigas giram juntas e a ligação leva só o momento desbalanceado
(24,37 − 22,97 = 1,40 kN·m; 1,40/0,19·10⁻³·0,10/30,08·10⁶·1,70 = 4,2·10⁻⁵ m⁴, a P1). No P1 do Térreo, V1 e V2: o mesmo
(0,022 mrad nas duas pontas). Com uma ligação por viga, o balanço da V7 (0,52 m, leva o P102) girava pela mola com o
momento inteiro: a base do P102 descia 1,11 mm (TQS 0,68) e o P102 levava 11 kN (TQS 38).

Oráculo do solver (trabalhos virtuais, Timoshenko & Gere, *Mecânica dos Sólidos*, δ = Σ∫ M·m/(E·I) dx; método das
forças com os dois hiperestáticos do engaste B): pilar = nó C engastado em x = 0. V7 em balanço de A (x = −L) a C, carga P
para baixo em A; V8 de C a B (x = +L), engastada em B, sem carga. Ligação P1 de comprimento a, inércia I_f, entre C e o
nó da viga N (x = −a, do lado da V7, a barra que chega primeiro na ordem geométrica, VI.10b5); as duas vigas ligam em N
pelo braço rígido de volta a C (o trecho deformável não muda, S.13d2). Momentos (convenção do lado esquerdo, positivo
tracionando embaixo): V7 M = −P(x + L); V8 m₁ = L − x (X₁ = força em B para cima), m₂ = 1 (X₂ = momento em B); na
ligação, o corpo livre (lado de N) leva todas as cargas: M = −P(x + L), m₁ = x − L, m₂ = −1, x ∈ [−a, 0].
    f₁₁ = ∫₀ᴸ (L − x)²/EI + ∫₋ₐ⁰ (x − L)²/EI_f      f₁₂ = ∫₀ᴸ (L − x)/EI − ∫₋ₐ⁰ (x − L)/EI_f
    f₂₂ = L/EI + a/EI_f      Δ₁ = −∫₋ₐ⁰ P(x + L)(x − L)/EI_f      Δ₂ = ∫₋ₐ⁰ P(x + L)/EI_f
    (com a V8 começando a g do centro do pilar, D-4454, as integrais dela vão de g a L)
    f·X = −Δ;  δ_A = ∫₋ᴸ⁰ P(x + L)²/EI + ∫₋ₐ⁰ M_total·(x + L)·(−1)/EI_f, M_total = M + X₁m₁ + X₂m₂.
Com uma ligação por viga (critério 0) a V8 não ajuda: δ_A = P·L³/(3EI) + ∫₋ₐ⁰ P(x + L)²/EI_f.
"""
from dataclasses import replace

import pytest
from numpy.polynomial import Polynomial as Pol

from estructo.analitico import contrato as ct
from estructo.analitico import modelo_vi, portico
from estructo.analitico.solver import snapshot as ss
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from test_solver_snapshot import E_POR, _pilar_isolado

L, A, P = 2.0, 0.10, 10.0
TODOS = (True,) * 6
LIVRE = (False,) * 6


def _integral(p, a, b):
    q = p.integ()
    return q(b) - q(a)


def _snap(alinhadas: float, v8: str = "V8", folga: tuple = (0.0, 0.0)):
    base = _pilar_isolado()
    sec = base.secoes[0]
    i_viga = sec.iy
    i_f = i_viga / 40
    mola = ct.MolaLigacao("teste", 1.5, 1.0, True, comprimento=A, inercia=i_f)
    org = base.barras[0].origem[0]
    nos = (ct.NoAnalitico("A", -L, 0.0, 3.0, TODOS, "1", "", 1, ()),
           ct.NoAnalitico("C", 0.0, 0.0, 3.0, TODOS, "1", "", 1, ()),
           ct.NoAnalitico("B", L, 0.0, 3.0, TODOS, "1", "", 1, ()))
    mods = (("ELS", (1.0, 1.0, 1.0, 1.0)),)

    def viga(ident, ni, nj, elemento, mi, mj):
        return replace(base.barras[0], id=ident, no_i=ni, no_j=nj, v_ref=(0.0, 0.0, 1.0), mola_i=mi, mola_j=mj,
                       offset_i=None, offset_j=None, modificadores=mods,
                       origem=(replace(org, elemento_id=elemento, motivo="trecho_viga"),))

    # D-4454: a V8 começa a `folga` (ao longo, para o lado) do centro do pilar
    off = (ct.Offset("OV8", "C", (*folga, 0.0), "eixo_pilar", (*folga, 3.0), "ligacao_viga_pilar"),) if any(folga) else ()
    barras = (viga("BV7", "A", "C", "V7", None, mola),
              replace(viga("BV8", "C", "B", v8, mola, None), offset_i="OV8" if off else None))
    vinc = tuple(ct.Vinculo(f"VI{n}", n, TODOS, (), "", False, ()) for n in ("C", "B"))
    par = tuple(p for p in base.parametros if p.chave not in ("portico_p1_vigas_alinhadas", "portico_p1_perpendicular"))
    par += (ct.Parametro("portico_p1_vigas_alinhadas", alinhadas, "teste"),)
    # o oráculo é o da ligação ao longo da viga (nó N em x = −a); a perpendicular (D-1935) tem o seu teste
    par += (ct.Parametro("portico_p1_perpendicular", 0.0, "teste"),)
    s = replace(base, nos=nos, barras=barras, offsets=off, vinculos=vinc, parametros=par,
                casos=(ct.CasoAnalise("T", "ELS"),), cargas=(), cargas_concentradas=(),
                cargas_nodais=(ct.CargaNodal("Q", "T", "A", (0.0, 0.0, -P), (0.0, 0.0, 0.0), ()),))
    return ct.com_hash(s), i_viga, i_f


def _flecha_dividida(i_viga, i_f, g=0.0):
    ei, ef = E_POR * i_viga, E_POR * i_f
    x = Pol([0.0, 1.0])
    m_p = -P * (x + L)
    m1_v8, m1_l = L - x, x - L
    f11 = _integral(m1_v8 ** 2, g, L) / ei + _integral(m1_l ** 2, -A, 0) / ef
    f12 = _integral(m1_v8, g, L) / ei - _integral(m1_l, -A, 0) / ef
    f22 = (L - g) / ei + A / ef
    d1 = _integral(m_p * m1_l, -A, 0) / ef
    d2 = -_integral(m_p, -A, 0) / ef
    det = f11 * f22 - f12 ** 2
    x1 = (-d1 * f22 + d2 * f12) / det
    x2 = (-d2 * f11 + d1 * f12) / det
    m_tot = m_p + x1 * m1_l - x2
    return _integral(P * (x + L) ** 2, -L, 0) / ei + _integral(m_tot * (-(x + L)), -A, 0) / ef


def _flecha_separada(i_viga, i_f):
    x = Pol([0.0, 1.0])
    return P * L ** 3 / (3 * E_POR * i_viga) + _integral(P * (x + L) ** 2, -A, 0) / (E_POR * i_f)


def test_vigas_alinhadas_dividem_a_ligacao():
    s, i_viga, i_f = _snap(1.0)
    r = ss.resolver_snapshot(s, "T")
    assert -r.deslocamentos["A"][2] == pytest.approx(_flecha_dividida(i_viga, i_f), rel=1e-9)


def test_criterio_zero_uma_ligacao_por_viga():
    s, i_viga, i_f = _snap(0.0)
    r = ss.resolver_snapshot(s, "T")
    assert -r.deslocamentos["A"][2] == pytest.approx(_flecha_separada(i_viga, i_f), rel=1e-9)
    assert _flecha_separada(i_viga, i_f) > 1.2 * _flecha_dividida(i_viga, i_f)    # o caso separa as duas regras


def test_folga_de_milimetros_ao_longo_do_eixo_divide_a_ligacao():
    """D-4454 (OBRA-6, V208 e V209 no P7 da Cobertura): pontas a 5 mm uma da outra, uma só P1; a V8 vai de 5 mm a L."""
    s, i_viga, i_f = _snap(1.0, folga=(0.005, 0.0))
    r = ss.resolver_snapshot(s, "T")
    assert -r.deslocamentos["A"][2] == pytest.approx(_flecha_dividida(i_viga, i_f, 0.005), rel=1e-9)


def test_folga_de_milimetros_com_a_ligacao_perpendicular():
    """D-4454 com a P1 perpendicular (D-1935, o padrão): encurtar a V8 em 5 mm só a enrijece um pouco; com uma P1 por viga a flecha seria
    várias vezes maior."""
    def flecha(folga):
        s, *_ = _snap(1.0, folga=folga)
        par = tuple(ct.Parametro(x.chave, 1.0, "teste") if x.chave == "portico_p1_perpendicular" else x for x in s.parametros)
        return -ss.resolver_snapshot(ct.com_hash(replace(s, parametros=par)), "T").deslocamentos["A"][2]
    junta, com_folga, separada = flecha((0.0, 0.0)), flecha((0.005, 0.0)), flecha((0.035, 0.0))
    assert 0.98 * junta < com_folga < junta
    assert separada > 2.0 * junta


@pytest.mark.parametrize("folga", [(0.035, 0.0), (0.0, 0.005)])
def test_folga_maior_ou_para_o_lado_uma_ligacao_por_viga(folga):
    """D-4454: a 35 mm ao longo do eixo (P201 da mesma obra), ou 5 mm para o lado (eixos diferentes), cada viga tem a sua P1."""
    s, i_viga, i_f = _snap(1.0, folga=folga)
    r = ss.resolver_snapshot(s, "T")
    assert -r.deslocamentos["A"][2] == pytest.approx(_flecha_separada(i_viga, i_f), rel=1e-9)


def test_igual_a_viga_continua_da_d997():
    """Com o critério ligado, V7 e V8 dão o mesmo resultado de uma só viga dividida no pilar (D-997)."""
    s, *_ = _snap(1.0)
    c, *_ = _snap(0.0, v8="V7")
    ra, rc = ss.resolver_snapshot(s, "T"), ss.resolver_snapshot(c, "T")
    assert ra.deslocamentos["A"] == pytest.approx(rc.deslocamentos["A"], rel=1e-12, abs=1e-15)


def _edificio(modelo: str, modo: float | None):
    ed = Edificio("D1817", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                      Pavimento("Piso 1", 3.0, 3.0, "Cobertura")])
    ed.modelo_estrutural = modelo
    proj = Projeto(edificios=[ed])
    fund, piso = ed.pavimentos
    for nome, x in (("P1", 0.0), ("P2", 4.0), ("P3", 8.0)):
        p = el.Pilar(nome, x=x, y=0.0, nasce_pavimento_id=fund.id, morre_pavimento_id=fund.id)
        el.converter_pilar_antigo(ed, p)
        el.sincronizar_lances(ed, p)
        for lc in p.lances:
            lc.b, lc.h = 0.20, 0.40
        ed.pilares.append(p)
    piso.vigas.append(el.Viga("V1", b=0.15, h=0.50, pontos=[(0.0, 0.0), (4.0, 0.0)]))
    piso.vigas.append(el.Viga("V2", b=0.15, h=0.50, pontos=[(4.0, 0.0), (8.0, 0.0)]))
    proj.criterios.append(Criterio("portico_flexibilizar_ligacoes", 1.0, "edifício", ed.id))
    if modo is not None:
        proj.criterios.append(Criterio("portico_p1_vigas_alinhadas", modo, "edifício", ed.id))
    return proj, ed


@pytest.mark.parametrize("modelo, modo, esperado", [
    ("VI", None, 1.0), ("IV", None, 0.0),          # padrão 2: pelo modelo
    ("IV", 1.0, 1.0), ("VI", 0.0, 0.0),
])
def test_criterio_resolvido_pelo_modelo_no_snapshot(modelo, modo, esperado):
    proj, ed = _edificio(modelo, modo)
    s = portico.gerar(proj, ed)
    par = {p.chave: p.valor for p in s.parametros}
    assert par["portico_p1_vigas_alinhadas"] == esperado


# --- nó de laje na barra da viga pela cota do eixo -------------------------------------------------------------------

def test_no_de_laje_acha_a_barra_pela_cota_do_eixo():
    """D-1971, OBRA-9, P102 do Superior: o pilar acaba em 3,83 e a V205 (eixo em 4,08) liga a ele por offset (0; −0,08; 0,25);
    a outra ponta da barra da esquerda está num nó de 3,88 (offset 0,20) e a da direita num nó de 4,08. Com a cota do nó
    analítico, o nó de laje em x = 0,19 do vão da esquerda (no eixo, 4,08) ficava com a barra da direita (Δz 0) e
    t < 0, e virava elo rígido ao nó do pilar a 0,29 m (fora da seção). Geometria (à mão): o ponto está no eixo da barra
    da esquerda, t = 0,194/0,48 = 0,4042, distância 0; à barra da direita, 0,29 m do braço rígido."""
    base = _pilar_isolado()
    org = replace(base.barras[0].origem[0], elemento_id="V205", motivo="trecho_viga")
    nos = (ct.NoAnalitico("E", 0.0, 0.0, 3.88, TODOS, "1", "", 1, ()),
           ct.NoAnalitico("C", 0.48, 0.08, 3.83, TODOS, "1", "", 1, ()),
           ct.NoAnalitico("D", 0.894, 0.0, 4.08, TODOS, "1", "", 1, ()))
    offs = (ct.Offset("OE", "E", (0.0, 0.0, 0.20), "altura_viga", (0.0, 0.0, 4.08), "teste"),
            ct.Offset("OC", "C", (0.0, -0.08, 0.25), "eixo_pilar", (0.48, 0.0, 4.08), "ligacao_viga_pilar"))
    esq = replace(base.barras[0], id="BE", no_i="E", no_j="C", offset_i="OE", offset_j="OC", v_ref=(0.0, 0.0, 1.0),
                  origem=(org,))
    dir_ = replace(base.barras[0], id="BD", no_i="C", no_j="D", offset_i="OC", offset_j=None, v_ref=(0.0, 0.0, 1.0),
                   origem=(org,))
    s = replace(base, nos=nos, barras=(esq, dir_), offsets=offs, vinculos=())
    m = modelo_vi._Montagem(s, 0.3)
    b, t = m.barra_da_viga("V205", 0.194, 0.0, 4.08)
    assert b.id == "BE"
    assert t == pytest.approx(0.194 / 0.48, rel=1e-9)
