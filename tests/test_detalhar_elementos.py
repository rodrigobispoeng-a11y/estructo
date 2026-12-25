"""P.15a: «Detalhar elementos» — os detalhes das aplicações entram no projeto num comando só, sem sobrescrever o que o
engenheiro editou ou verificou (D-345, D-391)."""
from __future__ import annotations

import pytest

from estructo.aplicacoes import detalhar as dtl
from estructo.desenho import verificacao as vf
from estructo.modelo import comandos as cm


@pytest.fixture
def modelo():
    import tools.exemplo_3d as ex
    p = ex.projeto_exemplo()
    return p, p.edificios[0]


def _doc(e, nome):
    return next(d for d in e.documentos if d.nome == nome)


def test_primeira_vez_cria_todos_e_segunda_nao_muda_nada(modelo):
    p, e = modelo
    # a vertical em 1:35 (o padrão até a D-1352): a prumada do P2 se divide em trechos, que este teste cobre
    from estructo.modelo import Criterio
    p.criterios.append(Criterio("pilares_escala_elevacao", "1:35", "edifício", e.id))
    r = dtl.detalhar(p, e)
    assert len(r.novos) == len(r.diferenca.criados) > 0 and not r.refeitos and not r.desatualizados
    cm.aplicar(e, r.diferenca)
    nomes = {d.nome for d in e.documentos}
    assert {"P2 Lances 1 - 6", "B2", "E1", "VA1"} <= nomes     # um de cada aplicação (o pilar em trechos, DET-PILARES)
    assert all(d.verificacao == vf.GERADA and not d.desatualizado for d in e.documentos)
    # «vigas» pede-se à parte; o desenho do DXF do TQS (T.8, «reserva_tqs») só existe em elemento importado sem DWG; o
    # edifício-modelo não tem tubulão (SE.6c), viga de rigidez na sapata (SE.3f2b), estaca broca (BR.1), escada em L, em U ou helicoidal (K.9d5) nem radier (SE.4b)
    fora = ("tubulao", "broca", "escada_especial", "radier", "viga_rigidez")
    assert {dtl.chave(d)[:2] for d in e.documentos} == {k for t in dtl.PADRAO for k in dtl.DETALHES_DO_TIPO[t]
                                                        if not k[1].startswith("reserva_tqs") and k[1] not in fora}
    r2 = dtl.detalhar(p, e)
    assert r2.diferenca.vazia and len(r2.iguais) == len(r.novos)
    cm.reverter(e, r.diferenca)                                # um desfazer tira tudo
    assert e.documentos == []


def test_gerado_refaz_editado_fica_e_marca_desatualizado(modelo):
    p, e = modelo
    cm.aplicar(e, dtl.detalhar(p, e).diferenca)
    pav = next(x for x in e.pavimentos if getattr(x, "sapatas", None))
    em_alavanca = {i for va in pav.vigas_alavanca for i in (va.sapata_divisa, va.equilibrio)}
    s_a, s_b = [s for s in pav.sapatas if s.id not in em_alavanca][:2]
    # o engenheiro edita o detalhe de s_b (o OK do editor passa a «Editada»)
    editado = _doc(e, s_b.nome)
    objetos = list(editado.objetos[:-1])
    cm.aplicar(e, vf.alterar_detalhe(e, editado.id, objetos=objetos))
    assert editado.verificacao == vf.EDITADA
    # as duas sapatas ficam mais altas no modelo
    for s in (s_a, s_b):
        cm.aplicar(e, cm.alterar(e, s.id, altura=s.altura + 0.20))
    gerado_antes = [o.id for o in _doc(e, s_a.nome).objetos]
    r = dtl.detalhar(p, e, tipos=("sapatas",))
    assert s_a.nome in r.refeitos and s_b.nome in r.desatualizados
    cm.aplicar(e, r.diferenca)
    assert [o.id for o in _doc(e, s_a.nome).objetos] != gerado_antes and not _doc(e, s_a.nome).desatualizado
    assert _doc(e, s_b.nome).objetos == objetos and _doc(e, s_b.nome).desatualizado     # a edição ficou
    assert _doc(e, s_b.nome).verificacao == vf.EDITADA
    # desfazer o comando tira a marca
    cm.reverter(e, r.diferenca)
    assert not _doc(e, s_b.nome).desatualizado


