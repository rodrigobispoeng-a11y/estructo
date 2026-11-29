"""K.4c: cargas na tela (lançamento na laje e na viga, somatório por caso e por pavimento).

Só tela e conversão de unidade; o cálculo é o do K.4a/K.4b (oráculos lá). Conversão: 1 tf = 9,80665 kN (ADR-0001).
"""
import pytest

from estructo.cargas import biblioteca as bc
from estructo.cargas import somatorios as som
from estructo.modelo import Obra
from estructo.modelo import elementos as el
from estructo_ui.janelas.cargas_elemento import JanelaCargasElemento
from estructo_ui.janelas.somatorio_cargas import AVISO_TQS, JanelaSomatorioCargas

from test_cargas_k4a import _caso

# D-378: oráculos com a carga da laje no contorno nos eixos (critério «Contorno da laje»)
pytestmark = pytest.mark.usefixtures("area_de_carga_nos_eixos")

TF = 9.80665


def _janela(qtbot, elemento, tipo, perfil="TQS"):
    j = JanelaCargasElemento(elemento, tipo, perfil)
    qtbot.addWidget(j)
    return j


def test_lancar_cargas_na_laje_com_unidade_do_perfil(qtbot):
    """Perfil TQS: 0,1 tf/m² de revestimento = 0,980665 kN/m²; 0,15 tf/m² de uso = 1,4709975 kN/m²."""
    _proj, _ed, _tipo, laje = _caso()
    j = _janela(qtbot, laje, "Laje")
    assert j.tabela.rowCount() == 0 and j.unidade == "tf/m²"
    j.adicionar()
    j.tabela.item(0, 1).setText("0,1")
    j.tabela.item(0, 3).setText("revestimento")
    j.adicionar("Variável")
    j.tabela.item(1, 1).setText("0,15")
    cargas = j.cargas()
    assert [(c.natureza, c.descricao) for c in cargas] == [("Permanente", "revestimento"), ("Variável", "")]
    assert [c.valor for c in cargas] == pytest.approx([0.1 * TF, 0.15 * TF], rel=1e-12)
    assert j.barra.botao_aplicar.isEnabled()
    j.tabela.item(1, 1).setText("abc")
    assert not j.barra.botao_aplicar.isEnabled() and "linha 2" in j.barra.motivo.text()
    assert j.nota.text().startswith("Ainda não validado")


def test_viga_em_kn_por_metro_no_perfil_si_e_cargas_existentes(qtbot):
    _proj, _ed, tipo, _laje = _caso()
    v1 = tipo.vigas[0]
    v1.cargas = [el.CargaAplicada("Permanente", 5.0, "alvenaria")]
    j = _janela(qtbot, v1, "Viga", perfil="SI")
    assert j.unidade == "kN/m" and j.tabela.item(0, 1).text() == "5,000"
    assert j.cargas() == [el.CargaAplicada("Permanente", 5.0, "alvenaria")]
    j.tabela.selectRow(0)
    j.remover()
    assert j.cargas() == []


def test_carga_da_biblioteca_entra_com_origem_e_travada(qtbot, monkeypatch):
    _proj, _ed, _tipo, laje = _caso()
    j = _janela(qtbot, laje, "Laje")
    area = bc.CargaTabela("Tabela B", "Revestimentos", "Porcelanato", 0.2 * TF, "pressao", False, 0.2, "tf/m2")
    linear = bc.CargaTabela("Tabela C", "Alvenarias", "Bloco 14", 1.0, "forca_por_comprimento", False, 1.0, "kN/m")
    avisos = []
    monkeypatch.setattr("estructo_ui.janelas.cargas_elemento.QMessageBox.warning", lambda *a: avisos.append(a[2]))
    assert not j.adicionar_da_biblioteca(linear, "X.DAT") and "carga por área" in avisos[0]
    assert j.adicionar_da_biblioteca(area, "X.DAT")
    (c,) = j.cargas()
    assert c.natureza == "Permanente" and c.valor == pytest.approx(0.2 * TF, rel=1e-12)
    assert c.origem["tabela"] == "Tabela B" and c.descricao == "Porcelanato"
    assert not j.tabela.cellWidget(0, 0).isEnabled()
    assert not (j.tabela.item(0, 1).flags() & j.tabela.item(0, 1).flags().ItemIsEditable)


def test_somatorio_por_caso_e_por_pavimento(qtbot):
    """Caso base do K.4a (PP 58,72 kN) com 1,0 kN/m² de revestimento (10 kN) e 1,5 kN/m² de uso (15 kN), Tipo com 2
    repetições: por ocorrência 58,72 / 10 / 15 kN; o edifício soma 2 × cada. No perfil SI os números são os kN."""
    proj, ed, tipo, laje = _caso(repeticoes=2)
    laje.cargas = [el.CargaAplicada("Permanente", 1.0), el.CargaAplicada("Variável", 1.5)]
    j = JanelaSomatorioCargas(proj, ed, "SI")
    qtbot.addWidget(j)
    assert j.aviso.text() == AVISO_TQS
    rotulos = [j.resumo.item(r, 0).text() for r in range(j.resumo.rowCount())]
    assert rotulos == ["Fundação", "Tipo (1/2)", "Tipo (2/2)", "Edifício"]
    assert [j.resumo.item(1, k).text() for k in range(1, 5)] == ["58,72", "10,00", "15,00", "83,72"]
    assert [j.resumo.item(3, k).text() for k in range(1, 5)] == ["117,44", "20,00", "30,00", "167,44"]
    j.resumo.setCurrentCell(2, 0)
    assert j.planta.currentText() == "Tipo (2/2)"
    casos = [j.parcelas.item(r, 0).text() for r in range(j.parcelas.rowCount())]
    assert casos.count("Peso próprio") == 5 and "Variável" in casos


