"""S.10: análise modal da grelha (pedido da frente de vigas para a vibração do item 23.3 da NBR 6118, D-292).

Massa tirada das cargas do caso (m = |F| / g, g = 9,80665 m/s²), matriz de massa consistente nas barras e problema
de autovalores generalizado K·φ = ω²·M·φ. Oráculos independentes, à mão:
- viga biapoiada de massa uniforme m (t/m): f_n = n²·π / (2L²) · √(EI/m) (Blevins, *Formulas for Natural Frequency
  and Mode Shape*, 1979, tabela 8-1, apoiada–apoiada, λ_n = nπ);
- viga contínua de dois vãos iguais: 1º modo antissimétrico, igual ao da biapoiada de um vão (λ = π); 2º modo, o do
  vão apoiado–engastado (λ = 3,9266) (Blevins, tabela 8-1 e seção 8.3, vigas contínuas de vãos iguais);
- balanço sem massa com massa M na ponta: ω² = k/M, k = 3EI/L³ (rigidez da ponta; Clough e Penzien, *Dynamics of
  Structures*, 2ª ed., 1993, cap. 2, sistema de um grau de liberdade);
- matriz de massa consistente da barra (Przemieniecki, *Theory of Matrix Structural Analysis*, 1968, 11.3):
  m·L/420 · [156, 22L, 54, −13L; ...] na flexão e m·L/6 · [2, 1; 1, 2] no axial.

Viga: E = 2,5e7 kN/m², 20 × 50: Iy = 2,0833e-3 m⁴; carga uniforme w = 10 kN/m → m = 10/9,80665 = 1,019716 t/m.
L = 4 m: √(EI/m) = √(2,5e7 · 2,0833e-3 / 1,019716) = 226,0007 m²/s; f1 = π/(2·16) · 226,0007 = 22,1876 Hz.
"""
import math

import numpy as np
import pytest

from estructo.analitico import modal
from estructo.analitico.solver import nucleo as nu
from estructo.analitico.solver import snapshot as ss

pytestmark = pytest.mark.usefixtures("pp_viga_pelo_volume_antes_d2329", "grelha_nl_incremental_antes_d2605")   # D-2329: oráculos pelo volume

E, G = 2.5e7, 2.5e7 / 2.4
A, IY, IZ, J = 0.1, 0.2 * 0.5 ** 3 / 12, 0.5 * 0.2 ** 3 / 12, 1.0e-3
L = 4.0
W = 10.0
M_LIN = W / 9.80665
GRELHA = (False, False, True, True, True, False)         # UZ, RX, RY ativos
PINO = (False, False, True, True, False, False)          # apoio em Z e garfo (RX)
F1 = math.pi / (2 * L ** 2) * math.sqrt(E * IY / M_LIN)


def _el(i, j, **kw):
    base = dict(e=E, g=G, a=A, iy=IY, iz=IZ, jt=J, v_ref=(0.0, 0.0, 1.0))
    base.update(kw)
    return nu.Elemento(i, j, **base)


def _viga(vaos=1, por_vao=8, **kw):
    n = vaos * por_vao
    nos = [(L * vaos * k / n, 0.0, 0.0) for k in range(n + 1)]
    els = [_el(k, k + 1, q=(0.0, 0.0, -W), **kw) for k in range(n)]
    apoios = {v * por_vao: PINO for v in range(vaos + 1)}
    return nu.Problema(nos, els, restricoes=apoios, gl_ativos={k: GRELHA for k in range(n + 1)})


def test_oraculo_numerico():
    assert M_LIN == pytest.approx(1.019716, rel=1e-6)
    assert math.sqrt(E * IY / M_LIN) == pytest.approx(226.0007, rel=1e-6)
    assert F1 == pytest.approx(22.1876, rel=1e-5)


