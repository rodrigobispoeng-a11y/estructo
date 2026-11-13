"""Q.2b2: bloco do arranjo padrão sob um ou vários pilares (domínio do lançamento). Oráculos de geometria à mão."""
from __future__ import annotations

import math

import pytest

from estructo.fundacoes.blocos import arranjos as ar
from estructo.geometria import poligonos as pg
from estructo.modelo import ERRO, Edificio, Pavimento, Projeto, validar
from estructo.modelo import blocos as bl
from estructo.modelo import elementos as el


def _caso(posicoes, b=0.20, h=0.50):
    ed = Edificio("Blocos", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                       Pavimento("Tipo", 3.0, 3.0, "Tipo")])
    fund, tipo = ed.pavimentos
    for i, (x, y) in enumerate(posicoes, 1):
        p = el.Pilar(f"P{i}", id=f"P{i}", x=x, y=y, nasce_pavimento_id=fund.id, morre_pavimento_id=tipo.id,
                     nasce_em="Pilar, bloco, sapata ou tubulão")
        el.sincronizar_lances(ed, p)
        for lc in p.lances:
            lc.b, lc.h = b, h
        ed.pilares.append(p)
    return Projeto(edificios=[ed]), ed, fund


def _plano(pts):
    return [c for q in sorted(pts) for c in q]


def _lados(secao):
    xs, ys = [q[0] for q in secao], [q[1] for q in secao]
    return max(xs) - min(xs), max(ys) - min(ys)


def test_um_pilar_quatro_estacas():
    proj, ed, fund = _caso([(5.0, 2.0)])
    lx, ly = _lados(bl.secao_do_pilar(ed, ed.pilares[0], fund.id))
    b = bl.bloco_sob_pilares(ed, fund.id, ["P1"], ar.CATALOGO[4][0], 0.5)
    # centro no centroide do pilar; eixos a ±3·D/2 = ±0,75; contorno a D/2 + 0,15 = 0,40 dos eixos → ±1,15
    assert b.origem == pytest.approx((5.0, 2.0)) and b.angulo == 0.0 and b.pilares == ["P1"]
    assert _plano((e.x, e.y) for e in b.estacas) == pytest.approx(
        _plano([(-0.75, -0.75), (0.75, -0.75), (-0.75, 0.75), (0.75, 0.75)]))
    assert _plano(b.contorno) == pytest.approx(_plano([(-1.15, -1.15), (1.15, -1.15), (1.15, 1.15), (-1.15, 1.15)]))
    # altura rígida (D-211, por estaca): c = distância do eixo (0,75; 0,75) ao canto do pilar (lx/2; ly/2)
    c = math.hypot(0.75 - lx / 2, 0.75 - ly / 2)
    assert b.altura == pytest.approx(max(0.40, math.ceil(2 * c / 3 / 0.05 - 1e-9) * 0.05))
    fund.blocos.append(b)
    assert not [p for p in validar(proj) if p.severidade == ERRO and "blocos" in p.caminho]


def test_dois_pilares_alinhados_pelo_eixo_e_contorno_ampliado():
    # P1 (0; 0) e P2 (3; 4): centro (1,5; 2), eixo x do bloco a atan(4/3) = 53,13°; 2 estacas a ±0,6 m no eixo
    proj, ed, fund = _caso([(0.0, 0.0), (3.0, 4.0)])
    b = bl.bloco_sob_pilares(ed, fund.id, ["P1", "P2"], ar.CATALOGO[2][0], 0.4, altura=1.2)
    assert b.origem == pytest.approx((1.5, 2.0)) and b.angulo == pytest.approx(math.atan2(4, 3))
    assert _plano(q for _, q in bl.estacas_na_planta(b)) == pytest.approx(
        _plano([(1.5 - 0.36, 2.0 - 0.48), (1.5 + 0.36, 2.0 + 0.48)]))
    # os pilares (a ±2,5 m do centro) saem do contorno das estacas: retângulo que envolve tudo, com a folga de 0,15
    for p in ed.pilares:
        for q in bl.secao_do_pilar(ed, p, fund.id):
            u, v = bl.para_local(b, q)
            assert pg.ponto_no_poligono((u, v), b.contorno) == pg.DENTRO
            assert min(pg.distancia_ponto_segmento((u, v), a, c) for a, c in
                       zip(b.contorno, b.contorno[1:] + b.contorno[:1])) >= 0.15 - 1e-9
    assert b.altura == 1.2
    fund.blocos.append(b)
    assert not [p for p in validar(proj) if p.severidade == ERRO and "blocos" in p.caminho]