def test_verificado_igual_ao_calculo_nao_fica_marcado(modelo):
    p, e = modelo
    cm.aplicar(e, dtl.detalhar(p, e, tipos=("blocos",)).diferenca)
    b = e.documentos[0]
    cm.aplicar(e, vf.verificar(e, b.id))
    r = dtl.detalhar(p, e, tipos=("blocos",))
    assert r.diferenca.vazia and b.nome in r.iguais and not r.desatualizados


def test_detalhe_sem_elemento_fica_com_aviso(modelo):
    p, e = modelo
    cm.aplicar(e, dtl.detalhar(p, e, tipos=("escadas",)).diferenca)
    nome = e.documentos[0].nome
    for pav in e.pavimentos:
        pav.escadas = []
    r = dtl.detalhar(p, e, tipos=("escadas", "blocos"))
    assert nome in r.sem_elemento and any(d.nome == nome for d in e.documentos)


def test_tipo_desconhecido_recusado(modelo):
    p, e = modelo
    with pytest.raises(ValueError):
        dtl.detalhar(p, e, tipos=("vigas_xyz",))


def test_marca_desatualizado_nao_muda_o_desenho():
    """Só a marca não conta como edição do desenho (não passa o ciclo nem marca folha)."""
    from estructo.desenho import documento as dd
    a = dd.DocumentoDesenho(tipo="armadura_pilar", nome="P1")
    b = dd.DocumentoDesenho(tipo="armadura_pilar", nome="P1", id=a.id, desatualizado=True)
    assert vf.so_verificacao(a, b)
    assert any("desatualizado" in x for x in dd.validar(dd.DocumentoDesenho(desatualizado="sim")))


# --- na janela principal ---------------------------------------------------------------------------------------------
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


def test_comando_na_janela_desfaz_e_marca_na_pasta(janela, modelo):
    p, e = modelo
    janela.definir_projeto(p)
    janela.perguntar_tipos_detalhar = lambda: None                        # cancelou: nada muda
    assert janela.detalhar_elementos() is None and e.documentos == []
    janela.perguntar_tipos_detalhar = lambda: ("blocos",)
    r = janela.detalhar_elementos()
    assert r.novos and len(e.documentos) == len(r.novos) and "novo" in janela.statusBar().currentMessage()
    b = next(d for d in e.documentos if "=" not in d.nome)              # um bloco sozinho (B1=B3 se dividiria)
    cm.aplicar(e, vf.alterar_detalhe(e, b.id, objetos=b.objetos[:-1]))   # editado à mão
    pav = next(x for x in e.pavimentos if getattr(x, "blocos", None))
    bloco = next(x for x in pav.blocos if x.nome == b.nome)
    cm.aplicar(e, cm.alterar(e, bloco.id, altura=bloco.altura + 0.30))
    r2 = janela.detalhar_elementos(("blocos",))
    assert b.nome in r2.desatualizados and b.desatualizado
    janela.selecionar_na_arvore(("pasta_edificio", e.id, "fundacoes"))
    itens = _itens(janela.itens.lista)
    item = next((i for i in itens if i.text(0).startswith(b.nome)), None)
    if item is None:                                                     # blocos na pasta do pavimento
        janela.selecionar_na_arvore(("pasta_pavimento", pav.id, "fundacoes"))
        item = next(i for i in _itens(janela.itens.lista) if i.text(0).startswith(b.nome))
    assert item.text(1) == "⚠" and "não foi sobrescrito" in item.toolTip(1)
    janela.pilha_desfazer.undo()                                         # o desfazer tira a marca
    assert not b.desatualizado


def test_salvar_biblioteca_com_erro_avisa_sem_quebrar(janela, modelo, tmp_path, monkeypatch):
    """Achado ao revisar a barra de estado: a falha ao gravar a biblioteca dava NameError (`silencioso`)."""
    from PySide6.QtWidgets import QMessageBox
    p, _e = modelo
    janela.definir_projeto(p)
    avisos = []
    monkeypatch.setattr(QMessageBox, "critical", lambda *a, **k: avisos.append(a[2]))
    assert janela.salvar_biblioteca(str(tmp_path / "nao_existe" / "x.estrbib")) is False
    assert avisos


