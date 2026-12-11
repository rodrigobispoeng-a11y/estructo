"""CA.1 (D-1480..1485): cadeias da cotagem automática da planta de fôrmas, num pórtico sintético cotado à mão.

Planta 10 × 6 m (coordenadas em m): vigas de 20 cm no contorno e uma no meio (x de 4,90 a 5,10), pilares 20 × 40 nos
cantos (P1..P4) e o P5 (20 × 40) no meio da viga do meio, de y = 3,00 a 3,40. Oráculo à mão:
- R2 (envoltória vista de baixo): só as faces dos pilares dos cantos, 0 | 0,20 | 9,80 | 10 (a viga do meio morre na
  de baixo, sem degrau; o P5 está escondido atrás da viga de baixo).
- R7 (cadeias internas que medem em x): uma linha atravessa os dois painéis: 20 | 470 | 20 | 470 | 20 cm.
- R8 (pilar localizado): em y, nenhuma cadeia passa pelas faces do P5 (3,00 e 3,40); a cadeia curta ao lado dele vai
  até a face vizinha mais perto: a de baixo da viga de cima (5,80, a 2,40 m) e não a de cima da de baixo (0,20, a
  2,80 m): 3,00 | 3,40 | 5,80 → 40 e 240 cm.
"""
from types import SimpleNamespace

import pytest

from estructo.desenho import cotagem_cadeias as cc

M = 0.05      # 1:50: metros por mm de papel


