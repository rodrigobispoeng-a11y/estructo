"""EO.1/OBRA-3 R02 (08/12/2026): o quadro de nota dos níveis à esquerda do corte esquemático, como nas plantas de
fôrmas da entrega (002, 009, 012, 021, 029): «NOTA: OS NÍVEIS APRESENTADOS / NESTE ESQUEMA SE REFEREM AO / NÍVEL OSSO
(N.O) DA ESTRUTURA», «ESP. REGULARIZAÇÃO DE / CONTRAPISO: 10cm», «ESP. REGULARIZAÇÃO DE / LAJES: 5cm» (DXF da
entrega, texto 10 e entrelinha 17 → 1,7 alturas). As espessuras vêm dos critérios de pranchas."""
from __future__ import annotations

from dataclasses import replace

import pytest

from estructo.desenho import planta_folha as plf
from estructo.modelo.pranchas import CriteriosPranchas, validar_criterios_pranchas


def test_texto_da_nota_pelos_criterios():
    c = CriteriosPranchas()
    assert c.nota_corte and validar_criterios_pranchas(c) == []
    linhas = plf.nota_do_corte(c)
    assert linhas[:3] == ("NOTA: OS NÍVEIS APRESENTADOS", "NESTE ESQUEMA SE REFEREM AO",
                          "NÍVEL OSSO (N.O) DA ESTRUTURA")
    assert "CONTRAPISO: 10cm" in linhas and "LAJES: 5cm" in linhas
    assert "CONTRAPISO: 7,5cm" in plf.nota_do_corte(replace(c, regularizacao_contrapiso=7.5))
    assert plf.nota_do_corte(replace(c, nota_corte=False)) == ()
    assert validar_criterios_pranchas(replace(c, regularizacao_lajes=-1.0))


def test_quadro_a_esquerda_do_corte():
    pytest.importorskip("PySide6")
    from estructo_ui.corte_esquematico import ENTRELINHA_NOTA, exportar_dxf
    from tests.test_escala_texto_planta_corte_27_11 import _edificio
    ed, pav, _h = _edificio()
    sem = exportar_dxf(ed, None, pavimento_em_edicao=pav.id, escala=100)
    linhas = plf.nota_do_corte(CriteriosPranchas())
    com = exportar_dxf(ed, None, pavimento_em_edicao=pav.id, escala=100, nota=linhas)
    xs_sem = [e.dxf.insert.x for e in sem.modelspace().query("TEXT")]
    textos = {e.dxf.text: e for e in com.modelspace().query("TEXT")}
    assert set(t for t in linhas if t) <= set(textos)
    # texto de 2 mm impressos na 1:100 = 0,2 m; as linhas a 1,7 alturas uma da outra
    a, b = textos[linhas[0]], textos[linhas[1]]
    assert a.dxf.height == pytest.approx(0.2) and a.dxf.insert.y - b.dxf.insert.y == pytest.approx(ENTRELINHA_NOTA * 0.2)
    # o quadro todo à esquerda do que o corte já tinha
    quadro = [p for p in com.modelspace().query("LWPOLYLINE") if p.dxf.layer == "CORTE-TEXTOS"]
    assert len(quadro) == 1 and max(x for x, *_ in quadro[0].get_points()) < min(xs_sem)


def test_nome_do_pavimento_dentro_do_andar_sem_a_coluna_da_esquerda():
    """EO.1 folha 002 (08/12/2026): no corte da folha, o nome do pavimento dentro do andar (no lugar da sigla de três
    letras) e sem a coluna de nomes à esquerda, como o corte esquemático da entrega; fora da folha, como antes."""
    pytest.importorskip("PySide6")
    from estructo_ui.corte_esquematico import exportar_dxf, geometria
    from tests.test_escala_texto_planta_corte_27_11 import _edificio
    ed, pav, _h = _edificio()
    antes = geometria(ed, 600.0, 400.0, None)
    agora = geometria(ed, 600.0, 400.0, None, nomes_no_andar=True)
    assert antes.com_nomes and not antes.nomes_no_andar
    assert not agora.com_nomes and agora.nomes_no_andar
    sigla = {a.sigla for a in antes.andares if a.sigla}
    textos = {e.dxf.text for e in exportar_dxf(ed, None, escala=100, nomes_no_andar=True).modelspace().query("TEXT")}
    assert sigla and not (sigla & textos)
    assert any(a.nome.upper() in textos for a in agora.andares)
    assert CriteriosPranchas().nomes_no_andar_corte


