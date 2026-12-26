"""MET.5: janela da calculadora de perfil metálico. O cálculo é o do núcleo (oráculos em test_aco_barra_carregada_met5.py);
aqui se confere a ligação: botão, unidades, busca do mais leve, figuras e memorial."""
from __future__ import annotations

import pytest
from PySide6.QtWidgets import QTableWidgetItem

from estructo import unidades as un
from estructo.aco import barra_carregada as bc


@pytest.fixture
def calc(qtbot):
    from estructo_ui.janelas.calculadora_perfil_metalico import (
        CalculadoraPerfilMetalico,
    )
    c = CalculadoraPerfilMetalico()
    qtbot.addWidget(c)
    return c


def _acao(calc, linha, coluna, texto):
    calc.acoes.setItem(linha, coluna, QTableWidgetItem(texto))


def test_botao_abre_a_calculadora(qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.registro.executar("calculadora.perfil_metalico")
    qtbot.waitUntil(lambda: j._calculadora_perfil_metalico.resultado is not None, timeout=60000)
    qtbot.addWidget(j._calculadora_perfil_metalico)
    assert j._calculadora_perfil_metalico.resultado.ok


def test_acoes_chegam_ao_calculo_em_kn(calc):
    _acao(calc, 0, 0, "1,5")
    _acao(calc, 2, 3, "-2")
    assert calc.estado.estado == "desatualizado" and calc.barra.resultado is None
    d = calc.dados()
    assert d.permanente.q == pytest.approx(un.para_interna(1.5, "forca_por_comprimento", calc.u_q))
    assert d.vento.n == pytest.approx(un.para_interna(-2, "forca", calc.u_f))
    assert calc.calcular() and calc.barra.resultado is calc.resultado and "Tração" in {v.nome for v in calc.resultado.verificacoes}


def test_acao_que_nao_e_numero_diz_qual(calc):
    _acao(calc, 1, 0, "abc")
    assert "Variável Q" in calc.erro.text()
    assert not calc.calcular() and calc.estado.estado == "falha" and calc.verificacoes.rowCount() == 0


def test_mais_leve_troca_o_perfil_e_a_familia(calc):
    calc.familia.setCurrentText("CS soldado")
    calc.busca.definir_valor(True)
    assert calc.achar_mais_leve()
    r = calc.resultado
    assert r.ok and calc.perfil.currentText() == r.secao.nome and calc.familia.currentText() != "CS soldado"
    assert bc.massa(r.secao) == min(bc.massa(bc.mais_leve(calc.dados(), [f]).secao) for f in bc.FAMILIAS[:4])


def test_sem_perfil_que_atenda_mantem_o_escolhido_e_avisa(calc):
    antes = calc.perfil.currentText()
    calc.altura_max.setValue(150)
    calc.vao.setValue(15.0)
    assert not calc.achar_mais_leve()
    assert "Nenhum perfil atende" in calc.erro.text() and calc.perfil.currentText() == antes and calc.resultado is not None


def test_familia_de_tubo_troca_o_aco_e_a_lista(calc):
    calc.familia.setCurrentText("Tubo circular")
    assert calc.perfil.currentText().startswith("TC") and calc.dados().aco == "NBR 8261 C circular"
    assert calc.calcular()


@pytest.mark.parametrize("perfil", ["W 360 × 39,0", 'U 6" × 12,20', "TR 200 × 100 × 6,30", "TC 114,30 × 6,30", "VS 500 × 86"])
def test_figuras_desenham_cada_forma(calc, perfil):
    from estructo_ui.janelas import cenas_calculadoras as cenas
    calc.escolher_perfil(perfil)
    calc.travamentos.setValue(2)
    _acao(calc, 1, 1, "0,1")
    _acao(calc, 1, 2, "0,5")
    calc.calcular()
    for plano in ("alma", "mesas"):
        calc.barra.ver(plano=plano)
        assert not calc.barra.grab().isNull()
    assert not calc.croqui.grab().isNull() and cenas.perfil_metalico(calc.croqui).pecas


def test_contorno_com_raios_fecha_a_area_do_catalogo():
    """A área do contorno desenhado do W 360 × 39,0 (com a concordância) é a publicada: 50,2 cm²."""
    from estructo_ui.janelas.croqui_perfil_metalico import contornos
    fora, _ = contornos("W 360 × 39,0")
    area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(fora, [*fora[1:], fora[0]], strict=True)) / 2
    assert area * 1e4 == pytest.approx(50.2, rel=0.01)


