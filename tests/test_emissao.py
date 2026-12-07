"""D.2O.2: Memorial (casca), Lista de emissão e Criar folha (MEM-01, DOC-02, DOC-13). Sem cálculo.

Oráculo: docs/interface/PEDIDOS-07-11-2026.md, linhas DOC-02 (ao salvar, a prancha entra na lista de
emissão com status em edição, aguardando emissão, emitida, atualizar), DOC-13 (Criar folha: a folha fica
na pasta do pavimento e aparece na lista de emissão) e MEM-01 (memorial gerado do modelo, casca agora).
Revisão: convenção usual de carimbo, primeira emissão R00 e cada reemissão a seguinte. Contagens à mão.
"""
import pytest

from estructo.modelo import AVISO, ERRO, Edificio, Obra, Pavimento, Projeto, validar
from estructo.modelo.arquivo_provisorio import de_dicionario, para_dicionario
from estructo.modelo.emissao import (
    ATUALIZAR, EM_EDICAO, EMITIDA, STATUS_EMISSAO, Folha, contagem_por_status, emitir, marcar_alterada,
    titulo_sugerido, validar_folha,
)
from estructo_ui.janela_principal import JanelaPrincipal
from estructo_ui.janelas.emissao import DialogoCriarFolha, JanelaListaEmissao
from estructo_ui.navegador import CAPITULOS_MEMORIAL, PASTAS_DE_REVISAO, produtos_da_pasta


def _projeto(folhas=()) -> Projeto:
    e = Edificio("Torre", "Residencial", pavimentos=[Pavimento("Térreo", 0.0, 3.0, "Térreo"),
                                                     Pavimento("Tipo", 3.0, 2.88, "Tipo")])
    e.folhas = list(folhas)
    return Projeto(obra=Obra("X", autores=["Rodrigo"]), edificios=[e])


# --- modelo ------------------------------------------------------------------------------------
def test_status_do_doc02():
    assert STATUS_EMISSAO == ("Em edição", "Aguardando emissão", "Emitida", "Atualizar")


def test_revisoes_r00_r01():
    f = Folha("Formas — Tipo")
    assert (f.status, f.rotulo_revisao) == (EM_EDICAO, "—")
    emitir(f, "07/11/2026")
    assert (f.status, f.rotulo_revisao, f.data_emissao) == (EMITIDA, "R00", "07/11/2026")
    marcar_alterada(f)
    assert f.status == ATUALIZAR
    emitir(f, "10/11/2026")
    assert (f.status, f.rotulo_revisao) == (EMITIDA, "R01")
    g = Folha("x")
    marcar_alterada(g)                       # nunca emitida: continua em edição
    assert g.status == EM_EDICAO


def test_titulo_sugerido_sem_repetir():
    folhas = [Folha("Formas — Tipo"), Folha("Formas — Tipo (2)")]
    assert titulo_sugerido("Formas", "Tipo", []) == "Formas — Tipo"
    assert titulo_sugerido("Formas", "Tipo", folhas) == "Formas — Tipo (3)"
    assert titulo_sugerido("Detalhes", "", []) == "Detalhes"


def test_validacao_e_arquivo():
    assert validar_folha(Folha("ok")) == []
    assert len(validar_folha(Folha("", formato="B0", status="Plotada"))) == 3
    assert validar_folha(Folha("x", status=EMITIDA)) == ["x: status Emitida sem nenhuma emissão registrada."]
    assert validar_folha(Folha("x", revisao=True)) != []
    p = _projeto([Folha("a"), Folha("b", pavimento_id="sumiu")])
    p.edificios[0].folhas[0].pavimento_id = p.edificios[0].pavimentos[1].id
    emitir(p.edificios[0].folhas[0], "07/11/2026")
    problemas = validar(p)
    assert any(x.severidade == AVISO and x.caminho == "edificios[0].folhas[1].pavimento_id" for x in problemas)
    assert not any(x.severidade == ERRO and "folhas" in x.caminho for x in problemas)
    volta = de_dicionario(para_dicionario(p))
    assert volta.edificios[0].folhas == p.edificios[0].folhas


