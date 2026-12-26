"""D.2B.5: busca universal agrupada (ACESSO-FERRAMENTAS 3.9)."""
import pytest
from PySide6.QtCore import QSettings, Qt

from estructo.modelo import Edificio, Material, Obra, Pavimento, Projeto, Secao
from estructo_ui.busca import GRUPOS, buscar
from estructo_ui.comandos import RegistroComandos
from estructo_ui.janela_principal import JanelaPrincipal
from estructo_ui.janelas.criterios import JanelaCriterios


def _projeto() -> Projeto:
    e = Edificio("Torre", pavimentos=[Pavimento("Térreo", 0.0, 3.0, "Térreo"),
                                      Pavimento("Tipo", 3.0, 2.88, "Tipo", repeticoes=8)])
    return Projeto(obra=Obra("X", autores=["A"]), edificios=[e],
                   materiais=[Material("C30", "concreto", 30.0), Material("CA-50", "aço", 500.0)],
                   secoes=[Secao("V 20x60", "retangular", {"b": 0.2, "h": 0.6})])


@pytest.fixture
def registro(qapp, tmp_path):
    return RegistroComandos(QSettings(str(tmp_path / "c.ini"), QSettings.Format.IniFormat))


def test_resultados_agrupados_na_ordem(registro):
    r = buscar("ti", registro, _projeto())   # "Tipo", "Estabilidade", "Critérios"...
    grupos = [x.grupo for x in r]
    assert grupos == sorted(grupos, key=GRUPOS.index)
    assert ("Pavimentos", "Tipo") in [(x.grupo, x.rotulo) for x in r]


def test_comando_mostra_caminho_e_atalho(registro):
    viga = next(x for x in buscar("viga", registro, None) if x.alvo == ("modelagem.viga",))
    assert viga.texto == "Viga  —  Modelo › Vigas › Criar  (V)"


def test_criterio_por_nome_ou_item_da_norma(registro):
    assert [x.alvo for x in buscar("15.5.3", registro, None)] == [("gama_z_nos_fixos",)]
    assert ("gama_c",) in [x.alvo for x in buscar("concreto", registro, None) if x.tipo == "criterio"]


def test_varias_palavras_sem_acento(registro):
    r = buscar("reducao vigas", registro, None)
    assert [x.alvo for x in r] == [("inercia_vigas",), ("pre_moldados_inercia_vigas",)]                   # a segunda é da PRE.7
    assert buscar("   ", registro, _projeto()) == []


def test_objetos_do_projeto(registro):
    p = _projeto()
    assert [(x.tipo, x.alvo) for x in buscar("ca-50", registro, p)] == [("material", (p.materiais[1].id,))]
    assert [(x.tipo, x.rotulo) for x in buscar("20x60", registro, p)] == [("secao", "V 20x60")]
    assert [x for x in buscar("torre", registro, None) if x.tipo == "pavimento"] == []   # sem projeto


# --- janela ---------------------------------------------------------------------------
@pytest.fixture
def janela(qtbot):
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.show()
    j.definir_projeto(_projeto())
    return j


def test_lista_tem_cabecalhos_nao_selecionaveis(janela):
    janela._atualizar_busca("c30")
    modelo = janela.modelo_busca
    textos = [modelo.item(i).text() for i in range(modelo.rowCount())]
    assert textos[0] == "MATERIAIS" and modelo.item(0).flags() == Qt.ItemFlag.NoItemFlags
    assert textos[1] == "C30  —  concreto"


def test_escolher_pavimento_seleciona_e_vira_pavimento_de_trabalho(janela):
    janela._atualizar_busca("terreo")
    indice = next(janela.modelo_busca.index(i, 0) for i in range(janela.modelo_busca.rowCount())
                  if janela.modelo_busca.item(i).text().startswith("Térreo"))
    janela._ao_escolher_na_busca(indice)
    terreo = janela.projeto.edificios[0].pavimentos[0]
    assert janela.pavimento_atual == terreo.id
    assert janela.modelo_arvore.itemFromIndex(janela.arvore.currentIndex()).data()[2] == terreo.id
    assert janela.ribbon.nomes_das_abas()[-1] == "Modificar | Pavimento"


def test_enter_abre_criterio_na_central(janela, monkeypatch):
    abertas = []
    monkeypatch.setattr(JanelaCriterios, "exec", lambda self: abertas.append(self.visiveis()) or 0)
    janela._executar_da_pesquisa("nos fixos")
    assert abertas == [["gama_z_nos_fixos"]]
    assert janela.barra_topo.pesquisa.text() == ""


def test_escolher_secao_seleciona_na_arvore(janela):
    janela._executar_da_pesquisa("V 20x60")
    assert janela.arvore.currentIndex().data() == "V 20x60"


# --- revisão D.2B -----------------------------------------------------------------------
def test_digitar_e_enter_executa_o_primeiro(janela, qtbot):
    chamadas = []
    janela.registro.definir_acao("modelagem.pilar", lambda: chamadas.append(1))
    campo = janela.barra_topo.pesquisa
    campo.setFocus()
    qtbot.keyClicks(campo, "pilar")
    popup = janela.completador.popup()
    assert popup.currentIndex().data() == "Pilar  —  Modelo › Pilares › Criar  (P)"   # não o cabeçalho
    janela._executar_da_pesquisa(campo.text())   # o completador trata o índice marcado
    janela._ao_escolher_na_busca(popup.currentIndex())
    assert chamadas == [1]


def test_escolher_cabecalho_executa_o_primeiro(janela):
    chamadas = []
    janela.registro.definir_acao("modelagem.pilar", lambda: chamadas.append(1))
    janela._atualizar_busca("pilar")
    janela._ao_escolher_na_busca(janela.modelo_busca.index(0, 0))
    assert chamadas == [1]


def test_comando_contextual_pela_busca_sem_selecao(janela, monkeypatch):
    abertos = []
    monkeypatch.setattr(janela, "editar_edificio", lambda i=None: abertos.append(i))
    janela.registro.executar("pavimento.editar")
    janela.registro.executar("edificio.editar")
    assert abertos == [None, None]
    janela.registro.executar("pavimento.tornar_atual")
    assert "Selecione um pavimento" in janela.statusBar().currentMessage()
