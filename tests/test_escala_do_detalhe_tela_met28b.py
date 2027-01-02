"""MET.28b na tela: a caixa «Escala da vista» da folha e a caixa «Escala» do editor refazem o detalhe metálico na escala nova."""
from __future__ import annotations

import pytest

pytest.importorskip("PySide6")

from estructo.aplicacoes import metalica_escala as ms
from estructo.desenho import comandos_documento as cd
from estructo.desenho import etapas_detalhamento as etapas
from estructo.desenho import gerar_folhas as gf
from estructo.desenho import verificacao as vf
from estructo.modelo import comandos as cm
from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto
from tests.test_peca_pre_moldada_tela_pre4 import _janela_com
from tools.bench.capturar_met21b import galpao


@pytest.fixture
def tela(qtbot):
    p, e = galpao()
    cm.aplicar(e, etapas.estrutura_metalica(p, e).diferenca)
    r = gf.gerar(e, ["metalicas"], criterios=p.criterios_pranchas)
    e.folhas += r.novas
    cm.aplicar(e, r.diferenca)
    j = _janela_com(qtbot, p)
    return j, j.projeto.edificios[0]


def _doc(e, nome="Detalhe 01"):
    return next(d for d in e.documentos if d.nome == nome)


def _vista(e, nome="Detalhe 01"):
    return next(v for v in e.vistas_folha if v.documento_id == _doc(e, nome).id)


def _alturas(d):
    return sorted(o.anotacao.altura_texto for o in d.objetos if o.anotacao is not None)


def test_na_folha_a_troca_refaz_o_desenho_e_desfaz_de_uma_vez(tela):
    j, e = tela
    aba = j.abrir_folha(e.id, _vista(e).folha_id)
    antes = _alturas(_doc(e))
    aba.vista.selecionar_vista(_vista(e).id)
    assert aba.trocar_escala("5")
    assert (_doc(e).escala, _vista(e).escala, _doc(e).verificacao) == (5, 5, vf.GERADA) and _alturas(_doc(e)) == antes
    j.desfazer_modelo()
    assert (_doc(e).escala, _vista(e).escala) == (10, 10) and ms.ESCOLHIDA not in _doc(e).aplicacao


def test_escala_fora_do_limite_nao_muda_nada(tela):
    j, e = tela
    aba = j.abrir_folha(e.id, _vista(e).folha_id)
    aba.vista.selecionar_vista(_vista(e).id)
    assert not aba.trocar_escala("1500")
    assert _vista(e).escala == 10 and "1:1000" in j.statusBar().currentMessage()


def test_na_folha_o_verificado_pergunta_antes(tela, monkeypatch):
    j, e = tela
    _doc(e).verificacao = vf.VERIFICADA
    aba = j.abrir_folha(e.id, _vista(e).folha_id)
    aba.vista.selecionar_vista(_vista(e).id)
    monkeypatch.setattr(j, "_confirmar_reedicao", lambda *_: False)
    assert not aba.trocar_escala("5") and (_doc(e).escala, _doc(e).verificacao) == (10, vf.VERIFICADA)
    monkeypatch.setattr(j, "_confirmar_reedicao", lambda *_: True)
    assert aba.trocar_escala("5") and (_doc(e).escala, _doc(e).verificacao) == (5, vf.NECESSITA)


def _no_editor(monkeypatch, j, e, fazer):
    """Abre o editor do «Detalhe 01», faz e grava com OK."""
    def exec_(janela):
        fazer(janela)
        return 1
    monkeypatch.setattr(JanelaDocumentoProjeto, "exec", exec_)
    monkeypatch.setattr(j, "_confirmar_reedicao", lambda *_: True)
    j.abrir_documento_do_projeto(e, _doc(e).id)


def test_no_editor_a_escala_refaz_e_o_detalhe_continua_gerado(tela, monkeypatch):
    j, e = tela

    def fazer(janela):
        assert janela.trocar_escala(5) and janela.trocar_escala(20)
        assert janela.vista.desfazer() and janela.vista.doc.escala == 5
    _no_editor(monkeypatch, j, e, fazer)
    assert (_doc(e).escala, _vista(e).escala, _doc(e).verificacao) == (5, 5, vf.GERADA)
    assert not etapas.estrutura_metalica(j.projeto, e).diferenca.alterados


def test_no_editor_desfazer_a_escala_nao_grava(tela, monkeypatch):
    j, e = tela

    def fazer(janela):
        assert janela.trocar_escala(5) and janela.vista.desfazer() and not janela.alterado()
    _no_editor(monkeypatch, j, e, fazer)
    assert _doc(e).escala == 10 and _doc(e).verificacao == vf.GERADA


