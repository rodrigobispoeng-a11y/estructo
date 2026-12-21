"""SF.1 (Eng. Rodrigo, 19/12/2026): toda folha gerada (emitida ou não) fica «Desatualizada» quando uma modificação salva
no modelo (fôrmas) ou num detalhe de armadura mostrado nela deixa o desenho dela para trás; a marca sai quando a folha é
atualizada. A revisão da emissão (status «Atualizar», P.7g) continua só na folha emitida.

Oráculo: as folhas marcadas e as frases esperadas escritas à mão a partir do modelo de teste (V1, V2, L1 e A1 no Tipo).
"""
import pytest

from estructo.desenho import documento as dd
from estructo.modelo import Obra, Projeto, adicionar_edificio
from estructo.modelo import comandos as cmd
from estructo.modelo import emissao as em
from estructo.modelo import invalidacao as inv
from estructo.modelo.emissao import AGUARDANDO, EM_EDICAO, Folha, VistaFolha
from tests.test_elementos_fisicos import _modelo, _pav


@pytest.fixture
def ctx():
    proj = Projeto(obra=Obra("Obra", autores=["A"]))
    e = adicionar_edificio(proj, _modelo())
    tipo, terreo = _pav(e, "Tipo"), _pav(e, "Térreo")
    formas_tipo = Folha("Formas — Tipo", "Formas", pavimento_id=tipo.id, status=AGUARDANDO)
    formas_terreo = Folha("Formas — Térreo", "Formas", pavimento_id=terreo.id)
    vigas_tipo = Folha("Vigas — Tipo", "Armação de vigas", pavimento_id=tipo.id)
    v1, v2 = tipo.vigas[0], tipo.vigas[1]
    doc_v1 = dd.DocumentoDesenho("armadura_viga", v1.nome, pavimento_id=tipo.id,
                                 posicao_modelo={"elementos": [{"id": v1.id, "x": 0.0, "y": 0.0, "angulo": 0.0}]})
    doc_v2 = dd.DocumentoDesenho("armadura_viga", v2.nome, pavimento_id=tipo.id,
                                 posicao_modelo={"elementos": [{"id": v2.id, "x": 0.0, "y": 0.0, "angulo": 0.0}]})
    e.documentos.append(doc_v1)
    e.documentos.append(doc_v2)
    vigas_terreo = Folha("Vigas — V2", "Armação de vigas", pavimento_id=terreo.id)
    e.folhas += [formas_tipo, formas_terreo, vigas_tipo, vigas_terreo]
    e.vistas_folha += [VistaFolha(vigas_tipo.id, doc_v1.id), VistaFolha(vigas_terreo.id, doc_v2.id)]
    return proj, e, cmd.Historico(proj), tipo


def _marcadas(e):
    return [f.titulo for f in e.folhas if f.desatualizada]


def test_folha_gerada_e_em_dia_ate_mudar(ctx):
    proj, e, h, tipo = ctx
    assert _marcadas(e) == [] and inv.folhas_desatualizadas(e) == []


def test_forma_da_viga_marca_a_planta_e_a_folha_do_detalhe(ctx):
    proj, e, h, tipo = ctx
    v1 = tipo.vigas[0]
    h.executar(cmd.alterar(e, v1.id, h=0.6))
    # oráculo: a planta do Tipo (onde está V1) e a folha que mostra o detalhe da V1; o Térreo e a folha da V2, não
    assert _marcadas(e) == ["Formas — Tipo", "Vigas — Tipo"]
    formas, vigas = e.folhas[0], e.folhas[2]
    assert em.descricao_desatualizada(formas) == f"Alterada a fôrma da viga {v1.nome}"
    assert em.descricao_desatualizada(vigas) == f"Alterada a fôrma da viga {v1.nome}"
    # a revisão da emissão não muda: as folhas nunca foram emitidas
    assert [f.status for f in e.folhas] == [AGUARDANDO, EM_EDICAO, EM_EDICAO, EM_EDICAO]
    assert all(f.alteracoes == [] for f in e.folhas)


def test_detalhe_editado_marca_so_a_folha_dele(ctx):
    proj, e, h, tipo = ctx
    doc_v2 = e.documentos[1]
    h.executar(cmd.alterar(e, doc_v2.id, escala=25))
    assert _marcadas(e) == ["Vigas — V2"]
    assert em.descricao_desatualizada(e.folhas[3]) == f"Alterado detalhamento da viga {doc_v2.nome}"


def test_so_verificar_o_detalhe_nao_marca(ctx):
    from estructo.desenho import verificacao as vf
    proj, e, h, tipo = ctx
    h.executar(cmd.alterar(e, e.documentos[1].id, verificacao=vf.VERIFICADA))
    assert _marcadas(e) == []


