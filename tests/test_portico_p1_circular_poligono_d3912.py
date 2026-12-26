"""D-3912 (VI.11j5, 26/12/2026): P1 da viga no pilar circular pelo polígono de 16 lados do TQS, e pela seção inteira quando
a viga passa ao lado do círculo.

Oráculo do TQS V25: OBRA-9 (só no material privado), P26 Ø 40 em três plantas. No GREFOR, a viga a 14,8 cm do centro sai com
Lapo = 0,40 e Capo = 0,263 m; as que passam ao lado do círculo (eixo a 22 e 23 cm) têm no .GRE a P1 da inércia do pilar.

À mão, no caso da D-2044 (REDMOL 1, Σ = 1/3, fator 0,75, módulo 1,1), R = 0,20 e vértices a cada 22,5°:
- eixo a 0,148 do centro: o lado de (0,14142; 0,14142) a (0,07654; 0,18478) corta y = 0,148 em x = 0,14142 − 0,06488 ×
  (0,148 − 0,14142)/0,04336 = 0,13157, e Capo = 0,26314; Leqv = 1,5 × 0,19 = 0,285; I = 0,75·0,285·0,26314³/12/3/1,1;
- eixo a 0,25 (a face da viga a 0,155 do centro): I da seção = 16 triângulos R, R, 22,5° em torno de um eixo pelo centro =
  (16/24)·R⁴·sen 22,5°·(2 + cos 22,5°) = 1,1935·10⁻³ m⁴ (o círculo cheio tem 1,2566·10⁻³); I = 0,75·1,1935·10⁻³/3/1,1."""
import math

import pytest

from estructo import criterios as cr
from estructo.analitico import portico
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from test_portico_viga_cobre_pilar_d1525 import _pilar, _topo_do_pilar


def _inercias(y, **crit):
    ed = Edificio("D-3912", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                      Pavimento("Piso 1", 3.0, 3.0, "Cobertura")])
    ed.modelo_estrutural = "VI"                                        # a viga ao lado do pilar só tem P1 no Modelo VI (D-1811)
    fund, piso = ed.pavimentos
    _pilar(ed, "P1", 0.0, 0.0, fund, fund)
    _pilar(ed, "P3", 8.0, 0.0, fund, fund)
    p2 = _pilar(ed, "P2", 4.0, y, fund, fund)
    p2.forma = "Circular"
    for lc in p2.lances:
        lc.b, lc.h = 0.40, 0.40
    va = el.Viga("VA", b=0.19, h=0.50, pontos=[(0.0, 0.0), (8.0, 0.0)])
    piso.vigas.append(va)
    proj = Projeto(edificios=[ed])
    proj.criterios = [Criterio(k, float(v), "edifício", ed.id) for k, v in ({"portico_vi_p1_modulo_tangente": 0} | crit).items()]
    snap = portico.gerar(proj, ed)
    topo = _topo_do_pilar(snap, p2)
    return [m.inercia for b in snap.barras if b.origem and b.origem[0].elemento_id == va.id
            for no, m in ((b.no_i, b.mola_i), (b.no_j, b.mola_j)) if no == topo.id and m is not None]


def test_criterio_ligado_por_padrao():
    assert cr.POR_CHAVE["portico_p1_circular_poligono"].padrao == 1.0


def test_eixo_dentro_do_circulo_pelas_cordas_do_poligono():
    assert _inercias(0.148) == pytest.approx([0.75 * 0.285 * 0.26314 ** 3 / 12 / 3 / 1.1] * 2, rel=1e-3)


@pytest.mark.parametrize("y", [0.25, 0.22, -0.23])
def test_viga_ao_lado_do_circulo_pela_secao_do_pilar(y):
    secao = 16 / 24 * 0.20 ** 4 * math.sin(math.pi / 8) * (2 + math.cos(math.pi / 8))
    assert secao == pytest.approx(1.1935e-3, rel=1e-4)
    assert _inercias(y) == pytest.approx([0.75 * secao / 3 / 1.1] * 2, rel=1e-3)


def test_sem_o_criterio_vale_a_regra_anterior():
    ligada, antes = _inercias(0.25), _inercias(0.25, portico_p1_circular_poligono=0)
    assert len(antes) == 2 and antes[0] != pytest.approx(ligada[0], rel=0.01)
