"""D-3851: a carga pontual no pé do pilar que nasce em viga vai à viga, na grelha e no pórtico.

Prédio da D-3133: a viga V1 de 8 m sobre P1 e P2 em cada piso, e o PC no meio do vão, nascido na viga do piso 1 e morto
no piso 2. Oráculo à mão (equilíbrio): 40 kN no pé do PC aumentam em 40 kN a soma das reações da base do pórtico e, pela
simetria, em 20 kN a de cada pilar. Antes, nenhum lance chegava ao piso 1 para recebê-la e ela sumia do pórtico."""
from __future__ import annotations

import pytest

from estructo.analitico import cargas, grelha, portico
from estructo.analitico.solver import snapshot as ss
from estructo.modelo import Criterio
from estructo.modelo import elementos as el

from test_pilar_compatibilizacao_d3133 import COMUM, _predio

TIRANTE = el.TRABALHO_PILAR[3]


def _com_carga(trabalho, ponto=(4.0, 0.0), no_no=0.0):
    """`no_no` = 0: a carga na barra da viga; no nó do pé (D-3914), `test_pontual_no_no_do_pe_d3914`."""
    proj, ed, pavs = _predio(trabalho)
    proj.criterios.append(Criterio("cargas_pontual_no_no_do_pe", no_no, "edifício", ed.id))
    pavs[1].cargas_pontuais.append(el.CargaPontual(pontos=[ponto], permanente=[0.0, 0.0, 40.0, 0.0, 0.0],
                                                   variavel=[0.0] * 5, nome="PC-C1"))
    return proj, ed, pavs


def _pontuais(snap):
    return [c for c in snap.cargas_concentradas if c.origem and c.origem[0].motivo == "carga_pontual"]


@pytest.mark.parametrize("trabalho", [COMUM, TIRANTE])
def test_portico_recebe_a_carga_na_viga(trabalho):
    proj, ed, pavs = _com_carga(trabalho)
    p = cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))
    (c,) = _pontuais(p)
    barra = next(b for b in p.barras if b.id == c.barra_id)
    assert barra.origem[0].elemento_id == pavs[1].vigas[0].id and c.forca[2] == pytest.approx(-40.0)
    r = ss.resolver_snapshot(p, c.caso)
    por_x = {}
    for no, v in r.reacoes.items():
        por_x[round(p.no(no).x)] = por_x.get(round(p.no(no).x), 0.0) + v[2]
    assert por_x == {0: pytest.approx(20.0, rel=1e-3), 8: pytest.approx(20.0, rel=1e-3)}


def test_grelha_recebe_a_mesma_carga_uma_vez():
    proj, ed, pavs = _com_carga(TIRANTE)
    g = cargas.carregar_grelha(proj, ed, grelha.gerar(proj, ed, pavs[1].id, 1), pavs[1].id)
    (c,) = _pontuais(g)
    assert next(b for b in g.barras if b.id == c.barra_id).tipo == "grelha_viga"
    assert c.forca[2] == pytest.approx(-40.0) and c.origem[0].papel == "carga"


def test_no_piso_de_cima_a_carga_segue_no_lance_que_chega():
    proj, ed, pavs = _predio(COMUM)
    pavs[2].cargas_pontuais.append(el.CargaPontual(pontos=[(4.0, 0.0)], permanente=[0.0, 0.0, 40.0, 0.0, 0.0],
                                                   variavel=[0.0] * 5, nome="PC-C2"))
    p = cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))
    (c,) = _pontuais(p)
    assert next(b for b in p.barras if b.id == c.barra_id).origem[0].motivo == "lance_pilar"


@pytest.mark.parametrize(("centro", "ponto"), [(0.0, 0.15), (0.11, 0.0), (0.25, 0.0), (0.15, 0.30)])
def test_carga_na_secao_do_pilar_deslocado_ou_ao_lado_da_viga_vai_a_viga(centro, ponto):
    # PC de 20 × 60 atravessado na viga de 20: centro e carga dentro e fora da largura dela; o momento do afastamento
    # gira a viga e não muda a soma das reações
    proj, ed, pavs = _com_carga(COMUM, (4.0, ponto))
    pc = next(p for p in ed.pilares if p.nome == "PC")
    pc.y = centro
    for lance in pc.lances:
        lance.b, lance.h = 0.20, 0.60
    p = cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))
    assert sum(c.forca[2] for c in _pontuais(p)) == pytest.approx(-40.0)
    assert sum(v[2] for v in ss.resolver_snapshot(p, _pontuais(p)[0].caso).reacoes.values()) == pytest.approx(40.0)
