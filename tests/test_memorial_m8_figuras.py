"""U.15r (M.8b, 28/11/2026): figura da seção do pilar no memorial. O desenho sai da própria seção dimensionada (o
contorno e as barras do arranjo adotado), sem cálculo novo; o PDF desenha em escala e monocromático.

Conferência à mão, caso A do `test_memorial_m1_pilares` (20 × 50 cm, cobrimento 3,0 cm, estribo φ 5, 12 φ 10):
- contorno de 0,20 × 0,50 m (quatro vértices em ±0,10 e ±0,25);
- 12 barras de raio 5 mm; o eixo da barra de canto fica a c + φt + φ/2 = 0,030 + 0,005 + 0,005 = 0,040 m das faces:
  x = ±(0,10 − 0,04) = ±0,06 m e y = ±(0,25 − 0,04) = ±0,21 m.
"""
from __future__ import annotations

import pytest

from estructo import memoria as me
from estructo.pilares.calculadora import DadosPilar, calcular
from estructo.pilares.memoria_pilar import memoria_do_pilar
from estructo.pilares.opcoes import OpcoesPilar
from estructo.pilares.processamento import LanceProcessado, PilarProcessado


@pytest.fixture(scope="module")
def memoria():
    # D-2448: o arranjo da conferência à mão (12 φ 10) é o da envoltória mínima pelo octógono circunscrito
    d = DadosPilar(b=0.20, h=0.50, comprimento=3.0, le_x=3.0, le_y=3.0, fck=30.0, cobrimento=0.03, n=1200.0,
                   mx_topo=20.0, my_topo=10.0, vx=20.0, vy=30.0, opcoes=OpcoesPilar(envoltoria_circunscrita=True))
    la = LanceProcessado("T", "Térreo", 0.0, 3.0, 0.20, 0.50, [], calcular(d))
    return memoria_do_pilar(PilarProcessado("p1", "P1", [la]), fck=30.0, cobrimento=0.03)


def _figura(m):
    return next(b for s in m.secoes for b in s.blocos if isinstance(b, me.Figura))


def test_figura_da_secao_do_pilar(memoria):
    f = _figura(memoria)
    assert "12 φ 10" in f.legenda and "20 × 50 cm" in f.legenda
    (contorno,) = f.poligonos
    xs, ys = sorted({round(x, 6) for x, _y in contorno}), sorted({round(y, 6) for _x, y in contorno})
    assert xs == [-0.10, 0.10] and ys == [-0.25, 0.25]
    assert len(f.circulos) == 12 and all(c[2] == pytest.approx(0.005) for c in f.circulos)
    cantos = {(round(abs(x), 4), round(abs(y), 4)) for x, y, _r, _cheio in f.circulos}
    assert (0.06, 0.21) in cantos


def test_figura_ida_e_volta_e_no_pdf(memoria, tmp_path):
    from estructo.desenho import memorial_pdf as mp
    from estructo.modelo import Edificio, Pavimento, Projeto
    from estructo.modelo import emissao as em
    from tests.test_saida_folha_p7f import _conteudo_pdf
    volta = me.Memoria.de_dict(memoria.para_dict())
    assert _figura(volta).circulos == _figura(memoria).circulos
    ed = Edificio("E", pavimentos=[Pavimento("Térreo", 0.0, 3.0, "Térreo")])
    for nivel in (mp.INTERMEDIARIO, mp.COMPLETO):
        caminho = tmp_path / f"{nivel}.pdf"
        mp.gerar_pdf(Projeto(edificios=[ed]), ed, em.Folha("M", em.CONTEUDO_MEMORIAL, "A4"), [memoria], caminho, nivel)
        texto = _conteudo_pdf(caminho).decode("cp1252", errors="replace")
        assert "Seção transversal" in texto, nivel
