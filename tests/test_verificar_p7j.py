"""P.7j: botão Verificar e cadeado (DOC-17, DOC-22; ciclo da 11.3 do PLANEJAMENTO).

Oráculo, pelo ciclo descrito na 11.3: o detalhe nasce «Gerada»; editar o desenho → «Editada»; Verificar → «Verificada»
(cadeado); editar de novo → «Necessita verificação». Verificar não muda o desenho e não marca a folha emitida; editar
o detalhe verificado de uma folha emitida pede confirmação (DOC-22) e marca a folha para atualizar (P.7g).
"""
from __future__ import annotations

import pytest

from estructo.desenho import arvore_detalhes as ad
from estructo.desenho import documento as dd
from estructo.desenho import folha as fl
from estructo.desenho import verificacao as vf
from estructo.modelo import comandos as cm
from estructo.modelo import emissao as em
from tests.test_detalhes_arvore_p7i import _com_detalhes
from tests.test_folha_p7a import _doc


def _com_folha_emitida():
    projeto, e, s1 = _com_detalhes()
    e.folhas.append(em.Folha("Fundações", "Armação de fundações", "A1"))
    hist = cm.Historico(projeto)
    hist.executar(fl.inserir_vista(e, e.folhas[0].id, s1.id))
    em.emitir(e.folhas[0], "14/11/2026")
    return projeto, e, s1, hist


def test_ciclo_gerada_editada_verificada_necessita():
    projeto, e, s1 = _com_detalhes()
    hist = cm.Historico(projeto)
    assert s1.verificacao == vf.GERADA and not vf.travado(s1)
    mais = list(s1.objetos) + [_doc("x", 1.0, 1.0).objetos[0]]
    hist.executar(vf.alterar_detalhe(e, s1.id, objetos=mais))
    assert s1.verificacao == vf.EDITADA
    hist.executar(vf.verificar(e, s1.id))
    assert s1.verificacao == vf.VERIFICADA and vf.travado(s1)
    with pytest.raises(cm.ComandoRecusado, match="já está verificado"):
        vf.verificar(e, s1.id)
    hist.executar(vf.alterar_detalhe(e, s1.id, objetos=list(s1.objetos)[:-1]))
    assert s1.verificacao == vf.NECESSITA and not vf.travado(s1)
    hist.desfazer()
    assert s1.verificacao == vf.VERIFICADA                                 # o desfazer volta o estado junto
    with pytest.raises(cm.ComandoRecusado):
        vf.verificar(e, "nao-existe")


def test_estado_no_arquivo_e_validacao():
    projeto, e, s1 = _com_detalhes()
    s1.verificacao = vf.VERIFICADA
    volta = dd.de_dict(dd.para_dict(s1))
    assert volta.verificacao == vf.VERIFICADA
    s1.verificacao = "Aprovadíssima"
    assert any("verificação do documento" in x for x in dd.validar(s1))


def test_verificar_nao_marca_a_folha_emitida_e_editar_marca_com_aviso():
    projeto, e, s1, hist = _com_folha_emitida()
    folha = e.folhas[0]
    assert vf.aviso_de_reedicao(e, s1.id).startswith("O detalhe já foi emitido em Fundações (R00)")
    hist.executar(vf.verificar(e, s1.id))
    assert folha.status == em.EMITIDA and folha.alteracoes == []          # verificar não muda o desenho
    aviso = vf.aviso_de_reedicao(e, s1.id)
    assert aviso.startswith("S1 já foi verificado") and "Fundações (R00)" in aviso and "nova revisão" in aviso
    hist.executar(vf.alterar_detalhe(e, s1.id, objetos=list(s1.objetos) + [_doc("x", 1.0, 1.0).objetos[0]]))
    assert folha.status == em.ATUALIZAR and s1.verificacao == vf.NECESSITA
    assert em.descricao_das_alteracoes(folha.alteracoes) == "Alterado detalhamento da fundação S1"
    _, e2, outro = _com_detalhes()
    assert vf.aviso_de_reedicao(e2, outro.id) == ""                        # nem verificado nem emitido


def test_arvore_leva_o_estado_e_o_produto_fica_verde():
    from estructo_ui.navegador import ESTADOS, produto_do_detalhe
    projeto, e, s1 = _com_detalhes()
    cm.aplicar(e, vf.verificar(e, s1.id))
    d = ad.detalhes_da_pasta(e, "fundacoes")[0]
    assert d.verificacao == vf.VERIFICADA
    p = produto_do_detalhe(d, "Edifício")
    assert p.estado == "verificado" and ESTADOS[p.estado][0] == "✓"
    s1.verificacao = vf.NECESSITA
    assert produto_do_detalhe(ad.detalhes_da_pasta(e, "fundacoes")[0], "Edifício").estado == "necessita_verificacao"


