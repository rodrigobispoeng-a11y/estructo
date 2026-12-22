"""Limpar edifício (pedido do Eng. Rodrigo, 22/11/2026 19h26 Cuiabá; D-459).

Oráculo (contagem à mão do caso montado aqui): o edifício tem 5 documentos
- D1 gerado pelo programa e não editado («Gerada», com aplicação), com vista na folha F1 (em edição);
- D2 gerado e depois editado («Editada»);
- D3 gerado e verificado («Verificada»);
- D4 desenhado à mão (sem aplicação);
- D5 gerado e não editado, com vista na folha F2 já emitida (R00) → protegido, nunca sai;
e o registro de um processamento (revisão 3, 2 avisos), e a pasta de resultados com r.npy (processamento) e
listagem.txt e vigas.pdf (relatórios). Logo: processamento 1 registro + 1 arquivo; gerados 1 (D1); editados 2 (D2, D3);
manuais 1 (D4); folhas emitidas 1 (F2); relatórios 2; protegidos 1 (D5).
Com as folhas emitidas marcadas (pedido de 22/11/2026 19h37), F2 sai com a vista dela e D5 deixa de ser protegido.

LE.1 (pedido do Eng. Rodrigo, 16/12/2026: «a lista de emissão ainda fica preenchida com as pranchas (sem desenho)»): a
folha não emitida que fica sem nenhuma vista sai junto. Contagem à mão: F1 só tem a vista de D1 (gerado); com os
gerados marcados, D1 sai e F1 fica vazia, então F1 sai. F2 é emitida: só sai com a categoria dela.
"""
import pytest

from estructo import limpeza as lp
from estructo.desenho.documento import DocumentoDesenho
from estructo.modelo import comandos as cm
from estructo.modelo import emissao as em
from tests.test_elementos_fisicos import _modelo


def _caso(tmp_path=None):
    e = _modelo()
    app = {"tipo": "sapata", "dados": {}, "objetos": []}
    docs = [DocumentoDesenho("armadura_fundacao", "D1", aplicacao=dict(app)),
            DocumentoDesenho("armadura_fundacao", "D2", aplicacao=dict(app), verificacao="Editada"),
            DocumentoDesenho("armadura_fundacao", "D3", aplicacao=dict(app), verificacao="Verificada"),
            DocumentoDesenho("detalhe_tipico", "D4"),
            DocumentoDesenho("armadura_fundacao", "D5", aplicacao=dict(app))]
    e.documentos.extend(docs)
    f1 = em.Folha("Fundações 1")
    f2 = em.Folha("Fundações 2", status=em.EMITIDA, revisao=0)
    e.folhas.extend([f1, f2])
    e.vistas_folha.extend([em.VistaFolha(f1.id, docs[0].id), em.VistaFolha(f2.id, docs[4].id)])
    e.processamento.revisao = 3
    e.processamento.data = "22/11/2026"
    e.processamento.avisos = {"pilares": [{"x": 1}], "vigas": [{"y": 2}]}
    pasta = None
    if tmp_path is not None:
        pasta = tmp_path / "p-resultados"
        pasta.mkdir()
        for nome in ("r.npy", "listagem.txt", "vigas.pdf"):
            (pasta / nome).write_bytes(b"x")
    return e, docs, pasta


def test_levantamento_conta_cada_categoria(tmp_path):
    e, _docs, pasta = _caso(tmp_path)
    lev = lp.levantar(e, pasta)
    assert lev.processamento and lev.avisos_do_calculo == 2
    assert lev.documentos == {lp.DESENHOS_GERADOS: ["D1"], lp.DESENHOS_EDITADOS: ["D2", "D3"],
                              lp.DESENHOS_MANUAIS: ["D4"]}
    assert lev.protegidos == ["D5"]
    assert lev.folhas_emitidas == ["Fundações 2"]
    assert [lev.quantidade(c) for c in lp.CATEGORIAS] == [2, 1, 2, 1, 1, 2]
    assert [a.name for a in lev.arquivos[lp.RELATORIOS]] == ["listagem.txt", "vigas.pdf"]
    assert lp.pasta_resultados(tmp_path / "p.estr") == pasta


