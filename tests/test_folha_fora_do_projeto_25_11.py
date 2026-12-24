"""Pedidos de 25/11/2026 (thread EMISSÃO): o desenho tirado da folha (tarja «Desenho fora do projeto», ⛔ na árvore)
volta pela árvore, com o botão direito: «Voltar para a folha de origem» (a folha de onde saiu, reorganizada na ordem
da numeração) ou «Pôr em folha nova» (no formato preferido do tipo de elemento e com o nome padrão). E a
«Nomenclatura das folhas» da Documentação: nome padrão e formatos em ordem de preferência por conteúdo da folha.

Oráculos (cálculo manual, mesma montagem da P.7c: documentos de 2 × 1 m a 1:50 = 40 × 20 mm, 20 mm entre eles,
primeiro lugar em (35, 554) na A1):
- S1, S2, S10 montados: (35, 554), (95, 554), (155, 554). Tira-se a S2 e redistribui: S10 em (95, 554). A S2 volta à
  folha de origem e a folha é reorganizada pela numeração: S1 (35), S2 (95), S10 (155), todos em y = 554.
- Folha nova: S2 é armadura de fundação → conteúdo «Armação de fundações», do edifício (sem planta). Formatos
  «A2, A0»: o detalhe de 40 × 20 mm cabe na A2 (a primeira); o de 40 × 25 m a 1:50 = 800 × 500 mm não cabe na A2
  (594 × 420 mm) e cabe na A0 (1189 × 841 mm, área útil ≈ 1189 − 35 − 180 − 20 = 954 mm de largura).
"""
from __future__ import annotations

import pytest

from estructo.desenho import folha as fl
from estructo.desenho import montagem as mt
from estructo.desenho import tarja_igualado as tj
from estructo.modelo import comandos as cm
from estructo.modelo import emissao as em
from estructo.modelo.pranchas import CriteriosPranchas, validar_criterios_pranchas
from tests.test_folha_p7a import _doc
from tests.test_folha_p7c import _montar


def _tres():
    projeto, ed, folha, hist, s1, executar = _montar()
    for nome in ("S2", "S10"):
        hist.executar(fl.documento_no_projeto(ed, _doc(nome)))
    hist.executar(mt.montar(ed, [folha.id]).diferenca)
    ids = {d.nome: d.id for d in ed.documentos}

    def posicoes():
        return {next(d.nome for d in ed.documentos if d.id == v.documento_id): v.posicao
                for v in fl.vistas_da_folha(ed, folha.id)}
    return ed, folha, hist, ids, posicoes


def _doc_de(ed, nome):
    return next(d for d in ed.documentos if d.nome == nome)


def test_tirar_da_folha_lembra_a_origem():
    ed, folha, hist, ids, posicoes = _tres()
    v2 = next(v for v in ed.vistas_folha if v.documento_id == ids["S2"])
    hist.executar(fl.apagar_vista(ed, v2.id))
    assert _doc_de(ed, "S2").folha_de_origem == folha.id and tj.fora_do_projeto(_doc_de(ed, "S2"))
    hist.desfazer()
    assert _doc_de(ed, "S2").folha_de_origem == ""


def test_voltar_para_a_folha_de_origem_na_ordem_da_numeracao():
    ed, folha, hist, ids, posicoes = _tres()
    assert posicoes() == {"S1": pytest.approx((35.0, 554.0)), "S2": pytest.approx((95.0, 554.0)),
                          "S10": pytest.approx((155.0, 554.0))}
    v2 = next(v for v in ed.vistas_folha if v.documento_id == ids["S2"])
    hist.executar(fl.apagar_vista(ed, v2.id))
    hist.executar(mt.redistribuir(ed, folha.id).diferenca)
    assert posicoes()["S10"] == pytest.approx((95.0, 554.0))
    hist.executar(fl.voltar_para_folha(ed, ids["S2"]))
    assert posicoes() == {"S1": pytest.approx((35.0, 554.0)), "S2": pytest.approx((95.0, 554.0)),
                          "S10": pytest.approx((155.0, 554.0))}
    s2 = _doc_de(ed, "S2")
    assert not tj.fora_do_projeto(s2) and s2.folha_de_origem == ""
    hist.desfazer()                                   # um Ctrl+Z: volta tudo
    assert "S2" not in posicoes() and posicoes()["S10"] == pytest.approx((95.0, 554.0))
    assert tj.fora_do_projeto(_doc_de(ed, "S2")) and _doc_de(ed, "S2").folha_de_origem == folha.id


