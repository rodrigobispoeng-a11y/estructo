"""Diagrama de tensões na base das sapatas (Eng. Rodrigo, 28/11/2026). Oráculos à mão (flexão composta, a resultante
no núcleo central: q = N/A·(1 ± 6e/B)):
- base 2 × 3 m, N = 600 kN centrado: q = 600/6 = 100 kPa em todo ponto;
- ex = 0,2 m: q = 100·(1 ± 6·0,2/2) = 160 kPa na borda u = +1 e 40 na u = −1;
- envoltória de ex = +0,2 e ex = −0,2: 160 nas duas bordas e 100 no centro;
- sapata girada de 90° com origem (10, 5) e centro local (0,5; 0): o ponto local (u, v) = (1, 0) do centro vai a
  (10 − 0, 5 + 1,5) = (10, 6,5).
"""
import math

import pytest

from estructo.fundacoes.sapatas import contato as ct
from estructo.fundacoes.sapatas import tensoes_base as tb

# D-2238: oráculos à mão com a carga da viga também no trecho rígido (comportamento anterior)
pytestmark = pytest.mark.usefixtures("carga_viga_no_rigido_antes_d2238")


def _sapata(combs, angulo=0.0, origem=(0.0, 0.0), uc=0.0, sigma=None):
    itens = [tb.CombinacaoBase(n, nat, ct.resolver(2.0, 3.0, 600.0, ex, 0.0), True) for n, nat, ex in combs]
    return tb.TensaoSapata("s", "S1", "p", origem, angulo, uc, 0.0, 2.0, 3.0, -1.5, sigma, itens)


def test_pressao_flexao_composta_e_envoltoria():
    s = _sapata([("C1", "característica", 0.0)])
    assert s.pressao("C1", [0.0, 0.9, -0.9], [0.0, 1.2, -1.4]) == pytest.approx([100.0] * 3)
    s = _sapata([("C1", "característica", 0.2), ("C2", "característica", -0.2), ("E1", "cálculo", 0.0)])
    assert s.pressao("C1", [1.0, -1.0], [0.0, 0.0]) == pytest.approx([160.0, 40.0])
    assert s.pressao(tb.ENVOLTORIA, [1.0, -1.0, 0.0], [0.0, 0.0, 0.0]) == pytest.approx([160.0, 160.0, 100.0])
    q, p = s.maximo(tb.ENVOLTORIA)
    assert q == pytest.approx(160.0) and abs(p[0]) == pytest.approx(1.0)
    assert s.nomes() == [tb.ENVOLTORIA, "C1", "C2", "E1"]
    assert s.fracao_comprimida(tb.ENVOLTORIA) == pytest.approx(1.0)


def test_comparacao_com_a_tensao_admissivel():
    s = _sapata([("C1", "característica", 0.2), ("E1", "cálculo", 0.0)], sigma=150.0)
    assert s.atende(tb.ENVOLTORIA) is False            # 160 > 150
    assert s.atende("E1") is None                      # combinação de cálculo: sem veredito
    s = _sapata([("C1", "característica", 0.2)], sigma=160.0)
    assert s.atende(tb.ENVOLTORIA) is True
    assert _sapata([("C1", "característica", 0.2)]).atende(tb.ENVOLTORIA) is None


def test_planta_e_malha():
    s = _sapata([("C1", "característica", 0.2)], angulo=math.pi / 2, origem=(10.0, 5.0), uc=0.5)
    assert s.para_planta(1.0, 0.0) == pytest.approx((10.0, 6.5))
    pts, tri = tb.malha(s, "C1", n=4)
    assert len(pts) == 25 and len(tri) == 32
    assert max(q for _x, _y, q in pts) == pytest.approx(160.0) and min(q for _x, _y, q in pts) == pytest.approx(40.0)


def test_sapatas_do_edificio_exemplo():
    """As sapatas do edifício-exemplo: a da alavanca fica nos avisos; as outras com combinações e pressão > 0."""
    from estructo.modelo import arquivo
    proj = arquivo.abrir("exemplos/Edificio-exemplo-completo.estr")
    ed = proj.edificios[0]
    ts, avisos = tb.tensoes_das_sapatas(proj, ed)
    assert ts and any("alavanca" in a for a in avisos)
    for s in ts:
        q, _p = s.maximo(tb.ENVOLTORIA)
        assert q > 0 and len(s.combinacoes) > 1


def test_botao_tensoes_no_solo_no_portico(qtbot):
    """No pórtico do edifício-exemplo, «Tensões no solo» desenha a base de cada sapata em cor, com isolinhas, os
    valores e a legenda na unidade de pressão do projeto; a tabela lista as sapatas; trocar a combinação refaz;
    na grelha de um pavimento o botão fica desligado."""
    from estructo import unidades as un
    from estructo.analitico import vista as va
    from estructo.modelo import arquivo
    from estructo_ui.janelas.visualizador_esforcos import VisualizadorEsforcos
    proj = arquivo.abrir("exemplos/Edificio-exemplo-completo.estr")
    ed = proj.edificios[0]
    j = VisualizadorEsforcos(proj, ed, "", "My", em_segundo_plano=False)
    qtbot.addWidget(j)
    assert "Fundação" in j.titulos_grupos and j.acao_tensoes_solo.isEnabled()
    j.acao_tensoes_solo.setChecked(True)
    ts, _av = j.tensoes_solo
    assert {"solo", "contorno", "valores", "legenda"} <= set(j._atores)
    assert j._atores["legenda"][0].GetTitle() == f"Unidade: {un.unidade_de_apresentacao('pressao')}"
    assert j.tabela.rowCount() == len(ts) and j.tabela.horizontalHeaderItem(0).text() == "Sapata"
    assert j.combinacao_solo.currentData() == tb.ENVOLTORIA and j.combinacao_solo.count() > 2
    j.combinacao_solo.setCurrentIndex(1)
    assert j.titulo_dados.text().startswith(f"Tensões no solo • {j.combinacao_solo.currentData()}")
    j.acao_tensoes_solo.setChecked(False)
    assert "solo" not in j._atores
    chave = next(k for _r, k in va.modelos_do_edificio(ed) if k)
    j.modelo.setCurrentIndex(j.modelo.findData(chave))
    assert not j.acao_tensoes_solo.isEnabled()
