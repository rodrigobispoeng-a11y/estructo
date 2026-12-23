"""D-2539 (VI.11b2c3): barras de diafragma do pilar solto na malha regular, vizinho e seção como no .POR do TQS.

Lido do FOR0001.POR do TQS (só leitura), barras da seção A = 10⁴, b = 10, h = 0,01, em quatro malhas com empate de
distância e pilares de lados paralelos à malha:
- EST-OP-PROTENDIDAS-19V (malha de 8 m, 19 pisos): P6 (8; 8) → P2 (8; 0) e P5 (0; 8); P7 (16; 8) → P3 (16; 0) e P6,
  e não ao P8 (24; 8), que tem viga;
- EST-OP-PROTENDIDAS-5: idem; EST-PB2B-COMPLETO e EST-PB5-INC (malha de 5 m): (15; 5) → (15; 0) e (10; 5), não (20; 5).
A regra da D-2428 (preso por viga primeiro, face mais perto) só apareceu no P7 girado a 45° da EST-OP-GEOMETRIA.

Oráculo do efeito, à mão: Iz = h·b³/12 = 0,01·10³/12 = 0,8333 m⁴.
"""
from __future__ import annotations

import math

import pytest

from estructo.analitico import portico
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el

XS, YS = (0.0, 8.0, 16.0, 24.0), (0.0, 8.0, 16.0)


def _modelo(giro_p7=0.0, **criterios):
    ed = Edificio("Malha", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                      Pavimento("Piso", 3.0, 3.0, "Tipo")])
    fund, piso = ed.pavimentos
    for k, (x, y) in enumerate(((x, y) for y in YS for x in XS), start=1):
        p = el.Pilar(f"P{k}", x=x, y=y, angulo=math.radians(giro_p7) if k == 7 else 0.0,
                     nasce_pavimento_id=fund.id, morre_pavimento_id=fund.id)
        el.converter_pilar_antigo(ed, p)
        el.sincronizar_lances(ed, p)
        for lc in p.lances:
            lc.b, lc.h = (0.50, 1.00) if k in (6, 7) else (0.40, 0.40)
        ed.pilares.append(p)
    for nome, pontos in {"V1": [(x, 0.0) for x in XS], "V2": [(x, 16.0) for x in XS],
                         "V3": [(0.0, y) for y in YS], "V4": [(24.0, y) for y in YS]}.items():
        piso.vigas.append(el.Viga(nome, id=nome, b=0.20, h=0.60, pontos=pontos))
    piso.lajes.append(el.Laje("L1", contorno=[(0.0, 0.0), (24.0, 0.0), (24.0, 16.0), (0.0, 16.0)], espessura=0.20))
    proj = Projeto(edificios=[ed])
    proj.criterios += [Criterio(k, v, "edifício", ed.id) for k, v in criterios.items()]
    return proj, ed


def _faixas(proj, ed):
    s = portico.gerar(proj, ed)
    assert s.erros == []
    fx = [b for b in s.barras if b.origem and b.origem[0].motivo == "faixa_laje_pilar_solto"]
    return s, fx, {frozenset((round(s.no(n).x, 3), round(s.no(n).y, 3)) for n in (b.no_i, b.no_j)) for b in fx}


P2, P3, P5, P6, P7, P8 = (8.0, 0.0), (16.0, 0.0), (0.0, 8.0), (8.0, 8.0), (16.0, 8.0), (24.0, 8.0)


def test_vizinhos_do_19v():
    _s, _fx, pares = _faixas(*_modelo())
    assert pares == {frozenset(q) for q in ((P6, P2), (P6, P5), (P7, P3), (P7, P6))}


def test_criterio_desligado_volta_a_d2428():
    _s, _fx, pares = _faixas(*_modelo(portico_faixa_desempate_so_girado=0.0))
    assert frozenset((P7, P8)) in pares and frozenset((P7, P6)) not in pares


def test_pilar_girado_segue_a_d2428():
    """P7 girado a 45°: entre os quatro a 8,00 m, os presos por viga primeiro: P3 (y = 0) e, a 90°, o P8."""
    _s, _fx, pares = _faixas(*_modelo(giro_p7=45.0))
    assert frozenset((P7, P3)) in pares and frozenset((P7, P8)) in pares and frozenset((P7, P6)) not in pares


def test_secao_da_barra_de_diafragma():
    s, fx, _pares = _faixas(*_modelo())
    secoes = {x.id: x for x in s.secoes}
    assert len(fx) == 4
    for b in fx:
        sc = secoes[b.secao_id]
        assert sc.iz == pytest.approx(0.01 * 10.0 ** 3 / 12.0) and (sc.iy, sc.j) == (0.0, 0.0)
        assert sc.area >= 1.0e3


def test_secao_do_painel_com_o_criterio_desligado():
    s, fx, _pares = _faixas(*_modelo(portico_faixa_secao_tqs=0.0))
    secoes = {x.id: x for x in s.secoes}
    assert all((secoes[b.secao_id].area, secoes[b.secao_id].iz) == pytest.approx((8.0 * 0.20, 0.20 * 8.0 ** 3 / 12.0))
               for b in fx)


@pytest.mark.parametrize("graus, girada", [(0.0, False), (90.0, False), (0.5, False), (30.0, True), (45.0, True)])
def test_secao_girada(graus, girada):
    c, s = math.cos(math.radians(graus)), math.sin(math.radians(graus))
    pol = [(x * c - y * s, x * s + y * c) for x, y in ((-0.3, -0.15), (0.3, -0.15), (0.3, 0.15), (-0.3, 0.15))]
    assert portico._secao_girada(pol) is girada
