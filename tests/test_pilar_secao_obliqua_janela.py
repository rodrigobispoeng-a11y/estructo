"""U.12f1: janela da seção à flexão composta oblíqua (aba Calculadora). O cálculo é o de `pilares.secao_avulsa`
(oráculos em test_pilar_secao_avulsa.py) e do núcleo de seção; aqui se confere a ligação: o botão abre a janela, os
campos em cm e tf chegam ao núcleo em m e kN, a tabela substitui as barras por número e o visualizador recebe a seção."""
from __future__ import annotations

import pytest

from estructo import unidades as u
from estructo.pilares import secao_avulsa as sa
from estructo_ui.janela_principal import JanelaPrincipal
from estructo_ui.janelas.secao_obliqua import JanelaSecaoObliqua


def test_botao_abre_a_janela(qtbot):
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.registro.executar("calculadora.secao_obliqua")
    js = j.findChild(JanelaSecaoObliqua, "janelaSecaoObliqua")
    assert js is not None and js.isVisible()
    j.registro.executar("calculadora.secao_obliqua")
    assert len(j.findChildren(JanelaSecaoObliqua)) == 1


def test_circular_tabela_e_visualizador(qtbot, monkeypatch):
    import estructo_ui.janelas.secao_obliqua as so
    monkeypatch.setattr(so, "ATRASO_MS", 10 ** 8)          # o visualizador só quando o teste pede
    js = JanelaSecaoObliqua(perfil="TQS")
    qtbot.addWidget(js)
    assert js.nsd.unidade == u.unidade_de_apresentacao("forca", "TQS") == "tf"
    js.forma.setCurrentIndex(js.forma.findData("circular"))
    js.diametro.definir_valor(0.50)
    js.cobrimento.definir_valor(0.045)
    js.bitola.setCurrentIndex(js.bitola.findData(20.0))
    js.estribo.setCurrentIndex(js.estribo.findData(6.3))
    js.nb.setValue(13)
    js.calcular_bt.click()                                # 06/12/2026: sem cálculo em tempo real
    d = js.dados()
    assert (d.forma, d.diametro, d.cobrimento, d.n_barras, d.bitola_mm, d.estribo_mm) == ("circular", 0.50, 0.045,
                                                                                          13, 20.0, 6.3)
    esperado = sa.montar_secao(d)
    assert [(b.x, b.y) for b in js.secao.barras] == [(b.x, b.y) for b in esperado.barras]
    assert "13 barras" in js.saida.text() and "Atende" in js.saida.text()
    js.copiar_para_tabela()
    assert js.usar_tabela.isChecked() and js.tabela.rowCount() == 13
    js.tabela.item(0, 2).setText("25")                     # 1ª barra vira φ 25 pela tabela
    js.calcular_bt.click()
    assert js.secao.barras[0].bitola_mm == 25.0 and js.secao.barras[1].bitola_mm == 20.0
    assert js.secao.barras[0].x == pytest.approx(esperado.barras[0].x, abs=1e-4)   # tabela em cm com 2 casas
    js.atualizar_interacao()
    assert js.visualizador is not None and js.visualizador.secao is js.secao
    js.tabela.item(0, 0).setText("40")                     # x = 40 cm, fora do círculo de raio 25 cm
    js.calcular_bt.click()
    assert js.secao is None and "fora da seção" in js.saida.text()
    js.atualizar_interacao()
    assert js.visualizador is None


def test_janela_fechada_durante_o_visualizador_nao_da_erro(qtbot, monkeypatch):
    """13/12/2026 (queda): o VisualizadorInteracao calcula a cena em `em_segundo_plano.executar`, que roda um laço de
    eventos próprio; se o programa fecha nesse instante, a janela e o layout somem e o addWidget levantava
    «QVBoxLayout already deleted». O visualizador falso apaga a janela no __init__, como o fechamento faria."""
    import shiboken6
    from PySide6.QtWidgets import QWidget
    import estructo_ui.janelas.secao_obliqua as so
    import estructo_ui.pilares.visualizador as vis
    monkeypatch.setattr(so, "ATRASO_MS", 10 ** 8)
    js = JanelaSecaoObliqua(perfil="TQS")
    js.calcular_bt.click()
    assert js.secao is not None

    class _FechaAJanela(QWidget):
        def __init__(self, *a, **k):
            super().__init__()
            shiboken6.delete(js)

    monkeypatch.setattr(vis, "VisualizadorInteracao", _FechaAJanela)
    js.atualizar_interacao()
    assert not shiboken6.isValid(js)


