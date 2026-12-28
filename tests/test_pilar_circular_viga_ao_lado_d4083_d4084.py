"""D-4083 e D-4084 (VI.11j6, 26/12/2026): o pilar circular na grelha é o polígono de 16 lados, e a laje presa no centro dele tem a
ligação da laje lisa também quando uma viga passa ao lado.

Oráculo do TQS V25: FOR0003M a FOR0005M.GRE e FOR0005MSE.GRE da OBRA-9 (só no material privado), P26 Ø 40 com a V207 e a V211 a 23 e 22 cm
do centro: as linhas da laje entram no pilar nos pontos do polígono e, do nó do centro, sai uma ligação ao pilar com o giro transversal
de 3883 tf·m/rad (1 tf = 10 kN) = 4·1,1·Ecs(C30)·I/3,63, com I = 1,1935·10⁻³ m⁴, a inércia do polígono (o círculo daria 4088).

À mão, R = 0,20 e vértices a cada 22,5°:
- linha y = 0,148 acima do centro: o lado de (0,14142; 0,14142) a (0,07654; 0,18478) é cortado em x = 0,13157 (conta na D-3912); no
  círculo, x = √(0,20² − 0,148²) = 0,13452;
- I do polígono = (16/24)·R⁴·sen 22,5°·(2 + cos 22,5°) = 1,1935·10⁻³ m⁴ (conta na D-3912);
- giro transversal da ligação, com um lance de 3,00 m embaixo e outro em cima, Σ = 2/3: k = 4·1,1·Ecs·I·2/3."""
import math

import pytest

from estructo import criterios as cr
from estructo.analitico import modelo_vi, portico
from estructo.analitico.solver import snapshot as ss
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from tests.test_grelha_pavimento import _caso, _gerar, _pilar


@pytest.mark.parametrize("chave", ["grelha_pilar_circular_poligono", "portico_vi_laje_lisa_viga_ao_lado"])
def test_criterios_ligados_por_padrao(chave):
    assert cr.POR_CHAVE[chave].padrao == 1.0


@pytest.mark.parametrize("ligado, x", [(1.0, 0.13157), (0.0, 0.13452)])
def test_face_da_laje_no_poligono_de_16_lados(ligado, x):
    proj, ed, cob, _laje = _caso(0.5)
    fund = ed.pavimentos[0]
    p = _pilar(ed, "P9", 2.0, 1.352, fund, fund, b=0.40, h=0.40)           # a linha y = 1,50 passa a 0,148 do centro
    p.forma = "Circular"
    proj.criterios.append(Criterio("grelha_pilar_circular_poligono", ligado, "edifício", ed.id))
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    faces = sorted({round(n.x - 2.0, 4) for n in s.nos if abs(n.y - 1.5) < 1e-6 and abs(n.x - 2.0) < 0.14
                    and abs(n.x - 2.0) > 0.128})
    assert faces == pytest.approx([-x, x], abs=6e-4)


def _vi(afastamento, ligado=1.0):
    ed = Edificio("D-4084", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Piso 1", 3.0, 3.0, "Tipo"),
                                                      Pavimento("Piso 2", 6.0, 3.0, "Cobertura")])
    ed.modelo_estrutural = "VI"
    ed.fck_pilares = 30.0
    fund, piso, cob = ed.pavimentos
    piso.fck = cob.fck = 30.0
    for nome, x, y in (("P1", 0.0, 0.0), ("P2", 8.0, 0.0), ("P3", 0.0, 8.0), ("P4", 8.0, 8.0), ("P5", 4.0, 4.0)):
        p = el.Pilar(nome, x=x, y=y, nasce_pavimento_id=fund.id, morre_pavimento_id=cob.id)
        el.converter_pilar_antigo(ed, p)
        el.sincronizar_lances(ed, p)
        if nome == "P5":
            p.forma = "Circular"
        for lc in p.lances:
            lc.b = lc.h = 0.40
        ed.pilares.append(p)
    for pav in (piso, cob):
        y = 4.0 + afastamento
        for nome, pts in (("V1", [(0.0, 0.0), (8.0, 0.0)]), ("V2", [(0.0, 8.0), (8.0, 8.0)]), ("V3", [(0.0, 0.0), (0.0, 8.0)]),
                          ("V4", [(8.0, 0.0), (8.0, 8.0)]), ("V5", [(0.0, y), (8.0, y)])):
            pav.vigas.append(el.Viga(nome, b=0.20, h=0.50, pontos=pts))
        pav.lajes.append(el.Laje("L1", contorno=[(0.0, 0.0), (8.0, 0.0), (8.0, 8.0), (0.0, 8.0)], espessura=0.18))
    proj = Projeto(edificios=[ed], criterios=[Criterio(k, v, "edifício", ed.id) for k, v in (
        ("G11_apoio_elastico_continuo", 0.0), ("portico_vi_p1_modulo_tangente", 0.0), ("portico_vi_laje_lisa_viga_ao_lado", ligado))])
    vi = modelo_vi.incorporar_lajes(proj, ed, portico.gerar(proj, ed))
    z = {n.id: n.z for n in vi.nos}
    return vi, [b for b in vi.barras if b.origem and b.origem[0].motivo == "vi_laje_lisa_p1" and abs(z[b.no_i] - 3.0) < 0.1]


def test_ligacao_da_laje_lisa_com_a_viga_ao_lado():
    vi, lig = _vi(0.22)
    assert len(lig) == 1
    b = lig[0]
    s, mat = next(x for x in vi.secoes if x.id == b.secao_id), next(x for x in vi.materiais if x.id == b.material_id)
    e = mat.fator_e * ss.modulos(mat.fck)[0]
    ecs = (0.8 + 0.2 * 30 / 80) * 5600 * math.sqrt(30) * 1e3
    inercia = 16 / 24 * 0.20 ** 4 * math.sin(math.pi / 8) * (2 + math.cos(math.pi / 8))
    assert 4 * 1.1 * ecs * inercia / 3.63 == pytest.approx(38830.0, rel=1e-3)      # a do TQS, no P26 da OBRA-9
    k = 4 * 1.1 * ecs * inercia * 2 / 3
    assert e * s.iy / 0.10 == pytest.approx(k / 2, rel=1e-3)               # k nas duas pontas, como na D-2593
    assert e * s.iz / 0.10 == pytest.approx(k / 2, rel=1e-3)


@pytest.mark.parametrize("afastamento, ligado", [(0.22, 0.0), (0.0, 1.0)])
def test_sem_o_criterio_ou_com_a_viga_no_centro_nao_ha_a_ligacao(afastamento, ligado):
    assert _vi(afastamento, ligado)[1] == []
