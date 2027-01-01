"""D-4610: ferramentas de metálica e de pré-moldado só no edifício do tipo.

Oráculo: a regra geral do Eng. Rodrigo (01/01/2027) e a decisão dele, no mesmo dia, de deixar livres as calculadoras avulsas.
"""
import pytest
from PySide6.QtWidgets import QDialog

from estructo.modelo import pre_moldado as pm
from estructo_ui.ferramentas_metalicas import SO_NO_METALICO, SO_NO_PRE_MOLDADO
from estructo_ui.janela_principal import JanelaPrincipal
from tests.test_edificio_metalico_met20a import _edificio, _projeto

CALCULADORAS = ("calculadora.perfil_metalico", "calculadora.ligacao_metalica", "calculadora.travessas",
                "calculadora.dente", "calculadora.ligacao", "calculadora.calice")


@pytest.fixture
def janela(qtbot):
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.show()
    return j


def _escondidos(janela, ids):
    return {i for i in ids if janela.ribbon.botoes[i].isHidden()}


def test_todo_comando_das_duas_areas_esta_na_lista(janela):
    ids = {c.id for c in janela.registro.todos()}
    assert SO_NO_METALICO | SO_NO_PRE_MOLDADO <= ids and not SO_NO_METALICO & SO_NO_PRE_MOLDADO
    assert {i for i in ids if i.startswith("metalica.")} <= SO_NO_METALICO
    assert {i for i in ids if i.startswith("premoldado.")} <= SO_NO_PRE_MOLDADO


@pytest.mark.parametrize("tipo, fora, dentro", [
    (None, SO_NO_METALICO | SO_NO_PRE_MOLDADO, frozenset()),
    (pm.MOLDADA_NO_LOCAL, SO_NO_METALICO | SO_NO_PRE_MOLDADO, frozenset()),
    (pm.PRE_MOLDADA, SO_NO_METALICO, SO_NO_PRE_MOLDADO),
    (pm.METALICA, SO_NO_PRE_MOLDADO, SO_NO_METALICO)])
def test_cada_tipo_libera_so_as_suas(janela, tipo, fora, dentro):
    if tipo is not None:
        janela.definir_projeto(_projeto(_edificio(tipo=tipo)))
    r = janela.registro
    assert _escondidos(janela, fora | dentro) == fora
    assert not any(r.disponivel(i) for i in fora) and all(r.disponivel(i) for i in dentro)
    assert all(r.disponivel(i) for i in CALCULADORAS) and not _escondidos(janela, CALCULADORAS)


def test_a_funcionalidade_gravada_nao_libera_no_concreto(janela, monkeypatch):
    p = _projeto(_edificio(tipo=pm.MOLDADA_NO_LOCAL))
    p.funcionalidades = [*p.funcionalidades, pm.FUNCIONALIDADE]
    janela.definir_projeto(p)
    monkeypatch.setattr(janela, "_confirmar_ativacao", lambda *_: pytest.fail("não se liga pela busca"))
    janela.registro.executar("lajes.alveolar")
    assert "só no edifício pré-moldado" in janela.statusBar().currentMessage()


def test_a_funcionalidade_desligada_no_arquivo_nao_tranca_o_pre_moldado(janela):
    p = _projeto(_edificio(tipo=pm.PRE_MOLDADA))
    p.funcionalidades = [f for f in p.funcionalidades if f != pm.FUNCIONALIDADE]
    janela.definir_projeto(p)
    assert all(janela.registro.disponivel(i) for i in SO_NO_PRE_MOLDADO)


def test_trocar_o_tipo_atualiza_na_hora_e_desfaz(janela, qtbot):
    from estructo_ui.janelas.edificio import JanelaEdificio, SubstituirEdificio
    e = _edificio(tipo=pm.MOLDADA_NO_LOCAL)
    p = _projeto(e)
    janela.definir_projeto(p)
    d = JanelaEdificio(e, None, p)
    qtbot.addWidget(d)
    d.tipo_estrutura.setCurrentText(pm.PRE_MOLDADA)
    janela._configurar(SubstituirEdificio(p, e, d.edificio()))
    assert janela.registro.disponivel("lajes.alveolar") and not _escondidos(janela, SO_NO_PRE_MOLDADO)
    janela.pilha_configuracoes.undo()
    assert _escondidos(janela, SO_NO_PRE_MOLDADO) == SO_NO_PRE_MOLDADO


def test_edificio_de_concreto_com_peca_de_aco_guarda_a_peca_e_as_propriedades(janela):
    """O que já está no modelo não some: a barra continua no edifício e o painel Propriedades a edita."""
    from estructo.modelo.barras_metalicas import BarraMetalica
    from estructo_ui.janelas import elementos as jel
    e = _edificio(tipo=pm.MOLDADA_NO_LOCAL)
    barra = BarraMetalica(nome="B1", perfil="W 200 × 15,0", inicio=(0.0, 0.0, 4.0), fim=(5.0, 0.0, 4.0))
    e.barras_metalicas.append(barra)
    janela.definir_projeto(_projeto(e))
    assert janela.projeto.edificios[0].barras_metalicas == [barra]
    descricao = jel.descricao_barra_metalica(e, [jel.AtributosBarraMetalica(barra, e)])
    assert any(x.chave == "perfil" for x in descricao.propriedades)
    assert not janela.registro.disponivel("metalica.tesoura")


def test_ajuda_diz_o_motivo_e_nao_executa(janela, qtbot):
    from estructo_ui.ajuda_comandos import JanelaAjudaComandos
    janela.definir_projeto(_projeto(_edificio(tipo=pm.MOLDADA_NO_LOCAL)))
    a = JanelaAjudaComandos(janela.registro, janela, inicial="lajes.alveolar")
    qtbot.addWidget(a)
    assert a.comando_atual() == "lajes.alveolar"
    assert "só no edifício pré-moldado" in a.texto.toPlainText() and not a.botao_executar.isEnabled()
    a._executar()
    assert a.result() != QDialog.DialogCode.Accepted


def test_funcionalidades_so_informa(qtbot):
    from estructo_ui.janelas.funcionalidades import JanelaFuncionalidades
    p = _projeto(_edificio(tipo=pm.MOLDADA_NO_LOCAL))
    p.funcionalidades = [*p.funcionalidades, pm.FUNCIONALIDADE]
    j = JanelaFuncionalidades(p)
    qtbot.addWidget(j)
    caixa = j.caixas[pm.FUNCIONALIDADE]
    assert not caixa.isChecked() and not caixa.isEnabled() and "Dados do edifício" in caixa.toolTip()
    assert pm.FUNCIONALIDADE in j.funcionalidades() and not j.barra.botao_aplicar.isEnabled()
