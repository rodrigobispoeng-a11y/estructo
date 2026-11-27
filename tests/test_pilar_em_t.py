"""Pilar «Em T» no modelador (pedido do Eng. Rodrigo, 20/11/2026): duas abas como o L, a mesa (comprimento ao longo do
x local, espessura) em cima e a alma (altura total ao longo do y local, espessura) centrada embaixo.

Oráculo à mão, T de mesa 0,60 × 0,20 e alma 0,20 com altura total 0,50 (a alma tem 0,30 abaixo da mesa):
- A = 0,60·0,20 + 0,20·0,30 = 0,12 + 0,06 = 0,18 m²;
- centroide: x = 0,30 (simétrico); y = (0,12·0,40 + 0,06·0,15)/0,18 = 0,057/0,18 = 0,316667 da base; com a caixa
  0,60 × 0,50 centrada no ponto de inserção: (0; 0,316667 − 0,25) = (0; 0,066667);
- inércia em torno do eixo horizontal pelo centroide: mesa 0,6·0,2³/12 + 0,12·(0,40 − 0,316667)² = 0,0004 + 0,000833
  = 0,001233; alma 0,2·0,3³/12 + 0,06·(0,15 − 0,316667)² = 0,00045 + 0,001667 = 0,002117; soma 0,003350 m⁴;
- em torno do eixo vertical: 0,2·0,6³/12 + 0,3·0,2³/12 = 0,0036 + 0,0002 = 0,0038 m⁴;
- lâminas (eixo médio): mesa em v = 0,40 − 0,316667 = 0,083333, de u = −0,30 a 0,30, espessura 0,20; alma em u = 0,
  de v = −0,316667 até o pé da mesa, 0,30 − 0,316667 = −0,016667, espessura 0,20."""
from __future__ import annotations

import math

import pytest

from estructo.geometria import poligonos as pg
from estructo.geometria.solidos import contorno_do_pilar, poligono_abas
from estructo.modelo import Pavimento
from estructo.modelo import elementos as el
from tests.test_lancamento import janela_planta  # noqa: F401  (fixture)
from tests.test_portico_espacial import _pilar, _projeto

ABAS = [(0.60, 0.20), (0.50, 0.20)]
YC = 0.057 / 0.18


