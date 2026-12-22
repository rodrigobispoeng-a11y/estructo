"""Corte esquemático na folha com escala livre e texto fixo, e sem duplicar desenhos nas folhas (pedidos do Eng.
Rodrigo, 04/12/2026 18h22–18h56 Cuiabá: «reduzir o corte para uns 60 %», «selecionar a escala, uma escala qualquer, e
o texto permanece com 2 mm», «não deve ser possível duplicar um desenho inserido nas pranchas»).

Oráculos (cálculo manual):
- corte do edifício de teste exportado em 1:150 e 1:400 com texto de 2 mm: as letras têm 2 × 150 = 300 mm e
  2 × 400 = 800 mm no modelo (2 mm impressos nas duas) e o título o dobro (600 e 1 600 mm).
- gerar a folha de fôrmas com o corte sintético de 10 × 20 m, área útil reservada (A1) de 80 × 140 mm: começa na
  escala inicial 1:250 → 40 × 80 mm, cabe → 1:250 (antes, pelo texto de 400 mm do modelo, saía 1:150, 66,7 × 133,3:
  a altura passa a 80/133,3 = 60 %). Com 30 × 40 m: 1:250 → 120 × 160 mm não cabe em 80 × 140; a área reservada
  cresce (até A4) para máx(90; 120 + 10) × máx(150; 160 + 10) = 130 × 170 mm e o corte fica em 1:250. Com 60 × 80 m:
  1:250 → 250 × 330 passa de A4; 1:300 → 210 × 276,7 cabe em A4 (em pé) → 1:300.
- «Escala…» no corte da folha, 1:250 → 1:500: o desenho é refeito com o texto de 2 × 500 = 1 000 mm (2 mm
  impressos) e um Ctrl+Z volta a escala e o desenho.
"""
from __future__ import annotations

import pytest

from estructo.desenho import folha as fl
from estructo.desenho import gerar_folhas as gf
from estructo.desenho import planta_folha as plf
from estructo.modelo import comandos as cm
from estructo.modelo.pranchas import CriteriosPranchas
from tests.test_escala_texto_planta_corte_27_11 import TEXTO_PAPEL, _desenho, _edificio, _vistas


def _gerar(ed, pav, hist, criterios, corte_mm):
    pedidos = []

    def planta(pid, escala=None):
        n = escala or 50
        return _desenho(10000, 6000, TEXTO_PAPEL * n), n

    def corte(pid, escala=None):
        pedidos.append(escala)
        return _desenho(*corte_mm, criterios.texto_minimo_corte * (escala or 100), "CORTE")
    r = gf.gerar(ed, {"formas"}, [pav.id], criterios, planta=planta, corte=corte)
    ed.folhas.extend(r.novas)
    if not r.diferenca.vazia:
        hist.executar(r.diferenca)
    return r, pedidos, corte


def test_exportar_o_corte_numa_escala_mantem_o_texto_impresso(qtbot):
    from estructo_ui.corte_esquematico import exportar_dxf
    ed, pav, _ = _edificio()
    for n in (150, 400):
        dxf = plf.em_mm(exportar_dxf(ed, None, pavimento_em_edicao=pav.id, escala=n, texto_mm=2.0), 1000.0)
        alturas = sorted({round(t.dxf.height, 6) for t in dxf.modelspace().query("TEXT")})
        assert alturas[0] == pytest.approx(2.0 * n) and alturas[-1] == pytest.approx(4.0 * n)
    sem = plf.em_mm(exportar_dxf(ed, None, pavimento_em_edicao=pav.id), 1000.0)     # a tela: texto do desenho
    assert plf.menor_texto_mm(sem) == pytest.approx(400.0, rel=0.15)


def test_corte_comeca_na_escala_inicial_menor_que_antes():
    ed, pav, hist = _edificio()
    c = CriteriosPranchas(escala_corte=250)
    r, pedidos, _ = _gerar(ed, pav, hist, c, (10000, 20000))
    docs, vistas = _vistas(ed, r.novas[0])
    vc = vistas["corte_esquematico"]
    assert vc.escala == 250 and pedidos == [250]
    cc = fl.caixa_no_papel(vc, docs[vc.documento_id])
    assert (cc[2] - cc[0], cc[3] - cc[1]) == pytest.approx((40.0, 80.0))
    assert plf.menor_texto_mm(plf.dxf_do_documento(docs[vc.documento_id])) / vc.escala == pytest.approx(2.0)