def test_editado_ou_verificado_sem_mudanca_no_modelo_nao_marca(modelo):
    """A edição do desenho sozinha não é «cálculo mudou» (revisão da P.15a): editado, e depois verificado, com o modelo
    igual, não ganha ⚠."""
    p, e = modelo
    cm.aplicar(e, dtl.detalhar(p, e, tipos=("blocos",)).diferenca)
    b = next(d for d in e.documentos if "=" not in d.nome)
    cm.aplicar(e, vf.alterar_detalhe(e, b.id, objetos=b.objetos[:-1]))
    r = dtl.detalhar(p, e, tipos=("blocos",))
    assert r.diferenca.vazia and b.nome in r.iguais and not r.desatualizados
    cm.aplicar(e, vf.verificar(e, b.id))
    r = dtl.detalhar(p, e, tipos=("blocos",))
    assert r.diferenca.vazia and not r.desatualizados and not b.desatualizado


def test_detalhe_gravado_pela_janela_da_aplicacao_nao_e_refeito(janela, modelo):
    """O detalhe ajustado na janela da sapata entra «Editada»: o Detalhar elementos não o refaz com os dados iniciais."""
    from estructo.aplicacoes import detalhar as d_
    p, e = modelo
    janela.definir_projeto(p)
    docs, _ = d_.gerar(p, e, ("sapatas",))
    doc = next(d for d in docs if d.aplicacao["tipo"] == "sapata")
    janela.pavimento_atual = doc.pavimento_id
    assert janela.gravar_detalhe_no_projeto(doc)
    gravado = next(d for d in e.documentos if d.nome == doc.nome)
    assert gravado.verificacao == vf.EDITADA
    r = dtl.detalhar(p, e, tipos=("sapatas",))
    assert doc.nome not in r.refeitos and doc.nome in r.iguais


# --- respostas do Eng. Rodrigo à D-391 (15/11/2026 20h32 UTC) -----------------------------------------------------------
def _folha_emitida_com(e, doc):
    from estructo.modelo import emissao as em
    f = em.Folha("Det. teste", formato="A1")
    f.status, f.revisao = em.EMITIDA, 0
    e.folhas.append(f)
    e.vistas_folha.append(em.VistaFolha(folha_id=f.id, documento_id=doc.id))
    return f


def test_grupo_dividido_apaga_o_detalhe_antigo_e_a_vista(modelo):
    import copy
    p, e = modelo
    docs, avisos = dtl.gerar(p, e, ("blocos",))
    b1 = next(d for d in docs if d.nome == "B1")
    grupo = copy.deepcopy(b1)
    grupo.nome = "B1=B3"                                                 # como se B1 e B3 fossem iguais antes
    antes = [grupo] + [d for d in docs if d.nome not in ("B1", "B3")]
    cm.aplicar(e, dtl.detalhar(p, e, ("blocos",), docs=antes, avisos=avisos).diferenca)
    grupo = next(d for d in e.documentos if d.nome == "B1=B3")
    _folha_emitida_com(e, grupo)
    r = dtl.detalhar(p, e, tipos=("blocos",))                            # agora B1 e B3 saem cada um no seu
    assert r.divididos == ["B1=B3"] and "B1=B3" not in r.sem_elemento
    assert {"B1", "B3"} <= set(r.novos)
    cm.aplicar(e, r.diferenca)
    assert all(d.id != grupo.id for d in e.documentos)
    assert all(v.documento_id != grupo.id for v in e.vistas_folha)
    cm.reverter(e, r.diferenca)                                          # o desfazer devolve o detalhe e a vista
    assert any(d.id == grupo.id for d in e.documentos) and any(v.documento_id == grupo.id for v in e.vistas_folha)


def test_refeito_em_folha_emitida_vai_para_confirmacao(modelo):
    from estructo.modelo import emissao as em
    p, e = modelo
    cm.aplicar(e, dtl.detalhar(p, e, tipos=("blocos",)).diferenca)
    b2 = next(d for d in e.documentos if d.nome == "B2")
    folha = _folha_emitida_com(e, b2)
    pav = next(x for x in e.pavimentos if getattr(x, "blocos", None))
    bloco = next(x for x in pav.blocos if x.nome == "B2")
    cm.aplicar(e, cm.alterar(e, bloco.id, altura=bloco.altura + 0.30))
    r = dtl.detalhar(p, e, tipos=("blocos",))
    assert r.refeitos_emitidos == {b2.id: "B2"} and "B2" in r.refeitos
    # recusado: fica como está, marcado
    recusado = dtl.sem_refazer(r, [b2.id])
    assert "B2" in recusado.desatualizados and "B2" not in recusado.refeitos
    antes = [o.id for o in b2.objetos]
    cm.aplicar(e, recusado.diferenca)
    assert [o.id for o in b2.objetos] == antes and b2.desatualizado and folha.status == em.EMITIDA
    cm.reverter(e, recusado.diferenca)
    assert not b2.desatualizado