def test_voltar_recusa_sem_origem_ou_com_a_folha_apagada():
    ed, folha, hist, ids, posicoes = _tres()
    with pytest.raises(cm.ComandoRecusado, match="folha nova"):
        fl.voltar_para_folha(ed, ids["S2"])           # está na folha: não tem origem
    v2 = next(v for v in ed.vistas_folha if v.documento_id == ids["S2"])
    hist.executar(fl.apagar_vista(ed, v2.id))
    ed.folhas.remove(folha)
    with pytest.raises(cm.ComandoRecusado, match="não existe mais"):
        fl.voltar_para_folha(ed, ids["S2"])


def test_folha_nova_no_formato_preferido_e_com_o_nome_padrao():
    ed, folha, hist, ids, posicoes = _tres()
    nova = fl.folha_nova_para(ed, ids["S2"])
    assert (nova.titulo, nova.conteudo, nova.formato, nova.pavimento_id) == (
        "Armação de fundações", "Armação de fundações", "A1", "")
    c = CriteriosPranchas(nomes_folhas={"Armação de fundações": "FUND {planta}"},
                          formatos_folhas={"Armação de fundações": ["A2", "A0"]})
    assert not validar_criterios_pranchas(c)
    nova = fl.folha_nova_para(ed, ids["S2"], c)
    assert (nova.titulo, nova.formato) == ("FUND", "A2")
    ed.folhas.append(nova)
    grande = _doc("S20", largura=40.0, altura=25.0)
    hist.executar(fl.documento_no_projeto(ed, grande))
    outra = fl.folha_nova_para(ed, grande.id, c)
    assert (outra.titulo, outra.formato) == ("FUND (2)", "A0")
    ed.folhas.append(outra)
    hist.executar(fl.inserir_vista(ed, outra.id, grande.id, criterios=c))
    assert len(fl.vistas_da_folha(ed, outra.id)) == 1


def test_nomenclatura_e_formatos_por_conteudo():
    c = CriteriosPranchas(nomes_folhas={"Armação de vigas": "VIGAS — {planta}"},
                          formatos_folhas={"Armação de vigas": ["A0", "A1"]})
    assert em.titulo_sugerido("Armação de vigas", "Tipo", [], criterios=c) == "VIGAS — Tipo"
    assert em.titulo_sugerido("Armação de vigas", "", [], criterios=c) == "VIGAS"
    assert em.titulo_sugerido("Formas", "Tipo", [], criterios=c) == "Formas — Tipo"          # sem nome: o de sempre
    assert em.titulo_sugerido("Armação de vigas", "Tipo", [], escritorio=True) == "Det. armadura das vigas"
    assert em.formatos_preferidos("Armação de vigas", c) == ["A0", "A1"]
    assert em.formatos_preferidos("Formas", c) == ["A1"]
    assert em.formatos_preferidos("Formas", CriteriosPranchas(caderno=True, formato_caderno="A3")) == ["A3"]
    for ruim in (CriteriosPranchas(formatos_folhas={"Armação de vigas": ["A1", "A1"]}),
                 CriteriosPranchas(formatos_folhas={"Armação de vigas": ["B2"]}),
                 CriteriosPranchas(formatos_folhas={"Armação de vigas": []}),
                 CriteriosPranchas(nomes_folhas={"Vigas": "x"}),
                 CriteriosPranchas(nomes_folhas={"Armação de vigas": "{pavimento}"})):
        assert validar_criterios_pranchas(ruim)