def _ed(abas=ABAS, forma="Em T"):
    proj, ed = _projeto([Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    fund = ed.pavimentos[0]
    p = _pilar(ed, "P1", 0.0, 0.0, 0.2, 0.2, fund, fund, forma=forma)
    if abas:
        for lc in p.lances:
            el.definir_abas(p, lc, abas)
    return proj, ed, p


def test_forma_na_lista_e_contorno():
    assert "Em T" in el.FORMAS_PILAR and el.FORMAS_COM_ABAS["Em T"] == 2
    _proj, _ed_, p = _ed()
    pts = list(contorno_do_pilar(p, p.lances[0]))
    assert len(pts) == 8
    assert abs(pg.area_assinada(pts)) == pytest.approx(0.18, rel=1e-12)
    assert pg.centroide(pts) == pytest.approx((0.0, YC - 0.25), abs=1e-12)
    assert (p.lances[0].b, p.lances[0].h) == pytest.approx((0.60, 0.50))      # caixa envolvente
    locais, bx, hy = poligono_abas("Em T", ABAS)
    assert (bx, hy) == (0.60, 0.50)
    assert _normalizado(locais) == pytest.approx(_normalizado([(0.2, 0.0), (0.4, 0.0), (0.4, 0.3), (0.6, 0.3),
                                                               (0.6, 0.5), (0.0, 0.5), (0.0, 0.3), (0.2, 0.3)]))


def test_titulo_na_planta():
    from estructo import planta as pl
    _proj, ed, p = _ed()
    fig = next(f for f in pl._figuras_pilares(ed, ed.pavimentos[0]) if f.elemento_id == p.id)
    assert fig.dimensao == "T60/50"


def test_portico_gera_a_secao_do_t():
    from estructo.analitico import portico
    proj, ed, p = _ed()
    s = portico.gerar(proj, ed)
    assert not any(d.codigo == "K2-SECAO" for d in s.erros)
    (b,) = s.barras_de(p.id)
    sec = next(x for x in s.secoes if x.id == b.secao_id)
    assert sec.area == pytest.approx(0.18, rel=1e-12)
    assert sorted((sec.iy, sec.iz)) == pytest.approx([0.00335, 0.0038], rel=1e-4)
    # o pórtico arredonda as coordenadas dos nós a 1e-9 m
    assert (s.no(b.no_i).x, s.no(b.no_i).y) == pytest.approx((0.0, YC - 0.25), abs=1e-9)


def test_validacao_das_abas():
    assert el.problemas_abas("Em T", ABAS) == []
    assert el.problemas_abas("Em T", [(0.60, 0.20)])                         # falta a alma
    assert "espessura" in el.problemas_abas("Em T", [(0.60, 0.50), (0.50, 0.20)])[0]   # mesa tão grossa quanto o T
    assert "espessura" in el.problemas_abas("Em T", [(0.20, 0.20), (0.50, 0.20)])[0]   # alma tão larga quanto a mesa


def test_laminas_do_t():
    from estructo.pilares.laminas import laminas_da_secao
    mesa, alma = laminas_da_secao("Em T", 0.6, 0.5, ABAS)
    assert (mesa.u0, mesa.v0, mesa.u1, mesa.v1, mesa.espessura) == pytest.approx(
        (-0.3, 0.4 - YC, 0.3, 0.4 - YC, 0.2))
    assert (alma.u0, alma.v0, alma.u1, alma.v1, alma.espessura) == pytest.approx((0.0, -YC, 0.0, 0.3 - YC, 0.2))
    assert mesa.area + alma.area == pytest.approx(0.18)


def test_dimensionamento_usa_o_t_da_calculadora():
    """O T da calculadora (`secao_avulsa.contorno_poligonal`, mesa em cima e alma centrada, outro código) coincide
    com o contorno do modelo levado ao centroide; o lance é dimensionado."""
    from estructo.pilares import dimensionamento as dm
    from estructo.pilares.contrato import EsforcoPilar
    from estructo.pilares.secao_avulsa import DadosSecaoAvulsa, contorno_poligonal
    _proj, ed, p = _ed()
    fund = ed.pavimentos[1]          # D-590: o lance fica na planta a que chega (Cobertura)
    forma, b, h, ex, ey, giro = dm.geometria_do_lance(p, p.lance(fund.id))
    assert (forma, b, h, ex, ey, giro) == ("T", 0.60, 0.50, 0.20, 0.20, 0.0)
    (cont,), _ = contorno_poligonal(DadosSecaoAvulsa(forma="T", b=b, h=h, esp_x=ex, esp_y=ey))
    modelo, _, _ = poligono_abas("Em T", ABAS)
    norm = lambda pts: sorted((round(x, 9) + 0.0, round(y, 9) + 0.0) for x, y in pts)   # noqa: E731
    assert norm(cont) == norm([(x - 0.30, y - YC) for x, y in modelo])
    es = [EsforcoPilar(p.id, fund.id, est, cota, "C1", "ELU", "Estructo", N=600.0)
          for est, cota in (("base", 0.0), ("topo", 3.0))]
    res = dm.dimensionar_pilares(ed, es)[(p.id, fund.id)]
    assert not isinstance(res, Exception)


def test_painel_escolhe_t_e_mexe_na_alma():
    from estructo_ui.janelas.elementos import AtributosPilar
    _proj, ed, p = _ed(None, "Retangular")
    for lc in p.lances:
        lc.b, lc.h = 0.6, 0.5
    a = AtributosPilar(ed, p, ed.pavimentos[0].id)
    a["forma"] = "Em T"
    assert [c for a in p.lances[0].abas for c in a] == pytest.approx([0.6, 0.2, 0.5, 0.2])
    a["aba2_e"] = 0.25
    assert p.lances[0].abas[1] == pytest.approx((0.5, 0.25)) and a["aba3_c"] is None
    a["trabalho"] = "Só tração (tirante)"                                      # tirante marcado no mesmo painel
    assert p.trabalho == "Só tração (tirante)"


def test_abas_gravam_e_voltam(tmp_path):
    from estructo.modelo import Obra
    from estructo.modelo.arquivo import abrir, salvar
    proj, _ed_, _p = _ed()
    proj.obra = Obra("X", autores=["A"])
    q = abrir(salvar(proj, tmp_path / "t.estr")).edificios[0].pilares[0]
    assert q.forma == "Em T" and q.lances[0].abas == ABAS


def _normalizado(pts):
    return [c for q in sorted((round(x, 7) + 0.0, round(y, 7) + 0.0) for x, y in pts) for c in q]


@pytest.mark.parametrize("insercao", ["Centro", "Canto 1", "Canto 2"])
@pytest.mark.parametrize("eixo", [((0.0, 0.0), (1.0, 0.0)), ((2.0, 0.0), (2.0, 1.0)), ((0.0, 0.0), (1.0, 2.0))])
def test_espelhar_t(insercao, eixo):
    """Oráculo: o contorno espelhado é a reflexão, ponto a ponto, do original pela reta (fórmula da reflexão)."""
    from estructo.modelo import comandos as cm
    _proj, ed, p = _ed([(0.8, 0.2), (0.5, 0.15)])
    p.x, p.y, p.angulo, p.insercao = 0.7, 0.3, 0.4, insercao
    (ax, ay), (bx, by) = eixo
    th = math.atan2(by - ay, bx - ax)
    c2, s2 = math.cos(2 * th), math.sin(2 * th)

    def refletir(q):
        u, v = q[0] - ax, q[1] - ay
        return (ax + c2 * u + s2 * v, ay + s2 * u - c2 * v)
    esperado = _normalizado(refletir(q) for q in contorno_do_pilar(p, p.lances[0]))
    cm.aplicar(ed, cm.espelhar(ed, [p.id], eixo[0], eixo[1], apagar_originais=True))
    novo = next(x for x in ed.pilares if x.id == p.id)
    assert novo.lances[0].abas == [(0.8, 0.2), (0.5, 0.15)]
    assert _normalizado(contorno_do_pilar(novo, novo.lances[0])) == pytest.approx(esperado, abs=1e-9)


def test_lancar_pilar_em_t_tirante_pela_barra(janela_planta):  # noqa: F811
    """20/11/2026: Forma e Trabalha em já na barra do comando Pilar. b × h 0,60 × 0,50, Em T, tirante: o pilar nasce
    em T com a mesa 0,60 × 0,20 e a alma 0,20 de altura total 0,50 (abas padrão, `abas_padrao`), marcado como tirante;
    a prévia na planta já é o T (8 vértices: a alma à mão de x = 30 − 0,10 a 30 + 0,10 no pé, y = 40 − 0,25)."""
    janela, planta, ed, _tipo = janela_planta
    janela.iniciar_comando("modelagem.pilar")
    campos = janela.barra_opcoes.campos
    campos["b"].definir_valor(0.60)
    campos["h"].definir_valor(0.50)
    campos["forma"].definir_valor("Em T")
    campos["trabalho"].definir_valor("Só tração (tirante)")
    planta.ponto_cursor = (30.0, 40.0)
    planta._atualizar_marcador()
    vertices = {(round(q.x(), 6), round(q.y(), 6)) for q in planta.previa.path().toFillPolygon()}
    assert {(29.9, 39.75), (30.1, 39.75), (29.7, 40.25), (30.3, 40.25)} <= vertices
    planta.ponto_escolhido((30.0, 40.0))
    novo = ed.pilares[-1]
    assert novo.forma == "Em T" and novo.trabalho == "Só tração (tirante)"
    assert all([c for a in lc.abas for c in a] == pytest.approx([0.60, 0.20, 0.50, 0.20]) for lc in novo.lances)
    planta.cancelar()
