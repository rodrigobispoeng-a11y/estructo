"""D-2052 (VI.10f4, OBRA-7 08-TIPO-03, 12/12/2026): o trecho da viga com excentricidade própria («EXC» do trecho no LDF,
`secoes_trecho[i]["exc"]`) fica com o eixo deslocado na grelha, com um elo rígido no degrau.

Oráculo de engenharia: o FOR0014M.GRE do TQS V26 da OBRA-7 (pasta privada). A V614 20/80 tem o primeiro trecho 35/80
com EXC 7,5 cm: as barras desse trecho ficam em x = 25,760 (nós 11194, 11109, 11195, 11275, no eixo do P6) e as do
outro em x = 25,835 (7,5 cm ao lado); o degrau em y = 20,902 tem duas barras RIGID (18 e 19). Sem o degrau, a carga da
V614 trocava entre o P1 e o P6 (GREANA01: P1 30,3 e P6 13,7 tf; Estructo antes 25,8 e 19,2; com o degrau e os REDMOL/
LEPMOL do GREFOR.LST, D-2055, 30,4 e 14,2).

Caso à mão: V1 de (0; 0) a (9; 0) com vértice em (4; 0); trecho 0 35/50 com EXC 0,075 (à esquerda do sentido = +y),
trecho 1 20/50; P1 em x = 0 e P2 em x = 9. Oráculo geométrico: as barras de viga com x < 4 ficam em y = 0,075 e as com
x > 4 em y = 0; no vértice x = 4 há dois nós, (4; 0,075) e (4; 0), ligados por um elo rígido; a grelha resolve e a soma
das reações é a carga. Com o critério desligado, todas as barras ficam em y = 0 e não há elo."""
from __future__ import annotations

import pytest

from test_grelha_pavimento import _pilar

from estructo.analitico import cargas, grelha
from estructo.analitico.solver import snapshot as ss
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el

EXC = 0.075


def _snap(ligado: bool):
    ed = Edificio("G", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                  Pavimento("Térreo", 3.0, 3.0, "Tipo")])
    proj = Projeto(edificios=[ed])
    if not ligado:
        proj.criterios.append(Criterio("grelha_excentricidade_trechos", 0.0, "edifício", ed.id))
    fund, ter = ed.pavimentos
    _pilar(ed, "P1", 0.0, 0.0, fund, fund, b=0.40, h=0.40)
    _pilar(ed, "P2", 9.0, 0.0, fund, fund)
    ter.vigas.append(el.Viga("V1", b=0.20, h=0.50, pontos=[(0.0, 0.0), (4.0, 0.0), (9.0, 0.0)],
                             secoes_trecho=[{"trecho": 0, "b": 0.35, "h": 0.50, "exc": EXC}]))
    return cargas.carregar_grelha(proj, ed, grelha.gerar(proj, ed, ter.id), ter.id)


def test_trecho_com_excentricidade_tem_eixo_deslocado_e_elo_no_degrau():
    s = _snap(True)
    assert s.erros == []
    nos = {n.id: n for n in s.nos}
    vigas = [b for b in s.barras if b.tipo == "grelha_viga"]
    assert vigas
    for b in vigas:
        a, c = nos[b.no_i], nos[b.no_j]
        xm = (a.x + c.x) / 2
        esperado = EXC if xm < 4.0 else 0.0
        assert a.y == pytest.approx(esperado, abs=1e-6) and c.y == pytest.approx(esperado, abs=1e-6), (xm, a, c)
    elos = [b for b in s.barras if b.tipo == "elo_rigido"
            and any(o.motivo == "degrau_excentricidade" for o in b.origem)]
    assert len(elos) == 1
    pts = sorted((round(nos[n].x, 6), round(nos[n].y, 6)) for n in (elos[0].no_i, elos[0].no_j))
    assert pts == [(4.0, 0.0), (4.0, EXC)]
    r = ss.resolver_snapshot(s, s.casos[0].id)
    carga = sum(v[2] for v in r.reacoes.values())   # reações para cima
    assert carga > 0.0


def test_criterio_desligado_mantem_eixo_reto():
    s = _snap(False)
    nos = {n.id: n for n in s.nos}
    for b in s.barras:
        if b.tipo == "grelha_viga":
            assert nos[b.no_i].y == pytest.approx(0.0, abs=1e-6) and nos[b.no_j].y == pytest.approx(0.0, abs=1e-6)
    assert not [b for b in s.barras if any(o.motivo == "degrau_excentricidade" for o in b.origem)]
