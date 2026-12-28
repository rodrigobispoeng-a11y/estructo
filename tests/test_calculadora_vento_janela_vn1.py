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
    assert calc.forcas.rowCount() and (calc.todos.rowCount() or tipo in cv.ABERTAS)              # as abertas só têm forças
    assert calc.secoes["Aberturas"].isHidden() == (tipo not in (*cv.FECHADAS, *cv.REDONDAS))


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


def test_carga_por_terca_como_o_notus(calc):
    # duas águas, 10°, vento a 90°, terças a 2 m e cpi de −0,332: o Notus dá 1,5618 kN/m na água de barlavento. (1,2 − 0,33)·0,900·2 = 1,566
    escolher(calc.aberturas, cv.DIGITADO)
    calc.cpi_max.setValue(-0.33)
    calc.cpi_min.setValue(-0.33)
    assert calc.calcular()
    calc.caso.setCurrentIndex(calc.caso.findText("Vento a 90°"))
    texto = calc.tabela.item(textos(calc.tabela, 0).index("Água esquerda"), 6).text()
    assert float(texto.split()[0].replace("−", "-").replace(",", ".")) == pytest.approx(un.de_interna(-1.5618, "forca_por_comprimento", calc.u_linear), abs=0.01)
    assert calc.tabela.item(textos(calc.tabela, 0).index("Lateral esquerda (barlavento)"), 6).text() == ""


def test_salva_e_abre_o_calculo(calc, qtbot, tmp_path):
    escolher(calc.tipo, cv.MARQUISE)
    calc.largura.setValue(2.5)
    calc.queda.setChecked(True)
    calc.s3_por_vida.setChecked(True)
    calc.vida_util.setValue(100)
    calc.probabilidade.setValue(50)
    escolher(calc.grupo_s3, 2)
    gravado, caminho = calc.dados(), calc.salvar(str(tmp_path / "marquise"))
    assert caminho.endswith(".vento.json")
    from estructo_ui.janelas.calculadora_vento import CalculadoraVento
    outra = CalculadoraVento()
    qtbot.addWidget(outra)
    assert outra.abrir(caminho) and outra.dados() == gravado and outra.grupo_s3.currentData() == 2
    ruim = tmp_path / "ruim.vento.json"
    for campo, valor in (("categoria", '"IX"'), ("tramos", "1000000000000"), ("comprimento", "2000"), ("s3", "NaN")):
        ruim.write_text(f'{{"formato": "estructo-vento", "dados": {{"{campo}": {valor}}}}}', encoding="utf-8")
        assert not outra.abrir(str(ruim)) and campo in outra.erro.text() and outra.dados() == gravado


def test_municipio_da_a_velocidade(qtbot):
    from estructo.normas.isopletas import ler_mapa
    from estructo_ui.janelas.calculadora_vento import DialogoMapa
    d = DialogoMapa(ler_mapa())
    qtbot.addWidget(d)
    d.busca.setText("foz do igua")
    d.busca.returnPressed.emit()
    assert d.v0 == 50.0 and d.ok.isEnabled() and d.busca.text() == "Foz do Iguaçu, PR" and d.mapa.ponto is not None
    d.mapa.escolher(*d.mapa.mapa.limites[:2])
    assert d.v0 is None and d.busca.text() == ""


def test_cilindro_troca_os_campos_e_as_aberturas(calc):
    escolher(calc.aberturas, cv.DOMINANTE)
    escolher(calc.tipo, cv.CILINDRO)
    assert calc.aberturas.currentData() == cv.QUATRO and calc.comprimento.isHidden() and not calc.altura.isHidden()
    escolher(calc.cobertura, cv.TOPO_ABERTO)
    assert calc.secoes["Aberturas"].isHidden() and calc.flecha.isHidden()
    calc.deitado.setChecked(True)
    calc.afastamento.setValue(25.0)
    assert not calc.comprimento.isHidden() and calc.altura.isHidden() and calc.calcular()
    assert "tf/m" in calc.forcas.item(1, 2).text() or "kN/m" in calc.forcas.item(1, 2).text()
    calc.deitado.setChecked(False)
    assert calc.calcular()
    nomes = textos(calc.forcas, 1)
    momento = next(f for f in calc.resultado.incidencias[0].forcas if f.nome == "Momento no nível do terreno")
    texto = calc.forcas.item(nomes.index("Momento no nível do terreno"), 2).text()
    assert float(texto.split()[0].replace(",", ".")) == pytest.approx(un.de_interna(momento.valor, "momento", calc.u_momento), abs=0.01)
    escolher(calc.tipo, cv.DUAS_AGUAS)
    escolher(calc.aberturas, cv.DOMINANTE)
    assert calc.aberturas.currentText() == "Abertura dominante numa face" and calc.aberturas.itemText(0) == "Quatro faces igualmente permeáveis"


