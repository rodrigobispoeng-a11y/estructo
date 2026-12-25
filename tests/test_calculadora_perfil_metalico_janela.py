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
