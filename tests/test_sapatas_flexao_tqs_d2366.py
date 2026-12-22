"""D-2366: flexão da sapata isolada rígida como o DIMSAP.LST do TQS.

O TQS calcula o momento na seção S1 do CEB-70 recuada do colar (a folga da trapezoidal) para dentro do pilar, com a
pressão bruta no solo (N + PP, sem descontar o peso próprio). O SapataCalc usa a S1 a 0,15·ap da face e a pressão
líquida (q − g). Os dois viram critérios (`sapatas_s1_recua_colar`, `sapatas_flexao_pressao_bruta`), padrão = TQS.

Oráculo (cálculo manual, sapata trapezoidal do exemplo do SapataCalc, centrada):
- B = L = 2,40 m; h = 0,70 m; h0 = 0,25 m; folga (colar) 0,025 m; pilar 0,40 × 0,40 m; γc = 25 kN/m³.
- Nd = 1,4 · 900 = 1260 kN; PP de cálculo com fator 1,4.
- Volume: placa 2,40² · 0,25 = 1,4400 m³; tronco de pirâmide de altura 0,45 m entre 2,40² e 0,45² (pilar + 2 · colar):
  V = 0,45/3 · (5,76 + 0,2025 + √(5,76 · 0,2025)) = 0,15 · (5,9625 + 1,08) = 1,056375 m³; total 2,496375 m³.
- PPd = 1,4 · 25 · 2,496375 = 87,373 kN; pressão bruta por metro de largura: (1260 + 87,373)/2,40 = 561,405 kN/m².
  (com o pilar centrado, σ = (N + PP)/(B·L); por metro de largura L, a carga linear no balanço é σ·L = (N+PP)/B)
- S1 do CEB-70: 0,15 · 0,40 = 0,06 m para dentro da face → s = 0,20 − 0,06 = 0,14 m do eixo; com o colar,
  s = 0,14 − 0,025 = 0,115 m.
- M bruto = (N + PP)/B · (B/2 − s)²/2: s = 0,14 → 561,405 · 1,06²/2 = 315,40 kN·m;
  s = 0,115 → 561,405 · 1,085²/2 = 330,45 kN·m.
"""
import copy
from types import SimpleNamespace

import pytest

from estructo.fundacoes.sapatas.sapatacalc import analysis as an
from estructo.fundacoes.sapatas.sapatacalc import project as pj

N_PP = 1260.0 + 1.4 * 25.0 * (2.4 ** 2 * 0.25 + 0.45 / 3 * (5.76 + 0.2025 + (5.76 * 0.2025) ** 0.5))


def _secoes(**opcoes):
    p = pj.example("Trapezoidal")
    p["footing"]["depth"] = None
    p["settlement"] = None
    p["bearing"] = None
    p["cases"][1]["self_weight_factor"] = 1.4
    p["footing"].update(opcoes)
    a = an.analyze(copy.deepcopy(p))
    r = next(r for r in a["results"] if r["nature"] == "De cálculo")
    return {s["eixo"]: s for s in r["design"]["secoes"]}


def test_padrao_do_sapatacalc_nao_muda():
    s = _secoes()
    assert s["x"]["s"] == pytest.approx(0.14, abs=1e-9)
    # pressão líquida: menor que a bruta (o peso não entra)
    assert s["x"]["M"] < N_PP / 2.4 * 1.06 ** 2 / 2 - 5


def test_pressao_bruta_na_s1_do_ceb():
    s = _secoes(flexao_pressao_bruta=True)
    assert s["x"]["s"] == pytest.approx(0.14, abs=1e-9)
    assert s["x"]["M"] == pytest.approx(N_PP / 2.4 * 1.06 ** 2 / 2, rel=1e-6)     # 315,40 kN·m
    assert s["y"]["M"] == pytest.approx(315.40, abs=0.01)


def test_s1_recua_o_colar_com_a_pressao_bruta():
    s = _secoes(s1_recuo=0.025, flexao_pressao_bruta=True)
    assert s["x"]["s"] == pytest.approx(0.115, abs=1e-9)
    assert s["x"]["M"] == pytest.approx(N_PP / 2.4 * 1.085 ** 2 / 2, rel=1e-6)    # 330,45 kN·m
    assert s["x"]["M"] == pytest.approx(330.45, abs=0.01)


def test_recuo_sozinho_aumenta_o_momento():
    assert _secoes(s1_recuo=0.025)["x"]["M"] > _secoes()["x"]["M"] + 10


def test_criterios_padrao_tqs_e_desligaveis():
    from estructo.criterios import valor_efetivo
    from estructo.fundacoes.sapatas import processamento as psp
    from estructo.modelo import Criterio
    ed = SimpleNamespace(id="E1", norma="NBR 6118:2023")
    assert valor_efetivo("sapatas_s1_recua_colar", (), ed.norma).valor is True
    assert valor_efetivo("sapatas_flexao_pressao_bruta", (), ed.norma).valor is True
    assert psp.flexao_tqs(SimpleNamespace(criterios=()), ed) == (True, True)
    crit = (Criterio("sapatas_s1_recua_colar", False), Criterio("sapatas_flexao_pressao_bruta", False))
    assert psp.flexao_tqs(SimpleNamespace(criterios=crit), ed) == (False, False)