def test_padrao_apaga_so_o_que_se_refaz_e_um_ctrl_z_volta_os_desenhos():
    e, docs, _ = _caso()
    antes = [d.id for d in e.documentos], [v.id for v in e.vistas_folha]
    padrao = [c for c, marcado in lp.PADRAO.items() if marcado]
    assert [f.titulo for f in lp.folhas_restantes(e, padrao)] == ["Fundações 2"]       # LE.1: F1 fica vazia
    dif = lp.diferenca_desenhos(e, padrao)
    cm.aplicar(e, dif)
    assert [d.nome for d in e.documentos] == ["D2", "D3", "D4", "D5"]
    assert [v.documento_id for v in e.vistas_folha] == [docs[4].id]     # a vista de D1 saiu; a da folha emitida fica
    cm.reverter(e, dif)
    assert ([d.id for d in e.documentos], [v.id for v in e.vistas_folha]) == antes


def test_sem_as_folhas_emitidas_o_desenho_delas_nunca_sai():
    # desde o pedido de 22/11/2026 19h37, só com FOLHAS_EMITIDAS marcada o desenho da folha emitida sai
    e, docs, _ = _caso()
    cm.aplicar(e, lp.diferenca_desenhos(e, [c for c in lp.CATEGORIAS if c != lp.FOLHAS_EMITIDAS]))
    assert [d.nome for d in e.documentos] == ["D5"]
    assert [v.documento_id for v in e.vistas_folha] == [docs[4].id]


def test_folhas_emitidas_saem_e_liberam_os_desenhos_delas():
    e, docs, _ = _caso()
    assert [f.titulo for f in lp.folhas_restantes(e, lp.CATEGORIAS)] == []          # LE.1: F1 fica vazia e sai
    assert [f.titulo for f in lp.folhas_restantes(e, [lp.FOLHAS_EMITIDAS])] == ["Fundações 1"]
    so_folhas = lp.diferenca_desenhos(e, [lp.FOLHAS_EMITIDAS])     # sem desenho marcado: só a vista da F2 sai
    assert [(x.tipo, x.id) for x in so_folhas.apagados] == [("VistaFolha", e.vistas_folha[1].id)]
    cm.aplicar(e, lp.diferenca_desenhos(e, [lp.FOLHAS_EMITIDAS, lp.DESENHOS_GERADOS]))
    assert [d.nome for d in e.documentos] == ["D2", "D3", "D4"]   # D1 e D5 (gerados) saem; F2 não protege mais
    assert e.vistas_folha == []


def test_registro_e_arquivos(tmp_path):
    e, _docs, pasta = _caso(tmp_path)
    antigo = lp.limpar_registro(e)
    assert antigo.revisao == 3 and not e.processamento.existe and e.processamento.avisos == {}
    feitos, falhas = lp.apagar_arquivos([pasta / "r.npy", pasta / "nao-existe.txt"])
    assert [a.name for a in feitos] == ["r.npy"] and falhas == []
    assert sorted(a.name for a in pasta.iterdir()) == ["listagem.txt", "vigas.pdf"]


def test_edificio_limpo_nao_tem_o_que_apagar():
    e = _modelo()
    lev = lp.levantar(e, None)
    assert lev.vazio
    assert lp.diferenca_desenhos(e, lp.CATEGORIAS).vazia


