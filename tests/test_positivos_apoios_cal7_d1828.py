"""CAL.7 (calibração do detalhamento contra o TQS, 11/12/2026): positivos iguais corridos pelos apoios internos.

Achado na OBRA-3 R02 (V12, 19/30, três vãos de P18 a P21): o TQS corre 2 ø8 C=1180 de ponta a ponta pelos apoios
P19 e P20; o Estructo parava o positivo de cada vão 10φ além da face do apoio interno (18.3.2.4 c) e ainda punha
reforços curtos embaixo nos apoios. D-1828: positivos «até os apoios» de vãos vizinhos, de mesma quantidade e bitola,
com o mesmo fundo e a mesma largura dos dois lados do apoio, viram uma barra só, enquanto ela couber em 12 m.

Oráculos à mão (fck 25, CA-50, c = 2,5 cm, ø5 nos estribos, ø12,5 nas barras, 20/50, pilares de 20 cm):
- dois vãos de 5 m (centros 0, 5, 10 m), q = 24 kN/m: positivo 9qL²/128 = 42,2 kN·m → 2 ø12,5 em cada vão, que vão
  inteiras aos apoios (teste V.6a). Sem o critério, cada uma vai da ponta (−0,10 + 0,025 = −0,075 m) até 10φ além da
  face do P2 (4,90 + 0,125 = 5,025 m), e a do vão 2 de 4,975 a 10,075 m. Com o critério: UMA barra de −0,075 a
  10,075 m, reto 1 015 cm + os dois ganchos (os mesmos de antes: mesmo n, mesma As,ef nos apoios extremos);
- dois vãos de 6,5 m com q = 12 kN/m (2 ø12,5 por vão): reto 13,15 m > 12 m → não junta (as duas ficam como estavam);
- três vãos de 4 m (centros 0, 4, 8, 12 m), q = 24 kN/m, contínua de três vãos iguais: RA = 0,4qL, RB = 1,1qL,
  M1 = 0,08qL² = 30,7 kN·m e M2 = 0,025qL² = 9,6 kN·m → 2 ø12,5 nos três vãos (As,mín = 0,15 %·20·50 = 1,5 cm²
  governa no vão 2). A barra inteira teria 12,15 m de reto (> 12 m): junta os vãos 1 e 2 (−0,075 a 8,025 m) e o
  vão 3 fica sozinho (de 7,975 a 12,075 m), a cadeia gulosa da esquerda para a direita;
- vão 2 com h = 40 cm ou com o topo 10 cm abaixo: o fundo muda 10 cm no P2 e a barra reta não passa → não junta.
"""
from __future__ import annotations

import math
from dataclasses import replace

import pytest

from estructo.vigas import armacao as am
from estructo.vigas import dimensionamento as dm
from estructo.vigas.esforcos import DIGITADO, ELU, DiagramaViga, EsforcoViga

from test_vigas_v6_armacao import PASSO, _dois_vaos, _par, _viga

C = 0.025


@pytest.fixture(autouse=True)
def _sem_abertura_do_vibrador(monkeypatch):
    monkeypatch.setattr(am.ParametrosArmacao, "vibrador_na", lambda self, face: 0.0)


def _tres_vaos(q: float, L: float) -> DiagramaViga:
    """Contínua de três vãos iguais: RA = RD = 0,4qL, RB = RC = 1,1qL (tabela clássica de vigas contínuas)."""
    ra, rb = 0.4 * q * L, 1.1 * q * L
    xs = [i * PASSO for i in range(int(round(3 * L / PASSO)) + 1)]

    def m(x):
        return ra * x + rb * max(x - L, 0.0) + rb * max(x - 2 * L, 0.0) - q * x * x / 2

    def v(x, dir_):
        r = ra + (rb if (x > L or (dir_ and x >= L)) else 0.0) + (rb if (x > 2 * L or (dir_ and x >= 2 * L)) else 0.0)
        return r - q * x
    xx, ms, vs = [], [], []
    for x in xs:
        for dir_ in ((False, True) if any(abs(x - k * L) < 1e-9 for k in (1, 2)) else (True,)):
            xx.append(x)
            ms.append(m(x))
            vs.append(v(x, dir_))
    return DiagramaViga("ELU1", ELU, tuple(xx), tuple(ms), tuple(vs))


