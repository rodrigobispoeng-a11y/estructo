"""OBRA-3 R02, lajes da Cobertura (10/12/2026): laje em «U» recusada pelo detalhamento automático.

- a tarja «NÃO DETALHADA» da laje em «L»/«U» fica no quadrado do círculo inscrito em volta do polo de
  inacessibilidade, não na caixa inteira (a faixa da L314 passava pelas lajes vizinhas e saía da planta);
- com a armação das duas faces importada do TQS, a laje recusada já tem as barras dele na planta: leva nome e «h=»
  dentro do contorno, longe das barras e chamadas, e não a tarja.
"""
from __future__ import annotations

from types import SimpleNamespace as NS

import pytest

from estructo.aplicacoes import laje_desenho as ld
from estructo.geometria import poligonos as pg


def test_tarja_da_laje_retangular_na_caixa():
    assert ld._caixa_da_tarja([(0, 0), (4, 0), (4, 3), (0, 3)]) == (0, 0, 4, 3)


def test_tarja_da_laje_em_u_no_quadrado_inscrito():
    """«U» de 6 × 4 m com braços e base de 1 m: o ponto mais longe das bordas fica no canto de dentro entre a base e um
    braço (a ≈ 0,59 m das faces, a √2·0,59 do canto de dentro); o quadrado tem o centro dentro da laje e o lado de
    2 × essa distância, bem menor que a caixa de 6 × 4."""
    u = [(0, 0), (6, 0), (6, 4), (5, 4), (5, 1), (1, 1), (1, 4), (0, 4)]
    x0, y0, x1, y1 = ld._caixa_da_tarja(u)
    assert x1 - x0 == pytest.approx(y1 - y0)
    assert 1.0 <= x1 - x0 <= 1.25
    assert pg.ponto_no_poligono(((x0 + x1) / 2, (y0 + y1) / 2), u) == pg.DENTRO


def test_nome_da_laje_recusada_dentro_e_fora_da_barra():
    """Faixa de 11 × 2 m (como a L301, de 0,97 m, em escala maior) com uma barra horizontal no meio dela, de ponta a ponta: o nome e o «h=16»
    ficam dentro da faixa e de um lado só da barra."""
    from estructo.desenho import documento as dd
    from estructo.desenho.ferro_desenho import Ferro
    faixa = [(0.0, 0.0), (11.0, 0.0), (11.0, 2.0), (0.0, 2.0)]
    laje = NS(id="l1", nome="L301", contorno=faixa, espessura=0.16)
    pav = NS(id="p", lajes=[laje])
    doc = dd.DocumentoDesenho(tipo="armadura_laje", nome="t", escala=50)
    doc.objetos.append(dd.ObjetoDesenho(nivel=ld.N_FERRO, ferro=Ferro(pontos=[(0.0, 1.0), (11.0, 1.0)], bitola=6.3)))
    import estructo.modelo.pavimento_tipo as pt
    original = pt.ler
    pt.ler = lambda lj, _p, _o: NS(espessura=lj.espessura)
    try:
        ld._nomear_recusadas([doc], pav, [NS(laje_id="l1", nome="L301")])
    finally:
        pt.ler = original
    textos = [o.anotacao for o in doc.objetos if o.nivel == ld.N_NOME]
    assert [t.texto for t in textos] == ["L301", "h=16"]
    ys = [t.pontos[0][1] for t in textos]
    assert all(0.0 < y < 2.0 for y in ys)
    assert all(y > 1.0 for y in ys) or all(y < 1.0 for y in ys)
