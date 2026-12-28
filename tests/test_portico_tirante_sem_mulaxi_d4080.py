"""D-4080 (VI.11j6, 26/12/2026): o pilar «Só tração (tirante)» encurta com a área × 1 nas verticais, sem o MULAXI.

Oráculo do TQS V25: FOR0001.POR/.RSX da OBRA-9 (só no material privado). A área que sai de N·L/(E·Δw) é a da seção × 3 (casos VTN) e
× 10 (principal) em 87 lances, e × 1,00 exato no P201, o único tirante.

À mão, no caso da D-1813 (P3 20 × 20 tirante, 3,00 m entre os nós): com a força N na barra, o alongamento é N·3,00/(E·0,04), com o E do
pórtico; na regra antiga era N·3,00/(E·0,04·MULAXI)."""
from dataclasses import replace

import pytest

from estructo import criterios as cr
from estructo.analitico import contrato as ct
from estructo.analitico import portico
from estructo.analitico import vtn
from estructo.analitico.solver import snapshot as ss
from estructo.modelo import Criterio, Projeto
from estructo.modelo.elementos import TRABALHO_PILAR

from test_fatia_pilar_7 import _caso


def _snap(ligado):
    ed, p3 = _caso()
    s = portico.gerar(Projeto(edificios=[ed], criterios=[Criterio("portico_tirante_sem_mulaxi", ligado, "edifício", ed.id)]), ed)
    (barra,) = [b for b in s.barras if b.origem[0].motivo == "lance_pilar" and b.origem[0].elemento_id == p3.id]
    return s, barra.id


def _fator_de_area(s, barra_id, eixo_z=1000.0):
    """Área × k que explica o alongamento da barra com uma força para baixo no pé do tirante."""
    b = next(x for x in s.barras if x.id == barra_id)
    pe, topo = sorted((s.no(b.no_i), s.no(b.no_j)), key=lambda n: n.z)
    snap = replace(s, casos=(ct.CasoAnalise("V", "ELU_vertical"),),
                   cargas_nodais=(ct.CargaNodal("FV", "V", pe.id, (0.0, 0.0, -eixo_z), (0.0, 0.0, 0.0),
                                                (ct.OrigemAnalitica("T", 1, "carga", None, 0, 1, "teste"),)),))
    r = ss.resolver_snapshot(ct.com_hash(snap), "V")
    n, along = abs(r.esforcos[b.id][0]), r.deslocamentos[topo.id][2] - r.deslocamentos[pe.id][2]
    mat = next(m for m in s.materiais if m.id == b.material_id)
    e = mat.fator_e * ss.modulos(mat.fck)[0]
    assert n > 10.0
    return n * 3.0 / (e * 0.20 * 0.20 * along)


def test_nome_do_modo_de_trabalho_e_criterio():
    assert vtn.TIRANTE in TRABALHO_PILAR
    assert cr.POR_CHAVE["portico_tirante_sem_mulaxi"].padrao == 1.0


def test_tirante_com_a_area_da_secao_no_principal_e_no_vtn():
    s, b = _snap(1.0)
    assert _fator_de_area(s, b) == pytest.approx(1.0, rel=1e-6)
    assert _fator_de_area(vtn.portico_vtn(s), b) == pytest.approx(1.0, rel=1e-6)


def test_regra_antiga_multiplicava_a_area_do_tirante():
    s, b = _snap(0.0)
    mulaxi = cr.POR_CHAVE["portico_mulaxi"].padrao
    assert mulaxi > 1.0
    assert _fator_de_area(vtn.portico_vtn(s), b) == pytest.approx(mulaxi, rel=1e-6)


def test_os_outros_pilares_nao_mudam():
    (novo, b), (antigo, b0) = _snap(1.0), _snap(0.0)

    def mods(s, fora):
        return sorted(x.modificadores for x in vtn.portico_vtn(s).barras if x.origem[0].motivo == "lance_pilar" and x.id != fora)
    assert mods(novo, b) == mods(antigo, b0) and mods(novo, b)
