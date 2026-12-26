"""VN.1: janela da calculadora de vento. O cálculo é o do núcleo (oráculos em test_calculadora_vento_vn1.py); aqui se confere a ligação."""
from __future__ import annotations

import pytest

from estructo import unidades as un
from estructo.cargas import calculadora_vento as cv
from estructo.modelo import pre_moldado as pm
from tests.test_edificio_metalico_met20a import _edificio, _projeto


@pytest.fixture
def calc(qtbot):
    from estructo_ui.janelas.calculadora_vento import CalculadoraVento
    c = CalculadoraVento()
    qtbot.addWidget(c)
    return c


def escolher(caixa, chave) -> None:
    caixa.setCurrentIndex(caixa.findData(chave))


def textos(tabela, coluna: int) -> list[str]:
    return [tabela.item(i, coluna).text() for i in range(tabela.rowCount())]


def test_so_abre_no_edificio_metalico_com_o_vento_dele(qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    ed = _edificio()
    ed.tipo_estrutura = pm.MOLDADA_NO_LOCAL
    ed.vento.v0, ed.vento.categoria, ed.vento.s3 = 45.0, "III", 0.95
    p = _projeto(ed)
    j.definir_projeto(p)
    j.registro.executar("calculadora.vento")
    assert getattr(j, "_calculadora_vento", None) is None and "metálico" in j.statusBar().currentMessage()
    ed.tipo_estrutura = pm.METALICA
    j.definir_projeto(p)
    j.registro.executar("calculadora.vento")
    c = j._calculadora_vento
    qtbot.addWidget(c)
    qtbot.waitUntil(lambda: c.resultado is not None, timeout=60000)
    d = c.resultado.dados
    assert (d.v0, d.categoria, d.s3) == (45.0, "III", 0.95)


@pytest.mark.parametrize("tipo", cv.TIPOS)
def test_todo_tipo_mostra_casos_e_desenha(calc, tipo):
    calc.largura.setValue(12.0)
    calc.flecha.setValue(2.0)
    escolher(calc.tipo, tipo)
    assert calc.estado.estado == "desatualizado" and calc.croqui.incidencia is None
    assert calc.calcular()
    for k in range(calc.caso.count()):
        calc.caso.setCurrentIndex(k)
        assert calc.croqui.incidencia is calc.resultado.incidencias[k] and not calc.croqui.grab().isNull()
    assert calc.forcas.rowCount() and calc.todos.rowCount()
    assert calc.secoes["Aberturas"].isHidden() == (tipo not in cv.FECHADAS)


def test_tabela_segue_o_caso_e_o_cpi(calc):
    calc.caso.setCurrentIndex(calc.caso.findText("Vento a 90°"))
    calc.cpi.setCurrentIndex(1)
    i = textos(calc.tabela, 0).index("Água esquerda")
    # oráculo do núcleo: q = 0,900 kN/m²; (−1,2 + 0,3)·0,900 = −0,810 kN/m², e × 5 m entre pórticos = −4,05 kN/m
    assert [calc.tabela.item(i, j).text() for j in (1, 2, 3)] == ["−1,20", "−0,30", "−0,90"]
    for coluna, valor, grandeza, unidade in ((4, -0.810, "pressao", calc.u_pressao), (5, -4.05, "forca_por_comprimento", calc.u_linear)):
        numero = float(calc.tabela.item(i, coluna).text().split()[0].replace("−", "-").replace(",", "."))
        assert numero == pytest.approx(un.de_interna(valor, grandeza, unidade), abs=0.002)


def test_dado_fora_da_norma_limpa_o_resultado(calc):
    escolher(calc.tipo, cv.ISOLADA_DUAS)
    calc.largura.setValue(20.0)
    assert not calc.calcular() and calc.estado.estado == "falha" and "ltura livre" in calc.erro.text()
    assert calc.resultado is None and calc.tabela.rowCount() == 0 and calc.caso.count() == 0


def test_mapa_sugere_a_velocidade(qtbot):
    from estructo.normas.isopletas import ler_mapa
    from estructo_ui.janelas.calculadora_vento import DialogoMapa
    d = DialogoMapa(ler_mapa())
    qtbot.addWidget(d)
    assert not d.ok.isEnabled()
    d._clicou(-5000.0, -5000.0)
    assert d.v0 is None and not d.ok.isEnabled()


def test_exporta_o_memorial(calc, tmp_path):
    pdf = calc.exportador.exportar_pdf(str(tmp_path / "vento"))
    assert open(pdf, "rb").read(5) == b"%PDF-"
