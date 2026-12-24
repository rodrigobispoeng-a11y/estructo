"""N.4e (D-105): objetos paramétricos guardados dentro do projeto.

Oráculo: a definição guardada é a mesma que entrou, e a mesa de fábrica inserida dela tem o volume à mão do N.4b
(tampo 1,2 × 0,8 × 0,04 + 4 pernas 0,05 × 0,05 × 0,71 = 0,0384 + 0,0071 = 0,0455 m³)."""
from __future__ import annotations

import json

import pytest

from estructo.geometria import volumetria as gv
from estructo.modelo import Obra, Projeto
from estructo.modelo import biblioteca_parametrica as bp
from estructo.modelo import parametricos as pm
from estructo.modelo.arquivo import abrir, salvar            # o formato que a tela grava
from estructo.modelo.arquivo_provisorio import ArquivoInvalido, de_dicionario, para_dicionario
from estructo_ui import volumetria_editor as ve
from estructo_ui import volumetria_parametricos as vp


@pytest.fixture
def janela(qtbot, tmp_path):
    projeto = Projeto(obra=Obra("X"))
    j = vp.JanelaParametricos(tmp_path / vp.NOME_ARQUIVO, projeto=projeto, executar=lambda c: c.redo())
    qtbot.addWidget(j)
    return j, projeto


def test_guardar_no_projeto_grava_abre_e_insere(janela, tmp_path):
    j, projeto = janela
    assert j.selecionar("Mesa", vp.ORIGEM_EXEMPLO) and j.botao_projeto.isEnabled()
    assert j.copiar_para(vp.ORIGEM_PROJETO)
    assert j._origem_atual() == vp.ORIGEM_PROJETO and not j.botao_projeto.isEnabled()
    assert j.arvore.topLevelItem(0).text(0) == "Neste projeto"
    salvar(projeto, tmp_path / "p.estr")
    lido = abrir(tmp_path / "p.estr")
    mesa = bp.procurar(bp.do_projeto(lido), "Mesa")
    assert mesa == bp.procurar(bp.exemplos(), "Mesa")
    assert sum(gv.volume(o) for o in pm.instanciar(mesa)) == pytest.approx(0.0455)
    assert [i.categoria for i in bp.do_projeto(lido).itens] == ["Mobiliário"]


def test_repetir_nao_duplica_e_o_diferente_ganha_sufixo(janela, monkeypatch):
    j, projeto = janela
    for _ in range(2):
        j.selecionar("Mesa", vp.ORIGEM_EXEMPLO)
        assert j.copiar_para(vp.ORIGEM_PROJETO)
    assert len(projeto.objetos_parametricos) == 1
    # editar o do projeto troca no lugar, sem mexer no escritório
    outra = pm.de_json(json.loads(json.dumps(pm.para_json(j.definicao_atual()))))
    outra.descricao = "alterada"
    monkeypatch.setattr(ve, "editar", lambda *a: (outra, "Gerais"))
    assert j.editar() and len(projeto.objetos_parametricos) == 1 and not j.escritorio.itens
    assert projeto.objetos_parametricos[0]["definicao"]["descricao"] == "alterada"
    j.selecionar("Mesa", vp.ORIGEM_EXEMPLO)
    assert j.copiar_para(vp.ORIGEM_PROJETO)
    assert [i.definicao.nome for i in bp.do_projeto(projeto).itens] == ["Mesa", "Mesa (2)"]


def test_levar_ao_escritorio_e_apagar_do_projeto(janela):
    j, projeto = janela
    j.selecionar("Guarda-corpo", vp.ORIGEM_EXEMPLO)
    assert not j.botao_escritorio.isEnabled()
    j.copiar_para(vp.ORIGEM_PROJETO)
    assert j.botao_escritorio.isEnabled() and j.copiar_para(vp.ORIGEM_ESCRITORIO)
    assert [i.definicao.nome for i in bp.abrir(j.caminho).itens] == ["Guarda-corpo"]
    assert j.selecionar("Guarda-corpo", vp.ORIGEM_PROJETO) and j.apagar(confirmar=False)
    assert projeto.objetos_parametricos == [] and len(bp.abrir(j.caminho).itens) == 1


def test_desfazer_do_comando():
    projeto = Projeto(obra=Obra("X"))
    c = vp.SubstituirObjetosDoProjeto(projeto, bp.dados_dos_itens(bp.exemplos()))
    c.redo()
    assert len(projeto.objetos_parametricos) == len(bp.exemplos().itens) and projeto.revisao == 1
    c.undo()
    assert projeto.objetos_parametricos == []