def _itens(lista):
    return [lista.topLevelItem(i).child(k) for i in range(lista.topLevelItemCount())
            for k in range(lista.topLevelItem(i).childCount())]


def test_botao_direito_no_desenho_fora_do_projeto(qtbot):
    """Na pasta Fundações, o S2 tirado da folha (⛔) tem «Voltar para a folha de origem» e «Pôr em folha nova»; o
    S1, que está na folha, não tem. Voltar: o S2 entra de novo na folha de origem, que abre. Folha nova: «Armação de
    fundações (2)»... aqui, com o nome padrão «FUND», a folha «FUND» em A2 com o S10, que abre."""
    from estructo.modelo import Obra, Projeto, adicionar_edificio
    from estructo.modelo.emissao import Folha
    from estructo_ui.folha.vista_folha import AbaFolha
    from estructo_ui.janela_principal import JanelaPrincipal
    from tests.test_elementos_fisicos import _edificio
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.show()
    projeto = Projeto(obra=Obra("X", autores=["A"]))
    ed = adicionar_edificio(projeto, _edificio())
    ed.folhas.append(Folha("Fundações", "Armação de fundações", "A1"))
    for nome in ("S1", "S2", "S10"):
        ed.documentos.append(_doc(nome))
    cm.aplicar(ed, mt.montar(ed, [ed.folhas[0].id]).diferenca)
    for nome in ("S2", "S10"):
        v = next(x for x in ed.vistas_folha if x.documento_id == _doc_de(ed, nome).id)
        cm.aplicar(ed, fl.apagar_vista(ed, v.id))
    projeto.criterios_pranchas = CriteriosPranchas(nomes_folhas={"Armação de fundações": "FUND"},
                                                   formatos_folhas={"Armação de fundações": ["A2", "A1"]})
    j.definir_projeto(projeto)
    j.selecionar_na_arvore(("pasta_edificio", ed.id, "fundacoes"))
    itens = {i.text(0).split("\n")[0]: i for i in _itens(j.itens.lista)}
    assert itens["S2"].text(1) == "⛔"
    assert "Voltar para a folha de origem" not in dict(j.itens.acoes_do_item(itens["S1"]))
    acoes = dict(j.itens.acoes_do_item(itens["S2"]))
    acoes["Voltar para a folha de origem"]()
    assert len(fl.vistas_da_folha(ed, ed.folhas[0].id)) == 2 and not tj.fora_do_projeto(_doc_de(ed, "S2"))
    assert isinstance(j.abas_centrais.currentWidget(), AbaFolha)
    j.selecionar_na_arvore(("pasta_edificio", ed.id, "fundacoes"))
    itens = {i.text(0).split("\n")[0]: i for i in _itens(j.itens.lista)}
    dict(j.itens.acoes_do_item(itens["S10"]))["Pôr em folha nova"]()
    nova = ed.folhas[-1]
    assert (nova.titulo, nova.formato, nova.conteudo) == ("FUND", "A2", "Armação de fundações")
    assert [v.documento_id for v in fl.vistas_da_folha(ed, nova.id)] == [_doc_de(ed, "S10").id]
    assert j.abas_centrais.currentWidget().vista.folha.id == nova.id


