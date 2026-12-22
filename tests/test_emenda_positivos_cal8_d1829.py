"""CAL.8 (calibração do detalhamento contra o TQS, 11/12/2026): emenda dos positivos corridos onde a barra passaria
de 12 m.

Achado na OBRA-3 R02 (V29, seis vãos de P25 a P902): os positivos 2 ø10 correm em duas barras (D-1828) que partem no
P9 porque a barra inteira passaria de 12 m. O TQS sobrepõe as duas sobre o P9 (N4 até 29 cm além da face esquerda, N5
desde 33,5 cm antes da face direita: 22,5 cm de traspasse); o Estructo parava cada uma 10φ além da face, deixava um vão
livre de 20 cm no meio do pilar de 40 cm e punha um reforço 2 ø10 C=75. D-1829: emenda por traspasse sobre o apoio
(18.3.2.4, último parágrafo; 9.5.2.2.1).

Oráculos à mão (fck 25, CA-50, c = 2,5 cm, ø5 nos estribos, ø12,5 nas barras, 20/50, pilares de 20 cm; dois vãos de
6,5 m, centros 0; 6,5; 13 m, q = 12 kN/m → 2 ø12,5 por vão e a barra inteira com 13,15 m de reto, que não junta):
- fbd = 2,25·0,7·0,3·25^(2/3)/1,4 = 2,886 MPa (9.3.2.1); ℓb = (12,5/4)·434,8/2,886 = 47,08 cm ≥ 25φ (9.4.2.4);
- só gravidade: no P2 o positivo da decalada é nulo, ℓ0t = ℓ0t,mín = máx(0,3·2·47,08 = 28,25; 15φ = 18,75; 20) =
  28,25 → 30 cm (de 5 em 5 cm); centrado no eixo 6,50: barra 1 até 6,65 e barra 2 desde 6,35 (antes 6,525 e 6,475,
  10φ além das faces 6,40 e 6,60);
- com uma combinação de M = +22 kN·m constante (vento): MRd de 2 ø12,5 (As = 2,454 cm²; d = 50 − 2,5 − 0,5 − 0,625 =
  46,375 cm; x = 2,454·43,48/(0,85·1,786·20·0,8) = 4,394 cm; z = d − 0,4x = 44,62 cm) = 47,61 kN·m; ℓb,nec = 47,08 ·
  22/47,61 = 21,76 cm (9.4.2.5, As,calc/As,ef ≤ Md/MRd); ℓ0t = 2·21,76 = 43,5 → 45 cm: até 6,725 e desde 6,275.
"""
from __future__ import annotations

import math

import pytest

from estructo.vigas import armacao as am
from estructo.vigas import dimensionamento as dm
from estructo.vigas.esforcos import DIGITADO, ELU, DiagramaViga, EsforcoViga

from test_vigas_v6_armacao import PASSO, _dois_vaos, _par, _viga


@pytest.fixture(autouse=True)
def _sem_abertura_do_vibrador(monkeypatch):
    monkeypatch.setattr(am.ParametrosArmacao, "vibrador_na", lambda self, face: 0.0)


L = 6.5


def _constante(m: float) -> DiagramaViga:
    xs = tuple(i * PASSO for i in range(int(round(2 * L / PASSO)) + 1))
    return DiagramaViga("ELU2", ELU, xs, tuple(m for _ in xs), tuple(0.0 for _ in xs))


def test_oraculos_a_mao():
    fbd = 2.25 * 0.7 * 0.3 * 25 ** (2 / 3) / 1.4
    assert fbd == pytest.approx(2.886, abs=1e-3)
    lb = 12.5 / 4 * 500 / 1.15 / fbd / 10                      # cm
    assert lb == pytest.approx(47.08, abs=0.01)
    assert max(0.3 * 2 * lb, 15 * 1.25, 20.0) == pytest.approx(28.25, abs=0.01)
    as_ = 2 * math.pi * 1.25 ** 2 / 4
    x = as_ * 50 / 1.15 / (0.85 * 2.5 / 1.4 * 20 * 0.8)
    mrd = as_ * 50 / 1.15 * (46.375 - 0.4 * x) / 100           # kN·m
    assert x == pytest.approx(4.394, abs=1e-3)
    assert mrd == pytest.approx(47.61, abs=0.01)
    assert 2 * lb * 22 / mrd == pytest.approx(43.5, abs=0.1)