def test_massa_consistente_da_barra():
    """Matriz de massa local de uma barra com q = 10 kN/m: os termos de Przemieniecki."""
    el = _el(0, 1, q=(0.0, 0.0, -W))
    m = nu.massa_local(el, nu._Dados(el, [(0.0, 0.0, 0.0), (L, 0.0, 0.0)]))
    c = M_LIN * L / 420
    flexao_z = np.array([[156, -22 * L, 54, 13 * L], [-22 * L, 4 * L ** 2, -13 * L, -3 * L ** 2],
                         [54, -13 * L, 156, 22 * L], [13 * L, -3 * L ** 2, 22 * L, 4 * L ** 2]]) * c
    assert m[np.ix_((2, 4, 8, 10), (2, 4, 8, 10))] == pytest.approx(flexao_z, rel=1e-12, abs=1e-12)
    flexao_y = np.array([[156, 22 * L, 54, -13 * L], [22 * L, 4 * L ** 2, 13 * L, -3 * L ** 2],
                         [54, 13 * L, 156, -22 * L], [-13 * L, -3 * L ** 2, -22 * L, 4 * L ** 2]]) * c
    assert m[np.ix_((1, 5, 7, 11), (1, 5, 7, 11))] == pytest.approx(flexao_y, rel=1e-12, abs=1e-12)
    assert m[np.ix_((0, 6), (0, 6))] == pytest.approx(np.array([[2, 1], [1, 2]]) * M_LIN * L / 6, rel=1e-12)
    assert np.all(m[3] == 0.0) and np.all(m[9] == 0.0)            # sem inércia de torção (hipótese, D-365)


def test_viga_biapoiada():
    r = nu.modos(_viga(), 3)
    assert r.frequencias[0] == pytest.approx(F1, rel=1e-4)
    assert r.frequencias[1] == pytest.approx(4 * F1, rel=1e-3)
    assert r.frequencias[2] == pytest.approx(9 * F1, rel=5e-3)
    assert r.massa == pytest.approx(M_LIN * L, rel=1e-12)
    # 1º modo: meio do vão com a maior amplitude, pontas paradas
    uz = [r.formas[0][6 * k + 2] for k in range(9)]
    assert abs(uz[4]) == pytest.approx(max(abs(x) for x in uz)) and uz[0] == uz[8] == 0.0


def test_viga_continua_de_dois_vaos():
    r = nu.modos(_viga(vaos=2), 2)
    assert r.frequencias[0] == pytest.approx(F1, rel=1e-4)
    f2 = 3.9266 ** 2 / (2 * math.pi * L ** 2) * math.sqrt(E * IY / M_LIN)
    assert r.frequencias[1] == pytest.approx(f2, rel=1e-3)


def test_rotula_na_barra_condensa_a_massa():
    """Apoios engastados com a rotação liberada na ponta das barras dos apoios: a mesma biapoiada."""
    p = _viga()
    lib = (False, False, False, False, True, False)
    p.elementos[0].lib_i = lib
    p.elementos[-1].lib_j = lib
    p.restricoes = {0: (False, False, True, True, True, False), 8: (False, False, True, True, True, False)}
    assert nu.modos(p, 1).frequencias[0] == pytest.approx(F1, rel=1e-4)


def test_balanco_com_massa_na_ponta():
    """Barra sem carga e P = 20 kN na ponta: M = 20/g; ω² = 3EI/(L³·M). A forma sai normalizada pela massa:
    φᵀMφ = 1, então uz da ponta = 1/√M. A mesma massa como carga concentrada na barra em a = L."""
    p = nu.Problema([(0.0, 0.0, 0.0), (L, 0.0, 0.0)], [_el(0, 1)], restricoes={0: (True,) * 6},
                    cargas={1: (0.0, 0.0, -20.0, 0.0, 0.0, 0.0)}, gl_ativos={0: GRELHA, 1: GRELHA})
    massa = 20.0 / 9.80665
    w = math.sqrt(3 * E * IY / L ** 3 / massa)
    r = nu.modos(p, 3)
    assert len(r.frequencias) == 1                                 # um só GL com massa
    assert r.frequencias[0] == pytest.approx(w / (2 * math.pi), rel=1e-12)
    assert abs(r.formas[0][8]) == pytest.approx(1 / math.sqrt(massa), rel=1e-12)
    p.cargas = {}
    p.elementos[0].pontuais = ((L, (0.0, 0.0, -20.0), (0.0, 0.0, 0.0)),)
    assert nu.modos(p, 1).frequencias[0] == pytest.approx(w / (2 * math.pi), rel=1e-12)


