"""P.7p: fluxo completo de emissão (pedido do coordenador de 15/11/2026).

- A revisão guarda os elementos que mudaram (dos registros de alteração), para a nuvem.
- Na emissão de uma revisão R01 em diante, cada detalhe cujo elemento mudou ganha a nuvem de revisão em volta e o
  triângulo com o número da revisão (prática do TQS e das pranchas do escritório revisadas; hipótese D-351: só a
  nuvem da revisão atual, na camada NUVEM, cor 1). Na R00 não há nuvem.
- Cada emissão vai para uma pasta própria, «Emissão aaaa-mm-dd», com « (2)» na segunda do mesmo dia.
"""
from __future__ import annotations

import ezdxf
import pytest

from estructo.desenho import emitir as emt
from estructo.desenho import folha as fl
from estructo.desenho import saida_folha as sf
from estructo.modelo import Obra, Projeto
from estructo.modelo import emissao as em
from tests.test_prancha_blocos_p7n import _doc_com_ferro, _edificio_com


def _projeto():
    docs = [_doc_com_ferro("B1"), _doc_com_ferro("B2")]
    e, folha = _edificio_com(docs)
    em.salvar_folha(folha)
    return Projeto(obra=Obra("Obra"), edificios=[e]), e, folha


def test_revisao_guarda_os_elementos_alterados():
    f = em.Folha("F", "Armação de fundações")
    em.emitir(f, "01/11/2026")
    em.registrar_alteracao(f, em.DETALHAMENTO, "Bloco", "B2")
    em.registrar_alteracao(f, em.ANOTACAO, "", "")
    r = em.atualizar_detalhamento(f, "02/11/2026")
    assert r.elementos == ["B2"] and r.rotulo == "R01"
    em.emitir(f, "03/11/2026")
    assert f.revisoes[-1].elementos == ["B2"]
    em.registrar_alteracao(f, em.DETALHAMENTO, "Bloco", "B1")
    em.emitir(f, "04/11/2026")                       # direto, sem «atualizar»: a revisão nova também os guarda
    assert f.revisoes[-1].elementos == ["B1"] and f.revisoes[-1].rotulo == "R02"


def test_nuvem_so_no_detalhe_alterado():
    projeto, e, folha = _projeto()
    em.emitir(folha, "01/11/2026")
    assert sf.nuvens_da_revisao(e, folha) == []                  # R00: sem nuvem
    em.registrar_alteracao(folha, em.DETALHAMENTO, "Bloco", "B2")
    em.emitir(folha, "02/11/2026")
    (nuvem,) = sf.nuvens_da_revisao(e, folha)
    docs = {d.id: d for d in e.documentos}
    v2 = next(v for v in fl.vistas_da_folha(e, folha.id) if docs[v.documento_id].nome == "B2")
    caixa = fl.caixa_no_papel(v2, docs[v2.documento_id])
    assert nuvem.numero == 1
    assert nuvem.caixa[0] < caixa[0] and nuvem.caixa[1] < caixa[1] and nuvem.caixa[2] > caixa[2] \
        and nuvem.caixa[3] > caixa[3]


def test_nuvem_no_dxf(tmp_path):
    projeto, e, folha = _projeto()
    em.emitir(folha, "01/11/2026")
    em.registrar_alteracao(folha, em.DETALHAMENTO, "Bloco", "B1")
    em.emitir(folha, "02/11/2026")
    caminho = tmp_path / "f.dxf"
    sf.exportar_dxf(projeto, e, folha, caminho)
    msp = ezdxf.readfile(caminho).modelspace()
    nuvens = [x for x in msp.query("LWPOLYLINE[layer=='NUVEM']") if any(b != 0 for *_, b in x.get_points("xyb"))]
    assert len(nuvens) == 1 and nuvens[0].closed
    assert "1" in [t.dxf.text for t in msp.query("TEXT[layer=='NUVEM']")]


def test_pasta_por_emissao(tmp_path):
    projeto, e, folha = _projeto()
    r = emt.emitir(projeto, e, [folha.id], tmp_path, "15/11/2026", ["dxf"], subpasta=True)
    assert r.pasta == str(tmp_path / "Emissão 2026-11-15") and r.arquivos
    assert all(a.startswith(r.pasta) for a in r.arquivos)
    r2 = emt.emitir(projeto, e, [folha.id], tmp_path, "15/11/2026", ["dxf"], subpasta=True)
    assert r2.pasta == str(tmp_path / "Emissão 2026-11-15 (2)")
    r3 = emt.emitir(projeto, e, [folha.id], tmp_path, "15/11/2026", ["dxf"])
    assert r3.pasta == str(tmp_path)


def test_criterios_da_emissao():
    from estructo.modelo.pranchas import CriteriosPranchas, validar_criterios_pranchas as validar
    c = CriteriosPranchas()
    assert (c.nuvem_revisao, c.camada_nuvem, c.cor_nuvem, c.pasta_por_emissao) == (True, "NUVEM", 1, True)
    c.camada_nuvem = "a b"
    assert any(campo == "camada_nuvem" for campo, _ in validar(c))


def test_janela_emitir_em_lote_e_subpasta(qtbot, tmp_path):
    from estructo_ui.janelas.emitir import JanelaEmitir
    from tests.test_emitir_p7l import _montado
    projeto, e, _s1 = _montado()
    em.emitir(e.folhas[0], "01/11/2026")
    janela = JanelaEmitir(projeto, e, str(tmp_path))
    qtbot.addWidget(janela)
    assert janela.subpasta.isChecked()                                   # o critério padrão
    janela.todas.click()
    assert janela.escolhidas() == [f.id for f in e.folhas]
    janela.pendentes.click()
    assert janela.escolhidas() == [f.id for f in e.folhas if f.status != em.EMITIDA]