def test_desenhos_da_propria_folha_e_disposicao_nao_marcam(ctx):
    """A planta refeita (desenho da tela) e mover a vista são a montagem da folha, não mudança do modelo."""
    from estructo.desenho import planta_folha as plf
    proj, e, h, tipo = ctx
    planta = dd.DocumentoDesenho(plf.TIPO_PLANTA, "Planta", pavimento_id=tipo.id,
                                 aplicacao={"tipo": plf.APLICACAO, "dxf": "", "objetos": []})
    e.documentos.append(planta)
    e.vistas_folha.append(VistaFolha(e.folhas[0].id, planta.id))
    h.executar(cmd.alterar(e, planta.id, escala=75))
    h.executar(cmd.alterar(e, e.vistas_folha[0].id, posicao=(30.0, 40.0)))
    assert _marcadas(e) == []


def test_pilar_marca_todas_as_plantas_por_onde_passa(ctx):
    proj, e, h, tipo = ctx
    h.executar(cmd.alterar(e, e.pilares[0].id, x=e.pilares[0].x + 0.05))
    # oráculo: P1 nasce na Fundação e vai à Cobertura: as duas plantas de fôrmas (Tipo e Térreo); nenhum detalhe de P1
    assert _marcadas(e) == ["Formas — Tipo", "Formas — Térreo"]


def test_marca_sai_ao_atualizar_e_desfazer_nao_a_tira(ctx):
    proj, e, h, tipo = ctx
    h.executar(cmd.alterar(e, tipo.vigas[0].id, h=0.6))
    h.desfazer()
    assert _marcadas(e) == ["Formas — Tipo", "Vigas — Tipo"]       # conservador, como o D-21
    assert all(em.marcar_em_dia(f) for f in e.folhas if f.desatualizada)
    assert _marcadas(e) == []


def test_marca_nao_repete_o_mesmo_elemento(ctx):
    proj, e, h, tipo = ctx
    h.executar(cmd.alterar(e, tipo.vigas[0].id, h=0.6))
    h.executar(cmd.alterar(e, tipo.vigas[0].id, h=0.7))
    assert len(e.folhas[0].desatualizada) == 1


def test_janela_do_edificio_marca_as_plantas(qapp, ctx):
    import copy

    from estructo_ui.janelas.edificio import SubstituirEdificio
    proj, e, h, tipo = ctx
    novo = copy.deepcopy(e)
    _pav(novo, "Tipo").pe_direito = 3.00
    SubstituirEdificio(proj, e, novo).redo()
    assert "Formas — Tipo" in _marcadas(e)


def test_marca_vai_e_volta_no_arquivo(ctx, tmp_path):
    from estructo.modelo import arquivo_provisorio as ap
    proj, e, h, tipo = ctx
    h.executar(cmd.alterar(e, tipo.vigas[0].id, h=0.6))
    caminho = tmp_path / "obra.estr"
    ap.salvar(proj, str(caminho))
    lido = ap.abrir(str(caminho))
    assert [f.desatualizada for f in lido.edificios[0].folhas] == [f.desatualizada for f in e.folhas]


def test_etapas_do_gerar_que_atualizam_cada_folha(ctx):
    from estructo.desenho import gerar_folhas as gf
    proj, e, h, tipo = ctx
    h.executar(cmd.alterar(e, tipo.vigas[0].id, h=0.6))
    h.executar(cmd.alterar(e, e.documentos[1].id, escala=25))
    titulos = {f.id: f.titulo for f in e.folhas}
    assert [titulos[i] for i in gf.desatualizadas_das_etapas(e, {"formas"})] == ["Formas — Tipo"]
    assert [titulos[i] for i in gf.desatualizadas_das_etapas(e, {"vigas"})] == ["Vigas — Tipo", "Vigas — V2"]
    assert [titulos[i] for i in gf.desatualizadas_das_etapas(e, {"vigas", "formas"}, [tipo.id])] == [
        "Formas — Tipo", "Vigas — Tipo"]
    assert gf.desatualizadas_das_etapas(e, {"pilares"}) == []