def test_escala_inicial_padrao_e_a_da_entrega():
    """Decisão do Eng. Rodrigo (08/12/2026 20h21 UTC, cartão): o corte esquemático em 1:200, do tamanho do corte da
    entrega da OBRA-3 (002 e 009: 10 m de altura em ~55 mm, ~1:185). Os testes acima seguem em 1:250 explícito,
    porque conferem o mecanismo da escala inicial, não o padrão. Oráculo: 10 × 20 m em 1:200 → 50 × 100 mm, cabe
    em 80 × 140 → 1:200."""
    ed, pav, hist = _edificio()
    c = CriteriosPranchas()
    assert c.escala_corte == 200
    r, pedidos, _ = _gerar(ed, pav, hist, c, (10000, 20000))
    docs, vistas = _vistas(ed, r.novas[0])
    vc = vistas["corte_esquematico"]
    assert vc.escala == 200 and pedidos == [200]
    cc = fl.caixa_no_papel(vc, docs[vc.documento_id])
    assert (cc[2] - cc[0], cc[3] - cc[1]) == pytest.approx((50.0, 100.0))


def test_corte_que_nao_cabe_aumenta_a_area_e_depois_a_escala():
    ed, pav, hist = _edificio()
    r, pedidos, _ = _gerar(ed, pav, hist, CriteriosPranchas(escala_corte=250), (30000, 40000))
    folha = r.novas[0]
    _, vistas = _vistas(ed, folha)
    assert vistas["corte_esquematico"].escala == 250 and folha.area_corte == pytest.approx((130.0, 170.0))
    ed, pav, hist = _edificio()
    r, pedidos, _ = _gerar(ed, pav, hist, CriteriosPranchas(escala_corte=250), (60000, 80000))
    folha = r.novas[0]
    _, vistas = _vistas(ed, folha)
    assert vistas["corte_esquematico"].escala == 300 and folha.area_corte == pytest.approx((210.0, 276.7), abs=0.1)
    assert pedidos == [250, 300]             # GD.21: o corte de cada escala desenhado uma vez só


def test_escala_livre_pelo_botao_direito_refaz_o_corte(qtbot):
    from estructo_ui.folha.vista_folha import AbaFolha
    ed, pav, hist = _edificio()
    c = CriteriosPranchas(escala_corte=250)
    r, _, corte = _gerar(ed, pav, hist, c, (10000, 20000))
    folha = r.novas[0]
    aba = AbaFolha(hist.projeto, ed, folha.id, hist.executar)
    qtbot.addWidget(aba)
    aba.refazer_corte = lambda doc, n: corte(doc.pavimento_id, n)
    docs, vistas = _vistas(ed, folha)
    vc = vistas["corte_esquematico"]
    aba.vista.perguntar_escala = lambda atual: 500
    cx = fl.caixa_no_papel(vc, docs[vc.documento_id])
    menu = aba.vista.menu_da_vista(fl_ponto(cx))
    next(a for a in menu.actions() if a.text() == "Escala…").trigger()
    docs, vistas = _vistas(ed, folha)
    vc = vistas["corte_esquematico"]
    doc = docs[vc.documento_id]
    assert vc.escala == 500 and doc.escala == 500
    assert plf.menor_texto_mm(plf.dxf_do_documento(doc)) == pytest.approx(1000.0)     # 2 mm impressos
    hist.desfazer()
    docs, vistas = _vistas(ed, folha)
    vc = vistas["corte_esquematico"]
    assert vc.escala == 250 and plf.menor_texto_mm(plf.dxf_do_documento(docs[vc.documento_id])) == pytest.approx(500.0)


def fl_ponto(caixa):
    from PySide6.QtCore import QPointF
    return QPointF((caixa[0] + caixa[2]) / 2, (caixa[1] + caixa[3]) / 2)


def test_o_mesmo_desenho_nao_entra_duas_vezes_nas_folhas():
    from estructo.modelo.emissao import VistaFolha
    ed, pav, hist = _edificio()
    r, _, _ = _gerar(ed, pav, hist, CriteriosPranchas(escala_corte=250), (10000, 20000))
    v = fl.vistas_da_folha(ed, r.novas[0].id)[0]
    copia = VistaFolha(v.folha_id, v.documento_id, v.escala, (v.posicao[0] + 50, v.posicao[1]), tuple(v.origem),
                       (), v.nome)
    with pytest.raises(cm.ComandoRecusado, match="não entra duas vezes"):
        cm.criar(ed, copia)