def test_duplo_clique_abre_a_conta(calc):
    i = next(i for i, v in enumerate(calc.resultado.verificacoes) if v.nome == bc.MX)
    calc.abrir_conta(i)
    assert calc.abas.currentWidget() is calc.conta
    linha = calc.conta.currentRow()
    assert calc.conta.item(linha, 0).text().startswith(bc.MX)
    assert calc.conta.item(linha + 1, 1).text() == "Zx"


def test_memorial_traz_as_duas_figuras(calc, tmp_path):
    from estructo_ui.exportar_calculadora import lados_da_janela, paginas
    calc.quadro.botoes[0].setChecked(True)
    pdf = calc.exportador.exportar_pdf(str(tmp_path / "perfil"))
    assert open(pdf, "rb").read(5) == b"%PDF-"
    pags, imagens = paginas("x", "B1", *lados_da_janela(calc))
    assert len(imagens) == 2 and "Flambagem lateral" in pags[1][1]


def test_dobrado_sob_medida_com_terca(calc):
    """MET.9: forma e medidas viram a designação, a terça chega ao cálculo e o Z simples não pede enrijecedor."""
    calc.familia.setCurrentText(bc.SOB_MEDIDA)
    assert calc.sob_medida.isVisibleTo(calc) and not calc.perfil.isVisibleTo(calc) and not calc.leve_bt.isEnabled()
    assert calc.dados().perfil == "Ze 200 × 65 × 20 × 2,00" and calc.dados().aco == "NBR 6650 CF-30"
    calc.succao_na_telha.setChecked(True)
    calc.corrente_tercas.setValue(8)
    calc.apoio.setValue(50)
    calc.apoio_p.setValue(80)
    d = calc.dados()
    assert d.succao_na_telha and d.corrente_tercas == 8 and (d.apoio, d.apoio_p) == pytest.approx((0.05, 0.08)) and d.corrente_diametro == pytest.approx(0.0127)
    assert calc.calcular() and calc.propriedades.item(3, 0).text().startswith("Centro de torção")
    calc.forma.setCurrentIndex(calc.forma.findText("Z simples"))
    assert calc.dados().perfil == "Z 200 × 65 × 2,00" and not calc.medidas[2].isEnabled()
    calc.apoio.setValue(0)
    calc.medidas[0].setValue(40)
    calc.medidas[3].setValue(8)
    calc.medidas[1].setValue(40)
    assert calc.calcular()                                                 # h = 40 = 5·t: no limite do que se aceita
    calc.medidas[1].setValue(30)
    assert "sem sentido" in calc.erro.text() and not calc.calcular()


@pytest.mark.parametrize("perfil", ["Ue 200 × 75 × 25 × 2,00", "U 150 × 50 × 3,00", "Ze 200 × 65 × 20 × 2,00", "Cartola 100 × 80 × 25 × 2,65",
                                    "Ld 75 × 50 × 3,00", "2Ue 200 × 75 × 20 × 2,00", "2U 150 × 50 × 3,00"])
def test_figuras_dos_dobrados(calc, perfil):
    from estructo_ui.janelas import cenas_calculadoras as cenas
    calc.escolher_perfil(perfil)
    assert calc.dados().perfil == perfil and calc.calcular()
    assert not calc.croqui.grab().isNull() and cenas.perfil_metalico(calc.croqui).pecas