def test_contagem():
    fs = [Folha("a"), Folha("b"), Folha("c", status="Aguardando emissão")]
    emitir(fs[1], "07/11/2026")
    assert contagem_por_status(fs) == {"Em edição": 1, "Aguardando emissão": 1, "Emitida": 1, "Atualizar": 0}


# --- árvore ------------------------------------------------------------------------------------
def test_pastas_memorial_e_emissao():
    chaves = [c for c, _, _ in PASTAS_DE_REVISAO]
    assert chaves[-2:] == ["memorial", "emissao"]
    secoes = produtos_da_pasta(("pasta_edificio", "e", "memorial"), {"e": "Torre"})
    assert [p.titulo for p in secoes[1].produtos] == list(CAPITULOS_MEMORIAL)


@pytest.fixture
def janela(qtbot):
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.show()
    j.definir_projeto(_projeto())
    return j


def _filho(item, dado):
    return next(item.child(i) for i in range(item.rowCount()) if item.child(i).data() == dado)


def _desenhos(janela, pav_id):
    e = janela.projeto.edificios[0]
    torre = janela.nos["Edifícios"].child(0)
    pav = next(p for p in janela.pavimentos_do_edificio(torre) if p.data()[2] == pav_id)
    return _filho(pav, ("grupo", e.id, pav_id, "desenhos"))


def test_criar_folha_vai_para_desenhos_e_lista(janela, monkeypatch):
    e = janela.projeto.edificios[0]
    tipo = next(p for p in e.pavimentos if p.nome == "Tipo")

    def exec_falso(self):
        assert self.planta.currentData() == tipo.id      # a planta escolhida na árvore
        assert self.titulo.text() == "Planta de fôrmas"    # P.7o: título do escritório; o pavimento vai no carimbo
        self.formato.setCurrentText("A0")
        return 1
    monkeypatch.setattr(DialogoCriarFolha, "exec", exec_falso)
    janela.selecionar_na_arvore(("grupo", e.id, tipo.id, "desenhos"))
    janela.registro.executar("documentacao.criar_folha")
    folha = janela.projeto.edificios[0].folhas[0]
    assert (folha.titulo, folha.formato, folha.status, folha.pavimento_id) == ("Planta de fôrmas", "A0", EM_EDICAO, tipo.id)
    pasta = _desenhos(janela, tipo.id)
    assert [pasta.child(i).text() for i in range(pasta.rowCount())] == ["Planta de fôrmas"]
    rotulos = [janela.nos["Edifícios"].child(0).child(i).text()
               for i in range(janela.nos["Edifícios"].child(0).rowCount())]
    assert "Lista de emissão (1)" in rotulos
    assert not janela.pilha_desfazer.canUndo()   # MOD-21: configuração fica fora do Ctrl+Z
    janela.pilha_configuracoes.undo()
    assert janela.projeto.edificios[0].folhas == []


def test_lista_emissao_emitir_e_status(janela, monkeypatch):
    e = janela.projeto.edificios[0]
    e.folhas = [Folha("Formas — Térreo", pavimento_id=e.pavimentos[0].id),
                Folha("Formas — Tipo", pavimento_id=e.pavimentos[1].id), Folha("Detalhes gerais")]

    def exec_falso(self):
        # 07/12/2026: a lista sai na ordem da numeração (Nº = «n/N» do carimbo), com o código ao lado
        assert [self.tabela.item(r, 2).text() for r in range(3)] == ["Formas — Térreo", "Formas — Tipo",
                                                                      "Detalhes gerais"]
        assert [self.tabela.item(r, 0).text() for r in range(3)] == ["01/03", "02/03", "03/03"]
        self.tabela.selectRow(1)
        self.emitir_escolhidas("07/11/2026")
        self.emitir_escolhidas("08/11/2026")              # já emitida em dia: não sobe revisão
        assert self.tabela.item(1, 7).text() == "R00"
        self.tabela.clearSelection()
        self.tabela.selectRow(0)
        self.trocar_status("Aguardando emissão")
        self.filtro.setCurrentText("Emitida")
        assert self.tabela.rowCount() == 1
        return 1
    monkeypatch.setattr(JanelaListaEmissao, "exec", exec_falso)
    janela.registro.executar("documentacao.lista_emissao")
    status = {f.titulo: (f.status, f.rotulo_revisao, f.data_emissao) for f in e.folhas}
    assert status == {"Formas — Tipo": ("Emitida", "R00", "07/11/2026"),
                      "Formas — Térreo": ("Aguardando emissão", "—", ""),
                      "Detalhes gerais": ("Em edição", "—", "")}


