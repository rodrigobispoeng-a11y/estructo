"""U.12e: janela da calculadora de pilar (aba Calculadora). O cálculo é o de `pilares.calculadora.calcular`
(oráculos em test_pilar_calculadora.py); aqui se confere a ligação: o botão abre a janela, os campos em tf chegam ao
núcleo em kN e m, o resultado aparece e a interação abre com a seção escolhida."""
from __future__ import annotations

import pytest

from estructo import unidades as u
from estructo.pilares import calculadora as calc
from estructo_ui.janela_principal import JanelaPrincipal
from estructo_ui.janelas.calculadora_pilar import JanelaCalculadoraPilar


@pytest.fixture
def janela(qtbot):
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    return j


def test_botao_da_calculadora_abre_a_janela(janela):
    janela.registro.executar("calculadora.pilar")
    jp = janela.findChild(JanelaCalculadoraPilar, "janelaCalculadoraPilar")
    assert jp is not None and jp.isVisible()
    janela.registro.executar("calculadora.pilar")                   # uma janela só
    assert len(janela.findChildren(JanelaCalculadoraPilar)) == 1


def test_campos_com_unidade_tf_e_o_resultado_bate_com_o_nucleo(qtbot):
    j = JanelaCalculadoraPilar(perfil="TQS")
    qtbot.addWidget(j)
    assert j.n.unidade == u.unidade_de_apresentacao("forca", "TQS") == "tf"
    for campo, v in ((j.le_x, 2.0), (j.le_y, 2.0), (j.n, 600.0), (j.mx_topo, -5.0), (j.my_topo, 5.0),
                     (j.mx_base, 5.0), (j.my_base, 5.0), (j.vx, 10.0), (j.vy, 50.0)):
        campo.definir_valor(v)                                       # valores internos em kN e kN·m
    j.recalcular()
    d = j.dados()
    assert (d.b, d.h, d.fck, d.n, d.vy) == (0.20, 0.50, 30.0, 600.0, 50.0)
    esperado = calc.calcular(d)
    a = j.resultado.escolha.arranjo
    assert (a.nx, a.ny, a.bitola_mm) == (esperado.escolha.arranjo.nx, esperado.escolha.arranjo.ny, 10.0)
    texto = j.saida.toPlainText()
    assert "Atende" in texto and "6 φ 10" in texto and "VRd2" in texto
    j.abrir_interacao()
    assert j._interacao is not None and j._interacao.secao is j.resultado.escolha.secao


def test_entrada_sem_solucao_mostra_o_erro(qtbot):
    j = JanelaCalculadoraPilar()
    qtbot.addWidget(j)
    j.n.definir_valor(20_000.0)                                      # 20 MN num 20 × 50: nenhum arranjo passa
    j.recalcular()
    assert j.resultado is None and "Sem resultado" in j.saida.toPlainText()
    assert not j.botao_interacao.isEnabled()


def test_torcao_e_estribo_automatico(qtbot):
    """U.10c2: o campo T e o estribo "automático" chegam ao núcleo; U.10b2a: a Asl de torção sai das barras e o
    arranjo cresce para 6 φ 12,5 (contas em test_pilar_calculadora)."""
    from dataclasses import replace
    j = JanelaCalculadoraPilar()
    qtbot.addWidget(j)
    # D-2060/D-2062: as contas de test_pilar_calculadora são do menor peso e do estribo só pela 18.4.3
    j.opcoes = replace(j.opcoes, folga_bitola_maior=0.0, estribo_tabela=False)
    for campo, v in ((j.le_x, 2.0), (j.le_y, 2.0), (j.mx_topo, -5.0), (j.my_topo, 5.0), (j.mx_base, 5.0),
                     (j.my_base, 5.0), (j.vx, 10.0), (j.vy, 50.0)):
        campo.definir_valor(v)
    j.recalcular()
    assert "Estribo do lance: φ5 c/12" in j.saida.toPlainText()
    j.estribo.setCurrentIndex(0)                                     # automático
    j.t.definir_valor(10.0)
    j.recalcular()
    d = j.dados()
    assert d.estribo_mm is None and d.t == 10.0
    texto = j.saida.toPlainText()
    assert "φ5 c/6" in texto and "TRd2" in texto and "descontada das barras" in texto     # U.10b2a: sem pendência
    assert "Pendente" not in texto and "Atende" in texto and "6 φ 12,5" in texto