def test_oraculos_a_mao():
    q, L = 24.0, 4.0
    assert 0.08 * q * L ** 2 == pytest.approx(30.72)
    assert 0.025 * q * L ** 2 == pytest.approx(9.6)
    # M no apoio B = 0,4qL·L − qL²/2 = −0,1qL²
    d = _tres_vaos(q, L)
    i = d.x.index(L)
    assert d.m[i] == pytest.approx(-0.1 * q * L ** 2)
    # pico do vão 2 em x = 1,5L: 0,4qL·1,5L + 1,1qL·0,5L − q(1,5L)²/2 = 0,025qL²
    j = d.x.index(1.5 * L)
    assert d.m[j] == pytest.approx(0.025 * q * L ** 2)
    assert 0.15 / 100 * 20 * 50 == pytest.approx(1.5)


def _armar(viga, diagrama, juntar: bool):
    res = dm.dimensionar_viga(viga, EsforcoViga("V1", DIGITADO, (diagrama,)), _par())
    return res, am.armar_viga(res, am.ParametrosArmacao(juntar_positivos_apoios=juntar))


def _positivos(arm):
    return sorted((b for b in arm.barras if b.face == am.INFERIOR and b.papel == am.PRINCIPAL), key=lambda b: b.s0)


def test_sem_o_criterio_cada_vao_para_dez_phi_alem_da_face():
    _res, arm = _armar(_viga([0.0, 5.0, 10.0]), _dois_vaos(24.0, 5.0), False)
    p1, p2 = _positivos(arm)
    assert (p1.qtd, p1.phi, p2.qtd, p2.phi) == (2, 12.5, 2, 12.5)
    assert (p1.s0, p1.s1) == pytest.approx((-0.1 + C, 4.9 + 0.125))
    assert (p2.s0, p2.s1) == pytest.approx((5.1 - 0.125, 10.1 - C))


def test_dois_vaos_iguais_viram_uma_barra():
    res, antes = _armar(_viga([0.0, 5.0, 10.0]), _dois_vaos(24.0, 5.0), False)
    _res, arm = _armar(_viga([0.0, 5.0, 10.0]), _dois_vaos(24.0, 5.0), True)
    p1, p2 = _positivos(antes)
    (pos,) = _positivos(arm)
    assert (pos.qtd, pos.phi) == (2, 12.5)
    assert (pos.s0, pos.s1) == pytest.approx((-0.075, 10.075))
    assert pos.reto == pytest.approx(1015.0)
    assert (pos.gancho_e, pos.gancho_d) == (p1.gancho_e, p2.gancho_d)      # os ganchos das pontas, de antes
    assert pos.gancho_e > 0 and pos.gancho_d > 0
    assert pos.comprimento <= am.COMPRIMENTO_MAXIMO_CM
    assert pos.descricao == "positivo dos vãos 1 a 2 (até os apoios)"
    assert [x for x in am.descobertos(arm.barras, res) if x[0] == am.INFERIOR] == []
    assert any("D-1828" in c[2] for c in arm.comprimentos)
    # a sobreposição de 5 cm sobre o P2 sai: 2 × 5 cm de ø12,5 a menos
    assert am.massa_kg(arm) < am.massa_kg(antes)


def test_passando_de_12_m_nao_junta():
    viga, diag = _viga([0.0, 6.5, 13.0]), _dois_vaos(12.0, 6.5)
    _res, antes = _armar(viga, diag, False)
    _res, arm = _armar(viga, diag, True)
    p1, p2 = _positivos(arm)
    assert (p1.qtd, p1.phi) == (p2.qtd, p2.phi) == (2, 12.5)
    assert replace(p1, s1=p2.s1, gancho_d=p2.gancho_d).reto == pytest.approx(1315.0)
    assert _positivos(arm) == _positivos(antes)