def test_memorial_abre_aba_em_construcao(janela):
    janela.registro.executar("documentacao.memorial")
    assert janela.abas_centrais.count() == 2
    assert "Memorial" in janela.abas_centrais.tabText(1)


def test_ok_desligado_sem_alteracao(qtbot):
    p = _projeto([Folha("a")])
    j = JanelaListaEmissao(p, p.edificios[0])
    qtbot.addWidget(j)
    assert not j.barra.botao_aplicar.isEnabled() and not j.botao_emitir.isEnabled()
    j.tabela.selectRow(0)
    assert j.botao_emitir.isEnabled()
    j.excluir()
    assert j.folhas == [] and j.barra.botao_aplicar.isEnabled()


def test_duas_folhas_na_mesma_planta_abrem_abas_separadas(janela):
    """Achado da revisão: a chave da aba era (editor, local) e a 2ª folha reaproveitava a aba da 1ª."""
    from estructo_ui.navegador import alvo_do_item
    e = janela.projeto.edificios[0]
    tipo = e.pavimentos[1].id
    e.folhas = [Folha("Formas — Tipo", pavimento_id=tipo), Folha("Armação de vigas — Tipo", pavimento_id=tipo)]
    janela.pilha_desfazer.push(__import__("estructo_ui.janelas.emissao", fromlist=["x"]).SubstituirFolhas(
        janela.projeto, e, e.folhas, "x"))
    for f in e.folhas:
        janela.abrir_editor(alvo_do_item(("folha", e.id, tipo, f.id), janela._rotulos))
    rotulos = [janela.abas_centrais.tabText(i) for i in range(janela.abas_centrais.count())]
    assert len(rotulos) == 3 and "Formas" in rotulos[1] and "Armação de vigas" in rotulos[2]


def test_folha_emitida_nao_volta_a_mao(qtbot):
    p = _projeto([Folha("a"), Folha("b")])
    emitir(p.edificios[0].folhas[0], "07/11/2026")
    j = JanelaListaEmissao(p, p.edificios[0])
    qtbot.addWidget(j)
    j.tabela.selectAll()
    j.trocar_status("Em edição")
    assert [(f.titulo, f.status) for f in j.folhas] == [("a", "Emitida"), ("b", "Em edição")]
    j.trocar_status("Aguardando emissão")
    assert [f.status for f in j.folhas] == ["Emitida", "Aguardando emissão"]
    assert "1 folha(s) já emitida(s) mantida(s)" in j.resumo.text()


def test_abrir_folha_na_lista_de_emissao(qtbot):
    """Pedido de 23/11/2026: botão «Abrir folha» na lista (uma folha escolhida); fecha a lista e marca a folha."""
    p = _projeto([Folha("A"), Folha("B")])
    j = JanelaListaEmissao(p, p.edificios[0])
    qtbot.addWidget(j)
    assert not j.botao_abrir.isEnabled()
    j.tabela.selectAll()
    assert not j.botao_abrir.isEnabled()            # duas escolhidas: não abre
    j.tabela.clearSelection()
    j.tabela.selectRow(1)
    assert j.botao_abrir.isEnabled()
    j.botao_abrir.click()
    assert j.folha_para_abrir == j._visiveis[1].id and j.result() == j.DialogCode.Accepted