def test_forma_em_l_na_calculadora(qtbot):
    """U.10b2e/f: a forma em L mostra as espessuras, esconde o método, mantém as cortantes e a torção (U.10b2f) e
    entrega ao domínio a mesma L do teste à mão (test_pilar_lance_metodo_geral: 12 φ 10)."""
    from estructo_ui.janelas.calculadora_pilar import JanelaCalculadoraPilar
    from dataclasses import replace
    j = JanelaCalculadoraPilar(perfil="TQS")
    qtbot.addWidget(j)
    # D-2060: o 12 φ10 do teste à mão é o arranjo de menor peso; o caso fixa a busca sem a bitola maior (o 8 φ12,5,
    # +4 % de área, é o que a folga de 10 % do critério escolhe, test_pilar_bitola_maior_d2060)
    j.opcoes = replace(j.opcoes, folga_bitola_maior=0.0, estribo_tabela=False)
    for campo, v in (("b", 0.60), ("h", 0.60), ("esp_x", 0.20), ("esp_y", 0.20), ("comprimento", 3.0),
                     ("le_x", 3.0), ("le_y", 3.0), ("n", 1500.0)):
        getattr(j, campo).definir_valor(v)
    j.mx_topo.definir_valor(-10.0)
    j.mx_base.definir_valor(10.0)
    j.my_topo.definir_valor(5.0)
    j.my_base.definir_valor(5.0)
    j.vy.definir_valor(30.0)                 # U.10b2f: cortante na L, pela perna vertical
    j.forma.setCurrentIndex(j.forma.findData("L"))
    j.calcular_bt.click()                    # 06/12/2026: sem cálculo em tempo real
    d = j.dados()
    assert (d.forma, d.esp_x, d.esp_y, d.vy) == ("L", 0.20, 0.20, 30.0)
    assert j._form_de[j.esp_x].isRowVisible(j.esp_x) and j._form_de[j.vy].isRowVisible(j.vy)
    assert not j._form_de[j.metodo].isRowVisible(j.metodo)
    assert j.resultado is not None and j.resultado.escolha.arranjo.n_barras == 12
    assert "pior de" in j.saida.toPlainText() and "D-303" in j.saida.toPlainText()
    assert j.resultado.cortante_y.vsd == pytest.approx(30.0)


# ---------------------------------------------------------------- P.12d2: abas, seleção comum e estado
def _pilar(qtbot):
    j = JanelaCalculadoraPilar(perfil="TQS")
    qtbot.addWidget(j)
    for campo, v in ((j.le_x, 2.8), (j.le_y, 2.8), (j.n, 1200.0), (j.mx_topo, -40.0), (j.my_topo, 25.0),
                     (j.mx_base, 20.0), (j.my_base, -10.0), (j.vy, 40.0)):
        campo.definir_valor(v)
    j.recalcular()
    return j


def test_abas_e_resumo_vem_do_resultado(qtbot):
    from estructo_ui.ferramenta_isolada import ATUALIZADO
    j = _pilar(qtbot)
    assert [j.abas.tabText(k).split("  ")[-1] for k in range(j.abas.count())] == [
        "Resumo", "Seções verificadas", "Memória", "Interação N-Mx-My"]
    assert list(j.secoes) == ["Geometria e materiais", "Lance e estabilidade", "Esforços de cálculo",
                              "Cortantes e torção"]
    r = j.resultado
    assert j.faixa_estado.estado == ATUALIZADO
    assert j.resumo.armadura.valor.text() == r.escolha.arranjo.descricao().partition(" (")[0]
    assert j.resumo.desenho.secao is r.escolha.secao
    assert j.resumo.lista_recusadas.count() == len(r.escolha.recusados)
    gov = r.escolha.resultado.governante()
    linhas = [j.tabela_secoes.item(k, 0).text() for k in range(j.tabela_secoes.rowCount())]
    assert sum(1 for t in linhas if t.startswith("◆")) == 1          # uma governante, marcada com símbolo
    k = next(i for i, t in enumerate(linhas) if t.startswith("◆"))
    assert j.tabela_secoes.item(k, 4).text() == f"{gov.aproveitamento:.3f}".replace(".", ",")
    texto = j.saida.toPlainText()                                    # memória em seções, sem perder conteúdo
    for titulo in ("Dados", "1. Dimensões", "2. Armadura longitudinal", "3. Estabilidade", "4. Estribos"):
        assert titulo in texto


def test_secao_escolhida_vai_para_a_interacao(qtbot):
    j = _pilar(qtbot)
    j.tabela_secoes.selectRow(1)                                     # base
    k = j.secao_escolhida()
    assert j.resultado.escolha.resultado.verificadas[k].secao.estacao == "base"
    j.abrir_interacao()
    assert j.abas.currentWidget() is j.aba_interacao and j._interacao.combinacao.currentIndex() == k
    assert j._interacao.secao is j.resultado.escolha.secao


