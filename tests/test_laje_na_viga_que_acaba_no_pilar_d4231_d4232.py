"""VI.11j7: a viga que acaba no pilar escolhido como apoio, desenhada só até o eixo da outra viga, e a laje que chega ali.

Oráculo: o P28 do Superior da OBRA-15 no TQS V25 (só no material privado), pilar 19 × 50, V903 e V907 50/30.
- D-4231 (FOR0001.POR, barra 1378; FOR0006MSE.GRE, nó 1729): a V903 é desenhada até o eixo da V907, a 15,5 cm do centro e 6 cm antes da
  face. O TQS a leva para dentro do pilar até a face menos 0,3·h: 0,095 − 0,3 × 0,30 = 0,005 m do centro. Antes ela saía do ponto
  desenhado (0,155), como se passasse ao lado do pilar.
- D-4232 (FOR0006MSE.GRE, RIGID 3190 e 3191): a linha da laje que corta o pilar vai ao nó da V903 (1729), a 5 mm do centro, que chega ao
  pilar pela P1 dela (4881), e não direto ao pilar."""
import math

import pytest

from estructo import criterios as cr
from estructo.analitico import grelha, modelo_vi, portico
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from tests.test_grelha_pavimento import _pilar

APOIO, EIXO_V907, Y_LINHA = 0.095 - 0.3 * 0.30, 0.155, 0.16


def _caso(declarado=True, **crit):
    ed = Edificio("D-4231", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    ed.modelo_estrutural = "VI"
    fund, cob = ed.pavimentos
    p28 = _pilar(ed, "P28", 0.0, 0.0, fund, fund, b=0.19, h=0.50)
    for nome, x, y in (("P1", 6.0, 0.0), ("P2", EIXO_V907, -5.0), ("P3", EIXO_V907, 5.0), ("P4", -3.0, 0.0), ("P5", -3.0, 5.0), ("P6", 6.0, 5.0)):
        _pilar(ed, nome, x, y, fund, fund, b=0.30, h=0.30)
    v903 = el.Viga("V903", b=0.50, h=0.30, pontos=[(EIXO_V907, 0.0), (6.0, 0.0)], apoios=[p28.id] if declarado else [])
    cob.vigas += [v903, el.Viga("V907", b=0.50, h=0.30, pontos=[(EIXO_V907, -5.0), (EIXO_V907, 5.0)], apoios=[p28.id]),
                  el.Viga("V1", b=0.20, h=0.50, pontos=[(-3.0, 5.0), (6.0, 5.0)]), el.Viga("V2", b=0.20, h=0.50, pontos=[(-3.0, 0.0), (-3.0, 5.0)])]
    cob.lajes.append(el.Laje("L1", contorno=[(-3.0, 0.0), (6.0, 0.0), (6.0, 5.0), (-3.0, 5.0)], espessura=0.15))
    crit = {"grelha_espacamento_macica": 0.5, "grelha_origem_y": Y_LINHA, **crit}
    return Projeto(edificios=[ed], criterios=[Criterio(k, v, "edifício", ed.id) for k, v in crit.items()]), ed, cob, v903


def _no_do_p28(s):
    return next(n.id for n in s.nos if math.dist((n.x, n.y, n.z), (0.0, 0.0, 3.0)) < 1e-6 and any(
        n.id in (b.no_i, b.no_j) for b in s.barras if b.origem and b.origem[0].motivo == "lance_pilar"))


@pytest.mark.parametrize("declarado, x", [(True, APOIO), (False, EIXO_V907)])
def test_a_viga_entra_no_pilar_escolhido_ate_a_face_menos_03h(declarado, x):
    proj, ed, _cob, v903 = _caso(declarado)
    s = portico.gerar(proj, ed)
    assert s.erros == []
    pilar, offs = _no_do_p28(s), {o.id: o.vetor for o in s.offsets}
    pontas = [offs[b.offset_i] for b in s.barras if b.origem and b.origem[0].elemento_id == v903.id and b.no_i == pilar]
    assert len(pontas) == 1 and pontas[0][:2] == pytest.approx((x, 0.0), abs=1e-9)


@pytest.mark.parametrize("ligado", [1.0, 0.0])
def test_a_laje_vai_ao_no_da_viga_a_5_mm_do_centro(ligado):
    proj, ed, cob, v903 = _caso(portico_vi_laje_no_apoio_junto_do_centro=ligado)
    pav, oc, nv = next(k for k in grelha.grelhas_da_transferencia(ed) if k[0] == cob.id)
    vi = modelo_vi.incorporar_lajes(proj, ed, portico.gerar(proj, ed), grelhas=[(pav, oc, nv, grelha.gerar(proj, ed, pav, oc, nv))], mapas={})
    nos, pilar = {n.id: n for n in vi.nos}, _no_do_p28(vi)
    faces = {n.id for n in vi.nos if abs(n.y - Y_LINHA) < 1e-3 and abs(abs(n.x) - 0.095) < 1e-3}
    alvos = {b.no_j if b.no_i in faces else b.no_i for b in vi.barras if b.tipo == "elo_rigido" and len({b.no_i, b.no_j} & faces) == 1}
    da_viga = {b.no_i for b in vi.barras if b.origem and b.origem[0].elemento_id == v903.id and b.origem[0].motivo == "trecho_viga"
               and abs(nos[b.no_i].x) < 0.01}
    p1 = [b for b in vi.barras if b.origem and b.origem[0].motivo == "vi_viga_p1_central" and pilar in (b.no_i, b.no_j)]
    assert len(faces) == 2 and len(alvos) == 1 and len(da_viga) == 1
    if ligado:
        assert alvos == da_viga != {pilar} and len(p1) == 1
    else:
        assert alvos == da_viga == {pilar} and p1 == []


def test_criterio_no_catalogo_ligado():
    d = cr.POR_CHAVE["portico_vi_laje_no_apoio_junto_do_centro"]
    assert d.padrao == 1.0 and (d.minimo, d.maximo) == (0.0, 1.0)
