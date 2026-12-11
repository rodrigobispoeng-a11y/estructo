"""CAL.11 (D-2002, 11/12/2026): grampos de suspensão da bitola de menor peso.

Depois de a reação da viga que termina na outra voltar (PR da CAL.11), toda viga apoiada ganhou grampos ø10 (D-405, a
bitola dos exemplos do escritório): uma carga de 1 kN levava 1 grampo ø10. A As,susp é a mesma (18.3.6: Rd/fywd,
somada à da cortante); só a bitola muda, de φ do estribo até ø10, a de menor peso n·A1·C, sem deixar o espaçamento
com os estribos da zona abaixo de 7 cm (vibrador).

Oráculos à mão (CA-50, fywd = 43,48 kN/cm²; estribo ø5 14 × 46 cm externo, c/20; zona de 50 cm):
- fundo = ⌊14 − 2·0,5⌋ = 13; perna = ⌊46 − 0,5⌋ = 45; dobra 8φ + 2,5φ + φ = 11,5φ: ø5 6, ø6,3 8, ø8 10, ø10 12 cm;
  C = 2·(45 + dobra) + 13: ø5 115, ø6,3 119, ø8 123, ø10 127 cm.
- 10 kN: As = 0,230 cm²; 1 grampo de qualquer bitola; o mais leve é 1 ø5 (0,19635·115 = 22,6 contra 99,7 do ø10).
- 120 kN: As = 2,760 cm²; ø5 n = ⌈2,760/0,3927⌉ = 8 (8·0,19635·115 = 180,6); ø6,3 n = 5 (185,5); ø8 n = 3 (185,5);
  ø10 n = 2 (199,5). 8 ø5 em 50 cm com os estribos c/20: s = 1/(1/20 + 8/50) = 4,8 cm < 7: fora. ø6,3: 1/(1/20 + 5/50)
  = 6,7 < 7: fora. ø8: 1/(1/20 + 3/50) = 9,1 cm: fica 3 ø8.
"""
import math
from types import SimpleNamespace

import pytest

from estructo.vigas import armacao as am

FYD = 50 / 1.15


def _g(rd: float, leve: bool):
    arm = SimpleNamespace(grampos=[], comprimentos=[])
    base = SimpleNamespace(phi=5.0, b=14.0, h=46.0, s=20.0)
    cg = am.CargaIndireta("V9", 2.0, rd, 0.14, 0.40)
    return am._grampos(arm, base, cg, am.ParametrosArmacao(grampo_mais_leve=leve), FYD, 1.75, 2.25)


def test_oraculos_a_mao():
    assert FYD == pytest.approx(43.48, abs=0.01)
    assert [am.perna_minima(p) for p in (5.0, 6.3, 8.0, 10.0)] == [6, 8, 10, 12]
    assert math.ceil(120 / FYD / (2 * math.pi * 0.5 ** 2 / 4)) == 8
    assert 1 / (1 / 20 + 3 / 50) == pytest.approx(9.09, abs=0.01)


def test_padrao_avulso_e_o_10():
    g = _g(10.0, False)
    assert (g.qtd, g.phi, g.comprimento) == (1, 10.0, 127)


def test_carga_pequena_um_grampo_de_5():
    g = _g(10.0, True)
    assert (g.qtd, g.phi, g.largura, g.perna, g.gancho, g.comprimento) == (1, 5.0, 13, 45, 6, 115)


def test_carga_grande_respeita_o_vibrador():
    g = _g(120.0, True)
    assert (g.qtd, g.phi, g.comprimento) == (3, 8.0, 123)


def test_criterio_no_catalogo_e_no_processamento():
    from estructo import criterios as cr
    assert cr.valor_efetivo("vigas_suspensao_grampo_mais_leve", (), "NBR 6118:2023").valor is False
    import inspect
    from estructo.vigas import processamento as vpr
    assert "grampo_mais_leve=bool(v(\"vigas_suspensao_grampo_mais_leve\"))" in inspect.getsource(vpr)