def test_base_da_fundacao_com_dois_metros_na_folha_e_andares_em_escala():
    """Corte da 002 da entrega (DXF do TQS, unidades de 0,2 mm): andares a 25 unidades por metro (1:200) e a faixa da
    fundação de 1 m com 51,5 (~2 m). Na folha (base_minima_m = 2): 9,50 → 10,50 desenhado com 2 m e os andares de
    cima em escala; fora da folha, como antes (1 m)."""
    pytest.importorskip("PySide6")
    from estructo_ui.corte_esquematico import BASE_MINIMA_FOLHA_M, geometria
    from tests.test_escala_texto_planta_corte_27_11 import _edificio
    ed, _pav, _h = _edificio()
    for base_m, esperado in ((0.0, None), (BASE_MINIMA_FOLHA_M, BASE_MINIMA_FOLHA_M)):
        g = geometria(ed, 600.0, 400.0, None, base_minima_m=base_m)
        nv = sorted(g.niveis, key=lambda n: n.cota)
        if len(nv) < 3:
            pytest.skip("edifício de teste sem dois andares acima da base")
        k = (nv[1].y - nv[-1].y) / (nv[-1].cota - nv[1].cota)       # px por metro nos andares
        base = (nv[0].y - nv[1].y) / k                               # a base, em metros dos andares
        if esperado is None:
            assert base == pytest.approx(nv[1].cota - nv[0].cota, rel=0.05) or base > nv[1].cota - nv[0].cota
        else:
            assert base == pytest.approx(esperado, rel=0.02)


def test_base_da_folha_um_vao_mais_larga_com_seis_sapatas():
    """Corte da 002 da entrega: a faixa da fundação passa um vão lateral de cada lado do prédio e tem uma sapata em cada
    pilar dela (6). Oráculo: base de B_ESQ − 450 a B_DIR + 450 (cm de desenho), 4 + 2 peças."""
    pytest.importorskip("PySide6")
    from estructo_ui.corte_esquematico import AVANCO_BASE_FOLHA, geometria
    from tests.test_escala_texto_planta_corte_27_11 import _edificio
    ed, _pav, _h = _edificio()
    ed.fundacao = "Sapatas"
    antes = geometria(ed, 600.0, 400.0, None)
    agora = geometria(ed, 600.0, 400.0, None, avanco_base=AVANCO_BASE_FOLHA)
    assert len(antes.pecas) == 4 and len(agora.pecas) == 6
    larg = lambda g: g.base.width()  # noqa: E731
    normal = [a for a in agora.andares if a.forma == "normal"][0].retangulo.width()
    assert larg(agora) / normal == pytest.approx((1800.0 + 900.0) / 1800.0, rel=1e-6)
    assert larg(antes) == pytest.approx([a for a in antes.andares if a.forma == "normal"][0].retangulo.width())


def test_corte_da_folha_sapata_trapezoidal_real_solo_fundo_e_laje_do_terreo():
    """Corte da 002 (pedidos do Eng. Rodrigo de 08/12/2026 21h42–21h43 Cuiabá): sapata trapezoidal na proporção de uma
    real (2,0 × 0,60 m, rodapé 0,25 m), solo 4,4 m abaixo da base (entrega em 1:200) e a laje do térreo, sobre a faixa
    da fundação, com a espessura das lajes dos outros andares. Oráculo: medidas em px = metros × px por metro."""
    pytest.importorskip("PySide6")
    from estructo_ui.corte_esquematico import (PROFUNDIDADE_SOLO_FOLHA_M, SAPATA_FOLHA_ALTURA_M,
                                               SAPATA_FOLHA_LARGURA_M, SAPATA_FOLHA_RODAPE_M, geometria)
    from tests.test_escala_texto_planta_corte_27_11 import _edificio
    ed, _pav, _h = _edificio()
    ed.fundacao = "Sapatas"
    g = geometria(ed, 600.0, 400.0, None, como_entrega=True)
    k = g.escala_y
    for p in g.pecas:
        assert p.retangulo.width() == pytest.approx(SAPATA_FOLHA_LARGURA_M * k)
        assert p.retangulo.height() == pytest.approx(SAPATA_FOLHA_ALTURA_M * k)
        ys = sorted({round(q.y(), 6) for q in p.contorno})
        assert ys[1] - ys[0] == pytest.approx((SAPATA_FOLHA_ALTURA_M - SAPATA_FOLHA_RODAPE_M) * k)
    assert max(q.y() for q in g.solo) - g.base.bottom() == pytest.approx(PROFUNDIDADE_SOLO_FOLHA_M * k)
    fund = [a for a in g.andares if a.forma == "fundacao"]
    outras = [a.laje.height() for a in g.andares if a.forma == "normal" and a.laje is not None]
    if fund and outras:
        assert fund[0].laje.height() == pytest.approx(outras[0])