def test_janela_de_nomenclatura_na_documentacao(qtbot, monkeypatch):
    """Documentação › Folhas › «Nomenclatura das folhas»: vigas «VIGAS — {planta}» em «A0 e A1»; OK grava nos
    critérios de pranchas; formato errado trava o OK. O Criar folha passa a sugerir o nome e o formato do conteúdo,
    e a janela dos critérios de distribuição não apaga a nomenclatura."""
    from estructo.modelo import Obra, Projeto, adicionar_edificio
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas.criterios_pranchas import JanelaCriteriosPranchas
    from estructo_ui.janelas.emissao import DialogoCriarFolha
    from estructo_ui.janelas.nomenclatura_folhas import JanelaNomenclaturaFolhas
    from estructo_ui.ribbon import ETAPAS
    from tests.test_elementos_fisicos import _edificio
    ids = [b.id for e in ETAPAS if e.nome == "Documentação" for a in e.abas for g in a.grupos for b in g.itens]
    assert "documentacao.nomenclatura_folhas" in ids
    projeto = Projeto(obra=Obra("X", autores=["A"]))
    ed = adicionar_edificio(projeto, _edificio())
    janela = JanelaNomenclaturaFolhas(projeto)
    qtbot.addWidget(janela)
    janela.definir("Armação de vigas", "VIGAS — {planta}", "A0 e A1")
    assert janela.barra.botao_aplicar.isEnabled() and janela.alterado()
    c = janela.criterios()
    assert c.nomes_folhas == {"Armação de vigas": "VIGAS — {planta}"}
    assert c.formatos_folhas == {"Armação de vigas": ["A0", "A1"]}
    janela.definir("Armação de lajes", formatos="A1, A7")
    assert not janela.barra.botao_aplicar.isEnabled() and "Armação de lajes" in janela.barra.motivo.text()
    janela.definir("Armação de lajes", formatos="")
    projeto.criterios_pranchas = janela.criterios()
    dialogo = DialogoCriarFolha(ed, ed.pavimentos[0].id, None, False, projeto.criterios_pranchas)
    qtbot.addWidget(dialogo)
    dialogo.conteudo.setCurrentText("Armação de vigas")
    assert dialogo.formato.currentText() == "A0"
    assert dialogo.titulo.text() == f"VIGAS — {ed.pavimentos[0].nome}"
    criterios = JanelaCriteriosPranchas(projeto)
    qtbot.addWidget(criterios)
    assert criterios.criterios().formatos_folhas == {"Armação de vigas": ["A0", "A1"]}
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.definir_projeto(projeto)
    monkeypatch.setattr(JanelaNomenclaturaFolhas, "exec", lambda self: (self.definir("Formas", "FORMAS"), 1)[1])
    j.editar_nomenclatura_folhas()
    assert j.projeto.criterios_pranchas.nomes_folhas["Formas"] == "FORMAS"


# --- fase da folha e tarja «projeto não liberado» (pedidos de 25/11/2026, 23h44–23h51 Cuiabá) -----------------------
def _tarja_sintetica(caminho):
    """A tarja particular do escritório não vem ao repositório (07/12/2026): um DXF com os dois textos dela."""
    import ezdxf
    dxf = ezdxf.new("R2018")
    dxf.modelspace().add_text("PROJETO NÃO LIBERADO", dxfattribs={"height": 5, "insert": (2, 20)})
    dxf.modelspace().add_text("PARA EXECUÇÃO!", dxfattribs={"height": 5, "insert": (10, 12)})
    dxf.saveas(caminho)
    return caminho


def test_sem_o_arquivo_particular_a_folha_sai_sem_tarja():
    from estructo.desenho import tarja_liberacao as tl
    folha = em.Folha()
    assert not folha.liberada and tl.arquivo() is None and not tl.vai_na_folha(folha, CriteriosPranchas())


