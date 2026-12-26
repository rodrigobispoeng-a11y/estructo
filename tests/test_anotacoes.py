"""D.2O.1: Anotações e Compatibilização por edifício (ANO-01, ANO-04). Sem cálculo.

Oráculo: docs/interface/PEDIDOS-07-11-2026.md, linhas ANO-01 (pasta Anotações no edifício com
categoria, descrição, data, autor e status, alimentada por capturas do modelador, 3D, detalhamento e
pranchas) e ANO-04 (pasta Compatibilização com a mesma mecânica, separada por disciplina:
EST × HID, EST × ARQ, EST × ELE…). Contagens conferidas à mão em cada teste.
"""
import pytest

from estructo.modelo import AVISO, ERRO, Edificio, Obra, Pavimento, Projeto, validar
from estructo.modelo.anotacoes import (
    DISCIPLINAS, STATUS_ANOTACAO, Anotacao, abertas, contagem_por_status, da_area, validar_anotacao,
)
from estructo.modelo.arquivo_provisorio import ArquivoInvalido, de_dicionario, para_dicionario
from estructo_ui.janela_principal import JanelaPrincipal
from estructo_ui.janelas.anotacoes import JanelaAnotacoes
from estructo_ui.navegador import PASTAS_DE_REVISAO, alvo_da_disciplina, alvo_do_item, etapa_da_pasta, produtos_da_pasta


def _lista():
    return [Anotacao("Furo na V12", status="Pendente"),
            Anotacao("Confirmar sobrecarga", categoria="Dúvida", status="Em análise"),
            Anotacao("Rebaixo do banheiro", status="Resolvida"),
            Anotacao("Shaft x V5", status="Pendente", disciplina="EST × HID"),
            Anotacao("Esquadria x V3", status="Cancelada", disciplina="EST × ARQ")]


def _projeto(anotacoes=()) -> Projeto:
    e = Edificio("Torre", "Residencial", pavimentos=[Pavimento("Térreo", 0.0, 3.0, "Térreo"),
                                                     Pavimento("Tipo", 3.0, 2.88, "Tipo")])
    e.anotacoes = list(anotacoes)
    return Projeto(obra=Obra("X", autores=["Rodrigo"]), edificios=[e])


# --- modelo ------------------------------------------------------------------------------------
def test_campos_pedidos_no_ano01():
    a = Anotacao("t")
    for campo in ("categoria", "descricao", "data", "autor", "status", "origem", "captura"):
        assert hasattr(a, campo)
    assert set(("Modelador", "Vista 3D", "Detalhamento de elemento", "Prancha")) <= set(
        __import__("estructo.modelo.anotacoes", fromlist=["x"]).ORIGENS_ANOTACAO)


def test_disciplinas_do_ano04():
    assert {"EST × HID", "EST × ARQ", "EST × ELE"} <= set(DISCIPLINAS)
    assert all(d.startswith("EST × ") for d in DISCIPLINAS)


def test_areas_e_contagens():
    lista = _lista()
    # internas: 3 (Furo, Confirmar, Rebaixo); EST × HID: 1; EST × ARQ: 1
    assert [a.titulo for a in da_area(lista)] == ["Furo na V12", "Confirmar sobrecarga", "Rebaixo do banheiro"]
    assert [a.titulo for a in da_area(lista, "EST × HID")] == ["Shaft x V5"]
    assert contagem_por_status(da_area(lista)) == {"Pendente": 1, "Em análise": 1, "Resolvida": 1, "Cancelada": 0}
    # abertas = pendente ou em análise: Furo, Confirmar, Shaft
    assert [a.titulo for a in abertas(lista)] == ["Furo na V12", "Confirmar sobrecarga", "Shaft x V5"]


def test_validacao():
    assert validar_anotacao(Anotacao("ok")) == []
    assert validar_anotacao(Anotacao("  ")) == ["Anotação sem título."]
    assert len(validar_anotacao(Anotacao("x", status="Feita", disciplina="EST × XYZ"))) == 2
    assert validar_anotacao(Anotacao(None)) != []          # arquivo adulterado não quebra
    p = _projeto([Anotacao(""), Anotacao("planta", pavimento_id="nao-existe")])
    problemas = validar(p)
    assert any(x.severidade == ERRO and x.caminho == "edificios[0].anotacoes[0]" for x in problemas)
    assert any(x.severidade == AVISO and x.caminho == "edificios[0].anotacoes[1].pavimento_id" for x in problemas)


