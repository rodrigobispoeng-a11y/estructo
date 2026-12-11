"""T.7: as posições do TQS conferidas com a tabela de ferros do próprio TQS viram barras do editor de armaduras.

Oráculo (escrito à mão, independente do código): a S1 importada (`test_tqs_sapatas.DADOS_S1`: N1 9 ø10 C = 138 e
N2 9 ø10 C = 147, malha de baixo da sapata) contra três tabelas do TQS:

- a tabela da listagem real (`test_tqs_tabela_ferros.LST`, S1: N1 e N2 iguais ao desenho): as duas posições vão ao
  editor, nenhuma travada;
- uma tabela com N1 igual (9 ø10 C = 138) e N2 ø12,5 C = 150: só N1 vai ao editor; N2 fica travada (não se seleciona
  nem se move) e os ferros dela ficam sem a origem do TQS;
- a tabela `DIVERGENTE` da T.6b (N1 com 10 barras, N2 ø12,5, N3 que o desenho não tem): nenhuma posição confere, o
  comando recusa.

Sem a tabela do TQS o elemento não tem conferência e o comando recusa. Depois de levado, o Detalhar elementos não refaz
o detalhe (a barra movida à mão fica onde está) e «Refazer pelo cálculo» tira a marca.
"""
import pytest
from test_tqs_tabela_central_t6b import DIVERGENTE, _com_detalhes
from test_tqs_tabela_ferros import LST

from estructo.aplicacoes import detalhar as dtl
from estructo.desenho import comandos_documento as cd
from estructo.desenho import documento as dd
from estructo.desenho import relacao_ferros as rf
from estructo.desenho import verificacao as vf
from estructo.modelo import comandos as cm
from estructo.tqs import editor as ed
from estructo.tqs import tabela_ferros as tf
from estructo.tqs.trava import armadura_do_detalhe

N2_DIVERGE = [["50A", 1, 10.0, 9, 138, 1242], ["50A", 2, 12.5, 9, 150, 1350]]


def _tabela_real():
    return [[t.aco, t.pos, t.bitola, t.quantidade, t.unitario, t.total] for t in tf.ler_tabela(LST)["S1"]]


def _doc_s1(e):
    return next(d for d in e.documentos if armadura_do_detalhe(e, d) is not None and d.nome.startswith("S1"))


def _levado(tabela):
    proj, e = _com_detalhes(tabela)
    doc = _doc_s1(e)
    res = ed.levar_ao_editor(e, [doc.id])
    cm.aplicar(e, res.diferenca)
    return proj, e, _doc_s1(e), res


def test_tabela_igual_leva_todas_as_posicoes():
    _p, _e, doc, res = _levado(_tabela_real())
    assert doc.tqs_editor["posicoes"] == [1, 2] and doc.tqs_editor["travadas"] == []
    assert doc.tqs_editor["tipo"] == "sapata"
    assert all(o.ferro.origem == "tqs" for o in doc.objetos if o.ferro is not None)
    assert doc.verificacao == vf.EDITADA
    assert (res.detalhes, res.posicoes, res.travadas) == (1, 2, 0)


def test_posicao_divergente_fica_travada():
    _p, _e, doc, res = _levado(N2_DIVERGE)
    assert doc.tqs_editor["posicoes"] == [1] and doc.tqs_editor["travadas"] == [2]
    ferros = [o for o in doc.objetos if o.ferro is not None]
    assert {o.ferro.origem for o in ferros if o.ferro.marca == 1} == {"tqs"}
    assert {o.ferro.origem for o in ferros if o.ferro.marca == 2} == {""}
    livres = {o.id for o in doc.editaveis()}
    assert all(o.id in livres for o in ferros if o.ferro.marca == 1)
    assert not any(o.id in livres for o in doc.objetos if dd.posicao_travada(o, {2}))
    n2 = next(o for o in ferros if o.ferro.marca == 2)
    with pytest.raises(cd.ComandoRecusado):
        cd.mover(doc, [n2.id], 0.1, 0.0)
    n1 = next(o for o in ferros if o.ferro.marca == 1)
    cd.aplicar(doc, cd.mover(doc, [n1.id], 0.1, 0.0))          # a conferida é ferro livre do editor
    assert res.travadas == 1 and "N2" in res.linhas[0][1]


def test_a_relacao_de_ferros_nao_muda_com_a_origem():
    """A tabela geral e o resumo saem dos ferros (`relacao_ferros`, desenhados pelo `tabela_aco`): N1 9 ø10 C = 138
    e N2 9 ø10 C = 147 antes e depois de levar ao editor."""
    proj, e = _com_detalhes(_tabela_real())
    antes = rf.posicoes(_doc_s1(e))
    cm.aplicar(e, ed.levar_ao_editor(e).diferenca)
    depois = rf.posicoes(_doc_s1(e))
    assert depois == antes
    assert [(p.marca, p.quantidade, p.bitola_mm, p.comprimento_cm) for p in depois] == [(1, 9, 10.0, 138),
                                                                                        (2, 9, 10.0, 147)]


def test_sem_tabela_ou_sem_posicao_conferida_recusa():
    proj, e = _com_detalhes(None)
    with pytest.raises(cm.ComandoRecusado, match="sem a tabela"):
        ed.levar_ao_editor(e, [_doc_s1(e).id])
    proj, e = _com_detalhes(DIVERGENTE)
    with pytest.raises(cm.ComandoRecusado, match="nenhuma posição confere"):
        ed.levar_ao_editor(e, [_doc_s1(e).id])