def test_fase_da_folha_e_tarja_nao_liberado(tmp_path, monkeypatch):
    """A folha nova é do projeto executivo (hipótese) e sai com a tarja; «Liberado para obra» tira a tarja. Posição no
    carimbo do escritório (oráculo: o TARJA.dxf do escritório, 7,5 unidades por mm, inserção do bloco a 75×): canto
    inferior esquerdo a (85,3; 61,2) mm do canto do carimbo, 76,5 × 64,35 mm. No DXF, o bloco na camada NAOLIBERADO;
    a folha liberada não tem a inserção. Fase desconhecida é erro de validação."""
    import ezdxf  # noqa: F401
    from estructo.desenho import saida_folha as sf
    from estructo.desenho import tarja_liberacao as tl
    monkeypatch.setenv(tl.VARIAVEL, str(_tarja_sintetica(tmp_path / tl.NOME_ARQUIVO)))
    projeto, ed, folha, hist, s1, executar = _montar()
    c = CriteriosPranchas(modelo_carimbo="Escritório")
    assert em.Folha().fase == "Projeto executivo"
    folha.fase = em.Folha().fase
    assert folha.fase == "Projeto executivo" and not folha.liberada and tl.vai_na_folha(folha, c)
    p = fl.papel_da_folha(folha, c)
    x0, y0 = p.carimbo[0], p.carimbo[1]
    r = tl.retangulo(p, c)
    assert r == pytest.approx((x0 + 85.3, y0 + 61.2, x0 + 85.3 + 76.5, y0 + 61.2 + 64.35))
    dxf = sf.dxf_da_folha(projeto, ed, folha, c)
    tarjas = [e for e in dxf.modelspace() if e.dxftype() == "INSERT" and e.dxf.name == tl.NOME_BLOCO]
    assert len(tarjas) == 1 and tarjas[0].dxf.layer == "NAOLIBERADO"
    assert tuple(tarjas[0].dxf.insert)[:2] == pytest.approx(r[:2])
    textos = {e.dxf.text for e in dxf.blocks[tl.NOME_BLOCO] if e.dxftype() == "TEXT"}
    assert {t.strip() for t in textos} == {"PROJETO NÃO LIBERADO", "PARA EXECUÇÃO!"}
    folha.fase = em.LIBERADO_OBRA
    assert not tl.vai_na_folha(folha, c)
    dxf = sf.dxf_da_folha(projeto, ed, folha, c)
    assert not [e for e in dxf.modelspace() if e.dxftype() == "INSERT" and e.dxf.name == tl.NOME_BLOCO]
    folha.fase = "Executivo"
    assert any("fase" in m for m in em.validar_folha(folha))
    folha.fase = em.FASES_FOLHA[0]
    assert not tl.vai_na_folha(folha, CriteriosPranchas(tarja_nao_liberado=False))


def test_lista_de_emissao_troca_a_fase_das_escolhidas(qtbot, tmp_path, monkeypatch):
    from PySide6.QtCore import QItemSelectionModel

    from estructo_ui.folha.vista_folha import AbaFolha
    from estructo_ui.janelas.emissao import COLUNAS, JanelaListaEmissao
    from estructo.desenho import tarja_liberacao as tl
    monkeypatch.setenv(tl.VARIAVEL, str(_tarja_sintetica(tmp_path / tl.NOME_ARQUIVO)))
    projeto, ed, folha, hist, s1, executar = _montar()
    folha.fase = em.FASE_PADRAO
    ed.folhas.append(em.Folha("Vigas", "Armação de vigas", "A1"))
    ed.folhas.append(em.Folha("Lajes", "Armação de lajes", "A1"))
    j = JanelaListaEmissao(projeto, ed)
    qtbot.addWidget(j)
    col = COLUNAS.index("Fase")
    linhas = {j.tabela.item(r, COLUNAS.index("Folha")).text(): r for r in range(j.tabela.rowCount())}
    for nome in ("Fundações", "Vigas"):
        j.tabela.selectionModel().select(j.tabela.model().index(linhas[nome], 0),
                                         QItemSelectionModel.SelectionFlag.Select | QItemSelectionModel.SelectionFlag.Rows)
    assert j.botao_fase.isEnabled()
    assert j.trocar_fase(em.LIBERADO_OBRA) == 2
    fases = {f.titulo: f.fase for f in j.folhas}
    assert fases == {"Fundações": em.LIBERADO_OBRA, "Vigas": em.LIBERADO_OBRA, "Lajes": "Projeto executivo"}
    linhas = {j.tabela.item(r, COLUNAS.index("Folha")).text(): r for r in range(j.tabela.rowCount())}
    assert j.tabela.item(linhas["Vigas"], col).text() == em.LIBERADO_OBRA
    assert ed.folhas[0].fase == "Projeto executivo" and j.alterado()      # só ao OK (a lista guarda cópias)
    # na tela: a folha não liberada mostra a tarja; liberada, não
    a = AbaFolha(projeto, ed, folha.id, executar)
    qtbot.addWidget(a)
    assert a.vista.tarja is not None
    folha.fase = em.LIBERADO_OBRA
    a.vista.redesenhar()
    assert a.vista.tarja is None


