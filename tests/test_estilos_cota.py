"""Estilos de cota do Estructo (pedido do Eng. Rodrigo, 06/12/2026): um padrão para a planta de fôrmas e outro para os
detalhes, num ponto só (`estructo.desenho.estilos_cota`). Oráculo à mão, passo a passo, em cm de papel (o detalhe do
pilar desenha em cm de papel: 1 mm = 0,1) e em m do documento a 1:50 (1 mm de papel = 0,05 m). Modelo do estilo dos
detalhes: a cota da seção do pilar (captura do Eng. Rodrigo, 06/12/2026: «linha contínua, texto verde, tick
inclinado a 45°»): linha de cota a 3 mm do objeto, chamada de 2 mm do objeto a 1,8 mm além da linha, linha 1,8 mm
além das chamadas, tique de 1,5 mm a 45°, texto Romans de 2 mm a 1 mm da linha, do lado de fora (D-1200)."""
from __future__ import annotations

import math
from pathlib import Path

import pytest

from estructo.desenho import cotas as ct
from estructo.desenho import estilos_cota as ec

L36 = lambda t, h: 0.36             # noqa: E731  largura fixa do texto «50» (cm de papel), para o oráculo


def _plano(v):
    return [x for q in v for x in (_plano(q) if isinstance(q, (tuple, list)) else [q])]


def _aprox(p, q):
    return _plano(p) == pytest.approx(_plano(q), abs=1e-9)


def test_cota_de_cima_em_tracos():
    # a = (0, 0), b = (5, 0), lado (0, 1): linha a 0,3; de −0,18 a 5,18; chamadas de 0,2 a 0,3 + 0,18 = 0,48
    c = ec.em_tracos((0.0, 0.0), (5.0, 0.0), (0.0, 1.0), "50", 0.1, largura=L36)
    (p, q), ch_a, ch_b, tq_a, tq_b = c.linhas
    assert _aprox(p, (-0.18, 0.3)) and _aprox(q, (5.18, 0.3))
    assert _aprox(ch_a, ((0.0, 0.2), (0.0, 0.48))) and _aprox(ch_b, ((5.0, 0.2), (5.0, 0.48)))
    # tique de 0,15 a 45°: meia projeção 0,15 / 2 × √0,5 = 0,0530330
    t = 0.15 / 2 * math.sqrt(0.5)
    assert _aprox(tq_a, ((t, 0.3 + t), (-t, 0.3 - t)))
    assert _aprox(tq_b, ((5.0 + t, 0.3 + t), (5.0 - t, 0.3 - t)))
    # texto no meio (2,5 − 0,36 / 2 = 2,32), base 0,1 acima da linha (0,4), 0,2 de altura, horizontal
    assert _aprox(c.insercao, (2.32, 0.4)) and c.angulo == pytest.approx(0.0) and c.altura == pytest.approx(0.2)
    assert not c.fora


def test_cota_de_baixo_texto_por_fora():
    # lado (0, −1): linha a −0,3; o texto embaixo dela, base a 0,1 + 0,2 abaixo: −0,6
    c = ec.em_tracos((0.0, 0.0), (5.0, 0.0), (0.0, -1.0), "50", 0.1, largura=L36)
    assert _aprox(c.linhas[0], ((-0.18, -0.3), (5.18, -0.3)))
    assert _aprox(c.insercao, (2.32, -0.6))


def test_cota_vertical_a_esquerda():
    # a = (0, 0), b = (0, 2), lado (−1, 0): linha em x = −0,3; texto em pé (90°), o pé dele 0,1 à esquerda da linha
    # (x = −0,4) e centrado: y = 1 − 0,18 = 0,82
    c = ec.em_tracos((0.0, 0.0), (0.0, 2.0), (-1.0, 0.0), "50", 0.1, largura=L36)
    assert c.angulo == pytest.approx(90.0)
    assert _aprox(c.insercao, (-0.4, 0.82))


def test_cota_curta_texto_depois_da_ponta():
    # 0,3 de cota não cabe 0,36 + 0,08: o texto começa 0,18 + 0,1 depois da ponta b, x = 0,3 + 0,28 = 0,58
    c = ec.em_tracos((0.0, 0.0), (0.3, 0.0), (0.0, 1.0), "50", 0.1, largura=L36)
    assert c.fora and _aprox(c.insercao, (0.58, 0.4))
    c = ec.em_tracos((0.0, 0.0), (0.3, 0.0), (0.0, 1.0), "50", 0.1, largura=L36, fora="a")
    assert _aprox(c.insercao, (-0.28 - 0.36, 0.4))


def test_cota_sobre_a_linha_sem_chamadas():
    # a cadeia do furo da viga: afastamento 0, sem chamadas; linha, dois tiques e o texto
    c = ec.em_tracos((0.0, 0.0), (5.0, 0.0), (0.0, 1.0), "50", 0.1, afastamento=0.0, origem=0.0, largura=L36)
    assert len(c.linhas) == 3 and _aprox(c.linhas[0], ((-0.18, 0.0), (5.18, 0.0)))


