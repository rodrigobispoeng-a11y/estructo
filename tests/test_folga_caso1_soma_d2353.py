"""D-2353 (Eng. Rodrigo, 16/12/2026): nos momentos de pilar (CARPIL e VTN), a diferença que cabe na folga medida no
próprio TQS, |M(caso «Todas») − M(soma de PP, permanentes e acidentais)| do FOR*.RSX, não conta.

Oráculo (cálculo manual):
- pórtico de uma barra de pilar vertical (0,0,0)–(0,0,3); no caso «Todas» o topo tem My 0,13 e Mz 0,50 tf·m; nos casos
  PP, permanentes e acidentais o topo tem My 0,05 + 0,02 + 0,03 = 0,10 e Mz 0,20 + 0,10 + 0,20 = 0,50 tf·m. Folga do |M|
  menor = |0,13 − 0,10| · 9,80665 = 0,294 kN·m; do maior = 0.
- placar: E 1,36, T 1,21, piso 0 → |E − T| = 0,15; com a folga 0,16 a diferença relativa é 0; com 0,10 é 0,05/1,21.
"""
from __future__ import annotations

import pytest

from estructo.tqs import placar as pl
from estructo.tqs import portico_rsx as pr

TF = 9.80665


def _barra(my_topo, mz_topo):
    # 12 valores: ponta i (pé) e ponta j (topo): N, Vy, Vz, T, My, Mz
    return ((1.0, 0, 0, 0, 0.0, 0.0, 1.0, 0, 0, 0, my_topo, mz_topo),)


def _portico(vtn: bool):
    suf = " - VTN" if vtn else ""
    titulos = (f"Todas permanentes e acidentais dos pavimentos{suf}", f"Peso Próprio{suf}",
               f"Cargas permanentes{suf}", f"Cargas acidentais{suf}")
    por = pr.PorticoTQS({1: (0.0, 0.0, 0.0), 2: (0.0, 0.0, 3.0)}, {1: (1, 2)}, titulos)
    casos = [_barra(0.13, 0.50), _barra(0.05, 0.20), _barra(0.02, 0.10), _barra(0.03, 0.20)]
    lance = pr.LanceXY("P1", 1, 0.0, 0.0, 0.0, 3.0, 10.0, 9.0, 5.0, 1.2, 0.2)
    return por, casos, lance


@pytest.mark.parametrize("vtn", [False, True])
def test_folga_pelo_proprio_tqs(vtn):
    por, casos, lance = _portico(vtn)
    f = pr.folgas_caso_todas(por, casos, 0, vtn, [lance])
    maior, menor = f[("P1", 1)]
    assert maior == pytest.approx(0.0, abs=1e-9)
    assert menor == pytest.approx(0.03 * TF, abs=1e-9)


def test_sem_as_partes_sem_folga():
    por, casos, lance = _portico(False)
    por = pr.PorticoTQS(por.nos, por.barras, por.titulos[:2])
    assert pr.folgas_caso_todas(por, casos[:2], 0, False, [lance]) == {}


def test_placar_desconta_a_folga():
    assert pl.diferenca_relativa(1.36, 1.21, 0.0) == pytest.approx(0.15 / 1.21)
    assert pl.diferenca_relativa(1.36, 1.21, 0.0, 0.16) == 0.0
    assert pl.diferenca_relativa(1.36, 1.21, 0.0, 0.10) == pytest.approx(0.05 / 1.21)


def test_comparacao_vtn_usa_a_folga():
    por, casos, lance = _portico(True)
    trechos = pr.trechos_de_pilar(por, casos[0])
    lance = pr.LanceXY("P1", 1, 0.0, 0.0, 0.0, 3.0, 10.0, 9.0, 0.50 * TF, 0.10 * TF, 0.2)   # o Estructo = a soma
    sem = pr.comparar(trechos, [lance], "caso", True)[0].linhas
    com = pr.comparar(trechos, [lance], "caso", True, folgas=pr.folgas_caso_todas(por, casos, 0, True, [lance]))[0].linhas
    l_sem = next(x for x in sem if x.grandeza == "|M| menor das pontas")
    l_com = next(x for x in com if x.grandeza == "|M| menor das pontas")
    assert l_sem.situacao == "fora" and l_com.situacao == "dentro"
    assert l_com.folga == pytest.approx(0.03 * TF)


def test_comparacao_carpil_usa_a_folga():
    """CARPIL P9 piso 8 da obra-padrão (0,12 e 0,51 tf·m): o |M| menor 0,12 · 9,80665 = 1,18 kN·m; o Estructo 1,36.
    Sem folga, fora (|E − T| = 0,18 > limite); com a folga do RSX 0,16, dentro."""
    from estructo.tqs import comparar_pilares as cp
    from estructo.tqs import resultados_pilares as rp
    carpil = [rp.PisoCarpil(1, (rp.BarraCarpil(1, 736, 1, 0.12, 0.51, 16.26, 0.08, 0.39, 17.38),))]
    est = [cp.LanceEstructo(1, "Piso 1", 20, 40, 16.26 * TF, 17.38 * TF, m_maior=0.51 * TF, m_menor=1.36, piso=1)]

    def linha(folgas):
        c = cp.comparar_pilar("P9", [], [], carpil, est, 200.0, m_max_grupo=10.0, folgas=folgas)
        return next(x for x in c.linhas if x.grandeza == "|M| máx, eixo de menor momento (G + Q)")
    assert linha(None).situacao == "fora"
    com = linha({("P9", 1): (0.0, 0.16)})
    assert com.situacao == "dentro" and com.folga == 0.16