def test_esparso_igual_ao_denso():
    p = _viga(vaos=2)
    densa = nu.modos(p, 3)
    esparsa = nu.modos(p, 3, denso_ate=0)
    assert esparsa.metodo == "esparso" and densa.metodo == "denso"
    assert esparsa.frequencias == pytest.approx(densa.frequencias, rel=1e-8)


def test_mecanismo_e_casca_bloqueiam():
    p = _viga()
    p.restricoes = {0: PINO}
    with pytest.raises(nu.Mecanismo):
        nu.modos(p, 1)
    p = _viga()
    p.cascas = [object()]
    with pytest.raises(ValueError, match="casca"):
        nu.modos(p, 1)


def test_grelha_do_snapshot_pela_combinacao():
    """V1 20 × 50, vão 4,00 em garfo (o caso do S.2b, `test_solver_snapshot._grelha_v1`), q = 5 kN/m de Permanente
    mais o peso próprio da viga, caso PP: 0,20 · 0,50 · 25 = 2,5 kN/m no vão livre de 3,80 (entre as faces dos
    pilares), repartido no eixo de 4,00 (K.4b): 2,5 · 3,8 / 4 = 2,375 kN/m. Combinação com fatores 1: m = 7,375/g.
    C30: Ecs = 0,875 · 5600 · √30 MPa (NBR 6118:2023 8.2.8). 4 barras de 1,00 m: a massa consistente com 4 elementos
    dá f1 acima do exato em menos de 0,1 % (convergência por cima, Clough e Penzien, cap. 16)."""
    from test_solver_snapshot import _grelha_v1
    from estructo.analitico import combinacoes as cm
    from estructo.fundacoes.blocos import cargas as cb
    s = _grelha_v1()
    casos = {c.id for c in s.casos}
    assert {"PP", "Permanente"} <= casos
    c = cm.CombinacaoAnalise("F1", cb.FREQUENTE, (("PP", 1.0), ("Permanente", 1.0)))
    r = modal.modos_da_combinacao(s, c, 2)
    e = 0.875 * 5600.0 * math.sqrt(30.0) * 1000.0
    m = 7.375 / 9.80665
    f1 = math.pi / (2 * 16) * math.sqrt(e * IY / m)
    assert r.massa == pytest.approx(m * 4.0, rel=1e-9)
    assert r.frequencias[0] == pytest.approx(f1, rel=1e-3) and r.frequencias[0] >= f1 * (1 - 1e-9)
    meio = next(n.id for n in s.nos if abs(n.x - 2.0) < 1e-9 and abs(n.y) < 1e-9)
    assert abs(r.formas[0][meio][2]) > 0.0
    # só um caso do snapshot: o mesmo que a combinação de um caso
    so_perm = ss.modos_snapshot(s, "Permanente", 1)
    assert so_perm.frequencias[0] == pytest.approx(f1 * math.sqrt(7.375 / 5.0), rel=1e-3)


