"""CAL.3 (calibração do detalhamento contra o TQS, 11/12/2026): porta-estribos e vigas de um apoio.

Achados na OBRA-2 (V101, 14/35, 11,17 m, um só apoio na V142; o TQS detalha só 2 ø10 corridos em cima e embaixo):
- D-1736: o porta-estribo não contava na ponta (D-1732: nada antes de ℓb,mín a partir da ponta), então a decalada
  pequena junto da ponta pedia 2 ø10 de reforço (N5, C=61) ao lado dos 2 ø10 do porta-estribo. Agora o porta-estribo
  de área ≥ a do reforço que chega à mesma ponta ganha ali o gancho do reforço (calculado no apoio extremo, perna
  mínima na ponta livre) e conta inteiro;
- D-1737: porta-estribo e negativo longo de mesma quantidade e bitola sobrepostos viram uma barra só (sem o traspasse);
- D-1738: a viga escolhida como apoio no LDF sob um pilar que só nasce ali (V107/V116 na V802, sob o P102) vale como
  apoio também nas vigas de concreto armado (a D-1694 era só das protendidas).

Oráculos à mão (fck 25, CA-50, c = 2,5 cm, ø10; 9.3.2.1, 9.4.2.4, 9.4.2.5 e 9.4.2.3):
- fctd = 0,7·0,3·25^(2/3)/1,4 = 1,2825 MPa; embaixo (boa) fbd = 2,25·1,2825 = 2,8856 MPa, ℓb = 2,5·434,8/2,8856 =
  376,7 mm; em cima de uma viga de 50 cm (má, η1 = 0,7) fbd = 2,0199 MPa, ℓb = 538,1 mm (≥ 25φ).
- Gancho no apoio extremo de 20 cm (t − c = 17,5 cm), As,calc = As,ef: ℓb,nec = 0,7·37,67 = 26,37 cm; a perna
  completa 26,37 − 17,5 = 8,87 cm, menor que a mínima 8φ + D/2 + φ = 8 + 2,5 + 1 = 11,5 → 12 cm.
"""
from __future__ import annotations

import math

import pytest

from estructo.vigas import armacao as am
from estructo.vigas import dimensionamento as dm
from estructo.vigas.entrada import PILAR, ApoioViga, VaoViga, VigaEntrada
from estructo.vigas.esforcos import DIGITADO, ELU, DiagramaViga, EsforcoViga

from test_vigas_v6_armacao import PASSO, _dois_vaos, _viga

FCTD = 0.7 * 0.3 * 25 ** (2 / 3) / 1.4
LB_BAIXO = 10 / 4 * (500 / 1.15) / (2.25 * FCTD) / 10             # cm
LB_CIMA = 10 / 4 * (500 / 1.15) / (2.25 * 0.7 * FCTD) / 10         # cm
PERNA_MIN = math.ceil(8 + 2.5 + 1 - 1e-9)                          # cm, ø10 CA-50 (D = 5φ)


@pytest.fixture(autouse=True)
def _sem_abertura_do_vibrador(monkeypatch):
    monkeypatch.setattr(am.ParametrosArmacao, "vibrador_na", lambda self, face: 0.0)


def test_oraculos_a_mao():
    assert LB_BAIXO == pytest.approx(37.67, abs=0.01)
    assert LB_CIMA == pytest.approx(53.81, abs=0.01)
    assert 0.7 * LB_BAIXO - 17.5 == pytest.approx(8.87, abs=0.01)
    assert PERNA_MIN == 12


# ------------------------------------------------------------------------------------------------- D-1736
def _um_apoio():
    """A V101 em miniatura: 14/35, 4 m, um apoio (P1 de 3,80 a 4,00) na ponta direita e a ponta esquerda livre; o
    diagrama do pórtico é o de uma biapoiada leve (q = 1,5 kN/m, Mmáx = 3 kN·m), que a decalada leva até as pontas."""
    comp, q = 4.0, 1.5
    ap = (ApoioViga("P1", PILAR, 3.8, 4.0),)
    ent = VigaEntrada("V1", "V1", 0.14, 0.35, comp, ap, (VaoViga(1, 0.0, 3.8, None, ap[0]),))
    xs = [i * PASSO for i in range(int(round(comp / PASSO)) + 1)]
    d = DiagramaViga("ELU1", ELU, tuple(xs), tuple(q * x * (comp - x) / 2 for x in xs),
                     tuple(q * (comp / 2 - x) for x in xs))
    par = dm.ParametrosViga(fck=25.0, cobrimento=0.025, phi_estribo=5.0, phi_long=10.0)
    return dm.dimensionar_viga(ent, EsforcoViga("V1", DIGITADO, (d,)), par)