def test_licenca_de_leitura_nao_guarda(qtbot, tmp_path, monkeypatch):
    avisos = []
    monkeypatch.setattr(vp.QMessageBox, "warning", lambda *a: avisos.append(a[2]))
    j = vp.JanelaParametricos(tmp_path / vp.NOME_ARQUIVO, projeto=Projeto(obra=Obra("X")), executar=lambda c: None)
    qtbot.addWidget(j)
    j.selecionar("Mesa")
    assert not j.copiar_para(vp.ORIGEM_PROJETO) and "só de leitura" in avisos[0]
    assert not j.do_projeto.itens


def test_novo_no_titulo_do_projeto_cria_nele(janela, monkeypatch):
    j, projeto = janela
    j.arvore.setCurrentItem(j.arvore.topLevelItem(0))                      # «Neste projeto», ainda vazio
    assert j.definicao_atual() is None and not j.botoes_edicao["Apagar"].isEnabled()
    monkeypatch.setattr(ve, "editar", lambda *a: (bp.procurar(bp.exemplos(), "Mesa"), "Gerais"))
    assert j.novo() and len(projeto.objetos_parametricos) == 1 and not j.caminho.exists()


def test_guardar_nao_refaz_o_portico():
    from estructo.execucao_global import chave_do_portico
    from estructo.memoria_global import conteudo_do_modelo
    from tests.test_elementos_fisicos import _modelo
    projeto, e = Projeto(obra=Obra("X")), _modelo()
    projeto.edificios.append(e)
    antes = chave_do_portico(projeto, e), conteudo_do_modelo(projeto, e)
    projeto.objetos_parametricos = bp.dados_dos_itens(bp.exemplos())
    assert None not in antes and (chave_do_portico(projeto, e), conteudo_do_modelo(projeto, e)) == antes


def test_arquivo_antigo_e_objeto_ruim(qtbot, tmp_path):
    dados = json.loads(json.dumps(para_dicionario(Projeto(obra=Obra("X")))))
    del dados["projeto"]["objetos_parametricos"]
    assert de_dicionario(dados).objetos_parametricos == []                 # projeto de antes abre sem objetos
    dados["projeto"]["objetos_parametricos"] = "x"
    with pytest.raises(ArquivoInvalido, match="objetos_parametricos"):
        de_dicionario(dados)
    dados["projeto"]["objetos_parametricos"] = [{"categoria": "Gerais"}]   # o projeto abre; a janela avisa e não troca
    projeto = de_dicionario(dados)
    j = vp.JanelaParametricos(tmp_path / vp.NOME_ARQUIVO, projeto=projeto, executar=lambda c: c.redo())
    qtbot.addWidget(j)
    assert "projeto não abriram" in j.aviso.text() and not j.botao_projeto.isEnabled()
    assert not j.copiar_para(vp.ORIGEM_PROJETO) and projeto.objetos_parametricos == [{"categoria": "Gerais"}]


def test_a_ia_lista_e_insere(tmp_path):
    from estructo.mcp import sessao as ss
    from estructo.modelo import adicionar_edificio
    from estructo.modelo.comandos import Historico
    from tests.test_elementos_fisicos import _modelo, _pav
    from tests.test_mcp_m2c import _executar
    projeto, e = Projeto(obra=Obra("X")), _modelo()
    adicionar_edificio(projeto, e)
    mesa = bp.BibliotecaParametrica()
    bp.adicionar(mesa, bp.procurar(bp.exemplos(), "Mesa"), "Mobiliário")
    projeto.objetos_parametricos = bp.dados_dos_itens(mesa)
    sessao = ss.Sessao(projeto, nivel=ss.NIVEL_EXECUCAO, historico=Historico(projeto))
    lista = _executar(sessao, "listar_objetos_parametricos", {})["itens"]
    assert [(x["nome"], x["origem"]) for x in lista][:2] == [("Mesa", "projeto"), ("Mesa", "exemplo")]
    assert len(lista) == 1 + len(bp.exemplos().itens)
    tipo = _pav(e, "Tipo")
    _executar(sessao, "inserir_parametrico", {"pavimento_id": tipo.id, "definicao": lista[0]["definicao"],
                                              "ponto": [1.0, 1.0]})
    assert sum(gv.volume(o) for o in tipo.volumetria) == pytest.approx(0.0455)


def test_pela_janela_principal(qtbot, monkeypatch, tmp_path):
    from tests.test_cortes_edicao import _janela
    janela, _planta, _ed, _tipo = _janela(qtbot)
    monkeypatch.setattr(vp, "caminho_da_biblioteca", lambda _p: tmp_path / vp.NOME_ARQUIVO)
    def usar(dialogo):
        dialogo.selecionar("Mesa")
        dialogo.copiar_para(vp.ORIGEM_PROJETO)
        dialogo.inserir()
    monkeypatch.setattr(vp.JanelaParametricos, "exec", usar)
    assert vp.perguntar_parametrico(janela) is not None
    assert janela.pilha_configuracoes.count() == 1                         # conta como projeto alterado
    assert [x["definicao"]["nome"] for x in janela.projeto.objetos_parametricos] == ["Mesa"]