@pytest.mark.parametrize("tipo", [cv.ARCO, cv.CUPULA, cv.CILINDRO])
def test_flecha_zero_nao_quebra_a_figura(calc, tipo):
    escolher(calc.cobertura, cv.TOPO_CUPULA)
    escolher(calc.tipo, tipo)
    calc.flecha.setValue(0.0)
    assert not calc.croqui.grab().isNull() and not calc.calcular() and "flecha" in calc.erro.text()
    calc.flecha.setValue(2.0)
    assert not calc.croqui.grab().isNull() and calc.calcular()


def test_exporta_o_memorial_do_cilindro(calc, tmp_path):
    escolher(calc.tipo, cv.CILINDRO)
    assert calc.calcular()
    pdf = calc.exportador.exportar_pdf(str(tmp_path / "silo"))
    assert open(pdf, "rb").read(5) == b"%PDF-"


def test_platibanda_nao_muda_a_inclinacao_desenhada():
    from estructo_ui.janelas.croqui_vento import perfil
    for tipo, topo in ((cv.DUAS_AGUAS, 7.763), (cv.UMA_AGUA, 9.527)):
        d = cv.DadosVento(tipo=tipo, platibanda=5.0)
        assert max(z for _y, z in perfil(d)) == pytest.approx(topo, abs=1e-3)
        assert perfil(d) == perfil(cv.DadosVento(tipo=tipo))


def test_barra_reticulado_e_torre_trocam_os_campos(calc):
    escolher(calc.tipo, cv.BARRA)
    assert calc.altura.isHidden() and calc.largura.isHidden() and calc.indice.isHidden() and not calc.barra.isHidden() and calc.secoes["Aberturas"].isHidden()
    escolher(calc.perfil, "cabo_fino")
    assert calc.extremos.isHidden() and not calc.angulo_corda.isHidden()
    escolher(calc.tipo, cv.RETICULADO)
    assert calc.barra.isHidden() and calc.entre_planos.isHidden() and not calc.comprimento.isHidden() and calc.trechos.isHidden()
    calc.planos.setValue(2)
    escolher(calc.tipo, cv.TORRE)
    assert calc.comprimento.isHidden() and calc.planos.isHidden() and not calc.trechos.isHidden() and not calc.largura_topo.isHidden()
    assert calc.calcular() and calc.abas.currentWidget() is calc.forcas and not calc.abas.isTabVisible(calc.abas.indexOf(calc.tabela))
    escolher(calc.tipo, cv.DUAS_AGUAS)
    assert calc.calcular() and calc.abas.isTabVisible(calc.abas.indexOf(calc.tabela)) and calc.largura_topo.isHidden()


@pytest.mark.parametrize("dados", [cv.DadosVento(tipo=cv.BARRA, perfil="t", barra=0.0603, comprimento=2.0), cv.DadosVento(tipo=cv.BARRA, barra=0.3, extremos=cv.UM_LIVRE),
                                   cv.DadosVento(tipo=cv.BARRA, perfil="fio_liso", barra=0.01, eixo_horizontal=True, afastamento=8.0),
                                   cv.DadosVento(tipo=cv.RETICULADO, comprimento=2.0, altura=12.0, planos=2), cv.DadosVento(tipo=cv.RETICULADO, afastamento=5.0),
                                   cv.DadosVento(tipo=cv.TORRE, largura=2.0, altura=60.0, trechos=30, afastamento=20.0),
                                   cv.DadosVento(tipo=cv.TORRE, secao_torre="triangular", barras="mistas", parte_circular=0.35, barra=0.05)])
def test_figura_e_arquivo_de_barras_e_torres(calc, tmp_path, dados):
    calc.definir_dados(dados)
    assert calc.calcular(), calc.erro.text()
    voltou = calc.dados()
    assert (voltou.barra, voltou.parte_circular, voltou.indice) == pytest.approx((dados.barra, dados.parte_circular, dados.indice))
    for k in range(calc.caso.count()):
        calc.caso.setCurrentIndex(k)
        assert not calc.croqui.grab().isNull()
    with open(calc.exportador.exportar_pdf(str(tmp_path / "vento")), "rb") as pdf:
        assert pdf.read(5) == b"%PDF-"