def test_recusas():
    proj, ed, fund = _caso([(0.0, 0.0)])
    tipo = ed.pavimentos[1]
    with pytest.raises(ValueError, match="não nasce"):
        bl.bloco_sob_pilares(ed, tipo.id, ["P1"], ar.CATALOGO[1][0], 0.4)
    with pytest.raises(ValueError, match="ao menos um"):
        bl.bloco_sob_pilares(ed, fund.id, [], ar.CATALOGO[1][0], 0.4)
    with pytest.raises(ValueError, match="inexistente"):
        bl.bloco_sob_pilares(ed, fund.id, ["X"], ar.CATALOGO[1][0], 0.4)


# --- tela -----------------------------------------------------------------------------------------------------------
from tests.test_lancamento import janela_planta  # noqa: E402,F401  (fixture: Tipo do exemplo)


def test_figura_do_bloco_na_planta():
    from estructo import planta as pl
    _proj, ed, fund = _caso([(5.0, 2.0)])
    b = bl.bloco_sob_pilares(ed, fund.id, ["P1"], ar.CATALOGO[3][0], 0.4, nome="B1")
    fund.blocos.append(b)
    (f,) = [x for x in pl.figuras_da_planta(ed, fund.id) if x.tipo == "Bloco"]
    assert f.titulo == "B1" and f.dimensao == f"h={round(b.altura * 100)}"
    assert len(f.arestas) == 3 * pl.LADOS_ESTACA                 # 3 estacas, cada uma um polígono de 32 lados
    raio = {round(math.dist(a, q), 9) for a, _ in f.arestas for _, q in bl.estacas_na_planta(b)
            if math.dist(a, q) < 0.3}
    assert raio == {0.2}


def test_lancar_bloco_pela_tela(janela_planta):
    """Modelagem › Fundação: a janela traz os pilares que nascem na planta (o selecionado marcado); OK cria o bloco
    pelo comando de domínio, a planta desenha e seleciona; Ctrl+Z desfaz; pilar já num bloco sai da lista."""
    janela, planta, ed, _tipo = janela_planta
    fund = next(p for p in ed.pavimentos if p.nome == "Fundação")
    janela.barra_topo.pavimento.setCurrentIndex(janela.barra_topo.pavimento.findData(fund.id))
    p1 = next(p for p in ed.pilares if p.nome == "P1")
    planta.selecionar({p1.id})
    assert janela.registro.implementado("modelagem.fundacao")
    vistos = {}

    def aceitar(d):
        vistos["pilares"] = d.pilares_escolhidos()
        d.n.setCurrentIndex(list(ar.CATALOGO).index(2))
        return True
    assert janela.lancar_bloco(aceitar)
    assert vistos["pilares"] == [p1.id]
    (b,) = fund.blocos
    assert b.nome == "B1" and b.pilares == [p1.id] and len(b.estacas) == 2
    assert any(f.tipo == "Bloco" and f.elemento_id == b.id for f in planta.figuras)
    assert planta.selecao == frozenset({b.id})

    def outra(d):
        vistos["lista"] = [d.lista.item(i).data(0x0100) for i in range(d.lista.count())]
        return False
    janela.lancar_bloco(outra)
    assert p1.id not in vistos["lista"]
    assert janela.desfazer_modelo()
    assert not fund.blocos
