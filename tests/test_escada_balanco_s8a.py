"""S.8a (K.10d2): a viga inclinada da escada em balanço como barra do pórtico entre os pilares.

Caso do `test_escada_k10d1` (oráculo à mão 1 de lá): E1 de (0; 0) a (4,05; 0), 16 espelhos de 0,1875, nasce 3,00
abaixo do Térreo; viga à esquerda 0,20 × 0,40, eixo em y = 0,70, vértices (0; 0,70; −2,8125) e (4,05; 0,70; 0,00);
pilares P0 (−0,4; 0,7) no Início e P1 (4,4; 0) no Fim, da Fundação (−3,00) ao Térreo; largura 1,20 centrada em y = 0
(braço −0,70 na normal (0; 1)). Sem vigas, lajes nem muro no edifício.

Oráculos por equilíbrio (cálculo à mão), caso "Permanente" (1,0 kN/m² lançado, só na escada):
- resultante 1,0 × 4,05 × 1,20 = 4,86 kN para baixo, no centro da escada em planta, (2,025; 0): as reações dos pilares
  somam Fz = +4,86 kN e, em torno da origem, Σ(M + r × F) das reações = −(r × F) da carga = −(0; 9,8415; 0) kN·m
  (My = −x·Fz = 2,025 × 4,86 = 9,8415). Com a carga no eixo da viga (sem a torção), o Mx daria 0,70 × 4,86 = 3,402:
  o oráculo separa os dois;
- caso "PP" da escada: 25 × volume da escada (`escadas.volume`, conferido no K.10d1) mais o peso dos pilares.
"""
import math

import pytest

from estructo.analitico import cargas, portico
from estructo.analitico import escadas as aesc
from estructo.analitico.solver import snapshot as ss
from estructo.modelo import elementos as el
from estructo.modelo import escadas as esc

from test_escada_k10 import _caso, _pav

A = el.ApoioEscada


def _balanco():
    proj, ed, e = _caso(tipo="Balanço", lado_viga="Esquerdo")
    ter = _pav(ed, "TER")
    ter.muros.clear()
    ter.vigas.clear()
    ter.lajes.clear()
    p0 = el.Pilar("P0", id="P0", x=-0.4, y=0.7, nasce_pavimento_id="FUN", morre_pavimento_id="TER")
    el.converter_pilar_antigo(ed, p0)   # D-590: montado na convenção antiga
    el.sincronizar_lances(ed, p0)
    ed.pilares.append(p0)
    e.apoios = [A("P0", "Pilar", "Início"), A("P1", "Pilar", "Fim")]
    e.cargas = [el.CargaAplicada("Permanente", 1.0, "revestimento")]
    return proj, ed, e


def _reacoes(snap, r):
    """(ΣF, ΣM em torno da origem) das reações dos vínculos."""
    f, m = [0.0] * 3, [0.0] * 3
    for v in snap.vinculos:
        n, x = snap.no(v.no), r.reacoes[v.no]
        p = (n.x, n.y, n.z)
        for k in range(3):
            f[k] += x[k]
        cr = (p[1] * x[2] - p[2] * x[1], p[2] * x[0] - p[0] * x[2], p[0] * x[1] - p[1] * x[0])
        for k in range(3):
            m[k] += x[3 + k] + cr[k]
    return f, m


def test_viga_no_portico_e_fora_das_pontas():
    proj, ed, e = _balanco()
    assert not [p for p in aesc.pontas(ed) if p.escada_id == e.id]
    s = portico.gerar(proj, ed)
    assert s.erros == []
    vigas = [b for b in s.barras if b.origem[0].motivo == "trecho_escada"]
    (b,) = vigas
    assert (s.no(b.no_i).z, s.no(b.no_j).z) == (pytest.approx(-2.8125), pytest.approx(0.0))
    # offset vertical (h/2)/cos α = 0,20 × 1,217478 = 0,243496 nas duas pontas
    offs = {o.id: o for o in s.offsets}
    assert offs[b.offset_i].vetor == pytest.approx((0.0, 0.0, -0.243496), abs=1e-6)
    assert offs[b.offset_j].vetor == offs[b.offset_i].vetor
    # P0 ganha nó na cota do pé da viga: o lance que chega ao Térreo vira duas barras e os de cima seguem até o último
    # Tipo (D-590: o pilar que chega ao Tipo, pavimento que se repete, passa por todas as repetições, como no TQS)
    p0 = [x for x in s.barras if x.origem[0].elemento_id == "P0" and x.origem[0].motivo == "lance_pilar"]
    assert sorted(round(s.no(x.no_j).z, 4) for x in p0) == [-2.8125, 0.0, 3.0, 5.88, 8.76, 11.64]
    elos = [x for x in s.barras if x.tipo == "elo_rigido" and x.origem[0].motivo == "apoio_escada_pilar"]
    assert len(elos) == 2