def test_dupla_cantoneira_mostra_os_campos_dela(calc):
    calc.show()
    assert not calc.ligacoes.isVisible()
    calc.familia.setCurrentText(bc.DUPLA_CANTONEIRA)
    assert calc.ligacoes.isVisible() and calc.afastamento.isVisible() and calc.dados().ligacoes is None
    _acao(calc, 0, 0, "0,02")
    _acao(calc, 1, 0, "0,02")
    _acao(calc, 0, 3, "3,00")
    calc.vao.setValue(2.0)
    calc.ligacoes.setValue(3)
    calc.afastamento.setValue(10.0)
    assert calc.achar_mais_leve() and calc.resultado.ligacoes == 3 and calc.resultado.secao.folga == 0.010
    from estructo_ui.janelas import cenas_calculadoras as cenas
    com_chapas = len(cenas.perfil_metalico(calc.croqui).pecas)
    calc.croqui.resultado = None
    assert com_chapas > len(cenas.perfil_metalico(calc.croqui).pecas)
    calc.familia.setCurrentIndex(0)
    assert not calc.ligacoes.isVisible()


def test_terca_continua_na_janela(calc):
    """MET.9b: os campos da continuidade só aparecem no esquema dela, chegam ao cálculo e voltam em uma coluna por apoio."""
    calc.show()
    assert not calc.secoes["Continuidade"].isVisible() and calc.reacoes.columnCount() == 5
    calc.familia.setCurrentText(bc.SOB_MEDIDA)
    calc.esquema.setCurrentText(bc.CONTINUA)
    assert calc.secoes["Continuidade"].isVisible()
    calc.numero_vaos.setValue(5)
    calc.espessura_extremo.setValue(2.65)
    for i in range(2):
        _acao(calc, i, 0, "0,03")
    calc.inclinacao.setValue(6.0)
    d = calc.dados()
    assert (d.numero_vaos, d.vao_extremo, d.transpasses) == (5, None, (0.6, 0.6, 0.6)) and d.espessura_extremo == pytest.approx(0.00265)
    assert calc.calcular() and calc.reacoes.columnCount() == 7 and calc.reacoes.horizontalHeaderItem(6).text() == "Apoio 6"
    assert not calc.barra.grab().isNull()
    calc.transpasses[0].setValue(100)
    assert not calc.calcular() and "1,5 vez a altura" in calc.erro.text()
    calc.transpasses[0].setValue(600)
    calc.numero_vaos.setValue(2)
    assert not calc.transpasses[1].isEnabled() and calc.dados().transpasses == (0.6, 0.0, 0.0) and calc.calcular()
    calc.esquema.setCurrentText(bc.BIAPOIADA)
    assert calc.calcular() and calc.reacoes.columnCount() == 5 and not calc.secoes["Continuidade"].isVisible()


def test_corrente_inclinada_e_escora_na_janela(calc):
    """MET.9c: os campos ligam com o número de terças e chegam ao cálculo."""
    calc.familia.setCurrentText(bc.SOB_MEDIDA)
    assert not calc.espacamento_tercas.isEnabled() and not calc.escora.isEnabled()
    calc.corrente_tercas.setValue(6)
    calc.espacamento_tercas.setValue(1.5)
    calc.escora.setCurrentIndex(calc.escora.findData("TC 42,20 × 2,00"))
    calc.inclinacao.setValue(10.0)
    d = calc.dados()
    assert calc.escora.isEnabled() and (d.espacamento_tercas, d.escora) == (1.5, "TC 42,20 × 2,00")
    assert calc.calcular() and {"Corrente inclinada", "Escora da cumeeira"} <= {v.nome for v in calc.resultado.verificacoes}