def test_ida_e_volta_no_arquivo():
    p = _projeto(_lista())
    p.edificios[0].anotacoes[0].pavimento_id = p.edificios[0].pavimentos[1].id
    dados = para_dicionario(p)
    volta = de_dicionario(dados)
    assert volta.edificios[0].anotacoes == p.edificios[0].anotacoes
    sem = dict(dados)
    sem["projeto"] = {**dados["projeto"], "edificios": [{k: v for k, v in dados["projeto"]["edificios"][0].items()
                                                         if k != "anotacoes"}]}
    assert de_dicionario(sem).edificios[0].anotacoes == []      # arquivo antigo
    dados["projeto"]["edificios"][0]["anotacoes"][0]["prioridade"] = 1
    with pytest.raises(ArquivoInvalido):
        de_dicionario(dados)


# --- árvore e ribbon ---------------------------------------------------------------------------
def test_pastas_no_edificio():
    chaves = [c for c, _, _ in PASTAS_DE_REVISAO]
    assert "anotacoes" in chaves and "compatibilizacao" in chaves
    assert etapa_da_pasta(("pasta_edificio", "e", "anotacoes")) == (7, None)
    assert etapa_da_pasta(("pasta_edificio", "e", "compatibilizacao")) == (8, "IFC e coordenação")
    secoes = produtos_da_pasta(("pasta_edificio", "e", "compatibilizacao"), {"e": "Torre"})
    assert [p.titulo for p in secoes[0].produtos] == list(DISCIPLINAS)
    assert alvo_do_item(("pasta_edificio", "e", "anotacoes"), {"e": "Torre"}).editor == "Anotações"


@pytest.fixture
def janela(qtbot):
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.show()
    j.definir_projeto(_projeto(_lista()))
    return j


def _item_pasta(janela, chave):
    raiz = janela.nos["Edifícios"]
    torre = raiz.child(0)
    for k in range(torre.rowCount()):
        if torre.child(k).data() == ("pasta_edificio", janela.projeto.edificios[0].id, chave):
            return torre.child(k)
    raise AssertionError(chave)


def test_rotulo_conta_abertas(janela):
    # internas abertas: Furo (pendente) e Confirmar (em análise) = 2; compatibilização: Shaft = 1
    assert _item_pasta(janela, "anotacoes").text() == "Anotações (2)"
    assert _item_pasta(janela, "compatibilizacao").text() == "Compatibilização (1)"


def test_comandos_no_ribbon(janela):
    assert janela.registro.obter("documentacao.anotacoes").etapa == 7 and janela.registro.implementado("documentacao.anotacoes")
    assert janela.registro.obter("bim.compatibilizacao").etapa == 8 and janela.registro.implementado("bim.compatibilizacao")


def _abrir(janela, monkeypatch, acao, comando):
    vistas = {}

    def exec_falso(self):
        vistas["janela"] = self
        acao(self)
        return 1
    monkeypatch.setattr(JanelaAnotacoes, "exec", exec_falso)
    janela.registro.executar(comando)
    return vistas["janela"]


def test_nova_anotacao_com_desfazer(janela, monkeypatch, qtbot):
    def acao(j):
        assert j.disciplina == ""
        assert j.tabela.rowCount() == 3
        a = j.nova()
        assert (a.autor, a.status, a.disciplina) == ("Rodrigo", "Pendente", "")
        j.campo_titulo.clear()
        qtbot.keyClicks(j.campo_titulo, "Laje L3 sem apoio")
        j.campo_categoria.setCurrentText("Correção")
        assert j.barra.botao_aplicar.isEnabled()
    _abrir(janela, monkeypatch, acao, "documentacao.anotacoes")
    e = janela.projeto.edificios[0]
    assert [a.titulo for a in e.anotacoes][-1] == "Laje L3 sem apoio"
    assert e.anotacoes[-1].categoria == "Correção"
    assert _item_pasta(janela, "anotacoes").text() == "Anotações (3)"
    assert not janela.pilha_desfazer.canUndo()   # MOD-21: configuração fica fora do Ctrl+Z
    janela.pilha_configuracoes.undo()
    assert len(janela.projeto.edificios[0].anotacoes) == 5
    assert _item_pasta(janela, "anotacoes").text() == "Anotações (2)"


