"""D-3128 (VI.11h6): borda comum da laje maciça com a nervurada, sem viga entre elas.

Oráculo de campo: FOR0009M.GRE e FOR0004M.GRE do TQS V26 da OBRA-8 (só no material privado): uma barra de 1,75 cm (1/20 da malha de 35 cm) corre pela
borda, com a altura da maciça, e as pontas das duas malhas são nós dela.

Caso à mão: nervurada de x = 0 a 2,60 (a de `test_grelha_nervurada`) e maciça de 12 cm de x = 2,60 a 4,55, com vigas 20 × 50 no contorno e nenhuma
em x = 2,60. A malha padrão da maciça é de 35 cm: barra de 1,75 cm."""
import math

import pytest

from estructo.analitico import grelha
from estructo.analitico.solver import snapshot as ss
from estructo.modelo import Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from estructo.modelo.formas_nervura import FormaNervura
from tests.test_grelha_pavimento import _pilar

BORDA = 2.60


def _caso(viga_na_borda=False, espessura=0.12):
    ed = Edificio("Borda", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                      Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    proj = Projeto(edificios=[ed])
    fund, cob = ed.pavimentos
    for i, (x, y) in enumerate(((0.0, 0.0), (4.55, 0.0), (4.55, 1.95), (0.0, 1.95)), start=1):
        _pilar(ed, f"P{i}", x, y, fund, fund)
    linhas = [("V1", [(0.0, 0.0), (4.55, 0.0)]), ("V2", [(0.0, 1.95), (4.55, 1.95)]), ("V3", [(0.0, 0.0), (0.0, 1.95)]),
              ("V4", [(4.55, 0.0), (4.55, 1.95)])]
    if viga_na_borda:
        linhas.append(("V5", [(BORDA, 0.0), (BORDA, 1.95)]))
    for nome, pts in linhas:
        cob.vigas.append(el.Viga(nome, b=0.20, h=0.50, pontos=pts))
    forma = FormaNervura("C65", "Teste", "bidirecional", 0.21, 0.65, 0.60, 0.56, 0.65, 0.60, 0.56)
    cob.lajes.append(el.Laje("L1", tipo="Nervurada", contorno=[(0.0, 0.0), (BORDA, 0.0), (BORDA, 1.95), (0.0, 1.95)], espessura=0.25,
                             nervura=el.NervuraLaje(forma, 0.04, 0.0, 0.0, [el.VazioLaje(c) for c in ((0.975, 0.975), (1.625, 0.975))])))
    cob.lajes.append(el.Laje("L2", tipo="Maciça", contorno=[(BORDA, 0.0), (4.55, 0.0), (4.55, 1.95), (BORDA, 1.95)], espessura=espessura))
    return proj, ed, cob


def _da_borda(s):
    return [b for b in s.barras if b.origem and b.origem[0].motivo == "borda_macica_nervurada"]


def test_barra_corre_pela_borda_inteira_com_a_secao_do_tqs():
    proj, ed, cob = _caso()
    s = grelha.gerar(proj, ed, cob.id, 1)
    assert s.erros == []
    nos = {n.id: n for n in s.nos}
    secoes = {x.id: x for x in s.secoes}
    barras = _da_borda(s)
    assert all(abs(nos[n].x - BORDA) < 1e-6 for b in barras for n in (b.no_i, b.no_j))
    comprimento = sum(math.dist((nos[b.no_i].x, nos[b.no_i].y), (nos[b.no_j].x, nos[b.no_j].y)) for b in barras)
    assert comprimento <= 1.95 + 1e-6 and len(barras) >= 3
    for b in barras:
        sec = secoes[b.secao_id]
        assert sec.area == pytest.approx(0.0175 * 0.12, rel=1e-9)
        assert sec.iy == pytest.approx(0.0175 * 0.12 ** 3 / 12, rel=1e-9)


def test_as_duas_lajes_se_entregam_a_carga_na_borda():
    """Cada ponta de linha das duas malhas na borda é nó da barra, e a flecha é uma só ao longo dela."""
    proj, ed, cob = _caso()
    s = grelha.carregada(proj, ed, cob.id, 1, 0)
    nos = {n.id: n for n in s.nos}
    da_borda = {n for b in _da_borda(s) for n in (b.no_i, b.no_j)}
    pontas = {n for b in s.barras if b.tipo == "grelha_laje" and b.origem[0].motivo != "borda_macica_nervurada" for n in (b.no_i, b.no_j)
              if abs(nos[n].x - BORDA) < 1e-6 and 0.10 < nos[n].y < 1.85}          # fora das vigas
    assert pontas and pontas <= da_borda
    r = ss.resolver_snapshot(s, "PP")
    # nenhuma junta: ao longo da borda a flecha é uma curva só, sem salto entre os nós da maciça e os da nervurada
    z = [r.deslocamentos[n][2] for n in sorted(da_borda, key=lambda n: nos[n].y)]
    saltos = [abs(b - a) for a, b in zip(z, z[1:])]
    assert max(saltos) < 0.6 * max(map(abs, z))


def test_com_viga_na_borda_nao_ha_barra():
    proj, ed, cob = _caso(viga_na_borda=True)
    assert _da_borda(grelha.gerar(proj, ed, cob.id, 1)) == []


def test_a_carga_nao_muda():
    """A barra não tem carga própria: a maciça mais grossa em 4 cm soma 25 · 0,04 · 1,85 · 1,75 = 3,2375 kN."""
    total = []
    for h in (0.12, 0.16):
        proj, ed, cob = _caso(espessura=h)
        s = grelha.carregada(proj, ed, cob.id, 1, 0)
        r = ss.resolver_snapshot(s, "PP")
        total.append(sum(v[2] for v in r.reacoes.values()))
    assert total[1] - total[0] == pytest.approx(3.2375, rel=0.03)