def test_tres_vaos_junta_ate_caber_em_12_m():
    viga, diag = _viga([0.0, 4.0, 8.0, 12.0]), _tres_vaos(24.0, 4.0)
    res, antes = _armar(viga, diag, False)
    assert [(b.qtd, b.phi) for b in _positivos(antes)] == [(2, 12.5)] * 3
    _res, arm = _armar(viga, diag, True)
    a, b = _positivos(arm)
    assert (a.s0, a.s1) == pytest.approx((-0.075, 7.9 + 0.125))     # 10φ além da face esquerda do P3
    assert (b.s0, b.s1) == pytest.approx((8.1 - 0.125, 12.075))
    assert a.descricao == "positivo dos vãos 1 a 2 (até os apoios)"
    assert b.descricao == "positivo do vão 3 (até os apoios)"
    assert a.comprimento <= am.COMPRIMENTO_MAXIMO_CM
    assert [x for x in am.descobertos(arm.barras, res) if x[0] == am.INFERIOR] == []


@pytest.mark.parametrize("mudanca", [{"secoes": ((-0.1, 0.20, 0.50), (5.0, 0.20, 0.40))},     # h 50 → 40
                                     {"desniveis": ((-0.1, 0.0), (5.0, 0.10))}])               # topo 10 cm abaixo
def test_fundo_diferente_nao_junta(mudanca):
    viga = replace(_viga([0.0, 5.0, 10.0]), **mudanca)
    _res, arm = _armar(viga, _dois_vaos(24.0, 5.0), True)
    aos_apoios = [b for b in _positivos(arm) if b.descricao.endswith("(até os apoios)")]
    assert [(b.qtd, b.phi) for b in aos_apoios] == [(2, 12.5), (2, 12.5)]      # iguais, mas o fundo muda no P2
    assert [b.descricao for b in aos_apoios] == ["positivo do vão 1 (até os apoios)", "positivo do vão 2 (até os apoios)"]


def test_criterio_no_catalogo_e_no_processamento():
    from estructo import criterios as cr
    assert cr.valor_efetivo("vigas_juntar_positivos_apoios", (), "NBR 6118:2023").valor is True
    import inspect
    from estructo.vigas import processamento as vpr
    assert "juntar_positivos_apoios=bool(v(\"vigas_juntar_positivos_apoios\"))" in inspect.getsource(vpr)


def test_porta_estribo_do_vao_sem_positivo_entra_na_cadeia():
    """Vão 3 curto sem positivo (V12 da OBRA-2, até a V43): o porta-estribo 2 ø8 dele corre junto com os positivos
    2 ø8 dos vãos 1 e 2. Barras à mão: o MRd por barra é o dos positivos (o porta-estribo não tem), os ganchos das
    pontas; dois porta-estribos sozinhos não viram positivo."""
    viga = _viga([0.0, 4.0, 8.0, 9.0])
    v1, v2, v3 = viga.vaos
    pos = lambda v, s0, s1, ge, gd, m: am.BarraViga(am.INFERIOR, 2, 8.0, s0, s1, ge, gd,  # noqa: E731
                                                     f"positivo do vão {v} (até os apoios)", m, am.PRINCIPAL)
    b1, b2 = pos(1, -0.075, 3.98, 10, 0.0, 9.0), pos(2, 4.02, 7.98, 0.0, 0.0, 7.0)
    b3 = am.BarraViga(am.INFERIOR, 2, 8.0, 8.02, 9.075, 0.0, 10, "porta-estribos (sem positivo)", 0.0, am.PORTA)
    barras, comp = [b1, b2, b3], []
    am._juntar_positivos(barras, viga.vaos, {1: b1, 2: b2, 3: b3}, viga, comp)
    (j,) = barras
    assert (j.qtd, j.phi, j.papel) == (2, 8.0, am.PRINCIPAL)
    assert (j.s0, j.s1, j.gancho_e, j.gancho_d) == (-0.075, 9.075, 10, 10)
    assert j.mrd_barra == 7.0
    assert j.comprimento == math.ceil(915.0 + 20)
    p1, p2 = replace(b3, s0=-0.075, s1=3.98), replace(b3, s0=4.02, s1=7.98)
    barras = [p1, p2]
    am._juntar_positivos(barras, viga.vaos, {1: p1, 2: p2}, viga, [])
    assert barras == [p1, p2]