# --- «Gerar detalhamento» com escolha livre (pedido de 25/11/2026, 23h45–23h46 Cuiabá) --------------------------------
def _para_gerar():
    from estructo.modelo import Obra, Projeto, adicionar_edificio
    from tests.test_elementos_fisicos import _edificio
    projeto = Projeto(obra=Obra("X", autores=["A"]))
    ed = adicionar_edificio(projeto, _edificio())
    pav = sorted(ed.pavimentos, key=lambda p: -p.cota)[0]
    hist = cm.Historico(projeto)
    for nome in ("S10", "S2", "S1"):
        hist.executar(fl.documento_no_projeto(ed, _doc(nome)))
    for nome in ("V2", "V1"):
        d = _doc(nome)
        d.tipo, d.pavimento_id = "armadura_viga", pav.id
        hist.executar(fl.documento_no_projeto(ed, d))
    return projeto, ed, pav, hist


def test_gerar_detalhamento_so_o_que_foi_escolhido():
    """Oráculo (contagem e montagem da P.7c): escolhidas só as fundações, uma folha «Armação de fundações» com S1, S2,
    S10 em (35, 554), (95, 554), (155, 554), nada de vigas nem fôrmas. Depois vigas e fôrmas: «Armação de vigas —
    <planta>» com V1 e V2 e uma folha «Formas» por pavimento. Gerar de novo não cria nada (já estão em folha); o desenho
    fora do projeto não entra."""
    from estructo.desenho import gerar_folhas as gf
    projeto, ed, pav, hist = _para_gerar()
    r = gf.gerar(ed, {"fundacoes"})
    assert [(f.titulo, f.conteudo, f.pavimento_id) for f in r.novas] == [
        ("Armação de fundações", "Armação de fundações", "")]
    ed.folhas.extend(r.novas)
    hist.executar(r.diferenca)
    assert {_doc_de(ed, n).nome: v.posicao for v in fl.vistas_da_folha(ed, r.novas[0].id)
            for n in ("S1", "S2", "S10") if _doc_de(ed, n).id == v.documento_id} == {
        "S1": pytest.approx((35.0, 554.0)), "S2": pytest.approx((95.0, 554.0)), "S10": pytest.approx((155.0, 554.0))}
    assert all(v.documento_id not in {_doc_de(ed, n).id for n in ("V1", "V2")} for v in ed.vistas_folha)
    # tira o S2 de propósito: não volta pelo gerar
    v2 = next(v for v in ed.vistas_folha if v.documento_id == _doc_de(ed, "S2").id)
    hist.executar(fl.apagar_vista(ed, v2.id))
    r = gf.gerar(ed, {"vigas", "formas", "fundacoes"})
    formas = [f for f in r.novas if f.conteudo == "Formas"]
    assert len(formas) == len(ed.pavimentos)
    vigas = [f for f in r.novas if f.conteudo == "Armação de vigas"]
    assert [(f.titulo, f.pavimento_id) for f in vigas] == [(f"Armação de vigas — {pav.nome}", pav.id)]
    ed.folhas.extend(r.novas)
    hist.executar(r.diferenca)
    assert len(fl.vistas_da_folha(ed, vigas[0].id)) == 2
    assert not any(v.documento_id == _doc_de(ed, "S2").id for v in ed.vistas_folha)
    # as perspectivas (G.10, 26/11/2026) nascem uma vez numa folha própria: fora daqui (test_perspectivas_folha)
    r = gf.gerar(ed, {c for c, _ in gf.CATEGORIAS} - {gf.PERSPECTIVAS})
    assert not r.novas and r.diferenca.vazia