def _armar(diagramas, emendar: bool):
    res = dm.dimensionar_viga(_viga([0.0, L, 2 * L]), EsforcoViga("V1", DIGITADO, diagramas), _par())
    par = am.ParametrosArmacao(juntar_positivos_apoios=True, emendar_positivos_apoio=emendar)
    return res, am.armar_viga(res, par)


def _positivos(arm):
    return sorted((b for b in arm.barras if b.face == am.INFERIOR and b.papel == am.PRINCIPAL), key=lambda b: b.s0)


def test_sem_o_criterio_cada_barra_para_dez_phi_alem_da_face():
    _res, arm = _armar((_dois_vaos(12.0, L),), False)
    p1, p2 = _positivos(arm)
    assert (p1.s1, p2.s0) == pytest.approx((6.4 + 0.125, 6.6 - 0.125))


def test_so_gravidade_emenda_com_o_minimo():
    res, arm = _armar((_dois_vaos(12.0, L),), True)
    p1, p2 = _positivos(arm)
    assert (p1.qtd, p1.phi, p2.qtd, p2.phi) == (2, 12.5, 2, 12.5)
    assert p1.s0 == pytest.approx(-0.075) and p2.s1 == pytest.approx(13.075)
    assert (p1.s1, p2.s0) == pytest.approx((6.65, 6.35))
    assert p1.comprimento <= am.COMPRIMENTO_MAXIMO_CM and p2.comprimento <= am.COMPRIMENTO_MAXIMO_CM
    assert any("D-1829" in c[2] and "ℓ0t = 30 cm" in c[2] for c in arm.comprimentos)
    assert [x for x in am.descobertos(arm.barras, res) if x[0] == am.INFERIOR] == []


def test_com_positivo_no_apoio_emenda_pelo_lb_nec():
    res, arm = _armar((_dois_vaos(12.0, L), _constante(22.0)), True)
    p1, p2 = _positivos(arm)
    assert (p1.qtd, p1.phi, p2.qtd, p2.phi) == (2, 12.5, 2, 12.5)
    assert (p1.s1, p2.s0) == pytest.approx((6.725, 6.275))
    assert any("D-1829" in c[2] and "ℓ0t = 45 cm" in c[2] for c in arm.comprimentos)
    inferiores = [b for b in arm.barras if b.face == am.INFERIOR]
    assert not any(b.descricao.startswith("reforço") for b in inferiores)     # a emenda cobre o positivo do apoio
    assert [x for x in am.descobertos(arm.barras, res) if x[0] == am.INFERIOR] == []


def test_emenda_que_passaria_de_12_m_fica_como_estava():
    """Barras fictícias à mão: a da esquerda já com 1 195 cm não cabe a emenda; ficam as pontas de antes."""
    viga = _viga([0.0, 11.5, 13.0])
    v1, v2 = viga.vaos
    b1 = am.BarraViga(am.INFERIOR, 2, 12.5, -0.075, 11.525, 30, 0.0, "positivo do vão 1 (até os apoios)", 9.0,
                      am.PRINCIPAL)
    b2 = am.BarraViga(am.INFERIOR, 2, 12.5, 11.475, 13.075, 0.0, 30, "positivo do vão 2 (até os apoios)", 9.0,
                      am.PRINCIPAL)
    chamadas = []

    def emenda(a, b, ap):
        chamadas.append(ap.nome)
        return None
    barras = [b1, b2]
    am._juntar_positivos(barras, viga.vaos, {1: b1, 2: b2}, viga, [], emenda)
    assert chamadas == ["P2"]                      # parte no P2 só pelos 12 m: a emenda é tentada
    assert barras == [b1, b2]


def test_criterio_no_catalogo_e_no_processamento():
    from estructo import criterios as cr
    assert cr.valor_efetivo("vigas_emendar_positivos_apoio", (), "NBR 6118:2023").valor is True
    import inspect
    from estructo.vigas import processamento as vpr
    assert "emendar_positivos_apoio=bool(v(\"vigas_emendar_positivos_apoio\"))" in inspect.getsource(vpr)
