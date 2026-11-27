"""P.7e: montagem automática das folhas pelos critérios de pranchas (ordenação, empacotamento, caderno).

Oráculo à mão, folha A1 de armação (moldura 25…831 × 10…584 mm; carimbo 651…831 × 10…130; espaçamento 20 mm entre
vistas; afastamento de 10 mm da moldura, pedido de 14/11/2026). Pedido de 15/11/2026 01h34 Cuiabá: na armação as
notas ficam só 60 mm acima do carimbo (651…831 × 130…190, D-346), sem corte nem detalhes típicos, e os detalhes vão em
linhas alinhadas pelo topo, em ordem crescente da esquerda para a direita e de cima para baixo:
- documento 2 × 1 m a 1:50 = 40 × 20 mm. O primeiro entra no alto à esquerda, (25 + 10, 584 − 10 − 20) = (35, 554).
  O segundo, na mesma linha, precisa de x ≥ 35 + 40 + 20 = 95: (95, 554); o terceiro (155, 554).
- documento 30 × 20 m a 1:50 = 600 × 400 mm: entra em (35, 574 − 400) = (35, 174). Um segundo igual não cabe na mesma
  folha (sobram 821 − 635 − 20 = 166 mm de largura e 174 − 20 − 10 = 144 mm de altura).
- o pequeno 40 × 20 depois do grande vai para a mesma linha (topo 574), à direita: x = 635 + 20 = 655, (655, 554),
  longe das notas (topo 190).
Folha A3 do caderno (moldura 25…410 × 10…287; carimbo 230…410 × 10…130; notas 230…410 × 130…287; corte
140…230 × 10…160; detalhes típicos 25…140 × 10…110): documento 15 × 8 m a 1:50 = 300 × 160 mm não cabe (largura
útil 205 mm); a 1:75 = 200 × 106,67 mm cabe em (25, 287 − 106,67) = (25, 180,33), sem o afastamento da moldura.
"""
from __future__ import annotations

import pytest

from estructo.desenho import folha as fl
from estructo.desenho import montagem as mt
from estructo.modelo.emissao import Folha
from estructo.modelo.pranchas import ORDENACOES, CriteriosPranchas
from tests.test_folha_p7a import _doc, _projeto


def _com_docs(*docs, folhas=1, formato="A1"):
    projeto, ed, folha, hist = _projeto()
    folha.formato = formato
    for k in range(1, folhas):
        ed.folhas.append(Folha(f"Folha {k + 1}", "Armação de fundações", formato))
    for d in docs:
        hist.executar(fl.documento_no_projeto(ed, d))
    return projeto, ed, hist


def _posicoes(ed):
    docs = {d.id: d.nome for d in ed.documentos}
    folhas = {f.id: k for k, f in enumerate(ed.folhas)}
    return {docs[v.documento_id]: (folhas[v.folha_id], v.posicao, v.escala) for v in ed.vistas_folha}


def test_sequencia_numerica_natural():
    _, ed, hist = _com_docs(_doc("S10"), _doc("S2"), _doc("S1"))
    r = mt.montar(ed, [ed.folhas[0].id])
    assert r.nao_couberam == [] and ed.vistas_folha == []          # planejar não mexe no edifício
    hist.executar(r.diferenca)
    p = _posicoes(ed)
    assert p["S1"][1] == pytest.approx((35.0, 554.0))
    assert p["S2"][1] == pytest.approx((95.0, 554.0))
    assert p["S10"][1] == pytest.approx((155.0, 554.0))
    hist.desfazer()                                                 # um Ctrl+Z desfaz a montagem toda
    assert ed.vistas_folha == []


def test_sequencia_passa_para_a_folha_seguinte_e_otimizar_aproveita():
    docs = (_doc("S1", 30.0, 20.0), _doc("S2", 30.0, 20.0), _doc("S3"))
    _, ed, hist = _com_docs(*docs, folhas=2)
    ids = [f.id for f in ed.folhas]
    hist.executar(mt.montar(ed, ids).diferenca)
    p = _posicoes(ed)
    assert p["S1"][:2] == (0, pytest.approx((35.0, 174.0)))
    assert p["S2"][:2] == (1, pytest.approx((35.0, 174.0)))
    assert p["S3"][:2] == (1, pytest.approx((655.0, 554.0)))      # a sequência não volta para a folha 1
    hist.desfazer()
    c = CriteriosPranchas(ordenacao=ORDENACOES[1])
    hist.executar(mt.montar(ed, ids, criterios=c).diferenca)
    p = _posicoes(ed)
    assert p["S3"][:2] == (0, pytest.approx((655.0, 554.0)))      # o menor preenche a folha 1


def test_nao_couberam_e_vistas_existentes_ficam():
    docs = (_doc("S1", 30.0, 20.0), _doc("S2", 30.0, 20.0), _doc("S3"))
    _, ed, hist = _com_docs(*docs)
    s3 = ed.documentos[2]
    hist.executar(fl.inserir_vista(ed, ed.folhas[0].id, s3.id, posicao=(25.0, 120.0)))
    antes = ed.vistas_folha[0].posicao
    r = mt.montar(ed, [ed.folhas[0].id])
    assert r.nao_couberam == [ed.documentos[1].id]   # S3 já está numa folha, não entra de novo
    hist.executar(r.diferenca)
    assert ed.vistas_folha[0].posicao == antes and len(ed.vistas_folha) == 2


def test_caderno_reduz_a_escala_so_quando_permitido():
    _, ed, hist = _com_docs(_doc("S1", 15.0, 8.0), formato="A3")
    ids = [ed.folhas[0].id]
    assert mt.montar(ed, ids, criterios=CriteriosPranchas(caderno=True)).nao_couberam == [ed.documentos[0].id]
    # sem o afastamento da moldura: o teste é da redução de escala, com a área útil do A3 justa para 1:75
    c = CriteriosPranchas(caderno=True, permitir_reducao_escala=True, afastamento_moldura=0.0)
    r = mt.montar(ed, ids, criterios=c)
    hist.executar(r.diferenca)
    v = ed.vistas_folha[0]
    assert (v.escala, v.nome) == (75, "S1 1:75") and v.posicao == pytest.approx((25.0, 287.0 - 160.0 / 1.5))
    assert r.reduzidos == {ed.documentos[0].id: (50, 75)}


def test_formato_das_folhas_novas():
    assert mt.formato_das_folhas(CriteriosPranchas()) == "A1"
    assert mt.formato_das_folhas(CriteriosPranchas(caderno=True, formato_caderno="A3")) == "A3"