def test_equilibrio_com_a_carga_excentrica():
    proj, ed, e = _balanco()
    s = cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))
    r = ss.resolver_snapshot(s, "Permanente")
    f, m = _reacoes(s, r)
    assert f == pytest.approx([0.0, 0.0, 4.86], abs=1e-6)
    assert m == pytest.approx([0.0, -2.025 * 4.86, 0.0], abs=1e-6)
    # a torção total da barra: m_t·L = 4,86 × 0,70 = 3,402 kN·m, em momentos concentrados de até 0,25 m
    ms = [c for c in s.cargas_concentradas if c.caso == "Permanente"]
    assert len(ms) == math.ceil(4.930786 / 0.25)
    assert sum(c.momento[0] for c in ms) == pytest.approx(0.70 * 4.86, rel=1e-6)


def test_peso_proprio_da_escada_vai_aos_pilares():
    proj, ed, e = _balanco()
    s = cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))
    r = ss.resolver_snapshot(s, "PP")
    f, _m = _reacoes(s, r)
    pilares = -sum(c.q[2] * (s.no(b.no_j).z - s.no(b.no_i).z) for c in s.cargas if c.caso == "PP"
                   for b in s.barras if b.id == c.barra_id and b.origem[0].motivo == "lance_pilar")
    assert f[2] == pytest.approx(25.0 * esc.volume(e) + pilares, rel=1e-6)


def test_sem_pilar_continua_nas_pontas():
    proj, ed, e = _balanco()
    e.apoios = [A("P0", "Pilar", "Início")]
    assert len([p for p in aesc.pontas(ed) if p.escada_id == e.id]) == 2
    s = portico.gerar(proj, ed)
    assert not [b for b in s.barras if b.origem[0].motivo == "trecho_escada"]


def test_com_patamar_salto_e_equilibrio():
    """Caso 2 do K.10n2 (oráculo 2 do K.10d1): o salto vertical do patamar vira elo rígido, sem carga; a resultante
    vertical dos casos chega aos pilares inteira (Σ q × comprimento real dos trechos, que o K.10d1 confere com o
    volume)."""
    from test_escada_k10n import _com_patamar
    proj, ed, pav, e1 = _com_patamar("Balanço")
    e1.posicao_degraus = 0.05
    for p_ in ed.pavimentos:                     # só a escada e os dois pilares
        p_.vigas.clear()
        p_.lajes.clear()
    # D-590: os pilares sobem da Fundação (0,00) a 6,00, acima do Tipo: o lance de cima chega a uma planta própria
    from estructo.modelo import Pavimento
    topo = Pavimento("Cobertura", 6.0, 3.0, "Cobertura")
    ed.pavimentos.append(topo)
    for pid in ("PA", "PB"):
        p = el.Pilar(pid, id=pid, x=0.0, y=0.0, nasce_pavimento_id=ed.pavimentos[0].id, morre_pavimento_id=topo.id)
        el.sincronizar_lances(ed, p)
        ed.pilares.append(p)
    e1.apoios = [A("PA", "Pilar", "Início"), A("PB", "Pilar", "Fim")]
    inst = ed.instancias_de(pav.id)[0]
    v = esc.viga_inclinada(ed, e1, pav.id, inst.indice)
    pa, pb = ed.pilares[-2], ed.pilares[-1]
    pa.x, pa.y = v.vertices[0][0] - 0.3, v.vertices[0][1]
    pb.x, pb.y = v.vertices[-1][0] + 0.3, v.vertices[-1][1]
    s = portico.gerar(proj, ed)
    assert s.erros == []
    assert len([b for b in s.barras if b.origem[0].motivo == "salto_escada"]) == 1
    sc = cargas.carregar_portico(proj, ed, s)
    total = sum(-q[2] * math.dist(a, b) for q, a, b in zip(v.cargas["PP"], v.vertices, v.vertices[1:]))
    escada = sum(-c.q[2] * (b.origem[0].intervalo[1] - b.origem[0].intervalo[0]) for c in sc.cargas if c.caso == "PP"
                 for b in sc.barras if b.id == c.barra_id and b.origem[0].motivo == "trecho_escada")
    assert escada == pytest.approx(total, rel=1e-9)
    r = ss.resolver_snapshot(sc, "PP")
    f, _m = _reacoes(sc, r)
    pilares = -sum(c.q[2] * (sc.no(b.no_j).z - sc.no(b.no_i).z) for c in sc.cargas if c.caso == "PP"
                   for b in sc.barras if b.id == c.barra_id and b.origem[0].motivo == "lance_pilar")
    assert f[2] == pytest.approx(total + pilares, rel=1e-6)
