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