def test_cota_objeto_no_estilo_dos_detalhes():
    # cota alinhada de (0, 0) a (1, 0) m com a linha em y = −0,15 (abaixo do objeto), 1:50 (1 mm = 0,05 m)
    mm = lambda v: v * 0.05                                         # noqa: E731
    g = ct.geometria("Cota alinhada", [(0.0, 0.0), (1.0, 0.0), (0.5, -0.15)], ec.parametros(ec.DETALHE), mm)
    # linha 1,8 mm (0,09 m) além das chamadas; chamada de 2 mm (0,1) do ponto a 1,8 mm além da linha (−0,24)
    assert _aprox(g.linhas[0], ((-0.09, -0.15), (1.09, -0.15)))
    assert _aprox(g.linhas[1], ((0.0, -0.1), (0.0, -0.24)))
    # texto por fora: o pé dele 1 mm + 2 mm abaixo da linha (−0,15 − 0,15 = −0,30)
    assert _aprox(g.ponto_texto, (0.5, -0.30))
    # a mesma cota no estilo da planta: linha sem prolongar e o texto em cima, 1 mm acima da linha (−0,10)
    f = ct.geometria("Cota alinhada", [(0.0, 0.0), (1.0, 0.0), (0.5, -0.15)], ct.ParametrosCota(), mm)
    assert _aprox(f.linhas[0], ((0.0, -0.15), (1.0, -0.15))) and _aprox(f.ponto_texto, (0.5, -0.10))
    assert _aprox(f.linhas[1], ((0.0, -0.05), (0.0, -0.225)))


def test_dxf_do_estilo_dos_detalhes():
    s = ec.dimstyle(ec.DETALHE, 50.0)
    # tique de 1,5 mm a 45°: o bloco ocupa 1,5 × √0,5 = 1,0607 mm de lado (75 × √0,5 = 53,03 no desenho a 50/mm)
    assert s["dimblk"] == "OBLIQUE" and s["dimasz"] == pytest.approx(53.033, abs=1e-3) and s["dimtad"] == 1
    assert "dimtsz" not in s
    assert s["dimexo"] == pytest.approx(100.0) and s["dimexe"] == pytest.approx(90.0) and s["dimdle"] == pytest.approx(90.0)
    assert s["dimgap"] == pytest.approx(50.0) and s["dimtxt"] == pytest.approx(100.0)
    assert ec.dimstyle(ec.DETALHE, 50.0, abaixo=True)["dimtad"] == 4
    # objeto acima da linha horizontal: texto embaixo; acima, em cima; na vertical à esquerda (leitura de baixo para
    # cima, o «em cima» é a esquerda), em cima
    assert ec.texto_abaixo((0, 0), (1, 0), (0.5, -0.2))
    assert not ec.texto_abaixo((0, 0), (1, 0), (0.5, 0.2))
    assert not ec.texto_abaixo((0, 0), (0, 1), (-0.2, 0.5))
    assert ec.texto_abaixo((0, 0), (0, 1), (0.2, 0.5))
    assert not ec.texto_abaixo((0, 0), (1, 0), (0.5, -0.2), ec.FORMA)


def test_ponto_unico_dos_valores():
    """Os valores de fábrica da planta e dos detalhes saem de `estilos_cota`, não de cópias."""
    from estructo.aplicacoes import pilar_detalhe as pd
    from estructo.aplicacoes import viga_desenho as vd
    from estructo.desenho import planta_dxf
    from estructo.estilo_planta import EstiloPlanta
    e, f = EstiloPlanta(), ec.FORMA
    assert (e.cota_simbolo, e.cota_simbolo_mm, e.cota_texto_mm, e.cota_afastamento_texto_mm, e.cota_extensao_mm,
            e.cota_afastamento_origem_mm) == (f.simbolo, f.simbolo_mm, f.texto_mm, f.afastamento_texto_mm,
                                              f.extensao_mm, f.afastamento_origem_mm)
    assert ct.ParametrosCota() == ct.ParametrosCota.do_estilo(e)
    assert planta_dxf.EstiloCota() == planta_dxf.EstiloCota.do_estilo(e)      # antes 0,8 mm do texto à linha aqui
    d = ec.DETALHE
    assert (pd.COTA_AFAST, pd.COTA_GAP, pd.COTA_ALEM, pd.TIQUE, pd.COTA_TEXTO) == pytest.approx(
        (d.afastamento_linha_mm / 10, d.afastamento_origem_mm / 10, d.alem_mm / 10, d.simbolo_mm / 10,
         d.afastamento_texto_mm / 10))
    assert vd.AFASTA_COTA == pytest.approx(d.afastamento_texto_mm / 10)
    # a viga não desenha mais o próprio tique (era `0.15 * math.sqrt(0.5)` em `_cota` e `_cota_furo`)
    assert "0.15 * math.sqrt(0.5)" not in Path(vd.__file__).read_text(encoding="utf-8")


def test_cores_da_tela_do_nivel_das_cotas():
    from estructo.desenho import cores_tela as cr
    for objeto in ("linha", "texto", "cota"):
        assert cr.aci_na_tela("viga", ec.NOME_NIVEL_COTAS, objeto, "41") == cr.VERDE
    assert cr.texto_da_cota_na_tela("250") == cr.VERDE


def test_viga_cota_da_ponta_no_nivel_das_cotas():
    """A cota da ponta solta da viga: a linha tracejada como antes (nível 236, Eng. Rodrigo 06/12/2026 23h48), chamadas,
    tiques e valor no nível das cotas, o valor do lado de fora."""
    from estructo.aplicacoes import pilar_detalhe as pd
    from estructo.aplicacoes import viga_desenho as vd
    from types import SimpleNamespace
    det = pd._Det(50, 50, pd.ESTILOS[pd.MODELO_LANCE])
    vd._Viga._cota(SimpleNamespace(d=det), 1.0, 3.0, 0.4, "41", 0.0)
    assert det.objetos[0].nivel == vd.N_COTA_PONTA and {o.nivel for o in det.objetos[1:]} == {vd.N_COTAS}
    t = next(o.anotacao for o in det.objetos if o.anotacao is not None)
    assert t.pontos[0][1] / det.m == pytest.approx(0.4 + 0.1)          # base do texto 1 mm acima da linha
    assert dict(vd.NIVEIS)[vd.N_COTAS] == ec.NOME_NIVEL_COTAS