def test_no_editor_com_edicao_a_escala_nao_perde_a_edicao(tela, monkeypatch):
    j, e = tela
    fora = []

    def fazer(janela):
        o = next(o for o in janela.vista.doc.objetos if o.anotacao is not None and o.anotacao.texto.startswith("PILAR"))
        fora.append(o.id)
        janela.vista.selecionar([o.id])
        assert janela.vista.comando(cd.apagar) and janela.trocar_escala(5)
    _no_editor(monkeypatch, j, e, fazer)
    d = _doc(e)
    assert d.escala == 5 == _vista(e).escala and d.verificacao == vf.EDITADA and fora[0] not in {o.id for o in d.objetos}
    assert any(o.anotacao is not None and o.anotacao.texto == "Escala: 1/5" for o in d.objetos)
    assert d.aplicacao[ms.ESCOLHIDA] == 5


def test_salvar_e_verificar_ajusta_a_folha_numa_acao_so(tela, monkeypatch):
    from estructo.desenho import folha as fl
    j, e = tela
    # só o primeiro detalhe (a base vai com a locação, AS.2z4): em quatro quadrantes (AS.2z) os outros enchem a folha, e com ela cheia a folha avisa, como em
    # `test_escala_do_detalhe_met28b.py`
    outros = {d.id for d in e.documentos if d.nome.startswith("Detalhe ") and d.nome != "Detalhe 01"}
    e.vistas_folha[:] = [v for v in e.vistas_folha if v.documento_id not in outros]
    assert {"Quadro de nós"} >= {d.nome for d in e.documentos for v in e.vistas_folha
                           if v.documento_id == d.id and v.folha_id == _vista(e).folha_id} - {"Detalhe 01"}

    def fazer(janela):
        assert janela.trocar_escala(5)
        janela.verificar_pedido = True
    _no_editor(monkeypatch, j, e, fazer)
    assert (_doc(e).escala, _vista(e).escala, _doc(e).verificacao) == (5, 5, vf.VERIFICADA)
    folha = next(f for f in e.folhas if f.id == _vista(e).folha_id)
    assert not fl.conflitos_da_folha(e, folha, j.projeto.criterios_pranchas)
    j.desfazer_modelo()
    assert (_doc(e).escala, _vista(e).escala, _doc(e).verificacao) == (10, 10, vf.GERADA)


def test_no_editor_escala_edicao_e_outra_escala_guarda_a_ultima(tela, monkeypatch):
    j, e = tela

    def fazer(janela):
        assert janela.trocar_escala(5) and janela.vista.comando(cd.apagar_um) and janela.trocar_escala(20)
    monkeypatch.setattr(cd, "apagar_um", lambda doc, _ids: cd.apagar(doc, [doc.objetos[-1].id]), raising=False)
    _no_editor(monkeypatch, j, e, fazer)
    assert (_doc(e).escala, _vista(e).escala, _doc(e).aplicacao[ms.ESCOLHIDA]) == (20, 20, 20)


def test_todo_desenho_metalico_abre_no_editor_de_pecas_metalicas(tela, monkeypatch):
    """Eng. Rodrigo, 25/12/2026: «Essas ferramentas são voltadas para concreto armado e não metálica»."""
    from estructo_ui.folha.editor_metalica import JanelaDesenhoMetalica
    j, e = tela
    abertas = []
    monkeypatch.setattr(JanelaDocumentoProjeto, "exec", lambda janela: abertas.append(janela) or 0)
    docs = [d for d in e.documentos if d.tipo == ms.TIPO]
    for d in docs:
        j.abrir_documento_do_projeto(e, d.id)
    assert len(abertas) == len(docs) > 10
    for janela in abertas:
        assert type(janela) is JanelaDesenhoMetalica and janela.botao_3d.isHidden()
        assert "editor.solda" in janela.ribbon.botoes and "editor.estribo" not in janela.ribbon.botoes


def test_cotar_no_editor_nao_prende_a_escala(tela, monkeypatch):
    j, e = tela

    def fazer(janela):
        assert janela.trocar_escala(5) and "escala 1:5" in janela.estado.text()
        janela.vista.selecionar([janela.vista.doc.objetos[-1].id])
        assert janela.vista.comando(cd.apagar) and janela.trocar_escala(10)
    _no_editor(monkeypatch, j, e, fazer)
    assert _doc(e).escala == 10 and _doc(e).verificacao == vf.EDITADA and ms.ESCOLHIDA not in _doc(e).aplicacao
