"""D-3853: o pilar que trabalha à tração apoia a viga em que nasce e carrega a viga em que morre, como o TQS.

Prédio da D-3133: vigas V1 de 8 m sobre P1 e P2 nos pisos 1 e 2, e o PC no meio, da viga do piso 1 à do piso 2. Oráculos à
mão: nos apoios da grelha, x = 0, 4 e 8 m onde o PC apoia e x = 0 e 8 m onde não; a viga de cima
recebe a tração do pórtico no topo do último lance do PC, metade em cada ponta, pela simetria."""
from __future__ import annotations

import pytest

from estructo.analitico import cargas, grelha
from estructo.analitico import combinacoes as cm
from estructo.analitico import pilares_nascendo as pn
from estructo.analitico.solver import snapshot as ss
from estructo.aplicacoes import pilares_do_modelo as pm
from estructo.modelo import elementos as el
from estructo.vigas import processamento as pv
from estructo.vigas.entrada import entrada_da_viga

from test_pilar_compatibilizacao_d3133 import COMUM, _apoios, _predio, _reacoes

TRACAO, TIRANTE = el.TRABALHO_PILAR[1], el.TRABALHO_PILAR[3]


@pytest.mark.parametrize("trabalho", [TRACAO, TIRANTE])
def test_apoia_onde_nasce_e_nao_onde_morre(trabalho):
    proj, ed, pavs = _predio(trabalho)
    assert set(_reacoes(proj, ed, pavs[1])[1]) == {0, 4, 8}
    g, r = _reacoes(proj, ed, pavs[2])
    assert set(r) == {0, 8} and any(a.codigo == "K3-PILAR-PENDURA" for a in g.diagnosticos)
    assert (_apoios(ed, pavs[1]), _apoios(ed, pavs[2])) == (["P1", "P2", "PC"], ["P1", "P2"])
    assert pn.nascendo_na_planta(ed, pavs[1].id) == []


def test_o_pilar_comum_carrega_a_viga_de_baixo_e_apoia_a_de_cima():
    proj, ed, pavs = _predio(COMUM)
    assert set(_reacoes(proj, ed, pavs[1])[1]) == {0, 8} and set(_reacoes(proj, ed, pavs[2])[1]) == {0, 4, 8}
    assert (_apoios(ed, pavs[1]), _apoios(ed, pavs[2])) == (["P1", "P2"], ["P1", "P2", "PC"])


def test_a_viga_de_cima_declarada_apoia():
    proj, ed, pavs = _predio(TIRANTE)
    pavs[2].vigas[0].apoios.append(next(p for p in ed.pilares if p.nome == "PC").id)
    assert set(_reacoes(proj, ed, pavs[2])[1]) == {0, 4, 8} and _apoios(ed, pavs[2]) == ["P1", "P2", "PC"]


@pytest.mark.parametrize(("trabalho", "forca"), [(TIRANTE, 40.0), (TRACAO, 0.0)])
def test_so_o_tirante_poe_a_forca_na_grelha_de_cima(trabalho, forca):
    proj, ed, pavs = _predio(trabalho)
    pc = next(p for p in ed.pilares if p.nome == "PC")
    g = cargas.carregar_grelha(proj, ed, grelha.gerar(proj, ed, pavs[2].id, 1), pavs[2].id)
    com = pn.carregar(proj, ed, g, pavs[2].id, 1, None,
                      {pc.id: {"PP": -25.0}, pn.chave_do_topo(pc.id): {"PP": -40.0}})
    antes, depois = (ss.resolver_snapshot(s, "PP").reacoes for s in (g, com))
    for no, v in depois.items():
        assert v[2] - antes[no][2] == pytest.approx(forca / 2, abs=1e-3)


def test_tirante_de_dois_lances_leva_o_que_as_plantas_do_meio_penduram():
    # Oráculo (equilíbrio do nó do piso 3): o que a grelha de cima entrega a P1 e P2 é o que o pórtico tem no topo deles
    proj, ed, pavs = _predio(TIRANTE, pisos=3)
    port = pm.portico_resolvido(proj, ed, "teste")
    snap, res = port.enrijecido or (port[0], port[1])
    pp = cm.CombinacaoAnalise("PP", "ELU", (("PP", 1.0),), "teste")
    topo = {e.pilar: e.N for e in cm.esforcos_de_pilares(snap, res, [pp]) if e.estacao == "topo" and e.cota == pytest.approx(9.0)}
    pontas = [topo[p.id] for p in ed.pilares if p.nome in ("P1", "P2")]
    g = pv.grelha_carregada(proj, ed, pavs[3].id, 1, pn.normais_do_portico(ed, port))
    r = ss.resolver_snapshot(g, "PP").reacoes
    assert len(pontas) == 2 and sum(v[2] for v in r.values()) == pytest.approx(sum(pontas), rel=1e-3)
    assert pv.pilares_nascendo(ed, pavs[1].id, entrada_da_viga(ed, pavs[1].id, pavs[1].vigas[0].id)) == []


def test_a_segunda_volta_da_transferencia_recebe_a_forca_do_tirante():
    proj, ed, _pavs = _predio(TIRANTE)
    port = pm.portico_resolvido(proj, ed, "teste")
    pc = next(p for p in ed.pilares if p.nome == "PC")
    assert set(pm.normais_da_volta(proj, ed, port)[0]) == {pc.id, pn.chave_do_topo(pc.id)}


def test_tirante_sem_o_portico_resolvido_avisa():
    proj, ed, pavs = _predio(TIRANTE)
    g = cargas.carregar_grelha(proj, ed, grelha.gerar(proj, ed, pavs[2].id, 1), pavs[2].id)
    assert any(d.codigo == "K4-TIRANTE-SEM-PORTICO" for d in pn.carregar(proj, ed, g, pavs[2].id, 1, None).diagnosticos)


def test_mola_do_tirante_com_o_pe_direito_de_baixo():
    # FOR0005M.GRE do TQS V25, OBRA-9: o tirante de 14 × 30 tem no Superior as mesmas molas do pilar comum de 14 × 30 que
    # morre ali, E·A sobre o pé-direito de baixo. Aqui, 3,00 m embaixo e 4,00 m em cima: A/L = 0,04/3,00
    proj, ed, pavs = _predio(TIRANTE)
    pavs[1].pe_direito, pavs[2].cota = 4.0, 7.0
    pc = next(p for p in ed.pilares if p.nome == "PC")
    g = grelha.gerar(proj, ed, pavs[1].id, 1)
    (v,) = [v for v in g.vinculos if v.mola_regra and any(o.elemento_id == pc.id for o in v.origem)]
    assert {a: k for a, b, k in v.mola_regra.coeficientes if a == b}["UZ"] == pytest.approx(0.04 / 3.0, rel=1e-6)
