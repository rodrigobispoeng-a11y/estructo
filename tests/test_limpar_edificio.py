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
    dif = lp.diferenca_desenhos(e, [c for c, marcado in lp.PADRAO.items() if marcado])
    cm.aplicar(e, dif)
    assert [d.nome for d in e.documentos] == ["D2", "D3", "D4", "D5"]
    assert [v.documento_id for v in e.vistas_folha] == [docs[4].id]     # a vista de D1 saiu; a da folha emitida fica
    assert len(e.folhas) == 2                                           # folhas nunca saem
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
    assert [f.titulo for f in lp.folhas_restantes(e, lp.CATEGORIAS)] == ["Fundações 1"]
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
    assert resumo == {"desenhos": 1, "folhas": 0, "processamento": True, "arquivos": 3, "falhas": []}
    assert not e.processamento.existe and e.id not in janela.processamentos_pilares
    assert [d.nome for d in e.documentos] == ["D2", "D3", "D4", "D5"]
    assert list(pasta.iterdir()) == []
    assert janela.ha_alteracoes()
    janela.pilha_desfazer.undo()                                # os desenhos voltam; o processamento não
    assert [d.nome for d in e.documentos] == ["D1", "D2", "D3", "D4", "D5"]
    resumo = janela.limpar_edificio(categorias=(lp.FOLHAS_EMITIDAS,), edificio=e)
    assert resumo["folhas"] == 1 and [f.titulo for f in e.folhas] == ["Fundações 1"]
    assert [v.documento_id for v in e.vistas_folha] == [e.documentos[0].id]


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
