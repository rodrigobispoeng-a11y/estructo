"""Pedido do Eng. Rodrigo de 12/12/2026, 23h47 (Cuiabá), estilo de plotagem: a rampa aparece na planta com uma linha de
interrupção à metade da altura e com hachura laranja com 60 % de transparência.

Oráculo à mão: laje L1 de 10 × 4 m entre as vigas inclinadas V1 (y = 0) e V2 (y = 4), ambas de dfs 0 em x = 0 a
dfs 2,00 m em x = 10 (rampa descendo 2 m). A meia altura (dfs 1,00 m) está em x = 5: a linha de interrupção é a reta
x = 5, de y = −0,15 a 4,15 (sobra de 15 cm), com o zigue-zague sempre no meio (y = 2; 13/12 00h01: centralizado,
3× maior: meia largura 0,36, altura 0,30, pontos (5; 1,64), (4,70; 1,88), (5,30; 2,12), (5; 2,36)); a região hachurada
é a metade do lado da planta (dfs perto de 0), 0 ≤ x ≤ 5, recortada pelo mesmo zigue-zague (a hachura contorna a
interrupção; área 20 m², o dente para fora compensa o dente para dentro). Laje plana encostada numa só viga inclinada
não é rampa."""
from __future__ import annotations

import pytest

from estructo import planta as pl
from estructo.modelo import Edificio, Pavimento
from estructo.modelo import elementos as el


def _caso():
    ed = Edificio("Rampa", "Residencial", pavimentos=[Pavimento("Térreo", 0.0, 3.0, "Tipo"),
                                                      Pavimento("Garagem", 3.0, 3.0, "Tipo")])
    pav = ed.pavimentos[1]
    pav.vigas += [el.Viga("V1", b=0.20, h=0.50, pontos=[(0.0, 0.0), (10.0, 0.0)], dfs=0.0, dfs_fim=2.0),
                  el.Viga("V2", b=0.20, h=0.50, pontos=[(0.0, 4.0), (10.0, 4.0)], dfs=0.0, dfs_fim=2.0),
                  el.Viga("V3", b=0.20, h=0.50, pontos=[(0.0, 4.0), (0.0, 9.0), (10.0, 9.0), (10.0, 4.0)])]
    pav.lajes += [el.Laje("L1", contorno=[(0.0, 0.0), (10.0, 0.0), (10.0, 4.0), (0.0, 4.0)], espessura=0.15),
                  el.Laje("L2", contorno=[(0.0, 4.0), (10.0, 4.0), (10.0, 9.0), (0.0, 9.0)], espessura=0.12)]
    return ed, pav


def test_rampa_metade_hachurada_e_linha_de_interrupcao_a_meia_altura():
    ed, pav = _caso()
    figs = {f.titulo: f for f in pl.figuras_da_planta(ed, pav.id) if f.tipo == "Laje" and f.camada == "ativo"}
    l1, l2 = figs["L1"], figs["L2"]
    zigue = [(5.0, 1.64), (4.70, 1.88), (5.30, 2.12), (5.0, 2.36)]
    inicio, *meio, fim = l1.interrupcao
    assert inicio == pytest.approx((5.0, -0.15)) and fim == pytest.approx((5.0, 4.15))
    assert meio == [pytest.approx(p) for p in zigue]                          # centrado e 3× maior
    regiao = {(round(x, 6), round(y, 6)) for x, y in l1.rampa}
    assert regiao == {(0.0, 0.0), (5.0, 0.0), *zigue, (5.0, 4.0), (0.0, 4.0)}  # contorna a interrupção
    area = 0.5 * abs(sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(l1.rampa, l1.rampa[1:] + l1.rampa[:1])))
    assert area == pytest.approx(20.0)
    assert l2.rampa == () and l2.interrupcao == ()                             # encosta só na V2


def test_rampa_na_tela_laranja_transparente_e_no_dxf(qtbot):
    from PySide6.QtGui import QColor
    from estructo.desenho import esquema_plotagem as ep
    from estructo_ui.planta.exportar_dxf import exportar_planta_formas
    from estructo_ui.planta.vista import VistaPlanta
    ed, pav = _caso()
    v = VistaPlanta()
    qtbot.addWidget(v)
    v.carregar(ed, pav.id)
    v.definir_escala(50)
    l1 = next(f for f in v.figuras if f.titulo == "L1")
    filhos = [c for c in v.itens[l1.elemento_id][0].childItems()]
    hachura = next(c for c in filhos if c.data(1) == "rampa")
    cor = hachura.brush().color()
    assert (cor.red(), cor.green(), cor.blue()) == (255, 127, 0) or cor.hue() in range(20, 40)   # ACI 30, laranja
    assert cor.alpha() == pytest.approx(round(255 * 0.40), abs=2)                                # 60 % transparente
    assert any(c.data(1) == "rampa_interrupcao" for c in filhos)
    p = ep.padrao().propriedades("Laje", "rampa", "formas")
    assert (p.hachura_nivel, p.hachura_transparencia) == (30, 60)
    doc, _rel = exportar_planta_formas(v)
    hachuras = [h for h in doc.modelspace().query("HATCH") if "RAMPA" in h.dxf.layer.upper()]
    assert hachuras
    assert doc.layers.get(hachuras[0].dxf.layer).transparency == pytest.approx(0.6)


def test_rampa_laranja_clareada_no_pdf_da_folha():
    # 60 % de transparência sobre o papel branco: cada canal vai a c + 0,6·(255 − c): FF8000 → FF, CC, 99
    import ezdxf
    from types import SimpleNamespace
    from estructo.desenho.saida_folha import _FundoReportLab
    doc = ezdxf.new()
    doc.layers.add("LAJE-RAMPA", color=30)
    h = doc.modelspace().add_hatch(color=256, dxfattribs={"layer": "LAJE-RAMPA"})
    h.paths.add_polyline_path([(0, 0), (1, 0), (1, 1)], is_closed=True)
    fundo = _FundoReportLab(None, 1.0, cinzas=True)
    fundo.enter_entity(h, SimpleNamespace(layer="LAJE-RAMPA", color="#FF8000"))
    assert fundo._cor_propria.upper() == "#FFCC99"