def test_refeitas_ficam_em_dia_menos_armacao_esperando_o_global(ctx):
    """A folha de armação com fôrma mudada depois do global continua desatualizada até o global refazer o detalhe."""
    from estructo import processamento as prc
    proj, e, h, tipo = ctx
    prc.registrar_global(e, e.processamento, proj.revisao, "19/12/2026", proj.criterios)
    h.executar(cmd.alterar(e, tipo.vigas[0].id, h=0.6))
    ids = {f.id for f in e.folhas}
    em_dia, falta = inv.marcar_refeitas(proj, e, ids)
    assert (em_dia, falta) == (["Formas — Tipo"], ["Vigas — Tipo"])
    assert _marcadas(e) == ["Vigas — Tipo"]
    prc.registrar_global(e, e.processamento, proj.revisao, "19/12/2026", proj.criterios)
    assert inv.marcar_refeitas(proj, e, ids) == (["Vigas — Tipo"], [])
    assert _marcadas(e) == []


# --- na tela ----------------------------------------------------------------------------------------------------------
@pytest.fixture
def tela(qtbot, monkeypatch):
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas.gerar_detalhamento import JanelaGerarDetalhamento
    from tests.test_folha_fora_do_projeto_25_11 import _para_gerar
    projeto, ed, pav, hist = _para_gerar()
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.definir_projeto(projeto)
    escolha = {"categorias": {"vigas", "fundacoes"}, "atualizar": True}

    def escolher(self):
        self.marcar(escolha["categorias"])
        self.atualizar_desatualizadas.setChecked(escolha["atualizar"])
        return 1
    monkeypatch.setattr(JanelaGerarDetalhamento, "exec", escolher)
    assert j.gerar_detalhamento() is not None
    return j, ed, escolha


def _folha_vigas(ed):
    return next(f for f in ed.folhas if f.conteudo == "Armação de vigas")


def _doc_v1(ed):
    return next(d for d in ed.documentos if d.nome == "V1")


def test_tela_detalhe_salvo_marca_a_folha_e_atualizar_folha_tira(tela):
    from estructo_ui import navegador as nv
    j, ed, _ = tela
    assert inv.folhas_desatualizadas(ed) == []          # o gerar entrega as folhas em dia
    assert j._executar_dominio(cmd.alterar(ed, _doc_v1(ed).id, escala=25))
    folha = _folha_vigas(ed)
    assert folha.desatualizada == [[em.DETALHAMENTO, "armadura_viga", "V1"]]
    j._atualizar_no_edificios()
    assert j._rotulos.get(f"desatualizada:{folha.id}") == "1"
    produto = nv.produtos_das_folhas([("folha", ed.id, folha.pavimento_id, folha.id)], j._rotulos)[0]
    assert produto.estado == "folha_desatualizada"
    aba = j.abrir_folha(ed.id, folha.id)
    assert not aba.faixa_desatualizada.isHidden()
    assert aba.texto_desatualizada.text() == "⚠ Folha desatualizada: Alterado detalhamento da viga V1."
    aba.botao_atualizar_folha.click()
    assert folha.desatualizada == [] and aba.faixa_desatualizada.isHidden()
    j._atualizar_no_edificios()
    assert f"desatualizada:{folha.id}" not in j._rotulos


def test_tela_gerar_de_novo_atualiza_as_desatualizadas(tela):
    j, ed, escolha = tela
    assert j._executar_dominio(cmd.alterar(ed, _doc_v1(ed).id, escala=25))
    escolha["atualizar"] = False
    j.gerar_detalhamento()
    assert _folha_vigas(ed).desatualizada                # caixa desmarcada: fica como estava
    escolha["categorias"] = {"fundacoes"}
    escolha["atualizar"] = True
    j.gerar_detalhamento()
    assert _folha_vigas(ed).desatualizada                # a etapa Vigas não foi escolhida
    escolha["categorias"] = {"vigas"}
    j.gerar_detalhamento()
    assert inv.folhas_desatualizadas(ed) == []


def test_tela_lista_de_emissao_mostra_a_coluna_desenho(tela):
    from estructo_ui.janelas.emissao import COLUNAS, JanelaListaEmissao
    j, ed, _ = tela
    assert j._executar_dominio(cmd.alterar(ed, _doc_v1(ed).id, escala=25))
    lista = JanelaListaEmissao(j.projeto, ed)
    col = COLUNAS.index("Desenho")
    textos = {lista.tabela.item(r, COLUNAS.index("Folha")).text(): lista.tabela.item(r, col).text()
              for r in range(lista.tabela.rowCount())}
    assert textos[_folha_vigas(ed).titulo] == "⚠ Desatualizada"
    fundacoes = next(f for f in ed.folhas if f.conteudo == "Armação de fundações")
    assert textos[fundacoes.titulo] == "✓ Em dia"
    lista.classificar(col)
    assert lista.tabela.item(0, COLUNAS.index("Folha")).text() == _folha_vigas(ed).titulo