def test_sinal_de_mx_na_convencao_da_tela(qtbot, monkeypatch):
    """Tela: Mx > 0 comprime o lado −y (contrato dos pilares, como a calculadora de pilar); núcleo: +Mx comprime o +y.
    Seção 20 × 50 assimétrica pela tabela (2 φ 20 em y = +20 cm, 2 φ 10 em y = −20 cm), N = 300 kN: o Mx = +60 da tela
    é o Mx = −60 do núcleo, que comprime o lado das barras finas e tracciona as grossas."""
    import estructo_ui.janelas.secao_obliqua as so
    monkeypatch.setattr(so, "ATRASO_MS", 10 ** 8)
    js = JanelaSecaoObliqua(perfil="SI")
    qtbot.addWidget(js)
    js.b.definir_valor(0.20)
    js.h.definir_valor(0.50)
    js.tabela.setRowCount(0)
    for x, y, phi in ((-0.06, 0.20, 20.0), (0.06, 0.20, 20.0), (-0.06, -0.20, 10.0), (0.06, -0.20, 10.0)):
        js._linha_tabela(x, y, phi, recalcular=False)
    js.usar_tabela.setChecked(True)
    js.nsd.definir_valor(300.0)
    js.msdx.definir_valor(60.0)
    js.msdy.definir_valor(0.0)
    js.recalcular()
    assert js.solicitacao() == (300.0, -60.0, 0.0)
    nucleo_neg = sa.resumo(js.secao, (300.0, -60.0, 0.0)).aproveitamento
    nucleo_pos = sa.resumo(js.secao, (300.0, 60.0, 0.0)).aproveitamento
    assert abs(nucleo_neg - nucleo_pos) > 0.05                   # a assimetria aparece
    assert f"= {nucleo_neg:.3f}".replace(".", ",") in js.saida.text()


def test_aba_do_diagrama_n_m_1_r(qtbot, monkeypatch):
    """U.12f2: a aba mostra as curvas do `secao_avulsa.diagrama_nm1r` (oráculos em test_pilar_secao_avulsa.py) na
    direção escolhida, com o Nsd da tela; seção inválida limpa o diagrama."""
    import estructo_ui.janelas.secao_obliqua as so
    monkeypatch.setattr(so, "ATRASO_MS", 10 ** 8)
    js = JanelaSecaoObliqua(perfil="SI")
    qtbot.addWidget(js)
    js.nsd.definir_valor(800.0)
    js.recalcular()
    assert js.diagrama is None                              # só calcula com a aba à vista
    js.abas.setCurrentIndex(1)
    d = js.diagrama
    esperado = sa.diagrama_nm1r(js.secao, 800.0, "x", 1.1)
    assert d.m_rd == pytest.approx(esperado.m_rd) and d.rigidez.ei_sec == pytest.approx(esperado.rigidez.ei_sec)
    assert "(EI)sec" in js.texto_nm1r.text() and "κ" in js.texto_nm1r.text()
    # valores exatos no gráfico (pedido de 13/11 22h02): MRd e (1/r) do fim da curva de ELU, MRd/γf3 e (1/r)B
    rot = js.rotulos_nm1r
    k_u, m_u = esperado.curva_elu[-1]
    for v in (f"{m_u:.2f}", f"{k_u:.6f}", f"{esperado.rigidez.ponto_b.momento:.2f}",
              f"{esperado.rigidez.curvatura_b:.6f}"):
        assert v.replace(".", ",") in rot
    assert any(t.startswith("(EI)sec = ") for t in rot) and "0,85fcd" in rot and "1,10fcd" in rot
    js.direcao_nm1r.setCurrentIndex(js.direcao_nm1r.findData("y"))
    assert js.diagrama.direcao == "y" and js.diagrama.m_rd < d.m_rd       # 20 × 50: menos braço em y
    js.b.definir_valor(0.10)
    js.cobrimento.definir_valor(0.06)                       # não cabe cobrimento + estribo + barra
    js.recalcular()
    js.atualizar_interacao()
    assert js.diagrama is None and "inválido" in js.texto_nm1r.text()