def test_compatibilizacao_abre_na_disciplina(janela, monkeypatch):
    def acao(j):
        assert j.disciplina == DISCIPLINAS[0]          # EST × ARQ
        assert [j.tabela.item(r, 0).text() for r in range(j.tabela.rowCount())] == ["Esquadria x V3"]
        j.area.setCurrentIndex(j.area.findData("EST × HID"))
        assert [j.tabela.item(r, 0).text() for r in range(j.tabela.rowCount())] == ["Shaft x V5"]
        j.campo_status.setCurrentText("Resolvida")
    _abrir(janela, monkeypatch, acao, "bim.compatibilizacao")
    shaft = next(a for a in janela.projeto.edificios[0].anotacoes if a.titulo == "Shaft x V5")
    assert shaft.status == "Resolvida"
    assert _item_pasta(janela, "compatibilizacao").text() == "Compatibilização"


def test_filtro_status_e_cancelar(janela, monkeypatch):
    def exec_cancela(self):
        self.filtro_status.setCurrentText("Resolvida")
        assert self.tabela.rowCount() == 1
        self.filtro_status.setCurrentIndex(1)       # abertas
        assert self.tabela.rowCount() == 2
        self.excluir()
        return 0
    monkeypatch.setattr(JanelaAnotacoes, "exec", exec_cancela)
    janela.editar_anotacoes()
    assert len(janela.projeto.edificios[0].anotacoes) == 5   # cancelar não grava
    assert janela.pilha_desfazer.count() == 0


def test_titulo_vazio_bloqueia_ok(janela, monkeypatch):
    def acao(j):
        assert not j.barra.botao_aplicar.isEnabled()          # nada alterado ainda
        j.campo_titulo.clear()
        j.campo_titulo.textEdited.emit("")
        assert not j.barra.botao_aplicar.isEnabled()
    _abrir(janela, monkeypatch, acao, "documentacao.anotacoes")


def test_status_conhecidos():
    assert STATUS_ANOTACAO == ("Pendente", "Em análise", "Resolvida", "Cancelada")


def test_vista_da_pasta_abre_lista(janela, monkeypatch):
    abertas_ = []
    monkeypatch.setattr(JanelaAnotacoes, "exec", lambda self: abertas_.append(self.disciplina) or 0)
    janela.arvore.setCurrentIndex(_item_pasta(janela, "compatibilizacao").index())
    janela._ao_selecionar()
    vista = janela.vista_principal
    assert vista.alvo.editor == "Compatibilização"
    assert vista.aviso.isHidden() and vista.botao_abrir.text() == "Abrir lista"
    assert janela.itens.rotulos()[:2] == ["EST × ARQ", "EST × HID"]
    janela.abrir_editor(alvo_da_disciplina(vista.alvo, "EST × HID"))
    assert abertas_ == ["EST × HID"]


def test_resumo_planta_removida_e_excluir_filtrado(qtbot):
    p = _projeto(_lista())
    e = p.edificios[0]
    e.anotacoes[0].pavimento_id = "apagada"
    j = JanelaAnotacoes(p, e)
    qtbot.addWidget(j)
    j.filtro_status.setCurrentText("Pendente")             # só "Furo na V12"
    assert j.campo_planta.currentText() == "(planta removida)"
    j.campo_status.setCurrentText("Resolvida")
    assert j.anotacoes[0].pavimento_id == "apagada"           # editar a ficha não apaga o vínculo
    assert "2 resolvida" in j.resumo.text() and "pendente" not in j.resumo.text()
    j.filtro_status.setCurrentText("Em análise")             # só "Confirmar sobrecarga"
    j.excluir()
    assert [a.titulo for a in j.anotacoes] == ["Furo na V12", "Rebaixo do banheiro", "Shaft x V5", "Esquadria x V3"]