def _arm(res, **kw):
    return am.armar_viga(res, am.ParametrosArmacao(bitolas_flexao=(10.0, 12.5, 16.0), porta_na_capacidade=True, **kw))


def test_sem_o_criterio_o_reforco_curto_repete_o_porta_estribo():
    reforcos = [b for b in _arm(_um_apoio()).barras if b.descricao.startswith("reforço inferior")]
    assert sorted((b.qtd, b.phi) for b in reforcos) == [(2, 10.0), (2, 10.0)]
    assert all(b.s1 - b.s0 < 0.6 for b in reforcos)                  # os pedaços curtos das pontas


def test_porta_estribo_ancorado_no_lugar_do_reforco():
    res = _um_apoio()
    arm = _arm(res, porta_como_reforco=True)
    assert not [b for b in arm.barras if b.descricao.startswith("reforço")]
    (porta,) = [b for b in arm.barras if b.face == am.INFERIOR]
    assert (porta.qtd, porta.phi, porta.papel) == (2, 10.0, am.PORTA)
    assert (porta.ancorada_e, porta.ancorada_d) == (True, True)
    # no P1, o gancho calculado à mão (12 cm, a mínima governa); na ponta livre, a perna mínima
    assert (porta.gancho_e, porta.gancho_d) == (PERNA_MIN, PERNA_MIN)
    (an,) = [a for a in arm.ancoragens if "porta-estribos ancorado" in a.rotulo]
    assert an.lb_nec == pytest.approx(0.7 * LB_BAIXO, rel=1e-3) and an.disponivel == pytest.approx(17.5)
    # a conferência não acha trecho descoberto e não há aviso
    assert am.descobertos(arm.barras, res, am.ParametrosArmacao(porta_na_capacidade=True)) == []
    assert arm.avisos == []


def test_ponta_ancorada_conta_inteira():
    lbp = am._lb_porta(_um_apoio())
    porta = am.BarraViga(am.INFERIOR, 2, 10.0, 0.0, 4.0, 12, 12, "porta", papel=am.PORTA)
    assert am._n_equivalente([porta], am.INFERIOR, 3.95, 10.0, lbp) == 0.0          # a 5 cm da ponta: nada
    ancorada = am.dataclasses.replace(porta, ancorada_d=True)
    assert am._n_equivalente([ancorada], am.INFERIOR, 3.95, 10.0, lbp) == pytest.approx(2.0)
    # a outra ponta continua pela fração ancorada (0,2/ℓb)
    assert am._n_equivalente([ancorada], am.INFERIOR, 0.2, 10.0, lbp) == pytest.approx(2 * 20 / LB_BAIXO, rel=2e-3)


def test_porta_estribo_mais_fino_que_o_reforco_nao_substitui():
    """Reforço de área maior que a do porta-estribo continua (V130 da OBRA-2: 2 ø12,5 junto dos 2 ø10)."""
    res = _um_apoio()
    pequeno = am.BarraViga(am.INFERIOR, 2, 10.0, 0.0, 4.0, 0, 0, "porta", papel=am.PORTA)
    barras = [pequeno]
    troca = am._porta_como_reforco(barras, am.INFERIOR, 3.7, 3.9, 3.85, 1.0, 2 * math.pi * 1.25 ** 2 / 4, False, True,
                                   0.025, 3.975, list(res.entrada.apoios), res.parametros, 35.0, 2.5,
                                   res.parametros.crit, False, lambda phi, topo: True,
                                   am.capacidade(res), 10.0, am._lb_porta(res), [], [], [])
    assert troca is False and barras == [pequeno]


# ------------------------------------------------------------------------------------------------- D-1737
def _continua(juntar: bool):
    """Contínua de dois vãos de 5 m, 20/50, q = 4 kN/m: o negativo do P2 e os porta-estribos em cima são 2 ø10."""
    par = dm.ParametrosViga(fck=25.0, cobrimento=0.025, phi_estribo=5.0, phi_long=10.0)
    res = dm.dimensionar_viga(_viga([0.0, 5.0, 10.0]), EsforcoViga("V1", DIGITADO, (_dois_vaos(4.0, 5.0),)), par)
    return res, _arm(res, porta_como_reforco=True, juntar_porta_estribos=juntar)