def _ret(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def _fig(tipo, ident, anel):
    return SimpleNamespace(camada="ativo", tipo=tipo, elemento_id=ident, contornos=[anel], titulo="",
                           posicao_rotulo=(0.0, 0.0), angulo_rotulo=0.0, dimensao="")


@pytest.fixture
def figuras():
    return [
        _fig("Pilar", "P1", _ret(0.0, 0.0, 0.2, 0.4)),
        _fig("Pilar", "P2", _ret(9.8, 0.0, 10.0, 0.4)),
        _fig("Pilar", "P3", _ret(0.0, 5.6, 0.2, 6.0)),
        _fig("Pilar", "P4", _ret(9.8, 5.6, 10.0, 6.0)),
        _fig("Pilar", "P5", _ret(4.9, 3.0, 5.1, 3.4)),
        _fig("Viga", "Vb", _ret(0.2, 0.0, 9.8, 0.2)),
        _fig("Viga", "Vt", _ret(0.2, 5.8, 9.8, 6.0)),
        _fig("Viga", "Ve", _ret(0.0, 0.4, 0.2, 5.6)),
        _fig("Viga", "Vd", _ret(9.8, 0.4, 10.0, 5.6)),
        _fig("Viga", "Vm1", _ret(4.9, 0.2, 5.1, 3.0)),
        _fig("Viga", "Vm2", _ret(4.9, 3.4, 5.1, 5.8)),
    ]


def test_envoltoria_de_baixo_so_os_pilares_dos_cantos(figuras):
    sol = cc.solidos(figuras)
    pts = cc.envoltoria(sol, 0, 1, -1)
    assert [round(p.c, 3) for p in pts] == [0.0, 0.2, 9.8, 10.0]


def test_envoltoria_da_esquerda_pilares_dos_cantos(figuras):
    sol = cc.solidos(figuras)
    pts = cc.envoltoria(sol, 1, 0, -1)
    assert [round(p.c, 3) for p in pts] == [0.0, 0.4, 5.6, 6.0]


def test_cadeia_interna_em_x_atravessa_os_dois_paineis(figuras):
    sol = cc.solidos(figuras)
    internas = cc.cadeias_internas(sol, figuras, 0, 1, M)
    assert len(internas) == 1
    _pos, corridas = internas[0]
    assert len(corridas) == 1
    medidas = [round((b - a) * 100, 1) for a, b in zip(corridas[0], corridas[0][1:])]
    assert medidas == [20.0, 470.0, 20.0, 470.0, 20.0]


def test_pilar_do_meio_localizado_em_y_pela_face_vizinha_mais_perto(figuras):
    sol = cc.solidos(figuras)
    internas = cc.cadeias_internas(sol, figuras, 1, 0, M)
    medidos = {0.0, 0.4, 5.6, 6.0} | {v for _p, cr in internas for cs in cr for v in cs}
    assert not ({3.0, 3.4} & {round(v, 3) for v in medidos})
    dos_pilares = cc.cadeias_dos_pilares(sol, figuras, 1, 0, M, medidos)
    assert len(dos_pilares) == 1
    pos, (cs,) = dos_pilares[0]
    assert [round(c, 3) for c in cs] == [3.0, 3.4, 5.8]
    # a linha fica no painel vizinho, a 3 mm de papel (0,15 m) da face do pilar
    assert round(abs(pos - 5.0), 3) == 0.25


def test_pilar_ja_cotado_nao_ganha_cadeia(figuras):
    sol = cc.solidos(figuras)
    medidos = {0.0, 0.4, 5.6, 6.0, 3.0, 3.4}
    assert cc.cadeias_dos_pilares(sol, figuras, 1, 0, M, medidos) == []


def test_criterios_da_envoltoria_com_os_valores_medidos_no_tqs():
    from estructo import criterios as cr
    norma = "NBR 6118:2023"
    assert cr.valor_efetivo("formas_cotagem_degrau", (), norma).valor == cc.DEGRAU_MINIMO == 0.10
    assert cr.valor_efetivo("formas_cotagem_profundidade", (), norma).valor == cc.PROFUNDIDADE_MAXIMA == 5.0
    assert cr.valor_efetivo("formas_cotagem_profundidade_pontas", (), norma).valor == cc.PROFUNDIDADE_PONTAS == 8.0


def test_profundidade_menor_tira_o_pilar_do_fundo(figuras):
    """Com o P5 sem a viga de baixo na frente (só ele no meio, a 3,00 m da face de baixo), a profundidade de 5 m o deixa
    na cadeia de baixo; com 2 m ele sai."""
    sem_vb = [f for f in figuras if f.elemento_id not in ("Vb", "Vm1")]
    sol = cc.solidos(sem_vb)
    com = [round(p.c, 3) for p in cc.envoltoria(sol, 0, 1, -1)]
    sem = [round(p.c, 3) for p in cc.envoltoria(sol, 0, 1, -1, profundidade=2.0)]
    assert 4.9 in com and 5.1 in com
    assert 4.9 not in sem and 5.1 not in sem


def test_texto_da_cota_deslocado_ao_longo_da_linha():
    """D-1486: o deslocamento anda o texto ao longo da linha e não muda a medida nem as linhas."""
    from estructo.desenho import cotas as ct
    pts = [(0.0, 0.0), (4.0, 0.0), (2.0, 1.0)]
    par = ct.ParametrosCota()
    mm = lambda v: v * M
    g0 = ct.geometria("Cota linear", pts, par, mm, "horizontal")
    g1 = ct.geometria("Cota linear", pts, par, mm, "horizontal", deslocamento=0.75)
    assert g1.valor == g0.valor and g1.linhas == g0.linhas
    assert round(g1.ponto_texto[0] - g0.ponto_texto[0], 6) == 0.75
    assert round(g1.ponto_texto[1] - g0.ponto_texto[1], 6) == 0.0
    gv = ct.geometria("Cota linear", [(0.0, 0.0), (0.0, 4.0), (1.0, 2.0)], par, mm, "vertical", deslocamento=-0.5)
    gv0 = ct.geometria("Cota linear", [(0.0, 0.0), (0.0, 4.0), (1.0, 2.0)], par, mm, "vertical")
    assert round(gv.ponto_texto[1] - gv0.ponto_texto[1], 6) == -0.5


def test_numero_sai_de_cima_do_titulo_dentro_das_chamadas():
    """Cota de 0 a 4 m na linha y = 0 (texto «400», 2 mm de altura a 1 mm da linha, em cima): um título cobrindo o meio
    (x de 1,7 a 2,3 m) empurra o número para o primeiro lugar livre, a passos de 1 mm de papel (0,05 m), alternando
    direita e esquerda; sem obstáculo fica no meio."""
    from shapely.geometry import box
    from estructo.desenho.cotas import largura_do_texto_mm
    assert cc.deslocamento_livre(0.0, 4.0, 0.0, 0, M, []) == 0.0
    titulo = box(1.7, 0.0, 2.3, 0.5)
    ocupadas = [titulo]
    d = cc.deslocamento_livre(0.0, 4.0, 0.0, 0, M, ocupadas)
    w = largura_do_texto_mm("400", 2.0) * M
    # o primeiro passo à direita em que o número (meia largura w/2) passa de 2,3 m: 2 + d − w/2 ≥ 2,3
    esperado = next(i * 0.05 for i in range(1, 40) if 2.0 + i * 0.05 - w / 2 >= 2.3 - 1e-9)
    assert abs(d - esperado) <= 0.05 + 1e-9 and d > 0
    assert not ocupadas[-1].intersection(titulo).area > (0.2 * M) ** 2
    # sem lugar dentro das chamadas: fica no meio
    assert cc.deslocamento_livre(0.0, 0.5, 0.0, 0, M, [box(-1, -1, 2, 2)]) == 0.0


def test_degrau_a_frente_tira_a_face_do_pilar_recuado():
    """D-1488 (OBRA-1 Térreo, entrega «296 31 443»): vista de baixo, a viga de trás (y = 2,00) acaba no P_t (14 cm, de
    x = 3,86 a 4,00); 17 cm adiante começa a parte da frente (y = 0), com o P_f (25 cm) na ponta. O degrau da frente,
    2 m à frente e a 17 cm da face direita do P_t, fica; essa face sai. Oráculo à mão: 0 | 3,86 | 4,17 | 4,42 | 8,00 →
    386, 31, 25 e 358 cm."""
    figs = [
        _fig("Viga", "Vt", _ret(0.0, 2.0, 3.86, 2.14)),
        _fig("Pilar", "Pt", _ret(3.86, 2.0, 4.0, 2.30)),
        _fig("Viga", "Vl", _ret(4.17, 0.25, 4.31, 2.0)),
        _fig("Pilar", "Pf", _ret(4.17, 0.0, 4.42, 0.25)),
        _fig("Viga", "Vf", _ret(4.42, 0.0, 8.0, 0.14)),
    ]
    pts = cc.envoltoria(cc.solidos(figs), 0, 1, -1)
    medidas = [round((b.c - a.c) * 100, 1) for a, b in zip(pts, pts[1:])]
    assert medidas == [386.0, 31.0, 25.0, 358.0]