def test_aba_de_tensoes_em_servico(qtbot, monkeypatch):
    """U.12f3: a aba mostra o `secao_avulsa.tensoes_servico` (oráculo do estádio II em test_pilar_secao_avulsa.py) com
    o Mx da tela trocado para o núcleo, a tabela das barras e o aviso de fyd."""
    import estructo_ui.janelas.secao_obliqua as so
    monkeypatch.setattr(so, "ATRASO_MS", 10 ** 8)
    js = JanelaSecaoObliqua(perfil="SI")
    qtbot.addWidget(js)
    js.abas.setCurrentIndex(2)
    js.n_serv.definir_valor(300.0)
    js.mx_serv.definir_valor(40.0)
    js.my_serv.definir_valor(5.0)
    js.atualizar_servico()
    esperado = sa.tensoes_servico(js.secao, 300.0, -40.0, 5.0)
    assert js.servico.sigma_barras == pytest.approx(esperado.sigma_barras)
    assert js.tabela_servico.rowCount() == len(js.secao.barras)
    assert js.tabela_servico.item(0, 4).text() == f"{esperado.sigma_barras[0]:.1f}".replace(".", ",")
    assert "σc,máx" in js.texto_servico.text() and "fyd" not in js.texto_servico.text()
    assert "αe = Es/Ecs" in js.texto_servico.text() and not hasattr(js, "alfa_e")      # D-291: sem campo de αe
    js.mx_serv.definir_valor(400.0)                         # muito além do serviço: barras em fyd
    js.atualizar_servico()
    assert js.servico is None or js.servico.escoou


def test_formas_l_u_e_vazada(qtbot, monkeypatch):
    """U.10b2c: a forma em L, em U ou vazada mostra as espessuras e a distância entre eixos e esconde as barras por face;
    a seção é a de `secao_avulsa` (oráculos em test_pilar_arranjo_poligonal.py), com o furo desenhado."""
    import estructo_ui.janelas.secao_obliqua as so
    monkeypatch.setattr(so, "ATRASO_MS", 10 ** 8)
    js = JanelaSecaoObliqua(perfil="TQS")
    qtbot.addWidget(js)
    js.forma.setCurrentIndex(js.forma.findData("vazada"))
    js.b.definir_valor(0.80)
    js.h.definir_valor(0.60)
    js.esp_x.definir_valor(0.20)
    js.esp_y.definir_valor(0.20)
    js.bitola.setCurrentIndex(js.bitola.findData(10.0))
    js.recalcular()
    assert js.form_secao.isRowVisible(js.esp_x) and not js.form_secao.isRowVisible(js.nx)
    d = js.dados()
    assert (d.forma, d.esp_x, d.esp_y, d.espacamento_mm) == ("vazada", 0.20, 0.20, 0.0)
    assert len(js.secao.furos) == 1 and len(js.secao.barras) == 14
    js.espacamento.setValue(200)
    js.calcular_bt.click()
    assert js.dados().espacamento_mm == 200.0
    assert [(b.x, b.y) for b in js.secao.barras] == [(b.x, b.y) for b in sa.montar_secao(js.dados()).barras]
    js.forma.setCurrentIndex(js.forma.findData("U"))
    js.calcular_bt.click()
    assert len(js.secao.contornos[0]) == 8 and not js.secao.furos
    js.forma.setCurrentIndex(js.forma.findData("retangular"))
    assert js.form_secao.isRowVisible(js.nx) and not js.form_secao.isRowVisible(js.esp_x)


def test_botoes_mais_menos_so_com_a_tabela_ja8g(qtbot):
    """JA.8g: os botões «+ barra»/«− barra» ficam numa linha de layout; somem e voltam com a tabela de coordenadas."""
    j = JanelaSecaoObliqua()
    qtbot.addWidget(j)
    j.show()
    assert not j.mais.isVisible() and not j.menos.isVisible()
    j.usar_tabela.setChecked(True)
    assert j.mais.isVisibleTo(j) and j.menos.isVisibleTo(j)
    j.usar_tabela.setChecked(False)
    assert not j.mais.isVisibleTo(j) and not j.menos.isVisibleTo(j)
