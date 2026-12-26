"""D-3133 (VI.11f4h): o pilar de compatibilização não apoia, na grelha nem na viga, a planta em que morre, como o TQS.

Três plantas; em cada piso, a viga V1 de 8 m sobre P1 e P2; o PC, no meio do vão, nasce na viga do piso 1. Oráculos à
mão: a reação de cada ponta é metade da carga da viga, e os vãos do modelo de vigas são os trechos entre os apoios."""
from __future__ import annotations

import pytest

from estructo.analitico import cargas, grelha
from estructo.analitico.solver import snapshot as ss
from estructo.modelo import Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from estructo.vigas.entrada import entrada_da_viga

COMPAT, COMUM = el.TRABALHO_PILAR[2], el.TRABALHO_PILAR[0]


def _predio(trabalho: str, pisos: int = 2):
    pavs = [Pavimento("Fundação", 0.0, 3.0, "Fundação"),
            *(Pavimento(f"Piso {k}", 3.0 * k, 3.0, "Tipo") for k in range(1, pisos + 1))]
    ed = Edificio("Compat", "Residencial", pavimentos=pavs)
    for nome, x, nasce in (("P1", 0.0, 0), ("P2", 8.0, 0), ("PC", 4.0, 1)):
        p = el.Pilar(nome, x=x, y=0.0, nasce_pavimento_id=pavs[nasce].id, morre_pavimento_id=pavs[-1].id)
        if nasce:
            p.nasce_em, p.trabalho = "Viga", trabalho
        el.sincronizar_lances(ed, p)
        for lc in p.lances:
            lc.b, lc.h = 0.20, 0.20
        ed.pilares.append(p)
    for pav in pavs[1:]:
        pav.vigas.append(el.Viga("V1", b=0.20, h=0.60, pontos=[(0.0, 0.0), (8.0, 0.0)]))
    return Projeto(edificios=[ed]), ed, pavs


def _reacoes(proj, ed, pav, k=1):
    """(kN) as reações da grelha com o peso próprio, pela posição x do apoio, arredondada ao metro."""
    g = cargas.carregar_grelha(proj, ed, grelha.gerar(proj, ed, pav.id, k), pav.id)
    r, soma = ss.resolver_snapshot(g, "PP"), {}
    for no, v in r.reacoes.items():
        soma[round(g.no(no).x)] = soma.get(round(g.no(no).x), 0.0) + v[2]
    return g, soma


def _apoios(ed, pav):
    ent = entrada_da_viga(ed, pav.id, pav.vigas[0].id)
    return sorted(a.nome for a in ent.apoios)


def test_na_planta_em_que_morre_a_viga_vence_o_vao_inteiro():
    proj, ed, pavs = _predio(COMPAT)
    g, r = _reacoes(proj, ed, pavs[2])
    assert set(r) == {0, 8}
    assert r[0] == pytest.approx(r[8], rel=1e-6)
    assert any(a.codigo == "K3-COMPATIBILIZACAO" for a in g.diagnosticos)
    assert _apoios(ed, pavs[2]) == ["P1", "P2"]


def test_pilar_comum_continua_apoiando():
    proj, ed, pavs = _predio(COMUM)
    _g, r = _reacoes(proj, ed, pavs[2])
    assert set(r) == {0, 4, 8} and r[4] > r[0]
    assert _apoios(ed, pavs[2]) == ["P1", "P2", "PC"]


def test_onde_continua_o_de_compatibilizacao_apoia():
    # três pisos: o PC passa no piso 2 (apoia) e morre no 3 (não apoia)
    proj, ed, pavs = _predio(COMPAT, pisos=3)
    assert set(_reacoes(proj, ed, pavs[2])[1]) == {0, 4, 8}
    assert set(_reacoes(proj, ed, pavs[3])[1]) == {0, 8}
    assert (_apoios(ed, pavs[2]), _apoios(ed, pavs[3])) == (["P1", "P2", "PC"], ["P1", "P2"])


def test_declarado_como_apoio_por_uma_viga_ele_apoia_onde_morre():
    # D-3852 (OBRA-3 remontada no TQS, P108): a V1 do piso 2 tem o PC como apoio escolhido
    proj, ed, pavs = _predio(COMPAT)
    pavs[2].vigas[0].apoios.append(next(p for p in ed.pilares if p.nome == "PC").id)
    g, r = _reacoes(proj, ed, pavs[2])
    comum = _reacoes(*(lambda t: (t[0], t[1], t[2][2]))(_predio(COMUM)))[1]
    assert r == {x: pytest.approx(v, rel=1e-6) for x, v in comum.items()} and set(r) == {0, 4, 8}
    assert not any(a.codigo == "K3-COMPATIBILIZACAO" for a in g.diagnosticos)
    assert _apoios(ed, pavs[2]) == ["P1", "P2", "PC"]
    # só na planta com a declaração: o prédio de três pisos declarado no piso 2 continua sem apoio no 3
    proj, ed, pavs = _predio(COMPAT, pisos=3)
    pavs[2].vigas[0].apoios.append(next(p for p in ed.pilares if p.nome == "PC").id)
    assert set(_reacoes(proj, ed, pavs[3])[1]) == {0, 8}