def test_gerar_detalhamento_por_pavimento_e_na_tela(qtbot, monkeypatch):
    from estructo.desenho import gerar_folhas as gf
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas.gerar_detalhamento import JanelaGerarDetalhamento
    from estructo_ui.ribbon import ETAPAS
    projeto, ed, pav, hist = _para_gerar()
    outro = next(p for p in ed.pavimentos if p.id != pav.id)
    r = gf.gerar(ed, {"vigas"}, pavimentos=[outro.id])
    assert not r.novas                                      # as vigas são do outro pavimento
    ids = [b.id for e in ETAPAS if e.nome == "Documentação" for a in e.abas for g in a.grupos for b in g.itens]
    assert "documentacao.gerar_detalhamento" in ids
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.definir_projeto(projeto)

    def escolher(self):
        self.marcar({"vigas", "fundacoes"})
        return 1
    monkeypatch.setattr(JanelaGerarDetalhamento, "exec", escolher)
    r = j.gerar_detalhamento()
    assert r is not None and {f.conteudo for f in ed.folhas} == {"Armação de fundações", "Armação de vigas"}
    assert len(ed.vistas_folha) == 5
    j.pilha_desfazer.undo()                                 # um Ctrl+Z tira as vistas
    assert not ed.vistas_folha


# --- «(com erro)» nos elementos detalhados (pedido de 25/11/2026, 23h53 Cuiabá) ------------------------------------
def test_elementos_detalhados_com_erro(qtbot):
    """S1 sobre o carimbo (conflito que trava a emissão) e V1 com erro da Central no elemento ligado ao detalhe
    (`viga_id`) saem «(com erro)»; S2, sem nada, sai só com o nome."""
    from estructo import avisos as av
    from estructo.desenho.propriedades_folha import propriedades_da_folha
    from estructo_ui.folha.vista_folha import AbaFolha
    projeto, ed, folha, hist, s1, executar = _montar()
    hist.executar(fl.documento_no_projeto(ed, _doc("S2")))
    v1 = _doc("V1")
    v1.tipo, v1.aplicacao = "armadura_viga", {"tipo": "viga", "viga_id": "viga-x", "objetos": []}
    hist.executar(fl.documento_no_projeto(ed, v1))
    hist.executar(mt.montar(ed, [folha.id]).diferenca)
    p = fl.papel_da_folha(folha)
    vs1 = next(v for v in ed.vistas_folha if v.documento_id == s1.id)
    r = fl.caixa_no_papel(vs1, s1)
    hist.executar(fl.mover_vista(ed, vs1.id, p.carimbo[0] + 5 - r[0], p.carimbo[1] + 5 - r[1]))
    central = av.Central()
    central.registrar(av.VIGAS, [av.Aviso("V-01", av.ERRO, "viga não dimensionada", "viga-x", av.VIGAS)])
    av.gravar_no_registro(ed.processamento, central)
    pr = propriedades_da_folha(projeto, ed, folha)
    assert set(pr.com_erro) == {"S1", "V1"} and "conflito" in pr.com_erro["S1"]
    assert pr.com_erro["V1"] == "viga não dimensionada"
    a = AbaFolha(projeto, ed, folha.id, executar)
    qtbot.addWidget(a)
    a.propriedades.atualizar()
    assert sorted(a.propriedades.elementos) == ["S1  (com erro)", "S2", "V1  (com erro)"]
    # pedido de 28/11/2026: o erro de verificação leva ao relatório do elemento; o conflito na folha não tem link
    assert pr.com_erro_ids == {"V1": "viga-x"} and a.propriedades.links_erro == {"V1": "elemento/viga-x"}


