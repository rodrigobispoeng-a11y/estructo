"""T.4h: encontros de vigas desenhados como o TQS, pelos edifícios de teste EST-ENC-… (montados e processados no TQS
V26.8.42 sem edição à mão, 29/11/2026; fôrma FOR0003.DWG lida por `tqs.formas_dwg`, fora do repositório).

Oráculos: as medidas da camada VIGAS da fôrma do TQS, escritas à mão aqui, e as contas de geometria ao lado.

- EST-ENC-CANTOS, célula A (cópia da V203/V213 do Guilherme-Anna): A 19/80 de (0; 0) a (6; 0); B 12/80 de (0; 0) a
  (−0,027; 6,70), apoiada na ponta da A. No TQS a A termina na face de fora da B, x = −0,060 (a face da B passa em
  x = −0,06 − 0,027·y/6,70: em y = ±0,095, −0,0596 e −0,0604), e a B termina na face de baixo da A, y = −0,095.
  Antes o Estructo levava a A até x = −0,087 (o canto do outro extremo da B) e a B até y = −0,102.
- EST-ENC-CIRCULAR, célula B (V212 em esquadro): viga 45/30 de (12; 0) a (12; 3,423) com vértice em y = 1,244 sobre um
  pilar 19 × 30 centrado no eixo. O TQS desenha as duas faces contínuas (x = 11,775 e 12,225) e o pilar; nenhum traço
  atravessado. Antes o Estructo desenhava um traço em y = 1,244, de x = 12,095 (face do pilar) a 12,225 (face da viga).
- EST-ENC-CIRCULAR, célula A (V211/V212): 45/30 de (0; 0) a (−0,019; 4,684), 12/30 de (0; 0) a (5,955; 0) apoiada
  nela, mesmo fundo. O TQS não desenha a linha da ponta da 12/30 encostada na face da 45/30 (fora de esquadro: a ponta
  fica a até 0,5 mm da face nos 12 cm).
"""
import math

import pytest

from estructo import planta as pl
from estructo.geometria import poligonos as pg
from estructo.tqs import formas_dxf as fd


def _viga(ident, eixo, b, alturas):
    from estructo.geometria.solidos import faixa_viga
    return (ident, tuple(eixo), tuple(faixa_viga(a, c, b) for a, c in zip(eixo, eixo[1:])), alturas)


def _caixa(anel):
    xs, ys = [p[0] for p in anel], [p[1] for p in anel]
    return min(xs), min(ys), max(xs), max(ys)


def test_canto_sem_pilar_com_viga_fora_de_esquadro():
    a = _viga("A", [(0, 0), (6, 0)], 0.19, (-0.8, 0.0))
    b = _viga("B", [(0, 0), (-0.027, 6.70)], 0.12, (-0.8, 0.0))
    r = pl.acabamento_dos_encontros([a, b], apoios={"B": {"A"}})
    x0, y0, x1, y1 = _caixa(r["A"][0])
    assert x0 == pytest.approx(-0.060, abs=5e-4)         # TQS: x = −0,060 (antes −0,087)
    assert (y0, x1, y1) == pytest.approx((-0.095, 6.0, 0.095), abs=1e-6)
    # a B é recortada pela A (que a recebe): o desenho junto, A ∪ B, desce até a face de baixo da A, y = −0,095
    # (antes −0,102, a B passava da A) e não vai além da face de fora da B na esquerda
    todos = [p for anel in r["A"] + r["B"] for p in anel]
    assert min(p[1] for p in todos) == pytest.approx(-0.095, abs=5e-4)
    assert min(p[0] for p in todos if p[1] < 0.1) == pytest.approx(-0.0604, abs=5e-4)


def test_viga_mais_larga_que_o_pilar_sem_traco_atravessado():
    v = _viga("V", [(12, 0), (12, 1.244), (12, 3.423)], 0.45, (-0.3, 0.0))
    pilar = [(11.905, 1.094), (12.095, 1.094), (12.095, 1.394), (11.905, 1.394)]
    aneis = pl.acabamento_dos_encontros([v], [pilar])["V"]
    fora = max(aneis, key=lambda r: abs(pg.area_assinada(r)))
    assert _caixa(fora) == pytest.approx((11.775, 0.0, 12.225, 3.423))
    # nenhuma aresta atravessada em y = 1,244 (antes: de 12,095 a 12,225, ida e volta)
    arestas = pl.arestas_visiveis({"V": aneis}, {"V": -0.3})["V"]
    assert not [s for s in arestas if abs(s[0][1] - 1.244) < 1e-6 and abs(s[1][1] - 1.244) < 1e-6]
    # o anel de fora tem só as duas faces e as duas pontas (área 0,45 × 3,423 = 1,54035 m²)
    assert abs(pg.area_assinada(fora)) == pytest.approx(0.45 * 3.423, rel=1e-6)


def test_ponta_encostada_na_face_fora_de_esquadro_sem_linha():
    larga = _viga("L", [(0, 0), (-0.019 * 1.244 / 4.684, 1.244)], 0.45, (-0.3, 0.0))
    estreita = _viga("E", [(0, 0), (5.955, 0)], 0.12, (-0.3, 0.0))
    c = pl.acabamento_dos_encontros([larga, estreita], apoios={"E": {"L"}})
    arestas = pl.arestas_visiveis(c, {"L": -0.3, "E": -0.3})["E"]
    perto = [s for s in arestas if all(abs(p[0] - 0.225) < 3e-3 for p in s)]
    assert perto == []                                   # TQS: sem a linha da ponta na face da 45/30


def test_face_fora_de_esquadro_cobre_a_ponta_na_conferencia():
    """A ponta da A (x = −0,06, de y = 0 a −0,095) contra a face da B fora de esquadro, inteira de y = −0,095 a 6,70:
    no trecho comum a face da B fica a até 0,4 mm (0,027 × 0,095 / 6,70 + o desvio do eixo); coberta. A mesma face
    2 mm ao lado não cobre."""
    face_b = ((-0.06 + 0.027 * 0.095 / 6.70, -0.095), (-0.06 - 0.027, 6.70))
    assert fd._trechos_descobertos((-0.06, 0.0), (-0.06, -0.095), [face_b], 1e-3) == []
    longe = ((face_b[0][0] - 0.002, face_b[0][1]), (face_b[1][0] - 0.002, face_b[1][1]))
    sobra = fd._trechos_descobertos((-0.06, 0.0), (-0.06, -0.095), [longe], 1e-3)
    assert sum(math.dist(*s) for s in sobra) == pytest.approx(0.095)