def test_trocar_aba_nao_recalcula_e_entrada_nova_descarta_a_interacao(qtbot, monkeypatch):
    from estructo.pilares import calculadora as calc_mod
    from estructo_ui.ferramenta_isolada import FALHA
    j = _pilar(qtbot)
    chamadas = []
    original = calc_mod.calcular
    monkeypatch.setattr(calc_mod, "calcular", lambda d: chamadas.append(d) or original(d))
    for k in range(j.abas.count()):
        j.abas.setCurrentIndex(k)
    assert chamadas == []
    antiga = j._interacao
    assert antiga is not None
    j.n.definir_valor(1300.0)                                        # recálculo: a interação antiga sai
    j.recalcular()
    assert len(chamadas) == 1 and j._interacao is not antiga
    j.n.definir_valor(60_000.0)                                      # sem solução: nada antigo fica na tela
    j.recalcular()
    assert j.resultado is None and j.faixa_estado.estado == FALHA
    assert j._interacao is None and j.tabela_secoes.rowCount() == 0
    assert j.resumo.armadura.valor.text() == "—"


def test_forma_circular_na_calculadora(qtbot):
    """U.10b2m: a forma circular esconde h, as espessuras e o método (sai pelo método geral), chama b de diâmetro e
    entrega ao domínio o mesmo pilar do teste à mão do modelo (test_pilar_circular_do_modelo_a_mao: D = 40 cm,
    N = 1500 kN, M = 40 kN·m, cobrimento 3 cm, estribo 5 mm → 7 φ 10, VRd2 = 349,71 kN)."""
    j = JanelaCalculadoraPilar()
    qtbot.addWidget(j)
    for campo, v in (("b", 0.40), ("h", 0.70), ("cobrimento", 0.03), ("comprimento", 3.0), ("le_x", 3.0),
                     ("le_y", 3.0), ("n", 1500.0), ("mx_topo", 40.0), ("mx_base", 40.0), ("vx", 20.0)):
        getattr(j, campo).definir_valor(v)
    j.estribo.setCurrentIndex(j.estribo.findData(5.0))
    j.forma.setCurrentIndex(j.forma.findData("circular"))
    j.calcular_bt.click()                    # 06/12/2026: sem cálculo em tempo real
    d = j.dados()
    assert (d.forma, d.b, d.h) == ("circular", 0.40, 0.40)          # h = b: o campo h fica escondido e não vale
    for w in (j.h, j.esp_x, j.esp_y, j.metodo, j.esp_x2, j.h2):
        assert not j._form_de[w].isRowVisible(w)
    assert j._form_de[j.b].labelForField(j.b).text() == "Diâmetro"
    r = j.resultado
    assert r is not None and r.ok and (r.escolha.arranjo.n, r.escolha.arranjo.bitola_mm) == (7, 10.0)
    assert r.cortante_x.vrd2 == pytest.approx(349.71, abs=0.01)
    assert "D-305" in j.saida.toPlainText()
    j.forma.setCurrentIndex(j.forma.findData("retangular"))
    assert j._form_de[j.b].labelForField(j.b).text() == "b (em x)" and j._form_de[j.h].isRowVisible(j.h)


def test_u_com_aba_da_direita_na_calculadora(qtbot):
    """U.10b2m: a U mostra a espessura e a altura da aba da direita (0 = igual à da esquerda) e as entrega ao
    domínio (U.10b2k); nas outras formas os campos somem e vão zerados."""
    j = JanelaCalculadoraPilar()
    qtbot.addWidget(j)
    for campo, v in (("b", 0.60), ("h", 0.60), ("esp_x", 0.20), ("esp_y", 0.20), ("esp_x2", 0.25), ("h2", 0.45),
                     ("n", 1000.0)):
        getattr(j, campo).definir_valor(v)
    j.forma.setCurrentIndex(j.forma.findData("U"))
    assert j._form_de[j.esp_x2].isRowVisible(j.esp_x2) and j._form_de[j.h2].isRowVisible(j.h2)
    d = j.dados()
    assert (d.forma, d.esp_x2, d.h2) == ("U", 0.25, 0.45)
    j.forma.setCurrentIndex(j.forma.findData("L"))
    assert not j._form_de[j.esp_x2].isRowVisible(j.esp_x2)
    assert (j.dados().esp_x2, j.dados().h2) == (0.0, 0.0)
