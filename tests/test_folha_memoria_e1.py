"""E1 (11/12/2026): a memória das contas da folha (`folha.memoria`) não muda nenhum resultado.

Oráculo: a mesma conta feita fora da memória (o caminho de antes, sem nada guardado). Documento de 2 × 1 m a 1:50 =
40 × 20 mm de papel; a caixa no papel da vista em (35, 554) vai a (75, 574)."""
from __future__ import annotations

import pytest

from estructo.desenho import documento as dd
from estructo.desenho import folha as fl
from estructo.desenho import detalhes_tipicos as dt
from estructo.modelo import comandos as cm
from tests.test_folha_p7a import _doc
from tests.test_folha_p7c import _montar


def _com_tres():
    projeto, ed, folha, hist, s1, executar = _montar()
    hist.executar(fl.inserir_vista(ed, folha.id, s1.id, posicao=(35.0, 554.0)))
    for nome, pos in (("S2", (60.0, 560.0)), ("S3", (300.0, 300.0))):     # S2 cruza a S1
        d = _doc(nome)
        hist.executar(fl.documento_no_projeto(ed, d))
        hist.executar(fl.inserir_vista(ed, folha.id, d.id, posicao=pos))
    return projeto, ed, folha, hist


def test_mesmos_resultados_com_e_sem_memoria():
    projeto, ed, folha, hist = _com_tres()
    docs = {d.id: d for d in ed.documentos}
    sem = ([fl.caixa_no_papel(v, docs[v.documento_id]) for v in ed.vistas_folha],
           fl._referencia(docs[ed.vistas_folha[0].documento_id]))
    assert sem[0][0] == pytest.approx((35.0, 554.0, 75.0, 574.0))
    conflitos, em_conflito, problemas = (fl.conflitos_da_folha(ed, folha), fl.vistas_em_conflito(ed, folha),
                                         fl.problemas_da_folha(ed, folha))
    assert conflitos and len(em_conflito) == 2
    with fl.memoria():
        for _ in range(2):                                   # a segunda vez vem da memória
            assert [fl.caixa_no_papel(v, docs[v.documento_id]) for v in ed.vistas_folha] == sem[0]
            assert fl._referencia(docs[ed.vistas_folha[0].documento_id]) == sem[1]
            assert fl.conflitos_da_folha(ed, folha) == conflitos
            assert fl.vistas_em_conflito(ed, folha) == em_conflito
            assert fl.problemas_da_folha(ed, folha) == problemas
        assert fl._guardado()
    assert fl._guardado() is None                           # fora do contexto nada fica guardado


def test_mudanca_no_meio_da_memoria_nao_usa_o_guardado():
    """Dentro da memória, a S2 movida para longe (comando: `comandos.aplicar` esquece) e o documento S3 trocado por
    um de 4 × 2 m (lista de objetos nova): as contas seguem iguais às feitas sem memória."""
    projeto, ed, folha, hist = _com_tres()
    with fl.memoria():
        assert len(fl.vistas_em_conflito(ed, folha)) == 2
        v2 = ed.vistas_folha[1]
        hist.executar(fl.mover_vista(ed, v2.id, 300.0, -200.0))
        assert fl.vistas_em_conflito(ed, folha) == set()
        s3 = next(d for d in ed.documentos if d.nome == "S3")
        v3 = next(v for v in ed.vistas_folha if v.documento_id == s3.id)
        antes = fl.caixa_no_papel(v3, s3)
        s3.objetos = [dd.ObjetoDesenho(primitiva=dt.Primitiva("Linha", [(0.0, 0.0), (4.0, 2.0)]))]
        depois = fl.caixa_no_papel(v3, s3)
    assert depois != antes and depois == fl.caixa_no_papel(v3, s3)
    assert fl.vistas_em_conflito(ed, folha) == set()


def test_aplicar_esquece():
    projeto, ed, folha, hist = _com_tres()
    with fl.memoria():
        fl.conflitos_da_folha(ed, folha)
        assert fl._guardado()
        cm.aplicar(ed, cm.Diferenca("nada", ed.id))
        assert fl._guardado() == {}
