"""PS.4: a janela de cálculo da piscina (veredito, mapa de tensões no solo e armaduras)."""
import sys

import pytest

sys.path.insert(0, "tests")
from test_piscina_ps3_modelo import _edificio

from estructo.modelo import piscinas as ps
from estructo_ui.janelas import calculo_piscina as jcp


def test_cor_da_tensao():
    assert jcp.cor_da_tensao(-1.0, -1.0, 10.0) == jcp.COR_TRACAO
    assert jcp.cor_da_tensao(0.0, 0.0, 10.0) == jcp.ESCALA[0]
    assert jcp.cor_da_tensao(10.0, 0.0, 10.0) == jcp.ESCALA[-1]


def test_janela_mostra_veredito_mapa_e_armaduras(qtbot):
    e, pav, pis = _edificio()
    j = jcp.JanelaCalculoPiscina(None, e, pav, pis)
    qtbot.addWidget(j)
    assert j.calculo is not None
    assert j.veredito.rowCount() == 6
    assert j.combinacao.count() == 3                  # sem lençol: vazia seca, cheia sem reaterro, cheia com solo
    assert j.combinacao.currentText().startswith("Cheia")   # abre na combinação da σ máxima
    base = len(j.calculo.elementos_da_base())
    assert len(j.mapa.valores) == base and max(j.mapa.valores) == pytest.approx(j.calculo.pico_solo()[0])
    assert j.armaduras.rowCount() == len(j.calculo.dimensionamento.armaduras)


def test_piscina_da_selecao_ou_unica():
    _e, pav, pis = _edificio()
    assert ps.piscina_da_selecao_ou_unica(pav, []) is pis
    assert ps.piscina_da_selecao_ou_unica(pav, [pav.paredes[0].id]) is pis
    pav.piscinas.append(ps.Piscina(nome="PIS2"))
    assert ps.piscina_da_selecao_ou_unica(pav, []) is None


def test_comando_calcular_piscina_abre_pela_arvore(qtbot):
    """Geotecnia › Piscinas › Calcular piscina com a piscina escolhida (aqui, a única do edifício)."""
    from estructo.modelo import Obra, Projeto
    from estructo_ui.janela_principal import JanelaPrincipal
    e, _pav, pis = _edificio()
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.definir_projeto(Projeto(obra=Obra("X", autores=["A"]), edificios=[e]))
    janela = j.calcular_piscina()
    assert janela is not None and janela.piscina is pis and janela.calculo is not None
    qtbot.addWidget(janela)


def test_cor_do_esforco_divergente():
    assert jcp.cor_do_esforco(0.0, 5.0) == jcp.DIVERGENTE[3]
    assert jcp.cor_do_esforco(-5.0, 5.0) == jcp.DIVERGENTE[0]
    assert jcp.cor_do_esforco(5.0, 5.0) == jcp.DIVERGENTE[-1]
    assert jcp.cor_do_esforco(1.0, 0.0) == jcp.DIVERGENTE[3]


def test_abas_esforcos_e_memoria(qtbot):
    e, pav, pis = _edificio()
    j = jcp.JanelaCalculoPiscina(None, e, pav, pis)
    qtbot.addWidget(j)
    c = j.calculo
    assert [j.abas.tabText(i) for i in range(j.abas.count())] == ["Tensões no solo", "Esforços", "Memória"]
    assert j.superficie.count() == len(c.resultado.malha.superficies)
    assert j.combinacao_esf.count() == len(c.resultado.combinacoes)
    j.superficie.setCurrentIndex(0)
    j.grandeza.setCurrentIndex(j.grandeza.findData("mb"))
    comb = j.combinacao_esf.currentData()
    esperado = [v for _p, v in c.mapa_esforcos(0, comb, "mb")]
    assert j.mapa_esf.valores == pytest.approx(esperado)
    assert j.legenda_esf.vmax == pytest.approx(max(abs(v) for v in esperado))
    assert j.memoria.toPlainText().startswith(f"PISCINA {pis.nome}")
    assert "5. ARMADURAS" in j.memoria.toPlainText()
