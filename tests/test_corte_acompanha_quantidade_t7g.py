"""T.7g (30/12/2026): aviso no editor quando a quantidade de barras da elevação e a do corte do pilar não batem. Oráculo: contagem à
mão das barras no pilar sintético (8 ø12,5 por lance, dois lances, seção 50 × 20 cm)."""
from __future__ import annotations

import copy

import pytest

from estructo.aplicacoes import pilar_detalhe as pdt
from estructo.desenho import comandos_documento as cd
from estructo.pilares.verificar_secao import barras_do_desenho, cortes_que_nao_batem
from test_tqs_pilar_lance_a_lance_t7c import EST, _f, _junto, _lances, _so_tqs


def _doc():
    fs = []
    for k in range(2):
        fs += [_f(1 + 2 * k, 0, 8, 12.5, 300.0 * k, 345.0), _f(2, 4, 20, 6.3, 300.0 * k + 60, poligono=EST)]
    docs, *_r = _so_tqs(_junto(fs, niveis=((0, 0.0), (1, 300.0), (2, 600.0))), _lances(k=2))
    assert len(docs) == 1
    return docs[0]


def _barra(doc, marca):
    return next(o for o in doc.objetos if o.ferro is not None and o.ferro.marca == marca)


def _quantidade(doc, marca, q):
    o = _barra(doc, marca)
    novo = copy.deepcopy(o)
    novo.ferro.quantidade = q
    cd.aplicar(doc, cd.DiferencaDocumento("quantidade", doc.id, alterados=(cd.EntradaDocumento(o.id, antes=copy.deepcopy(o),
                                                                                              depois=novo),)))


def _conferir(doc):
    return [x[:3] for x in cortes_que_nao_batem(doc, pdt.N_BARRA_CORTE)]


def test_detalhe_novo_nao_avisa_e_a_quantidade_mudada_avisa_so_no_lance():
    doc = _doc()
    niveis = [v["nivel"] for v in doc.aplicacao["barras_secao"].values()]
    assert _conferir(doc) == [] and len(set(niveis)) == 2
    _quantidade(doc, 1, 10)
    assert _conferir(doc) == [(niveis[0], 10, 8)]
    _quantidade(doc, 1, 8)
    assert _conferir(doc) == []


def test_apagar_o_ferro_ou_a_barra_do_corte_avisa():
    doc = _doc()
    lance = next(iter(doc.aplicacao["barras_do_corte"]))
    ids = [k for k, v in doc.aplicacao["barras_secao"].items() if v["lance"] == lance]
    doc.objetos = [o for o in doc.objetos if o.id != ids[2]]
    assert [x[1:] for x in _conferir(doc)] == [(8, 7)]
    doc.objetos = [o for o in doc.objetos if o.id != _barra(doc, 1).id]
    assert [x[1:] for x in _conferir(doc)] == [(0, 7)]


def test_ferro_em_corte_soma_nos_dois_e_nao_avisa():
    from estructo.desenho import documento as dd
    from estructo.desenho.ferramentas_ferro import _corte_no_documento
    doc = _doc()
    v = doc.aplicacao["barras_secao"]
    a, b = [dd.geometria(o).pontos[0] for o in doc.objetos if o.id in v][:2]
    meio = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    cd.aplicar(doc, _corte_no_documento(doc, [meio], meio))
    lance = v[next(o.id for o in doc.objetos if o.id in v)]["lance"]
    assert len(barras_do_desenho(doc, lance, pdt.N_BARRA_CORTE)) == 9
    assert _conferir(doc) == []


@pytest.mark.parametrize("parte", [0.1, 0.25, 0.35, 0.5, 0.7, 0.9])
@pytest.mark.parametrize("modo", ["quebrar", "dividir"])
def test_quebrar_ou_dividir_o_ferro_nao_muda_as_barras_do_lance(modo, parte):
    from estructo.desenho import ferramentas_ferro as ff
    doc = _doc()
    o = _barra(doc, 1)
    (x, y0), (_x, y1) = o.ferro.pontos[0], o.ferro.pontos[-1]
    f = ff.quebrar_no_documento if modo == "quebrar" else ff.dividir_no_documento
    cd.aplicar(doc, f(doc, o.id, (x, y0 + parte * (y1 - y0))))
    assert sum(k.ferro is not None and k.ferro.tipo == "reto" for k in doc.objetos) == 3
    assert _conferir(doc) == []


@pytest.mark.parametrize("somar, esperado", [(False, []), (True, [(16, 8), (16, 8)])])
def test_ferro_unico_nos_dois_lances_conta_nos_dois(somar, esperado):
    from estructo.desenho import ferramentas_ferro as ff
    doc = _doc()
    cd.aplicar(doc, ff.juntar_no_documento(doc, _barra(doc, 1).id, _barra(doc, 3).id, somar))
    assert [x[1:] for x in _conferir(doc)] == esperado


def test_ponta_movida_nao_muda_as_barras_do_corte():
    """A barra do lance de baixo esticada 60 cm passa 105 do nível, no meio do lance de cima: continua sendo só do corte dela."""
    doc = _doc()
    f = _barra(doc, 1).ferro
    topo = max(p[1] for p in f.pontos)
    f.pontos = [(x, y + 0.6 if y == topo else y) for x, y in f.pontos]
    assert _conferir(doc) == []


def test_detalhe_antigo_sem_o_vinculo_nao_e_conferido():
    doc = _doc()
    del doc.aplicacao["barras_do_corte"]
    _quantidade(doc, 1, 10)
    assert _conferir(doc) == []


def test_o_editor_mostra_e_tira_o_aviso():
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication
    from estructo.modelo import Edificio, Obra, Projeto
    from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto
    app = QApplication.instance() or QApplication([])
    doc = _doc()
    ed = Edificio("E", "Residencial")
    ed.documentos.append(doc)
    dlg = JanelaDocumentoProjeto(doc, None, Projeto(edificios=[ed], obra=Obra("O", autores=["A"])), ed)
    def textos():
        return [dlg.conferencia.item(i).text() for i in range(dlg.conferencia.count()) if "no corte" in dlg.conferencia.item(i).text()]
    assert textos() == []
    _quantidade(dlg.vista.doc, 1, 10)
    dlg._conferir()
    assert len(textos()) == 1 and "10 barras na elevação e 8 no corte" in textos()[0]
    dlg.deleteLater()
    app.processEvents()