def test_detalhe_ligado_pelo_id_da_aplicacao_e_pelo_nome(ctx):
    """O detalhe do processamento grava `aplicacao["viga_id"]` (sem posição no modelo); o de pilar liga pelo nome
    («P1 Lance 2», «P1=P2»)."""
    proj, e, h, tipo = ctx
    v1 = tipo.vigas[0]
    p1, p2 = e.pilares[0], e.pilares[1]
    for d in e.documentos:
        d.posicao_modelo = {}
    e.documentos[0].aplicacao = {"tipo": "viga", "viga_id": v1.id, "objetos": []}
    pilares = Folha("Pilares", "Armação de pilares")
    doc_p = dd.DocumentoDesenho("armadura_pilar", f"{p2.nome}={p1.nome} Lance 2")
    e.documentos.append(doc_p)
    e.folhas.append(pilares)
    e.vistas_folha.append(VistaFolha(pilares.id, doc_p.id))
    h.executar(cmd.alterar(e, v1.id, h=0.6))
    assert "Vigas — Tipo" in _marcadas(e) and "Pilares" not in _marcadas(e)
    h.executar(cmd.alterar(e, p1.id, x=p1.x + 0.05))
    assert pilares.desatualizada == [[em.FORMA, "Pilar", p1.nome]]


# --- SF.2: «Atualizar folhas» na lista de emissão ---------------------------------------------------------------------
def test_tela_lista_de_emissao_atualiza_as_desatualizadas_sem_perder_o_editado(tela):
    """SF.2: sem escolha, o botão refaz todas as desatualizadas; a fase trocada na lista antes continua na cópia e o
    OK da lista não devolve a marca de desatualizada. Oráculo: só a folha de vigas foi marcada (detalhe da V1)."""
    from estructo_ui.janelas.emissao import COLUNAS, JanelaListaEmissao
    j, ed, _ = tela
    assert j._executar_dominio(cmd.alterar(ed, _doc_v1(ed).id, escala=25))
    vigas = _folha_vigas(ed)
    lista = JanelaListaEmissao(j.projeto, ed)
    assert lista.botao_atualizar_desenhos.isHidden()           # sem a janela principal, oculto
    lista.definir_atualizar_desenhos(lambda ids: j.atualizar_folhas(ed, ids))
    assert not lista.botao_atualizar_desenhos.isHidden() and lista.botao_atualizar_desenhos.isEnabled()
    assert [f.titulo for f in lista.a_atualizar_desenho()] == [vigas.titulo]
    lista.tabela.selectRow(0)
    lista.trocar_fase(em.FASES_FOLHA[0])                     # editado na lista antes de atualizar
    lista.tabela.clearSelection()
    fase_editada = {f.id: f.fase for f in lista.folhas}
    lista.botao_atualizar_desenhos.click()
    assert vigas.desatualizada == [] and inv.folhas_desatualizadas(ed) == []
    assert all(not f.desatualizada for f in lista.folhas)
    assert {f.id: f.fase for f in lista.folhas} == fase_editada
    col = COLUNAS.index("Desenho")
    assert {lista.tabela.item(r, col).text() for r in range(lista.tabela.rowCount())} == {"✓ Em dia"}
    assert not lista.botao_atualizar_desenhos.isEnabled()
    assert lista.resumo.text().startswith("1 folha(s) atualizada(s).")
    # o OK grava as fases; a marca não volta
    from estructo_ui.janelas.emissao import SubstituirFolhas
    assert lista.alterado()
    j._configurar(SubstituirFolhas(j.projeto, ed, lista.folhas, "Alterar lista de emissão"))
    assert inv.folhas_desatualizadas(ed) == []


def test_lista_de_emissao_atualiza_so_as_escolhidas(tela):
    from estructo_ui.janelas.emissao import JanelaListaEmissao
    j, ed, _ = tela
    assert j._executar_dominio(cmd.alterar(ed, _doc_v1(ed).id, escala=25))
    outra = next(f for f in ed.folhas if f.conteudo == "Armação de fundações")
    em.marcar_desatualizada(outra, em.DADOS, "", "")
    lista = JanelaListaEmissao(j.projeto, ed)
    pedidos = []
    lista.definir_atualizar_desenhos(lambda ids: pedidos.append(list(ids)) or j.atualizar_folhas(ed, ids))
    linha = next(r for r, f in enumerate(lista._visiveis) if f.id == outra.id)
    lista.tabela.selectRow(linha)
    assert [f.id for f in lista.a_atualizar_desenho()] == [outra.id]
    lista.atualizar_folhas_desatualizadas()
    assert pedidos == [[outra.id]]
    assert _folha_vigas(ed).desatualizada and not outra.desatualizada
