"""M.4c: a IA pede o «Refazer pelo cálculo» de um detalhe (D-391), pelo mesmo `detalhar.refazer_pelo_calculo` da tela.

Oráculo: o detalhe gerado pelo «Detalhar elementos» de partida (sem processar) é guardado; depois de «editado à mão»
(objetos apagados, verificação «Editada»), o refazer pela IA, com o modelo igual, tem que devolver o MESMO desenho,
«Gerada» e sem a marca. Detalhe de folha emitida a IA não refaz (D-871: a IA nunca muda o desenho de folha emitida).
"""
from __future__ import annotations

import copy

from test_andamento_global import _caso

from estructo.aplicacoes import detalhar as dt
from estructo.desenho import verificacao as vf
from estructo.mcp import sessao as ss
from estructo.mcp.servidor import criar_servidor
from estructo.modelo import comandos as cmd
from tests.test_mcp_m2a import _rodar


def _preparado():
    proj, ed = _caso()
    h = cmd.Historico(proj)
    sessao = ss.Sessao(proj, nivel=ss.NIVEL_EXECUCAO, historico=h, cliente="Claude")
    servidor = criar_servidor(sessao)
    (r, erro), = _rodar(servidor, ("detalhar_elementos", {"tipos": ["pilares"]}))
    assert not erro and r["resultado"] == ss.EXECUTADA
    doc = ed.documentos[0]
    original = copy.deepcopy(doc)
    doc.objetos, doc.verificacao = [], vf.EDITADA                      # «editado à mão»
    return proj, ed, h, servidor, doc, original


def test_refazer_volta_ao_desenho_do_calculo_e_desfaz():
    _proj, _ed, h, servidor, doc, original = _preparado()
    (r, erro), = _rodar(servidor, ("refazer_detalhe", {"documento_id": doc.id}))
    assert not erro and r["resultado"] == ss.EXECUTADA, r
    assert dt.mesmo_desenho(doc, original) and doc.objetos
    assert (doc.verificacao, doc.desatualizado) == (vf.GERADA, False)
    h.desfazer()
    assert (doc.objetos, doc.verificacao) == ([], vf.EDITADA)


def test_folha_emitida_e_id_desconhecido_recusados(monkeypatch):
    _proj, _ed, _h, servidor, doc, _original = _preparado()
    monkeypatch.setattr(vf, "folhas_emitidas_com", lambda edificio, doc_id: ["F1"])
    (r, erro), (r2, erro2) = _rodar(servidor, ("refazer_detalhe", {"documento_id": doc.id}),
                                    ("refazer_detalhe", {"documento_id": "nao-existe"}))
    assert not erro and r["resultado"] == ss.RECUSADA_VALIDACAO and "folha emitida" in r["motivo"]
    assert not erro2 and r2["resultado"] == ss.RECUSADA_VALIDACAO and "não existe" in r2["motivo"]
    assert (doc.objetos, doc.verificacao) == ([], vf.EDITADA)
