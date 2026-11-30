"""Item 2 da fila de otimização (revisão de 23/11/2026, aprovado pelo Eng. Rodrigo): a recusa de um comando só refaz a
conferência interna dos documentos de desenho quando o comando mexe em documento.

Oráculo: a regra de recusa não muda (um comando é recusado se e só se cria erro grave novo). A conferência de um
documento (`desenho.documento.validar`) só lê o próprio documento, então com o comando fora dos documentos ela dá o
mesmo resultado antes e depois e não pode mudar a recusa. Os testes contam as chamadas a essa conferência e conferem
a recusa nos dois casos.
"""
import pytest

from estructo.desenho import documento as dd
from estructo.desenho.detalhes_tipicos import Primitiva
from estructo.modelo import ERRO, Obra, Projeto, adicionar_edificio, validar
from estructo.modelo import comandos as cmd
from tests.test_elementos_fisicos import _modelo, _pav


def _doc(nome, nivel_do_objeto=9):
    doc = dd.DocumentoDesenho(nome=nome, niveis=[dd.NivelDesenho(9, "Geral")])
    doc.objetos = [dd.ObjetoDesenho(nivel_do_objeto, Primitiva("Linha", [(0.0, 0.0), (1.0, 0.0)]), id="L")]
    return doc


@pytest.fixture
def ctx(monkeypatch):
    proj = Projeto(obra=Obra("Obra", autores=["A"]))
    e = adicionar_edificio(proj, _modelo())
    e.documentos.append(_doc("D1"))
    e.documentos.append(_doc("D2"))
    chamadas = []
    original = dd.validar

    def contar(doc, *a, **k):
        chamadas.append(doc.nome)
        return original(doc, *a, **k)
    monkeypatch.setattr(dd, "validar", contar)
    return proj, e, cmd.Historico(proj), chamadas


def test_documento_invalido_e_mesmo_acusado_na_validacao_completa():
    assert dd.validar(_doc("ok")) == []
    assert dd.validar(_doc("ruim", nivel_do_objeto=77)) != []      # objeto num nível que não existe


def test_comando_do_modelo_nao_confere_os_documentos(ctx):
    proj, e, h, chamadas = ctx
    viga = _pav(e, "Tipo").vigas[0]
    h.executar(cmd.alterar(e, viga.id, nome="V99"))
    assert chamadas == []                                   # nenhum documento conferido na recusa
    h.desfazer()
    h.refazer()
    assert chamadas == []
    validar(proj)                                           # a validação completa continua conferindo os dois
    assert sorted(chamadas) == ["D1", "D2"]


def test_comando_em_documento_confere_e_recusa_documento_invalido(ctx):
    proj, e, h, chamadas = ctx
    ruim = _doc("D3", nivel_do_objeto=77)
    with pytest.raises(cmd.ComandoRecusado):
        h.executar(cmd.criar(e, ruim))
    assert "D3" in chamadas and ruim not in e.documentos     # recusado e desfeito
    chamadas.clear()
    h.executar(cmd.criar(e, _doc("D4")))
    assert {"D1", "D2", "D4"} <= set(chamadas)


def test_documento_ja_invalido_nao_trava_o_modelo(ctx):
    """Com um documento já inválido no projeto (arquivo antigo), comandos do modelo seguem aceitos como antes: o erro
    do documento existia antes e depois e nunca foi motivo de recusa."""
    proj, e, h, _ = ctx
    e.documentos.append(_doc("D5", nivel_do_objeto=77))
    assert any(p.severidade == ERRO and "D5" in p.mensagem for p in validar(proj))
    viga = _pav(e, "Tipo").vigas[0]
    h.executar(cmd.alterar(e, viga.id, nome="V98"))
    assert viga.nome == "V98"
