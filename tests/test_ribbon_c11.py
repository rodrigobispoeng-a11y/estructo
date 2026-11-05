"""C.11: abas Reservatórios e Muros de arrimo no ribbon.

Oráculo: a ordem de abas aprovada pelo Eng. Rodrigo em 05/11/2026 (PLANEJAMENTO 3), escrita à mão;
os tipos de elemento sem critério no catálogo hoje (C.10.1), conferidos no teste C.10.2.
"""
import pytest

from estructo.modelo import Edificio, Obra, Pavimento, Projeto
from estructo_ui.janelas.criterios import NENHUM_CRITERIO, JanelaCriterios
from estructo_ui.ribbon import ABAS, ATALHO_CRITERIOS_DA_ABA, COMANDO_CRITERIOS_POR_TIPO, GRANDE

ORDEM = ["Projeto", "Critérios", "Modelagem", "Vigas", "Pilares", "Lajes", "Fundações", "Reservatórios",
         "Muros de arrimo", "Protensão", "Análise", "Detalhamento", "BIM"]
LANCAMENTO = {"Reservatórios": ["reservatorios.lancar", "reservatorios.editar"],
              "Muros de arrimo": ["muros.lancar", "muros.editar"]}
ATALHO = {"Reservatórios": "reservatorios.criterios", "Muros de arrimo": "muros.criterios"}


@pytest.fixture
def principal(qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    jp = JanelaPrincipal()
    qtbot.addWidget(jp)
    jp.show()
    return jp


def _projeto():
    e = Edificio("Torre A", pavimentos=[Pavimento("Tipo", 0.0, 3.0)])
    return Projeto(obra=Obra("X", autores=["Eng. Rodrigo"]), edificios=[e])


def test_ordem_completa_das_abas(principal):
    assert [a.nome for a in ABAS] == ORDEM
    assert principal.ribbon.nomes_das_abas() == ORDEM
    assert principal.ribbon.tabText(principal.ribbon.currentIndex()) == "Modelagem"


@pytest.mark.parametrize("aba", list(LANCAMENTO))
def test_comandos_da_aba_registrados(principal, aba):
    esperados = LANCAMENTO[aba] + [ATALHO[aba]]
    da_aba = [c.id for c in principal.registro.todos() if c.aba == aba]
    assert da_aba == esperados
    for id_ in esperados:
        assert id_ in principal.ribbon.botoes
        assert principal.registro.pesquisar(principal.registro.obter(id_).rotulo)
    definicao = next(a for a in ABAS if a.nome == aba)
    assert any(i.tamanho == GRANDE and i.id == LANCAMENTO[aba][0] for g in definicao.grupos for i in g.itens)
    assert ATALHO_CRITERIOS_DA_ABA[ATALHO[aba]] == aba


@pytest.mark.parametrize("aba", list(LANCAMENTO))
def test_lancamento_em_construcao_nao_altera_modelo(principal, aba):
    projeto = _projeto()
    principal.definir_projeto(projeto)
    antes = (len(projeto.edificios[0].pavimentos), list(projeto.criterios))
    principal.ribbon.setCurrentIndex(principal.ribbon.nomes_das_abas().index(aba))
    for id_ in LANCAMENTO[aba]:
        assert not principal.registro.implementado(id_)
        principal.lista_comandos.clear()
        principal.ribbon.botoes[id_].click()
        rotulo = principal.registro.obter(id_).rotulo
        assert principal.lista_comandos.item(0).text() == f"{rotulo}: comando em construção"
        assert principal.statusBar().currentMessage() == f"{rotulo}: comando em construção"
    assert (len(projeto.edificios[0].pavimentos), list(projeto.criterios)) == antes
    assert not principal.pilha_desfazer.canUndo()


@pytest.mark.parametrize("aba", list(LANCAMENTO))
def test_atalho_abre_criterios_no_tipo_da_aba(principal, monkeypatch, aba):
    projeto = _projeto()
    principal.definir_projeto(projeto)
    vistos = []

    def aceitar(self):
        vistos.append((self.tipo_atual(), self.paginas_secao.currentWidget() is self.vazio,
                       NENHUM_CRITERIO in self.texto_vazio.text(), self.chave_atual()))
        return 1

    monkeypatch.setattr(JanelaCriterios, "exec", aceitar)
    principal.ribbon.setCurrentIndex(principal.ribbon.nomes_das_abas().index(aba))
    principal.ribbon.botoes[ATALHO[aba]].click()
    assert vistos == [(aba, True, True, None)]
    # mesma ação do comando por tipo da aba Critérios
    principal.registro.executar(COMANDO_CRITERIOS_POR_TIPO[aba])
    assert vistos[1] == vistos[0]
    # OK sem alteração não muda os critérios; o desfazer volta ao estado anterior
    assert projeto.criterios == []
    while principal.pilha_desfazer.canUndo():
        principal.pilha_desfazer.undo()
    assert projeto.criterios == []


@pytest.mark.parametrize("aba", list(LANCAMENTO))
def test_atalho_sem_projeto_avisa(principal, aba):
    principal.registro.executar(ATALHO[aba])
    assert "Crie ou abra um projeto" in principal.statusBar().currentMessage()