def test_somatorio_em_tf_no_perfil_tqs(qtbot):
    proj, ed, _tipo, laje = _caso()
    laje.cargas = [el.CargaAplicada("Variável", TF)]           # 1 tf/m² × 10 m² = 10 tf
    j = JanelaSomatorioCargas(proj, ed, "TQS")
    qtbot.addWidget(j)
    assert j.u_forca == "tf" and j.resumo.item(1, 3).text() == "10,00"
    assert j.totais_do_edificio() == pytest.approx(som.somar(proj, ed, ed.pavimentos[1].id).por_caso(), rel=1e-12)


def test_janela_principal_grava_cargas_pelo_comando_e_desfaz(qtbot, monkeypatch):
    from estructo.modelo import Projeto
    from estructo_ui.janela_principal import JanelaPrincipal
    proj, ed, tipo, laje = _caso()
    jp = JanelaPrincipal()
    qtbot.addWidget(jp)
    jp.definir_projeto(Projeto(obra=Obra("X", autores=["A"]), edificios=[ed]))
    jp._fora_da_arvore = {laje.id}
    assert jp._laje_ou_viga_selecionada() == (ed, "Laje", laje)

    def aceitar(self):
        self.adicionar("Variável", 2.0, "uso")
        return 1
    monkeypatch.setattr(JanelaCargasElemento, "exec", aceitar)
    assert jp.editar_cargas_do_elemento()
    assert laje.cargas == [el.CargaAplicada("Variável", 2.0, "uso")]
    jp.pilha_desfazer.undo()
    assert laje.cargas == []
    jp._fora_da_arvore = set()
    assert not jp.editar_cargas_do_elemento()


def test_carga_da_barra_de_opcoes_entra_como_permanente():
    from estructo_ui.janela_principal import _carga_da_barra
    assert _carga_da_barra(0.0) == []
    assert _carga_da_barra(3.0) == [el.CargaAplicada("Permanente", 3.0, "carga da barra de opções")]


def test_valor_sem_edicao_nao_arredonda_pela_tela(qtbot):
    """2,0 kN/m² aparece como 0,204 tf/m²; reler esse texto daria 2,0006 kN/m². Sem edição, fica o valor exato."""
    _proj, _ed, _tipo, laje = _caso()
    laje.cargas = [el.CargaAplicada("Variável", 2.0, "uso")]
    j = _janela(qtbot, laje, "Laje")
    assert j.tabela.item(0, 1).text() == "0,204"
    assert j.cargas() == laje.cargas
    j.tabela.item(0, 1).setText("0,204")
    j.tabela.item(0, 1).setText("0,2")
    assert j.cargas()[0].valor == pytest.approx(0.2 * TF, rel=1e-12)


def test_planta_com_carga_invalida_nao_mostra_total_parcial(qtbot):
    """Revisão do K.4c: carga inválida só na ocorrência 2 do Tipo; essa linha e a do edifício ficam "—" com o motivo
    (o total parcial, 58,72 kN de PP em vez de 117,44, não pode aparecer)."""
    from estructo.modelo import pavimento_tipo as pt
    proj, ed, tipo, laje = _caso(repeticoes=2)
    laje.excecoes = {pt.chave(tipo.id, 2): {"cargas": [{"natureza": "Xyz", "valor": 1.0}]}}
    j = JanelaSomatorioCargas(proj, ed, "SI")
    qtbot.addWidget(j)
    assert [j.resumo.item(1, k).text() for k in range(1, 5)] == ["58,72", "0,00", "0,00", "58,72"]
    for r in (2, 3):
        assert [j.resumo.item(r, k).text() for k in range(1, 5)] == ["—"] * 4
    assert "L1" in j.resumo.item(2, 0).toolTip() and j.resumo.item(3, 0).toolTip().startswith("incompleto")
    assert j.totais_do_edificio() is None
    j.planta.setCurrentIndex(1)
    assert "total do edifício fica incompleto" in j.avisos.text()


def test_janela_avisa_excecao_de_cargas_na_ocorrencia(qtbot):
    from estructo.modelo import pavimento_tipo as pt
    _proj, _ed, tipo, laje = _caso(repeticoes=2)
    laje.excecoes = {pt.chave(tipo.id, 2): {"cargas": [{"natureza": "Variável", "valor": 3.0}]}}
    j = _janela(qtbot, laje, "Laje")
    assert j.findChild(type(j.nota), "avisoExcecao").text().startswith("1 ocorrência(s)")
