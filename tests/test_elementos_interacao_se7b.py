"""SE.7b: o editor das fundações e do solo na janela da interação, os comandos de domínio dele e o relatório."""
import pytest
from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication

from estructo.fundacoes.interacao import elementos as elm
from estructo.fundacoes.interacao import perfis
from estructo.modelo import comandos as cm
from estructo.modelo.comandos_modelador import definir_linha_da_camada, definir_sondagem
from estructo.modelo.elementos import EstacaRadier, Laje, Sapata, Tubulao
from estructo_ui.janelas import interacao_solo_estrutura as ise
from estructo_ui.janelas.elementos_interacao import DADO, PainelElementos
from tests.test_janela_interacao_se7 import FORCAS, linha
from tests.test_modelo_conjunto_se7 import quatro
from tests.test_portico_blocos_vizinhos_se3d import furo


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def edificio():
    """Um bloco com dois furos, a 1 e 3 m (pesos 3/4 e 1/4), uma sapata e um radier com duas estacas."""
    ed, projeto, _m = quatro(FORCAS)
    fund = next(p for p in ed.pavimentos if p.blocos)
    x, y = elm.do_edificio(projeto, ed)[0].centro
    fund.sondagens[:] = [furo("SP-01", x + 1.0, 10), furo("SP-02", x - 3.0, 20)]
    for s in fund.sondagens:
        s.y = y
    fund.sapatas.append(Sapata("S1", origem=(20.0, 0.0), contorno=[(-1.0, -0.75), (1.0, -0.75), (1.0, 0.75), (-1.0, 0.75)], altura=0.5))
    fund.lajes.append(Laje("R1", contorno=[(30.0, 0.0), (36.0, 0.0), (36.0, 6.0), (30.0, 6.0)], espessura=0.5,
                           estacas=[EstacaRadier("E1", x=31.0, y=1.0, comprimento=10.0), EstacaRadier("E2", x=35.0, y=5.0, comprimento=10.0)]))
    return ed, projeto, fund


def janela(ed, projeto, **mais):
    def executar(dif):
        cm.aplicar(ed, dif)
        projeto.revisao += 1
        return True
    return ise.JanelaInteracao(projeto, ed, executar=executar, **mais)


def test_lista_das_fundacoes():
    ed, projeto, fund = edificio()
    b, s, e1, e2 = elm.do_edificio(projeto, ed)
    assert [f.tipo for f in (b, s, e1, e2)] == [elm.BLOCO, elm.SAPATA, elm.ESTACA_RADIER, elm.ESTACA_RADIER]
    assert s.dimensoes == "Isolada; 200 × 150 cm" and s.centro == pytest.approx((20.0, 0.0)) and s.fundo == pytest.approx(fund.cota - 0.5)
    assert e1.pilares == ("R1",) and e1.fundo == pytest.approx(fund.cota - 0.5 + 0.05 - 10.0)      # embutida 5 cm
    assert [(p.nome, round(w, 6)) for p, w in elm.furos_da(b, perfis.do_edificio(ed), perfis.DUAS)] == [("SP-01", 0.75), ("SP-02", 0.25)]


def test_comando_da_sondagem_em_varias_fundacoes():
    ed, projeto, fund = edificio()
    b, s, e1, e2 = elm.do_edificio(projeto, ed)
    alvo = fund.sondagens[1].id
    dif = definir_sondagem(ed, [b.id, s.id, e2.id], alvo)
    assert len(dif.alterados) == 3 and "SP-02" in dif.descricao
    cm.aplicar(ed, dif)
    assert fund.blocos[0].sondagem == fund.sapatas[0].sondagem == alvo and [e.sondagem for e in fund.lajes[0].estacas] == ["", alvo]
    assert definir_sondagem(ed, [b.id], alvo).vazia
    assert elm.com_escolha_propria(projeto, ed) == [("SP-02", f"{b.nome}, S1, E2 (R1)")]
    cm.reverter(ed, dif)
    assert not elm.com_escolha_propria(projeto, ed)
    for ids, escolha in (([b.id], "outro"), ([b.id], perfis.ESCOLHIDA), ([fund.lajes[0].id], alvo)):
        with pytest.raises(cm.ComandoRecusado):
            definir_sondagem(ed, ids, escolha)