def test_porta_estribos_juntos_do_negativo_igual():
    _res, antes = _continua(False)
    cima0 = [b for b in antes.barras if b.face == am.SUPERIOR]
    assert sorted(b.papel for b in cima0) == [am.PORTA, am.PORTA, am.PRINCIPAL]
    neg = next(b for b in cima0 if b.papel == am.PRINCIPAL)
    for p in (b for b in cima0 if b.papel == am.PORTA):                # traspasse ℓb da ø10 de cima (à mão)
        assert min(p.s1, neg.s1) - max(p.s0, neg.s0) == pytest.approx(LB_CIMA / 100, abs=2e-3)
    res, agora = _continua(True)
    (cima,) = [b for b in agora.barras if b.face == am.SUPERIOR]
    ini, fim = res.entrada.s_inicio + 0.025, res.entrada.s_fim - 0.025
    assert (cima.qtd, cima.phi, cima.papel) == (2, 10.0, am.PRINCIPAL)
    assert (cima.s0, cima.s1) == (pytest.approx(ini), pytest.approx(fim))
    assert (cima.gancho_e, cima.gancho_d) == (PERNA_MIN, PERNA_MIN)
    # economia: os dois traspasses de 2 barras
    total = lambda arm: sum(b.qtd * (b.s1 - b.s0) for b in arm.barras if b.face == am.SUPERIOR)   # noqa: E731
    assert total(antes) - total(agora) == pytest.approx(2 * 2 * LB_CIMA / 100, abs=1e-2)
    assert am.descobertos(agora.barras, res, am.ParametrosArmacao(porta_na_capacidade=True)) == []


def test_nao_junta_se_passa_de_12_m():
    longe = am.BarraViga(am.SUPERIOR, 2, 10.0, 0.0, 7.0, 12, 0, "negativo de P1 (longo)", 10.0, am.PRINCIPAL)
    porta = am.BarraViga(am.SUPERIOR, 2, 10.0, 6.5, 12.5, 0, 12, "porta-estribos", papel=am.PORTA)
    barras = [longe, porta]
    am._juntar_porta(barras, [])
    assert barras == [longe, porta]


def test_criterios_ligados_no_catalogo():
    from estructo import criterios as cr
    for chave in ("vigas_porta_estribos_como_reforco", "vigas_juntar_porta_estribos"):
        assert cr.valor_efetivo(chave, (), "NBR 6118:2023").valor is True


# ------------------------------------------------------------------------------------------------- D-1738
def test_viga_escolhida_sob_pilar_que_nasce_e_apoio_da_viga_de_concreto_armado():
    """V1 20/50 de (0; 0) a (5; 0) no P1 e na V2 (escolha do LDF); a V2 vai de (5; −3) a (5; 3) entre o P2 e o P4, e
    no encontro (5; 0) nasce o P3. A viga apoia no P1 (s = 0) e na V2 (s = 5)."""
    from estructo.modelo import Pavimento
    from estructo.modelo import elementos as el
    from estructo.vigas import entrada as en

    from test_fatia_viga_grelha import caso
    from test_grelha_pavimento import _pilar
    proj, ed, ter, v1 = caso(q=20.0)
    fund = ed.pavimentos[0]
    ed.pilares = [p for p in ed.pilares if p.nome == "P1"]
    for nome, y in (("P2", -3.0), ("P4", 3.0)):
        _pilar(ed, nome, 5.0, y, fund, fund)
    v2 = el.Viga("V2", b=0.20, h=0.60, pontos=[(5.0, -3.0), (5.0, 3.0)])
    ter.vigas.append(v2)
    v1.apoios = [v2.id]
    ed.pavimentos.append(Pavimento("Cobertura", 6.0, 3.0, "Cobertura"))
    _pilar(ed, "P3", 5.0, 0.0, ter, ter, b=0.20, h=0.20, nasce_em="Viga")
    ent = en.entrada_da_viga(ed, ter.id, v1.id)
    assert [a.nome for a in ent.apoios] == ["P1", "V2"]
    assert not any(v.balanco for v in ent.vaos)
