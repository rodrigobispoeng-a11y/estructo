"""D-2493 (VI.11c3f, 22/12/2026): a folga do .GRE com 3 casas (D-2354) também nas linhas de aço do RELGER
(`GRUPOS_FOLGA_VARIANTE_ACO`). Ligada por padrão no `validar_obra` pelo Eng. Rodrigo em 22/12/2026 (cartão); desliga com
`--sem-folga-tres-casas-aco`.

Oráculo (cálculo manual, obra-padrão Tipo V8 vão 1, «As apoio dir. (−)» no P9):
- T 6,23 cm² (RELGER, 3 ø16), E 6,43 (2 ø20), E(3 casas) 6,23 → folga |6,23 − 6,43| = 0,20.
- limite ±0,13 (texto do critério): |E − T| = 0,20 > 0,13 → fora; com a folga 0,20 ≤ 0,33 → dentro.
- placar: piso 0 → (0,20 − 0,20) / 6,23 = 0 (sem a folga: 0,20 / 6,23 = 3,2 %).
- sem pedir (grupos da D-2354) a linha de flexão fica como estava.
"""
from __future__ import annotations

import pytest

from estructo.tqs import comparar_vigas as cv
from estructo.tqs import placar as pl


def _comp(e_as: float, e_asw: float) -> cv.ComparacaoViga:
    c = cv.ComparacaoViga("Tipo · V8")
    c.linhas = [cv.Linha("V8", 1, "Flexão", "As apoio dir. (−)", "cm²", 6.23, e_as, situacao=cv.FORA,
                         criterio="TOLERÂNCIAS v1 item 13 · limite ±0,13"),
                cv.Linha("V8", 1, "Cisalhamento", "Asw", "cm²/m", 1.70, e_asw, situacao=cv.OK,
                         criterio="TOLERÂNCIAS v1 item 14 · limite ±0,09")]
    return c


def test_aco_ganha_folga_quando_pedido():
    base, var = [_comp(6.43, 1.70)], [_comp(6.23, 1.72)]
    n = cv.com_folga_da_variante(base, var, "do .GRE com 3 casas", cv.GRUPOS_FOLGA_VARIANTE_ACO)
    assert n == 2
    flx, asw = base[0].linhas
    assert flx.folga == pytest.approx(0.20)
    assert flx.situacao == cv.OK
    assert "folga do .GRE com 3 casas 0,20 (D-2354)" in flx.criterio
    assert pl.diferenca_relativa(flx.estructo, flx.tqs, 0.0, flx.folga) == pytest.approx(0.0, abs=1e-9)
    assert pl.diferenca_relativa(flx.estructo, flx.tqs, 0.0) == pytest.approx(0.20 / 6.23)
    assert asw.folga == pytest.approx(0.02) and asw.situacao == cv.OK


def test_padrao_da_d2354_nao_muda():
    base = [_comp(6.43, 1.70)]
    assert cv.com_folga_da_variante(base, [_comp(6.23, 1.72)], "do .GRE com 3 casas") == 0
    assert base[0].linhas[0].folga == 0.0 and base[0].linhas[0].situacao == cv.FORA


def test_grupos_do_aco_contem_os_da_d2354():
    assert set(cv.GRUPOS_FOLGA_VARIANTE) <= set(cv.GRUPOS_FOLGA_VARIANTE_ACO)
    assert {"Flexão", "Cisalhamento"} <= set(cv.GRUPOS_FOLGA_VARIANTE_ACO)


def _validar_obra():
    import importlib.util
    from pathlib import Path
    caminho = Path(__file__).resolve().parents[1] / "tools" / "validar_obra.py"
    spec = importlib.util.spec_from_file_location("validar_obra_d2493", caminho)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.mark.parametrize(("extra", "esperado"), [([], True), (["--sem-folga-tres-casas-aco"], False)])
def test_validar_obra_liga_a_folga_do_aco_por_padrao(monkeypatch, extra, esperado):
    """Decisão do Eng. Rodrigo (22/12/2026): a folga das 3 casas no aço é o padrão do placar."""
    vo = _validar_obra()
    pedido = {}

    def falso(*args):
        pedido["aco"] = args[-1]
        return {}

    monkeypatch.setattr(vo, "validar", falso)
    assert vo.main(["tqs", "saida", *extra]) == 0
    assert pedido["aco"] is esperado