def test_comando_da_linha_da_camada():
    ed, _p, fund = edificio()
    s = fund.sondagens[0]
    dif = definir_linha_da_camada(ed, s.id, 0, "estaca.modulo", "Areia compacta")
    cm.aplicar(ed, dif)
    assert fund.sondagens[0].camadas[0].linhas == {"estaca.modulo": "Areia compacta"} and "Areia compacta" in elm.linhas_fixadas(ed)[0][1]
    cm.aplicar(ed, definir_linha_da_camada(ed, s.id, 0, "estaca.modulo", ""))
    assert fund.sondagens[0].camadas[0].linhas == {}
    for camada, grandeza, nome in ((9, "estaca.modulo", ""), (0, "outra", ""), (0, "estaca.modulo", "Rocha sã")):
        with pytest.raises(cm.ComandoRecusado):
            definir_linha_da_camada(ed, s.id, camada, grandeza, nome)


def test_editor_escolhe_e_troca_a_sondagem(app):
    ed, projeto, fund = edificio()
    j = janela(ed, projeto)
    p = j.elementos
    assert j.paginas.currentWidget() is p and p.lista.rowCount() == 4
    assert linha(p.lista, 0)[-2:] == ["Do edifício", "SP-01 (75 %), SP-02 (25 %)"]
    j.sondagens.setCurrentIndex(3)                                   # o critério ainda não gravado já aparece
    assert linha(p.lista, 0)[-1] == "SP-01" and "mais próxima" in p.sondagem.itemText(0)
    p.escolher(fund.blocos[0].id)
    p.escolher(fund.sapatas[0].id, acrescentar=True)
    assert len(p.escolhidas()) == 2 and "2 fundações" in p.rotulo.text() and not p.botao_editar.isEnabled()
    p.sondagem.setCurrentIndex(p.sondagem.findData(fund.sondagens[1].id))
    p.sondagem.activated.emit(p.sondagem.currentIndex())
    assert fund.blocos[0].sondagem == fund.sapatas[0].sondagem == fund.sondagens[1].id
    assert linha(p.lista, 0)[-2:] == ["SP-02", "SP-02"] and len(p.escolhidas()) == 2        # a escolha fica
    p.tipo.setCurrentIndex(p.tipo.findData(elm.ESTACA_RADIER))
    assert [p.lista.item(i, 0).data(DADO) for i in range(p.lista.rowCount())] == [e.id for e in fund.lajes[0].estacas]
    j.grab()


def test_planta_e_camadas(app):
    ed, projeto, fund = edificio()
    j = janela(ed, projeto)
    p = j.elementos
    p.planta.resize(600, 400)
    assert p.planta.em(p.planta.tela(20.0, 0.0)) == ("fundacao", fund.sapatas[0].id)
    s = fund.sondagens[1]
    assert p.planta.em(p.planta.tela(s.x, s.y)) == ("furo", s.id)
    p.escolher(fund.sapatas[0].id)
    p.mostrar_furo(s.id)
    campo = p.camadas.cellWidget(0, 4)
    campo.setCurrentIndex(campo.findData("Areia compacta"))
    campo.activated.emit(campo.currentIndex())
    assert fund.sondagens[1].camadas[0].linhas == {"sapata.tensao": "Areia compacta"} and p.furo.currentData() == s.id
    assert p.camadas.cellWidget(0, 4).currentData() == "Areia compacta" and "4,0 kgf/cm²" in p.camadas.cellWidget(0, 4).currentText()


def test_alteracao_vence_o_resultado(app):
    from estructo.fundacoes.interacao import modelo_conjunto as mc
    from tests.test_modelo_conjunto_se7 import resolver
    ed, projeto, _m = quatro(FORCAS)
    j = janela(ed, projeto, calcular=lambda: mc.calcular(projeto, ed, resolver(FORCAS)))
    j.processar()
    assert j.paginas.currentWidget() is j.resultados and not j._vencido
    p = j.elementos
    p.escolher(p.fundacoes[0].id)
    p.sondagem.setCurrentIndex(p.sondagem.findData(perfis.PROXIMA))
    p.sondagem.activated.emit(p.sondagem.currentIndex())
    assert j._vencido and "Processar" in j.estado.text() and not j.botao_relatorio.isEnabled()


def test_sem_quem_altere_so_mostra(app):
    ed, projeto, _f = edificio()
    p = PainelElementos(projeto, ed, ise.JanelaInteracao._tabela, ise.JanelaInteracao._preencher)
    assert not p.sondagem.isEnabled() and not p.botao_editar.isEnabled() and not p.botao_furo.isEnabled() and not p.camadas.cellWidget(0, 4).isEnabled()