def test_liberar_para_obra_entra_como_revisao():
    """Pedido de 25/11/2026 (00h01–00h02 Cuiabá): de executivo para «Liberado para obra», a folha emitida (R00) passa a
    «Atualizar» e a revisão seguinte (R01) diz «Liberado para obra»; de estudo preliminar para básico ou executivo,
    nada de revisão (status e revisão iguais)."""
    f = em.Folha("Vigas", "Armação de vigas", "A1", fase=em.FASES_FOLHA[0])
    em.emitir(f, "01/11/2026")
    assert (f.rotulo_revisao, f.status) == ("R00", em.EMITIDA)
    assert not em.trocar_fase(f, "Projeto básico") and not em.trocar_fase(f, "Projeto executivo")
    assert (f.rotulo_revisao, f.status, f.alteracoes) == ("R00", em.EMITIDA, [])
    assert em.trocar_fase(f, em.LIBERADO_OBRA)
    assert f.status == em.ATUALIZAR and em.descricao_das_alteracoes(f.alteracoes) == "Liberado para obra"
    em.atualizar_detalhamento(f, "25/11/2026")
    em.emitir(f, "25/11/2026")
    assert (f.rotulo_revisao, f.revisoes[-1].descricao) == ("R01", "Liberado para obra")
    assert not em.trocar_fase(f, em.LIBERADO_OBRA)          # já liberada: nada
    nova = em.Folha("Lajes", "Armação de lajes", "A1")
    assert em.trocar_fase(nova, em.LIBERADO_OBRA) and nova.status == em.EM_EDICAO   # nunca emitida: vai na 1ª
    with pytest.raises(ValueError):
        em.trocar_fase(nova, "Executivo")


def test_fase_no_codigo_da_folha():
    """Decisão do Eng. Rodrigo (25/11/2026, cartão): a sigla da fase no código, EST-<fase>-<pavimento>-<nº>; EP, PB,
    PE, LO. Trocar a fase muda o código; o projeto salvo com o código antigo do padrão passa ao novo."""
    from estructo.desenho import carimbo as cb
    from estructo.modelo.arquivo_provisorio import de_dicionario, para_dicionario
    projeto, ed, folha, hist, s1, executar = _montar()
    siglas = []
    for fase in em.FASES_FOLHA:
        folha.fase = fase
        siglas.append(cb.dados_do_carimbo(projeto, ed, folha)["codigo"])
    # sem sigla de obra nos critérios, o campo sai do código (EO.5, D-1350)
    assert siglas == ["001-SCO-EP-ARM-FUN-LOC-R00", "001-SCO-PB-ARM-FUN-LOC-R00", "001-SCO-PE-ARM-FUN-LOC-R00",
                      "001-SCO-LO-ARM-FUN-LOC-R00"]
    projeto.criterios_pranchas = CriteriosPranchas(modelo_codigo="{disciplina}-{pavimento}-{numero:02d}")
    dados = para_dicionario(projeto)
    # 07/12/2026: os padrões antigos passam à nomenclatura do escritório, com o número no início
    assert de_dicionario(dados).criterios_pranchas.modelo_codigo == CriteriosPranchas().modelo_codigo
    projeto.criterios_pranchas = CriteriosPranchas(modelo_codigo="{numero:03d}-{disciplina}")
    assert de_dicionario(para_dicionario(projeto)).criterios_pranchas.modelo_codigo == "{numero:03d}-{disciplina}"


def test_gerar_detalhamento_marcar_e_desmarcar_todos(qtbot):
    """Pedido de 26/11/2026 22h12 Cuiabá: «Marcar todos» e «Desmarcar todos» no «O que gerar» (e nos pavimentos)."""
    from PySide6.QtWidgets import QPushButton
    from estructo.desenho import gerar_folhas as gf
    from estructo_ui.janelas.gerar_detalhamento import JanelaGerarDetalhamento
    _projeto, ed, _pav, _hist = _para_gerar()
    j = JanelaGerarDetalhamento(ed)
    qtbot.addWidget(j)
    botao = lambda nome: j.findChild(QPushButton, nome)
    assert not j.categorias() and not j.barra.botao_aplicar.isEnabled()
    botao("gerar_marcar_todos").click()
    assert j.categorias() == {c for c, _ in gf.categorias_do_edificio(ed)} and j.barra.botao_aplicar.isEnabled()
    botao("gerar_desmarcar_todos").click()
    assert not j.categorias() and not j.barra.botao_aplicar.isEnabled()
    botao("pavimentos_desmarcar_todos").click()
    assert j.pavimentos() == []
    botao("pavimentos_marcar_todos").click()
    assert len(j.pavimentos()) == len(ed.pavimentos)