def test_miniatura_ganha_o_cadeado_verde(qtbot):
    from estructo_ui.folha.miniatura_documento import COR_VERIFICADO, miniatura_do_documento
    projeto, e, s1 = _com_detalhes()

    def verdes(figura):
        imagem = figura.toImage()
        return sum(imagem.pixelColor(x, y).name().upper() == COR_VERIFICADO
                   for x in range(imagem.width()) for y in range(imagem.height()))
    sem = miniatura_do_documento(s1, 72)
    assert verdes(sem) == 0
    s1.verificacao = vf.VERIFICADA
    com = miniatura_do_documento(s1, 72)
    assert com is not sem and verdes(com) > 50


@pytest.fixture
def janela(qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.show()
    return j


def _itens(lista):
    return [lista.topLevelItem(i).child(k) for i in range(lista.topLevelItemCount())
            for k in range(lista.topLevelItem(i).childCount())]


def test_menu_verificar_na_pasta_e_reedicao_pede_confirmacao(janela, monkeypatch):
    from estructo_ui.folha import editor_documento as ed_doc
    from estructo_ui.navegador import COR_VERIFICADO
    projeto, e, s1, _ = _com_folha_emitida()
    janela.definir_projeto(projeto)
    janela.selecionar_na_arvore(("pasta_edificio", e.id, "fundacoes"))
    item = next(i for i in _itens(janela.itens.lista) if i.text(0).startswith("S1"))
    acoes = dict(janela.itens.acoes_do_item(item))
    assert set(acoes) == {"Abrir", "Verificar", "Memorial intermediário…", "Memorial completo…"}     # + P.9d
    acoes["Verificar"]()
    assert s1.verificacao == vf.VERIFICADA and e.folhas[0].status == em.EMITIDA
    item = next(i for i in _itens(janela.itens.lista) if i.text(0).startswith("S1"))   # a pasta se refaz
    assert item.text(1) == "✓" and item.foreground(1).color().name().upper() == COR_VERIFICADO
    assert dict(janela.itens.acoes_do_item(item))["Verificado ✓"] is None
    assert not janela.verificar_detalhe(s1.id)                             # já verificado: recusa na barra
    # DOC-22: reabrir e editar; ao salvar, a caixa avisa. Recusada, nada muda; aceita, grava e marca a folha
    avisos = []
    monkeypatch.setattr(janela, "_confirmar_reedicao", lambda nome, aviso: avisos.append(aviso) or False)

    class Falsa:
        verificar_pedido = False

        def __init__(self, doc, parent=None, **_kw):     # projeto e edificio (botões de grelha e faixas)
            self.doc = doc

        def exec(self):
            return True

        def alterado(self):
            return True

        def documento(self):
            d = dd.de_dict(dd.para_dict(self.doc))
            d.objetos = list(d.objetos) + [_doc("x", 1.0, 1.0).objetos[0]]
            return d

        def campos_alterados(self):                                     # P.3h
            return {"objetos": self.documento().objetos}
    monkeypatch.setattr(ed_doc, "JanelaDocumentoProjeto", Falsa)
    janela.abrir_documento_do_projeto(e, s1.id)
    assert len(avisos) == 1 and "já foi verificado" in avisos[0]
    assert s1.verificacao == vf.VERIFICADA and e.folhas[0].status == em.EMITIDA
    monkeypatch.setattr(janela, "_confirmar_reedicao", lambda nome, aviso: True)
    janela.abrir_documento_do_projeto(e, s1.id)
    assert s1.verificacao == vf.NECESSITA and e.folhas[0].status == em.ATUALIZAR
    janela.pilha_desfazer.undo()
    assert s1.verificacao == vf.VERIFICADA


def test_editor_salvar_e_verificar(janela, qtbot):
    from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto
    projeto, e, s1 = _com_detalhes()
    j = JanelaDocumentoProjeto(s1)
    qtbot.addWidget(j)
    assert j.botao_verificar.isEnabled() and "Gerada" in j.estado.text()
    j.salvar_e_verificar()
    assert j.verificar_pedido and j.result() == 1
    s1.verificacao = vf.VERIFICADA
    j2 = JanelaDocumentoProjeto(s1)
    qtbot.addWidget(j2)
    assert not j2.botao_verificar.isEnabled() and "Verificada" in j2.estado.text()