def test_refazer_pelo_calculo_descarta_a_edicao(modelo):
    p, e = modelo
    cm.aplicar(e, dtl.detalhar(p, e, tipos=("blocos",)).diferenca)
    b2 = next(d for d in e.documentos if d.nome == "B2")
    cm.aplicar(e, vf.alterar_detalhe(e, b2.id, objetos=b2.objetos[:-1]))
    pav = next(x for x in e.pavimentos if getattr(x, "blocos", None))
    bloco = next(x for x in pav.blocos if x.nome == "B2")
    cm.aplicar(e, cm.alterar(e, bloco.id, altura=bloco.altura + 0.30))
    cm.aplicar(e, dtl.detalhar(p, e, tipos=("blocos",)).diferenca)
    assert b2.desatualizado and b2.verificacao == vf.EDITADA
    dif = dtl.refazer_pelo_calculo(p, e, b2.id)
    cm.aplicar(e, dif)
    assert b2.verificacao == vf.GERADA and not b2.desatualizado
    assert dtl.detalhar(p, e, tipos=("blocos",)).diferenca.vazia             # igual ao cálculo de agora
    with pytest.raises(cm.ComandoRecusado):
        from estructo.desenho import documento as dd
        solto = dd.DocumentoDesenho(nome="à mão")
        e.documentos.append(solto)
        dtl.refazer_pelo_calculo(p, e, solto.id)


def test_janela_confirma_refazer_em_folha_emitida_e_menu_refazer(janela, modelo):
    from estructo.modelo import emissao as em
    p, e = modelo
    janela.definir_projeto(p)
    janela.detalhar_elementos(("blocos",))
    b2 = next(d for d in e.documentos if d.nome == "B2")
    folha = _folha_emitida_com(e, b2)
    pav = next(x for x in e.pavimentos if getattr(x, "blocos", None))
    bloco = next(x for x in pav.blocos if x.nome == "B2")
    janela._executar_dominio(cm.alterar(e, bloco.id, altura=bloco.altura + 0.30))
    status_antes = folha.status            # a invalidação do modelo já pode ter marcado a folha (H.4b)
    folha.status = em.EMITIDA              # aqui conta só o que o Detalhar faz
    objetos_antes = [o.id for o in b2.objetos]
    perguntas = []
    janela.confirmar_detalhar = lambda texto: perguntas.append(texto) or False      # recusa
    r = janela.detalhar_elementos(("blocos",))
    assert perguntas and "B2" in perguntas[0] and "B2" in r.desatualizados and b2.desatualizado
    assert [o.id for o in b2.objetos] == objetos_antes and folha.status == em.EMITIDA and status_antes
    janela.confirmar_detalhar = lambda texto: True                                  # aceita: refaz e a folha
    r = janela.detalhar_elementos(("blocos",))                                      # passa a «Atualizar»
    assert "B2" in r.refeitos and not b2.desatualizado and folha.status == em.ATUALIZAR
    # editado à mão: o menu da pasta oferece «Refazer pelo cálculo», que volta ao cálculo («Gerada»)
    janela._executar_dominio(vf.alterar_detalhe(e, b2.id, objetos=b2.objetos[:-1]))
    janela.selecionar_na_arvore(("pasta_edificio", e.id, "fundacoes"))
    item = next(i for i in _itens(janela.itens.lista) if i.text(0).startswith("B2"))
    assert "Refazer pelo cálculo" in dict(janela.itens.acoes_do_item(item))
    janela.confirmar_detalhar = lambda texto: perguntas.append(texto) or True
    assert janela.refazer_detalhe_pelo_calculo(b2.id)
    assert "se perde" in perguntas[-1] and "folha emitida" in perguntas[-1]
    assert b2.verificacao == vf.GERADA and not b2.desatualizado
    janela.pilha_desfazer.undo()
    assert b2.verificacao == vf.EDITADA