# --- janela -------------------------------------------------------------------------------------
@pytest.fixture
def janela(qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.show()
    return j


def test_botao_na_ribbon_e_limpeza_pela_janela(janela, tmp_path):
    from estructo.modelo import Obra, Projeto, adicionar_edificio
    assert janela.registro.implementado("ferramentas.limpar_edificio")
    assert janela.registro.pesquisar("limpar")[0].id == "ferramentas.limpar_edificio"
    e, _docs, pasta = _caso(tmp_path)
    proj = Projeto(obra=Obra("Obra", autores=["A"]))
    adicionar_edificio(proj, e)
    janela.definir_projeto(proj, str(tmp_path / "p.estr"))
    janela.processamentos_pilares[e.id] = object()
    resumo = janela.limpar_edificio(categorias=(lp.PROCESSAMENTO, lp.DESENHOS_GERADOS, lp.RELATORIOS), edificio=e)
    # LE.1: F1 ficou sem desenho e saiu da lista de emissão
    assert resumo == {"desenhos": 1, "folhas": 1, "processamento": True, "arquivos": 3, "falhas": []}
    assert [f.titulo for f in e.folhas] == ["Fundações 2"]
    assert not e.processamento.existe and e.id not in janela.processamentos_pilares
    assert [d.nome for d in e.documentos] == ["D2", "D3", "D4", "D5"]
    assert list(pasta.iterdir()) == []
    assert janela.ha_alteracoes()
    janela.pilha_desfazer.undo()                                # os desenhos voltam; o processamento não
    assert [d.nome for d in e.documentos] == ["D1", "D2", "D3", "D4", "D5"]
    resumo = janela.limpar_edificio(categorias=(lp.FOLHAS_EMITIDAS,), edificio=e)
    assert resumo["folhas"] == 1 and e.folhas == []                 # a lista de folhas não volta pelo Ctrl+Z
    assert e.vistas_folha == []


def test_dialogo_marca_o_padrao_e_bloqueia_categoria_vazia(qtbot, tmp_path):
    from estructo_ui.janelas.limpar_edificio import DialogoLimparEdificio
    e, _docs, pasta = _caso(tmp_path)
    d = DialogoLimparEdificio(e.nome, lp.levantar(e, pasta))
    qtbot.addWidget(d)
    assert d.categorias() == (lp.PROCESSAMENTO, lp.DESENHOS_GERADOS, lp.RELATORIOS)
    assert "(2)" in d.opcoes[lp.DESENHOS_EDITADOS].text()
    assert d.opcoes[lp.FOLHAS_EMITIDAS].isEnabled() and not d.opcoes[lp.FOLHAS_EMITIDAS].isChecked()
    d2 = DialogoLimparEdificio(e.nome, lp.levantar(_modelo(), None), varios_edificios=True)
    qtbot.addWidget(d2)
    assert d2.categorias() == () and not any(c.isEnabled() for c in d2.opcoes.values())
    d3 = DialogoLimparEdificio(e.nome, lp.levantar(e, pasta), varios_edificios=True)
    qtbot.addWidget(d3)
    assert lp.RELATORIOS not in d3.categorias()     # a pasta é do projeto: com vários edifícios, desmarcada


# --- LE.1: limpeza completa (pedido do Eng. Rodrigo, 16/12/2026) ------------------------------------------------------
def test_folha_com_desenho_feito_a_mao_ou_nunca_usada_fica():
    # contagem à mão: F3 tem a vista de D4 (feito à mão, desmarcado) e a de D1 (gerado): fica com D4; F4 nunca teve
    # vista (criada à mão, vazia): fica; F1 só com D1: sai
    e, docs, _ = _caso()
    f3, f4 = em.Folha("Detalhes 3"), em.Folha("Vazia 4")
    e.folhas.extend([f3, f4])
    e.vistas_folha.extend([em.VistaFolha(f3.id, docs[3].id), em.VistaFolha(f3.id, docs[0].id)])
    padrao = [c for c, marcado in lp.PADRAO.items() if marcado]
    assert [f.titulo for f in lp.folhas_vazias(e, padrao)] == ["Fundações 1"]
    assert lp.levantar(e).folhas_vazias == ["Fundações 1"]
    cm.aplicar(e, lp.diferenca_desenhos(e, padrao))
    assert [v.documento_id for v in e.vistas_folha] == [docs[4].id, docs[3].id]


def test_registro_sem_avisos_ainda_conta_como_processamento():
    # antes do LE.1 o registro só com os grupos processados (R.1) dava zero, e a caixa ficava desligada
    e = _modelo()
    e.processamento.grupos_processados = {"vigas": "abc"}
    assert lp.levantar(e).quantidade(lp.PROCESSAMENTO) == 1
    lev = lp.levantar(_modelo())
    lev.resultados_sessao = True                     # o global guardado na sessão (relatórios) também conta
    assert lev.quantidade(lp.PROCESSAMENTO) == 1


def test_arquivos_das_subpastas_e_memorias_guardadas_com_o_projeto(tmp_path):
    from estructo import resultados_salvos as rs
    e, _docs, pasta = _caso(tmp_path)
    (pasta / "pilares").mkdir()
    (pasta / "pilares" / "relatorio.pdf").write_bytes(b"x")
    assert [a.name for a in lp.arquivos_da_pasta(pasta)[lp.RELATORIOS]] == ["listagem.txt", "relatorio.pdf",
                                                                           "vigas.pdf"]
    projeto = tmp_path / "p.estr"
    rs._escrever(rs.caminho_dos_resultados(projeto), {"formato": rs.FORMATO, "edificios": {e.id: {}, "outro": {}}})
    assert lp.levantar(e, pasta, projeto).resultados_salvos
    assert lp.limpar_resultados_salvos(projeto, e.id)
    assert list(rs.abrir(projeto)["edificios"]) == ["outro"]          # o outro edifício do projeto fica
    assert lp.limpar_resultados_salvos(projeto, "outro") and not rs.caminho_dos_resultados(projeto).exists()
    assert not lp.limpar_resultados_salvos(projeto, e.id)


def test_grelhas_do_ultimo_global_esquecidas(tmp_path, monkeypatch):
    from estructo.analitico import memoria_grelhas as mg
    monkeypatch.setenv("ESTRUCTO_MEMORIA_LANCES", str(tmp_path / "memoria-lances"))
    e = _modelo()
    assin = {"edificio": "a"}
    assert mg.guardar(e, assin, {"p1": {"grelha": 1}}) == 1
    assert mg.do_ultimo_global(e)[0] == {"p1": {"grelha": 1}}
    assert mg.esquecer(e) >= 2
    assert mg.do_ultimo_global(e) == ({}, None)


def test_janela_tira_os_resultados_da_sessao(janela, tmp_path):
    from estructo import resultados_salvos as rs
    from estructo.modelo import Obra, Projeto, adicionar_edificio
    e, _docs, _pasta = _caso()
    e.processamento = type(e.processamento)()          # registro vazio: só a sessão tem o resultado
    proj = Projeto(obra=Obra("Obra", autores=["A"]))
    adicionar_edificio(proj, e)
    caminho = tmp_path / "p.estr"
    janela.definir_projeto(proj, str(caminho))
    pav = e.pavimentos[0].id
    janela.resultado_global = (e.id, object(), "Processamento global", 1.0)
    janela.assinaturas_global = {e.id: {}}
    janela.processamentos_vigas[pav] = object()
    janela.relatorios_estabilidade = {e.id: object()}
    rs._escrever(rs.caminho_dos_resultados(caminho), {"formato": rs.FORMATO, "edificios": {e.id: {}}})
    janela._resultados_salvos = rs.abrir(caminho)
    assert janela._processado(("edificio", e.id))
    resumo = janela.limpar_edificio(categorias=(lp.PROCESSAMENTO,), edificio=e)
    assert resumo["processamento"]
    assert janela.resultado_global is None and not janela._processado(("edificio", e.id))
    assert janela.assinaturas_global == {} and pav not in janela.processamentos_vigas
    assert janela.relatorios_estabilidade == {} and janela.contexto_dos_relatorios() is None
    assert not rs.caminho_dos_resultados(caminho).exists() and janela._resultados_salvos["edificios"] == {}


def test_processar_gerar_e_limpar_nao_deixa_nada(tmp_path, monkeypatch):
    """LE.1, de ponta a ponta no edifício-exemplo 3D: global com o detalhamento, «Gerar detalhamento» com todas as
    categorias, limpeza com todas as categorias; depois, o projeto é o de antes do processamento linha a linha (as
    linhas do arquivo, `arquivo._linhas`), menos as cotas que o Gerar pôs nas plantas e o registro delas, que ficam por
    decisão do Eng. Rodrigo (16/12/2026), e nada sobra ao lado do projeto nem na sessão."""
    import json
    import shutil
    from pathlib import Path

    from estructo import processamento as pr
    from estructo.analitico import memoria_grelhas as mg
    from estructo.modelo import arquivo as arq
    from tools import emitir_obra as eo
    monkeypatch.setenv("ESTRUCTO_MEMORIA_LANCES", str(tmp_path / "cache" / "memoria-lances"))
    monkeypatch.setenv("ESTRUCTO_PREPARO_FOLHAS", "0")
    (tmp_path / "obra").mkdir()
    caminho = tmp_path / "obra" / "obra.estr"
    shutil.copyfile(Path(__file__).resolve().parents[1] / "exemplos" / "Edificio-exemplo-3D.estr", caminho)
    projeto = arq.abrir(caminho)
    e = projeto.edificios[0]
    # a janela sem diálogos troca métodos das classes (andamento, Gerar detalhamento, carga da vista 3D): o
    # monkeypatch guarda os originais e os devolve no fim, senão os testes seguintes do mesmo processo ficam sem a
    # vista 3D (os marcadores da consistência no 3D voltavam vazios na main, depois do #1764)
    from estructo_ui.janelas import andamento as ja
    from estructo_ui.janelas import gerar_detalhamento as gd
    from estructo_ui.vista3d import widget as w3d
    for classe, nome in ((ja.JanelaAndamento, "exec"), (gd.JanelaGerarDetalhamento, "exec"),
                         (w3d.Vista3D, "carregar")):
        monkeypatch.setattr(classe, nome, getattr(classe, nome))
    j = eo.janela_sem_dialogos(projeto, e)
    j.definir_projeto(projeto, str(caminho))
    j._edificio_de_trabalho = lambda: e
    j._edificio_selecionado = lambda: e

    iniciais = {d.id for p in e.pavimentos for d in p.desenhos}

    def retrato():
        saida = {}
        for tabela, itens in arq._linhas(projeto, None).items():
            for chave, valores in itens.items():
                dados = json.loads(valores[-1])
                if tabela == "pavimentos":       # as cotas que o Gerar pôs ficam (decisão de 16/12/2026)
                    dados["desenhos"] = [d for d in dados["desenhos"]
                                         if d["id"] in iniciais or not d["tipo"].startswith("Cota")]
                if tabela == "edificios":
                    dados.pop("cotagens")
                if tabela == "projeto":
                    dados.pop("revisao")         # a revisão do projeto conta os comandos, não é produto
                saida[(tabela, chave)] = json.dumps(dados, sort_keys=True)
        return saida
    antes = retrato()
    j.processar_global(tuple(g[0] for g in pr.GRUPOS), edificio=e, detalhar=True)
    j.gerar_detalhamento()
    j.salvar_projeto()
    assert e.documentos and e.folhas and e.vistas_folha                     # o caso tem o que limpar
    assert j._processado(("edificio", e.id)) and rs_existe(caminho) and mg.do_ultimo_global(e)[0]
    j.limpar_edificio(categorias=lp.CATEGORIAS, edificio=e)
    depois = retrato()
    assert [k for k in set(antes) | set(depois) if antes.get(k) != depois.get(k)] == []
    assert e.documentos == [] and e.folhas == [] and e.vistas_folha == []
    assert lp.registro_vazio(e.processamento)
    assert sorted(p.name for p in caminho.parent.iterdir()) == ["obra.estr"]       # sem «.resultados»
    assert not j._processado(("edificio", e.id)) and j.contexto_dos_relatorios() is None
    assert mg.do_ultimo_global(e) == ({}, None) and mg.do_modelo(e, projeto.criterios) == {}
    assert not j._resultados_na_sessao(e)
    lev = lp.levantar(e, lp.pasta_resultados(caminho), caminho)
    lev.resultados_sessao = j._resultados_na_sessao(e)
    assert lev.vazio


def rs_existe(caminho) -> bool:
    from estructo import resultados_salvos as rs
    return rs.caminho_dos_resultados(caminho).exists()
