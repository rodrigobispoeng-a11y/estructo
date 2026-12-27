"""D-3990 (VI.11j5, 26/12/2026): no Modelo VI a face da laje vai ao pilar em que ela apoia na grelha, também com outro pilar
nascendo sobre ele, e a ligação da laje sem viga (D-2593) vale nesse pilar.

Oráculo do TQS V25: FOR0004MSE.GRE da OBRA-6 (só no material privado): as quatro faces do P17 19 × 40 vão ao nó 1467, no centro
dele, e dele sai uma ligação ao pilar; nenhuma vai ao P102, que nasce sobre o P17 a 10,5 cm do centro. As do P4 (Ø 40) vão à
ligação do P4, e não ao P101, que nasce no mesmo ponto.

À mão, no caso da D-2593 com o P5 40 × 65 em (4; 4) parando no Piso 1 e o P6 20 × 30 nascendo sobre ele, no centro ou a 0,10 m: no Piso 1
todas as faces ficam num nó em (4; 4) e há uma ligação só, até o nó do P5."""
from types import SimpleNamespace as NS

import pytest

from estructo import criterios as cr
from estructo.analitico import modelo_vi, portico
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from test_vi_face_no_apoio_da_viga_d3018 import _no


def test_criterio_ligado_por_padrao():
    assert cr.POR_CHAVE["portico_vi_face_no_pilar_da_grelha"].padrao == 1.0


def test_a_face_vai_ao_pilar_do_vinculo_da_grelha(monkeypatch):
    monkeypatch.setattr(modelo_vi, "_raio_do_pilar", lambda p: p.raio)
    baixo, cima = NS(id="b", raio=0.60), NS(id="c", raio=0.60)
    m = NS(nos={"nb": _no("nb", 0.0, 0.0), "nc": _no("nc", 0.105, 0.0), "nd": _no("nd", 0.0, 0.0)})
    face = _no("f", 0.20, 0.0)
    pilares = [("nc", cima), ("nb", baixo)]
    assert modelo_vi._pilar_da_face(m, pilares, face) == ("nc", cima)                       # o mais perto, como antes
    assert modelo_vi._pilar_da_face(m, pilares, face, ("b", (0.0, 0.0))) == ("nb", baixo)
    # dois pilares no mesmo ponto: vale o do vínculo, e não o primeiro da lista
    assert modelo_vi._pilar_da_face(m, [("nd", cima), ("nb", baixo)], face, ("b", (0.0, 0.0))) == ("nb", baixo)
    # sem o nó dele no ponto (outro trecho do pilar), a regra anterior
    assert modelo_vi._pilar_da_face(m, pilares, face, ("b", (0.5, 0.0))) == ("nc", cima)


def _vi(dx, ligado=1.0, ids=("a", "z")):
    ed = Edificio("D-3990", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                      Pavimento("Piso 1", 3.0, 3.0, "Tipo"), Pavimento("Piso 2", 6.0, 3.0, "Cobertura")])
    ed.modelo_estrutural = "VI"
    fund, piso, cob = ed.pavimentos
    for nome, x, y, b, h, nasce, morre in (
            ("P1", 0.0, 0.0, 0.4, 0.4, fund, cob), ("P2", 8.0, 0.0, 0.4, 0.4, fund, cob), ("P3", 0.0, 8.0, 0.4, 0.4, fund, cob),
            ("P4", 8.0, 8.0, 0.4, 0.4, fund, cob), ("P5", 4.0, 4.0, 0.40, 0.65, fund, piso), ("P6", 4.0 + dx, 4.0, 0.2, 0.3, piso, cob)):
        p = el.Pilar(nome, x=x, y=y, nasce_pavimento_id=nasce.id, morre_pavimento_id=morre.id)
        p.id = {"P5": ids[0], "P6": ids[1]}.get(nome, p.id)
        if nome == "P6":
            p.nasce_em = el.APOIOS_PILAR[3]
        el.sincronizar_lances(ed, p)
        for lc in p.lances:
            lc.b, lc.h = b, h
        ed.pilares.append(p)
    for pav in (piso, cob):
        for nome, pts in (("V1", [(0.0, 0.0), (8.0, 0.0)]), ("V2", [(0.0, 8.0), (8.0, 8.0)]),
                          ("V3", [(0.0, 0.0), (0.0, 8.0)]), ("V4", [(8.0, 0.0), (8.0, 8.0)])):
            pav.vigas.append(el.Viga(nome, b=0.20, h=0.50, pontos=pts))
        pav.lajes.append(el.Laje("L1", contorno=[(0.0, 0.0), (8.0, 0.0), (8.0, 8.0), (0.0, 8.0)], espessura=0.18))
    proj = Projeto(edificios=[ed], criterios=[Criterio("G11_apoio_elastico_continuo", 0.0, "edifício", ed.id),
                                              Criterio("portico_vi_face_no_pilar_da_grelha", ligado, "edifício", ed.id)])
    vi = modelo_vi.incorporar_lajes(proj, ed, portico.gerar(proj, ed))
    return vi, {n.id: n for n in vi.nos}, next(p for p in ed.pilares if p.nome == "P5")


def _ligacao_e_faces(vi, nos):
    (b,) = [b for b in vi.barras if b.origem and b.origem[0].motivo == "vi_laje_lisa_p1" and abs(nos[b.no_i].z - 3.0) < 0.4]
    faces = [e for e in vi.barras if e.tipo == "elo_rigido" and e.origem[0].motivo == "vi_laje_pilar"
             and abs(nos[e.no_i].z - 3.0) < 0.4]
    return b, faces


@pytest.mark.parametrize("ids", [("a", "z"), ("z", "a")])
@pytest.mark.parametrize("dx", [0.0, 0.10])
def test_faces_num_no_so_com_uma_ligacao_ao_pilar_de_baixo(dx, ids):
    vi, nos, p5 = _vi(dx, ids=ids)
    b, faces = _ligacao_e_faces(vi, nos)
    assert (nos[b.no_i].x, nos[b.no_i].y) == pytest.approx((4.0, 4.0))
    assert any(o.elemento_id == p5.id for o in nos[b.no_j].origem)
    assert len(faces) == 8 and all(b.no_i in (e.no_i, e.no_j) for e in faces)


def test_sem_o_criterio_a_face_mais_perto_do_pilar_de_cima_vai_a_ele():
    # como antes: a face junto do P6 vai ao pé dele, e as outras ao P5 por elo rígido, sem a ligação da laje
    vi, nos, _p5 = _vi(0.10, 0.0)
    no_piso = [b for b in vi.barras if b.origem and abs(nos[b.no_i].z - 3.0) < 0.4]
    assert not [b for b in no_piso if b.origem[0].motivo == "vi_laje_lisa_p1"]
    centros = [min(round(nos[n].x, 3) for n in (e.no_i, e.no_j) if nos[n].y == pytest.approx(4.0) and abs(nos[n].x - 4.05) < 0.06)
               for e in no_piso if e.origem[0].motivo == "vi_laje_pilar"]
    assert sorted(centros) == [4.0] * 7 + [4.1]
