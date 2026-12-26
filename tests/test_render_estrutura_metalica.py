"""Estrutura metálica no render (26/12/2026): barras, chapas e parafusos saíam com o material de concreto do preset."""
from __future__ import annotations

from dataclasses import replace

import numpy as np
import pytest

pytest.importorskip("PySide6")

from test_macros_de_ligacao_met28 import fazer, galpao

from estructo.cena3d import Cena3D, PlanoCorte, RendererNulo
from estructo.geometria.solidos import Prisma, e_de_aco, solidos_do_edificio
from estructo.modelo import ligacoes_modelo as lgm
from estructo.render import raytracing as rt
from estructo_ui.vista3d.renderizar import malhas_dos_prismas


@pytest.fixture(scope="module")
def solidos():
    g = galpao()
    fazer(g, lgm.BASE, *g.e.pilares, furos_graute="2")
    fazer(g, lgm.SIMPLES, g.mez.vigas[2], g.mez.vigas[0])
    cena = Cena3D(RendererNulo())
    cena.carregar(g.e)
    return cena.desenhados()


def _bloco(tipo, z0, z1):
    return Prisma("c", "c", tipo, "pav", 1, ((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)), (), z0, z1)


def test_perfis_chapas_e_parafusos_saem_como_aco_pintado(solidos):
    assert {"Chapa metálica", "Parafusos"} <= {p.tipo for p in solidos}
    concreto = _bloco("Sapata", -1.0, -0.5)
    malhas = malhas_dos_prismas([*solidos, concreto])
    aco = [m for m in malhas if m.material == rt.ACO_PINTADO]
    outros = [m for m in malhas if m.material != rt.ACO_PINTADO]
    assert aco
    # o que não é aço é só a sapata
    assert outros and max(float(np.max(m.vertices[:, 2])) for m in outros) < 0.1


def test_graute_do_detalhe_exato_nao_e_aco():
    from estructo.aplicacoes import metalica_3d as m3
    from estructo.aplicacoes import metalica_desenho as md
    from tools.bench.capturar_met21b import galpao as galpao_padrao
    p, e = galpao_padrao()
    pecas = m3.montar(md.montar(e, p.criterios), solidos_do_edificio(e)).solidos
    graute = [p for p in pecas if p.id.endswith(":grout")]
    assert graute and not any(map(e_de_aco, graute))
    assert all(e_de_aco(p) for p in pecas if p.id.endswith((":chapas", ":parafusos")))


def test_pilar_de_aco_inclinado_e_aco():
    g = galpao()
    g.e.pilares[0] = replace(g.e.pilares[0], inclinado=True, topo_dx=0.8)
    trechos = [p for p in solidos_do_edificio(g.e) if p.elemento_id == g.e.pilares[0].id]
    assert trechos and all(map(e_de_aco, trechos))


def test_face_cortada_do_aco_fica_na_cor_da_peca(solidos):
    verde = (0.1, 0.8, 0.1)
    perfis = [p for p in solidos if e_de_aco(p)]
    malhas = malhas_dos_prismas(perfis, corte=PlanoCorte((0, 0, 1.0), (0, 0, -1.0)), cor_corte=verde)
    assert {m.material for m in malhas} == {rt.ACO_PINTADO}