def test_grelha_com_laje():
    """Laje L1 4,00 × 2,50 sobre V1–V4 (o caso de `test_solver_snapshot.test_grelha_com_laje_equilibrio`): a massa do
    caso é a carga vertical do caso (`cargas.balanco`, do gerador) dividida por g; os caminhos denso e esparso dão os
    mesmos modos, em ordem crescente."""
    from test_grelha_pavimento import _caso, _gerar
    from estructo.analitico import cargas
    from estructo.modelo import Criterio
    proj, ed, cob, _laje = _caso(plastifica=False)
    for chave in ("grelha_apoio_elastico_independente", "grelha_apoio_laje_pilar_independente"):
        proj.criterios.append(Criterio(chave, 0.0, "edifício", ed.id))
    s = cargas.carregar_grelha(proj, ed, _gerar(proj, ed, cob), cob.id)
    assert s.erros == [] and not s.cargas_concentradas
    densa = ss.modos_snapshot(s, "PP", 4)
    assert densa.massa == pytest.approx(cargas.balanco(s)["PP"][0] / 9.80665, rel=1e-9)
    assert list(densa.frequencias) == sorted(densa.frequencias) and densa.frequencias[0] > 0.0
    esparsa = ss.modos_snapshot(s, "PP", 4, denso_ate=0)
    assert esparsa.metodo == "esparso"
    assert esparsa.frequencias == pytest.approx(densa.frequencias, rel=1e-7)


def test_massa_so_do_peso():
    """Carga horizontal não vira massa: q = (5, 0, −10) dá a mesma frequência e a mesma massa que (0, 0, −10)."""
    p = _viga()
    p.gl_ativos = {k: (True, False, True, True, True, False) for k in range(9)}      # UX ativo para a carga axial
    p.restricoes[0] = (True, False, True, True, False, False)
    for el in p.elementos:
        el.q = (5.0, 0.0, -W)
    r = nu.modos(p, 1)
    assert r.frequencias[0] == pytest.approx(F1, rel=1e-4)
    assert r.massa == pytest.approx(M_LIN * L, rel=1e-12)


def test_sem_carga_avisa():
    from test_solver_snapshot import _grelha_v1
    s = _grelha_v1()
    r = ss.modos_snapshot(s, "Variável", 2)
    assert r.frequencias == () and "S10-SEM-MASSA" in {d.codigo for d in r.avisos}


def test_modos_com_a_inercia_fissurada():
    """D-365 (Eng. Rodrigo, 15/11/2026: inércia fissurada). V1 com q = 50 kN/m e As = 6 cm² (o caso do S.4c,
    `test_els_grelha_s4c.test_viga_fissurada_bate_com_branson_a_mao`, onde os fatores de Branson já têm oráculo): os
    modos usam o snapshot da grelha não linear, a frequência fica abaixo da integral e a massa é a mesma. Com q = 5
    (M < Mr, sem fissurar) a fissurada é a integral."""
    from test_solver_snapshot import _grelha_v1
    from estructo.analitico import combinacoes as cm
    from estructo.analitico import els_grelha as eg
    from estructo.fundacoes.blocos import cargas as cb
    from estructo.modelo import Edificio, Obra, Projeto
    ed = Edificio("E")
    proj = Projeto(obra=Obra("X"), edificios=[ed])
    c = cm.CombinacaoAnalise("F1", cb.FREQUENTE, (("Permanente", 1.0),))
    s = _grelha_v1(q=50.0)
    arm = {b.id: eg.ArmaduraBarra(6e-4, 0.0, 0.04, 0.04) for b in s.barras if b.tipo == "grelha_viga"}
    fis = modal.modos_fissurados(s, c, proj, ed, arm, 2)
    integral = modal.modos_da_combinacao(s, c, 2)
    nl = eg.resolver(s, c, proj, ed, arm)
    assert fis.frequencias == pytest.approx(ss.modos_snapshot(nl.snapshot, "F1", 2).frequencias, rel=1e-12)
    assert fis.frequencias[0] < integral.frequencias[0]
    assert fis.massa == pytest.approx(integral.massa, rel=1e-12)
    s = _grelha_v1(q=5.0)
    fis = modal.modos_fissurados(s, c, proj, ed, None, 1)
    assert fis.frequencias[0] == pytest.approx(modal.modos_da_combinacao(s, c, 1).frequencias[0], rel=1e-9)
    assert any(d.codigo == "S4C-ARMADURA-MINIMA" for d in fis.avisos)