def test_ja_levado_recusa_e_desfazer_volta():
    _p, e, doc, res = _levado(_tabela_real())
    with pytest.raises(cm.ComandoRecusado, match="já está no editor"):
        ed.levar_ao_editor(e, [doc.id])
    cm.reverter(e, res.diferenca)
    volta = _doc_s1(e)
    assert volta.tqs_editor == {} and volta.verificacao == vf.GERADA
    assert all(o.ferro.origem == "" for o in volta.objetos if o.ferro is not None)


def test_detalhar_nao_refaz_o_levado_ao_editor():
    proj, e, doc, _ = _levado(_tabela_real())
    n1 = next(o for o in doc.objetos if o.ferro is not None and o.ferro.marca == 1)
    cd.aplicar(doc, cd.mover(doc, [n1.id], 0.25, 0.0))
    movido = next(o for o in doc.objetos if o.id == n1.id).ferro.pontos
    r = dtl.detalhar(proj, e, ("sapatas",))
    assert doc.nome not in r.refeitos
    assert not any(x.id == doc.id for x in r.diferenca.apagados)
    cm.aplicar(e, r.diferenca)
    agora = _doc_s1(e)
    assert next(o for o in agora.objetos if o.id == n1.id).ferro.pontos == movido
    assert agora.tqs_editor["posicoes"] == [1, 2]


def test_refazer_pelo_calculo_tira_a_marca():
    proj, e, doc, _ = _levado(N2_DIVERGE)
    livres_levado = len(doc.editaveis())
    cm.aplicar(e, dtl.refazer_pelo_calculo(proj, e, doc.id))
    agora = _doc_s1(e)
    assert agora.tqs_editor == {} and agora.verificacao == vf.GERADA
    assert all(o.ferro.origem == "" for o in agora.objetos if o.ferro is not None)
    assert len(agora.editaveis()) > livres_levado        # N2 volta a ser selecionável (detalhe travado todo)


def test_gravacao_guarda_origem_e_posicoes():
    _p, _e, doc, _ = _levado(N2_DIVERGE)
    lido = dd.de_dict(dd.para_dict(doc))
    assert lido.tqs_editor == doc.tqs_editor
    assert [o.ferro.origem for o in lido.objetos if o.ferro is not None] == \
        [o.ferro.origem for o in doc.objetos if o.ferro is not None]
    doc.tqs_editor = {"posicoes": ["N1"], "travadas": []}
    assert any("detalhe do TQS" in m for m in dd.validar(doc))


def test_todos_os_detalhes_do_edificio_e_o_do_estructo_fica_de_fora():
    proj, e = _com_detalhes(_tabela_real())
    res = ed.levar_ao_editor(e)
    assert [n for n, _t in res.linhas] == [_doc_s1(e).nome]      # só o detalhe com armadura do TQS
    cm.aplicar(e, res.diferenca)
    assert sum(1 for d in e.documentos if ed.levado(d)) == 1


# --- tela: o editor de armaduras com o detalhe do TQS levado (T.7) ---------------------------------------------------
from test_faixa_estribos_viga import janela  # noqa: E402,F401 (fixture)


def test_editor_solta_o_desenho_e_trava_o_que_refaz_a_viga(janela, qtbot):  # noqa: F811
    """Viga com a armadura do TQS (`test_tqs_armadura_vigas.DADOS`) e uma tabela do TQS igual ao desenho menos a
    última posição (quantidade a mais): «Ferros no editor» pelo ribbon solta as outras; no editor, Ferro reto e a janela
    do ferro ficam livres, Juntar ferros (refaz a viga pelo cálculo) continua travado com o aviso."""
    from test_fatia_viga_grelha import caso
    from test_tqs_armadura_vigas import DADOS

    from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto
    proj, e, _ter, v = caso(q=20.0)
    v.armadura_tqs = DADOS
    janela.definir_projeto(proj)
    janela.detalhar_elementos(("vigas",))
    doc = next(d for d in e.documentos if d.tipo == "armadura_viga")
    pos = rf.posicoes(doc)
    tabela = [[p.aco, p.marca, p.bitola_mm, p.quantidade + (1 if p is pos[-1] else 0), p.comprimento_cm, 0]
              for p in pos]
    v.armadura_tqs = {**DADOS, "tabela": tabela}
    janela.consultas = []
    janela.comandos_modelador.mostrar_consulta = lambda t, linhas, nota="": janela.consultas.append(linhas)
    assert janela.comandos_modelador.levar_tqs_editor() is True
    doc = next(d for d in e.documentos if d.tipo == "armadura_viga")
    assert doc.tqs_editor["travadas"] == [pos[-1].marca]
    assert doc.tqs_editor["posicoes"] == [p.marca for p in pos[:-1]]
    ed_j = JanelaDocumentoProjeto(doc, janela, projeto=proj, edificio=e)
    qtbot.addWidget(ed_j)
    assert ed_j.trava_tqs("editar_ferro") is False and ed_j.trava_tqs("juntar_ferros") is True
    assert ed_j._viga_do_detalhe() == (None, None)
    assert ed_j.usar("Juntar ferros") is False
    assert "refaria o detalhe" in ed_j.mensagem.text() and f"N{pos[-1].marca}" in ed_j.mensagem.text()
    assert ed_j.usar("Ferro reto") is True
    janela.pilha_desfazer.undo()                         # um desfazer: o detalhe volta travado inteiro
    assert not ed.levado(next(d for d in e.documentos if d.tipo == "armadura_viga"))
