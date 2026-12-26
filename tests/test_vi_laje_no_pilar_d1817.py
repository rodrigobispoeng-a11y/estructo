"""D-1817 (11/12/2026, OBRA-9): no Modelo VI, o nó de laje que fica dentro do pilar, ligado na grelha às pontas da viga
pelo trecho rígido (`elo_rigido` «trecho_rigido_viga», que não entra no pórtico), liga ao nó do pilar por elo rígido,
como as barras RIGID do .GRE do TQS no pilar. Antes ficava solto, só com as barras de laje: na OBRA-9 os nós de laje
dentro do P20, do P18 e do P203 do Superior desciam 26 a 48 mm com o pilar parado.

Caso: quadrado 6 × 6 m, pilares 40 × 40 nos cantos e o P5 em (3; 0,05), com a V1 (eixo y = 0) passando 5 cm fora
do centro dele (como a V216 no P20 da OBRA-9), vigas de borda 20 × 50 e a laje L1 (12 cm) no Piso 1, em Modelo VI.

A grelha gerada para esse caso começa a laje na face do P5; a da OBRA-9 (treliçada com ponta plastificada) leva a barra
de laje até o nó do eixo da viga dentro do pilar. O teste reproduz essa topologia: acrescenta à grelha do Piso 1 uma
barra de laje (cópia de uma da malha) do nó de laje mais próximo até o nó (3; 0) da V1 dentro do P5, que a grelha liga
às pontas da viga pelo trecho rígido.

Oráculo (cinemática do elo rígido, McGuire, Gallagher e Ziemian, *Matrix Structural Analysis*, 2.ª ed., cap. 9): o nó
de laje dentro do pilar tem u = u_pilar + θ_pilar × d, com d o vetor do nó do pilar ao nó de laje; em particular
uz_laje = uz_pilar + θx·dy − θy·dx, a menos de 10⁻⁹ m.
"""
from dataclasses import replace

import numpy as np
import pytest

from estructo.analitico import contrato as ct
from estructo.analitico import grelha, modelo_vi, portico
from estructo.analitico.solver import snapshot as ss
from estructo.modelo import Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el


def _caso():
    ed = Edificio("D-1817", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                      Pavimento("Piso 1", 3.0, 3.0, "Cobertura")])
    ed.modelo_estrutural = "VI"
    fund, piso = ed.pavimentos
    for nome, x, y in (("P1", 0.0, 0.0), ("P2", 6.0, 0.0), ("P3", 0.0, 6.0), ("P4", 6.0, 6.0), ("P5", 3.0, 0.05)):
        p = el.Pilar(nome, x=x, y=y, nasce_pavimento_id=fund.id, morre_pavimento_id=fund.id)
        el.converter_pilar_antigo(ed, p)
        el.sincronizar_lances(ed, p)
        for lc in p.lances:
            lc.b, lc.h = 0.40, 0.40
        ed.pilares.append(p)
    for nome, pts in (("V1", [(0.0, 0.0), (6.0, 0.0)]), ("V2", [(0.0, 6.0), (6.0, 6.0)]),
                      ("V3", [(0.0, 0.0), (0.0, 6.0)]), ("V4", [(6.0, 0.0), (6.0, 6.0)])):
        piso.vigas.append(el.Viga(nome, b=0.20, h=0.50, pontos=pts))
    piso.lajes.append(el.Laje("L1", contorno=[(0.0, 0.0), (6.0, 0.0), (6.0, 6.0), (0.0, 6.0)], espessura=0.12))
    return Projeto(edificios=[ed]), ed, piso


def _grelha_com_barra_no_pilar(proj, ed, piso):
    pav, oc, nv = next(k for k in grelha.grelhas_da_transferencia(ed) if k[0] == piso.id)
    g = grelha.gerar(proj, ed, pav, oc, nv)
    nos = {n.id: n for n in g.nos}
    rig = {no for b in g.barras if b.tipo == "elo_rigido" for no in (b.no_i, b.no_j)}
    alvo = next(k for k in sorted(rig) if abs(nos[k].x - 3.0) < 1e-6 and abs(nos[k].y) < 1e-6)
    laje = {no for b in g.barras if b.tipo == "grelha_laje" for no in (b.no_i, b.no_j)}
    vizinho = min(sorted(laje), key=lambda k: (nos[k].x - 3.0) ** 2 + nos[k].y ** 2)
    modelo = next(b for b in g.barras if b.tipo == "grelha_laje")
    nova = replace(modelo, id="B-D1817", no_i=alvo, no_j=vizinho, v_ref=(0.0, 0.0, 1.0))
    return [(pav, oc, nv, replace(g, barras=tuple(g.barras) + (nova,)))], nos[alvo]


def test_no_de_laje_no_pilar_segue_o_pilar_como_corpo_rigido():
    proj, ed, piso = _caso()
    grelhas, alvo = _grelha_com_barra_no_pilar(proj, ed, piso)
    p5 = next(p for p in ed.pilares if p.nome == "P5")
    s = portico.gerar(proj, ed)
    mapas = {}
    vi = modelo_vi.incorporar_lajes(proj, ed, s, grelhas=grelhas, mapas=mapas)
    no_laje = next(iter(mapas.values()))[alvo.id]
    nos = {n.id: n for n in vi.nos}
    pil = next(n.id for n in vi.nos if abs(n.z - 3.0) < 1e-9 and any(o.motivo == "pilar" and o.elemento_id == p5.id
                                                                         for o in n.origem))
    assert any(b.tipo == "elo_rigido" and b.origem[0].motivo == "vi_laje_pilar" and {b.no_i, b.no_j} == {pil, no_laje}
               for b in vi.barras)
    meio = min(vi.nos, key=lambda n: (n.x - 3.0) ** 2 + (n.y - 3.0) ** 2 + (n.z - 3.0) ** 2)
    snap = replace(vi, casos=(ct.CasoAnalise("T", "ELU_vertical"),), cargas=(), cargas_concentradas=(),
                   engastamentos=(),
                   cargas_nodais=(ct.CargaNodal("C", "T", meio.id, (0.0, 0.0, -100.0), (0.0, 0.0, 0.0), ()),))
    r = ss.resolver_snapshot(snap, "T")
    up, ul = np.array(r.deslocamentos[pil]), np.array(r.deslocamentos[no_laje])
    d = np.array([nos[no_laje].x - nos[pil].x, nos[no_laje].y - nos[pil].y, nos[no_laje].z - nos[pil].z])
    assert ul[:3] == pytest.approx(up[:3] + np.cross(up[3:], d), abs=1e-9)