def test_ligada_na_janela_principal(qtbot, tmp_path, monkeypatch):
    """Pela janela principal: a troca entra no desfazer, o bloco e o furo abrem nas janelas deles e a linha fixada passa pelo boletim sem se perder."""
    from estructo_ui.janela_principal import JanelaPrincipal
    ed, projeto, fund = edificio()
    fund.lajes.clear()
    principal = JanelaPrincipal(QSettings(str(tmp_path / "pref.ini"), QSettings.Format.IniFormat))
    qtbot.addWidget(principal)                                       # aberta, o filtro de teclas dela engole o Esc dos testes seguintes
    principal.definir_projeto(projeto)
    j = principal.abrir_interacao_solo()
    p = j.elementos
    p.escolher(fund.blocos[0].id)
    p.sondagem.setCurrentIndex(p.sondagem.findData(fund.sondagens[1].id))
    p.sondagem.activated.emit(p.sondagem.currentIndex())
    assert fund.blocos[0].sondagem == fund.sondagens[1].id
    principal.pilha_desfazer.undo()
    assert fund.blocos[0].sondagem == ""
    j.conferir_modelo()
    assert linha(p.lista, 0)[-2] == "Do edifício"
    abertos = []
    monkeypatch.setattr(principal, "editar_bloco", lambda ident: abertos.append(ident) or False)
    p.escolher(fund.blocos[0].id)
    p.botao_editar.click()
    assert abertos == [fund.blocos[0].id]
    p.mostrar_furo(fund.sondagens[0].id)
    campo = p.camadas.cellWidget(0, 6)
    campo.setCurrentIndex(campo.findData("Areia compacta"))
    campo.activated.emit(campo.currentIndex())

    def aceitar(dialogo):
        dialogo.na.setText("3,5")
        return True
    monkeypatch.setattr(principal, "executar_janela_esquema", aceitar)
    p.botao_furo.click()
    assert fund.sondagens[0].nivel_agua == 3.5 and fund.sondagens[0].camadas[0].linhas == {"estaca.modulo": "Areia compacta"}
    assert "3,50" in p.dados_do_furo.text()
    j.close()


def test_linhas_por_tipo_na_janela(app):
    """SE.7e: a aba acompanha o tipo da fundação escolhida, cada uma com as grandezas dela; a escolha de um tipo não passa para o outro."""
    ed, projeto, fund = edificio()
    fund.tubuloes.append(Tubulao("T1", origem=(20.0, 6.0)))
    j = janela(ed, projeto)
    p = j.elementos

    def colunas():
        return [p.camadas.horizontalHeaderItem(k).text().split(" ")[0] for k in range(4, p.camadas.columnCount())]
    p.escolher(fund.sapatas[0].id)
    assert p.aba.tabText(p.aba.currentIndex()) == "Sapatas" and colunas() == ["Tensão", "Módulo"]
    p.escolher(fund.tubuloes[0].id)
    assert p.aba.tabText(p.aba.currentIndex()) == "Tubulões" and colunas() == ["Tensão", "n_h", "Módulo"] and "não muda" in p.nota.text()
    p.escolher(fund.blocos[0].id)
    assert p.aba.tabText(p.aba.currentIndex()) == "Estacas" and colunas() == ["Capacidade", "n_h", "Módulo"] and "Aoki" in p.nota.text()
    i = [s.id for s in fund.sondagens].index(p.furo.currentData())
    campo = p.camadas.cellWidget(0, 4)
    campo.setCurrentIndex(campo.findData("Argila siltosa"))
    assert "K 0,22 MPa, α 4,0 %" in campo.currentText()
    campo.activated.emit(campo.currentIndex())
    assert fund.sondagens[i].camadas[0].linhas == {"estaca.capacidade": "Argila siltosa"} and p.aba.currentIndex() == 2
    assert elm.linhas_fixadas(ed)[0][1] == "Estacas: Capacidade de carga (Aoki e Velloso), Argila siltosa"
    p.aba.setCurrentIndex(0)
    assert [p.camadas.cellWidget(0, k).currentData() for k in (4, 5)] == ["", ""]
    campo = p.camadas.cellWidget(0, 4)
    campo.setCurrentIndex(campo.findData("Areia compacta"))
    campo.activated.emit(campo.currentIndex())
    assert p.aba.currentIndex() == 0 and p.camadas.cellWidget(0, 4).currentData() == "Areia compacta"        # com o bloco escolhido, a aba fica