def test_caixao_e_cantoneira_dobrada_na_janela(calc):
    form = calc.secoes["Perfil"].layout_conteudo.itemAt(0).layout()
    assert not form.isRowVisible(calc.solda) and not form.isRowVisible(calc.por_uma_aba)
    calc.familia.setCurrentText(bc.CAIXAO_UE)
    assert form.isRowVisible(calc.solda) and calc.perfil.currentText().startswith("2Ue") and calc.dados().aco == "NBR 6650 CF-30"
    calc.espacamento_solda.setValue(300)
    assert calc.dados().espacamento_solda == pytest.approx(0.3) and not calc.dados().solda_continua
    calc.solda.definir_valor(True)
    calc.solda.escolhaAlterada.emit(True)                                    # como no clique
    assert calc.dados().solda_continua and calc.dados().espacamento_solda == 0 and not calc.espacamento_solda.isEnabled()
    assert calc.calcular() and calc.resultado.secao.solda_continua
    calc.escolher_perfil("2U 180 × 60 × 4,00")
    assert calc.familia.currentText() == bc.SOB_MEDIDA and calc.medidas[1].value() == 60 and not calc.medidas[2].isEnabled()
    calc.escolher_perfil("Ld 75 × 50 × 3,00")
    assert form.isRowVisible(calc.por_uma_aba) and not form.isRowVisible(calc.solda)
    calc.por_uma_aba.setChecked(True)
    assert calc.nome_do_perfil() == "Ld 75 × 50 × 3,00" and calc.dados().por_uma_aba
    calc.vao.setValue(1.5)
    for i in range(2):
        _acao(calc, i, 0, "0")
        _acao(calc, i, 3, "0,3")
    assert calc.calcular() and calc.resultado.secao.forma == "L"


@pytest.mark.parametrize("travamentos", [0, 1])
def test_diagrama_de_flecha_da_cantoneira_igual_a_verificacao(calc, travamentos):
    from estructo_ui.janelas import croqui_perfil_metalico as cr
    calc.escolher_perfil("Ld 75 × 50 × 3,00")
    calc.vao.setValue(2.0)
    calc.travamentos.setValue(travamentos)
    calc.inclinacao.setValue(15.0)
    _acao(calc, 0, 0, "0,03")
    assert calc.calcular()
    vistas = {v.nome: v.solicitante for v in calc.resultado.verificacoes}
    barra = calc.findChild(cr.CroquiBarra)
    for plano, nome in ((cr.PLANO_ALMA, "Flecha"), ("mesas", "Flecha lateral")):
        barra.ver(plano=plano, combinacao=cr.ENVOLTORIA)
        assert max(abs(c).max() for c in barra.curvas()[2][3]) == pytest.approx(vistas[nome], rel=0.01)


def test_parafusos_do_transpasse_e_cumeeira_na_janela(calc):
    """MET.9f: a seção dos parafusos só aparece na contínua; os campos chegam ao cálculo, com a força axial e a terça da cumeeira."""
    calc.show()
    assert not calc.secoes["Parafusos"].isVisible() and not calc.carga_cumeeira.isEnabled()
    calc.familia.setCurrentText(bc.SOB_MEDIDA)
    calc.esquema.setCurrentText(bc.CONTINUA)
    assert calc.secoes["Parafusos"].isVisible()
    for i in range(2):
        _acao(calc, i, 0, "0,03")
    _acao(calc, 2, 0, "0")
    _acao(calc, 2, 3, "0,5")
    calc.inclinacao.setValue(6.0)
    calc.corrente_tercas.setValue(6)
    calc.espacamento_tercas.setValue(1.5)
    assert calc.carga_cumeeira.isEnabled()
    calc.carga_cumeeira.setValue(50)
    calc.parafusos_suporte.setValue(3)
    d = calc.dados()
    assert (d.parafuso_diametro, d.parafuso_classe, d.parafusos_ponta, d.parafusos_suporte) == (0.0127, "ASTM A307", 2, 3)
    assert (d.parafuso_entre, d.parafuso_borda, d.carga_cumeeira) == (0.0, 0.04, 0.5)
    assert calc.calcular() and not calc.barra.grab().isNull()
    nomes = {v.nome for v in calc.resultado.verificacoes}
    assert {"Parafusos do transpasse", "Furos do transpasse", "Parafusos do suporte", "Furos do suporte", "Compressão", bc.AXIAL,
            "Terça da cumeeira"} <= nomes
    calc.parafuso_diametro.setCurrentIndex(0)
    assert not calc.parafuso_classe.isEnabled() and calc.calcular()
    assert not {n for n in (v.nome for v in calc.resultado.verificacoes) if "arafusos" in n}
    calc.parafuso_diametro.setCurrentIndex(1)
    calc.parafuso_classe.setCurrentText("ASTM A325")
    assert not calc.calcular() and "não existe" in calc.erro.text()
