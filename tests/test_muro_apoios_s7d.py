"""S.7d (D-193): viga e pilar apoiados no muro integrado, no pórtico.

Muro M1 de (0; 0) a (4; 0), H = 3,0, h = 0,4, t = 0,2, base engastada (opção explícita), topo na cota 0 da planta
Subsolo; malha de 0,5 m (9 nós no topo).

Oráculos (cálculo à mão e equilíbrio):
- viga V1 0,20 × 0,40 sobre o topo, de (0; 0) a (4; 0), sem pilar nenhum: sem o S.7d ela não tem apoio (mecanismo,
  K2-SEM-APOIO); com ele, cada nó do topo ganha um nó da viga na projeção (9 elos) e o peso dela vai ao engaste do
  muro: ΣFz das reações = 25 × (0,20 × 0,40 × 4,0 + volume das cascas do muro que pesam), o balanço do caso PP;
- viga apoiada continuamente num apoio muito mais rígido do que ela: o momento no meio do vão fica muito abaixo do da
  viga biapoiada, q·L²/8 (q = 25 × 0,08 = 2 kN/m, L = 4: 4 kN·m), e a flecha relativa ao muro é nula (elo rígido);
- pilar P1 0,20 × 0,20 em (2,0; 0,15), 5 cm fora da superfície média do fuste (y = 0,10), que nasce no topo do muro
  (Subsolo, cota 0) e sobe 3 m: a base liga ao nó do topo mais próximo
  por elo rígido, sem vínculo externo, e o peso dele (25 × 0,04 × 3 = 3 kN) chega ao engaste do muro.
"""
import pytest

from estructo.analitico import cargas, portico
from estructo.analitico.solver import snapshot as ss
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from estructo.modelo import muros as mu


def _projeto(viga=True, pilar=False):
    ed = Edificio("M", "Residencial", pavimentos=[Pavimento("Subsolo", 0.0, 3.0, "Subsolo", id="SUB"),
                                                  Pavimento("Térreo", 3.0, 3.0, "Térreo", id="TER")])
    sub = ed.pavimentos[0]
    m = mu.Muro(nome="M1", pontos=[(0.0, 0.0), (4.0, 0.0)], altura=3.0, altura_base=0.4, largura_base=2.0, ponta=0.3,
                espessura_topo=0.2, espessura_base=0.2, integrado=True, tensao_admissivel=200.0)
    sub.muros.append(m)
    if viga:
        sub.vigas.append(el.Viga("V1", id="V1", pontos=[(0.0, 0.0), (4.0, 0.0)], b=0.20, h=0.40))
    if pilar:
        p = el.Pilar("P1", id="P1", x=2.0, y=0.15, nasce_pavimento_id="SUB", morre_pavimento_id="SUB")
        el.sincronizar_lances(ed, p)
        for lc in p.lances:
            lc.b = lc.h = 0.20
        ed.pilares.append(p)
    proj = Projeto(edificios=[ed])
    proj.criterios.append(Criterio("muros_base_engastada", 1.0, "edifício", ed.id))
    return proj, ed, m


def _fz(snap, r):
    return sum(r.reacoes[v.no][2] for v in snap.vinculos)


def test_viga_sobre_o_muro_apoia_nos_nos_do_topo():
    proj, ed, m = _projeto()
    s = portico.gerar(proj, ed)
    assert s.erros == []
    elos = [b for b in s.barras if b.tipo == "elo_rigido" and b.origem[0].motivo == "viga_sobre_muro"]
    assert len(elos) == 9
    sc = cargas.carregar_portico(proj, ed, s)
    r = ss.resolver_snapshot(sc, "PP")
    assert _fz(sc, r) == pytest.approx(cargas.balanco(sc)["PP"][0], rel=1e-9)
    vigas = [b for b in sc.barras if b.origem[0].elemento_id == "V1" and b.tipo == "portico"]
    viga = sum(-c.q[2] * (b.origem[0].intervalo[1] - b.origem[0].intervalo[0]) for c in sc.cargas if c.caso == "PP"
               for b in vigas if b.id == c.barra_id)
    assert viga == pytest.approx(25.0 * 0.20 * 0.40 * 4.0, rel=1e-6)
    mmax = max(abs(r.esforcos[b.id][k]) for b in vigas for k in (4, 5, 10, 11))
    assert mmax < 0.05 * 2.0 * 4.0 ** 2 / 8
    for e in elos:                    # elo rígido: u_j = u_i + θ_i × (x_j − x_i) (movimento de corpo rígido)
        ui, uj = r.deslocamentos[e.no_i], r.deslocamentos[e.no_j]
        a, b = sc.no(e.no_i), sc.no(e.no_j)
        d = (b.x - a.x, b.y - a.y, b.z - a.z)
        t = ui[3:6]
        esperado = (ui[0] + t[1] * d[2] - t[2] * d[1], ui[1] + t[2] * d[0] - t[0] * d[2], ui[2] + t[0] * d[1] - t[1] * d[0])
        assert uj[:3] == pytest.approx(esperado, abs=1e-12)


def test_sem_muro_a_viga_solta_e_erro():
    proj, ed, m = _projeto()
    ed.pavimentos[0].muros.clear()
    assert "K2-SEM-APOIO" in {d.codigo for d in portico.gerar(proj, ed).erros}


def test_viga_acima_do_topo_nao_liga():
    proj, ed, m = _projeto()
    m.dfs = 0.5                                        # topo 0,10 m abaixo do fundo da viga
    s = portico.gerar(proj, ed)
    assert not [b for b in s.barras if b.origem[0].motivo == "viga_sobre_muro"]


def test_pilar_nascendo_no_topo_do_muro():
    proj, ed, m = _projeto(viga=False, pilar=True)
    s = portico.gerar(proj, ed)
    assert s.erros == []
    (elo,) = [b for b in s.barras if b.tipo == "elo_rigido" and b.origem[0].motivo == "pilar_no_muro"]
    base = {elo.no_i, elo.no_j}
    assert not [v for v in s.vinculos if v.no in base]
    assert "S7-PILAR-NO-MURO" in {d.codigo for d in s.diagnosticos}
    sc = cargas.carregar_portico(proj, ed, s)
    r = ss.resolver_snapshot(sc, "PP")
    pilar = sum(-c.q[2] * (sc.no(b.no_j).z - sc.no(b.no_i).z) for c in sc.cargas if c.caso == "PP"
                for b in sc.barras if b.id == c.barra_id and b.origem[0].elemento_id == "P1")
    assert pilar == pytest.approx(25.0 * 0.04 * 3.0, rel=1e-6)
    assert _fz(sc, r) == pytest.approx(cargas.balanco(sc)["PP"][0], rel=1e-9)


# --- grelha: laje e viga apoiadas no muro (apoio rígido em Z) e transferência ao pórtico --------------------------------
def _duas_paredes(viga=False):
    """Laje maciça 4 × 4 m, h = 0,12, entre dois muros iguais frente a frente (M1 em y = 0, aterro em −Y; M2 em y = 4,
    aterro em +Y), sem pilares nem vigas: laje armada numa direção apoiada em dois bordos opostos. Pela simetria em
    y = 2, cada muro recebe metade do peso: 25 × 0,12 × 16 / 2 = 24 kN."""
    ed = Edificio("M", "Residencial", pavimentos=[Pavimento("Subsolo", 0.0, 3.0, "Subsolo", id="SUB")])
    sub = ed.pavimentos[0]
    for nome, pts in (("M1", [(0.0, 0.0), (4.0, 0.0)]), ("M2", [(4.0, 4.0), (0.0, 4.0)])):
        sub.muros.append(mu.Muro(nome=nome, id=nome, pontos=pts, altura=3.0, altura_base=0.4, largura_base=2.0,
                                 ponta=0.3, espessura_topo=0.2, espessura_base=0.2, integrado=True,
                                 tensao_admissivel=200.0, lado_aterro="Direito"))
    sub.lajes.append(el.Laje("L1", id="L1", contorno=[(0.0, 0.0), (4.0, 0.0), (4.0, 4.0), (0.0, 4.0)], espessura=0.12))
    if viga:
        sub.vigas += [el.Viga("V1", id="V1", pontos=[(0.0, -0.1), (4.0, -0.1)], b=0.20, h=0.40),
                      el.Viga("V2", id="V2", pontos=[(0.0, 4.1), (4.0, 4.1)], b=0.20, h=0.40)]
    proj = Projeto(edificios=[ed])
    proj.criterios.append(Criterio("muros_base_engastada", 1.0, "edifício", ed.id))
    return proj, ed


def test_laje_entre_dois_muros_metade_em_cada():
    from estructo.analitico import grelha
    proj, ed = _duas_paredes()
    g = cargas.carregar_grelha(proj, ed, grelha.gerar(proj, ed, "SUB", 1), "SUB")
    assert g.erros == []
    r = ss.resolver_snapshot(g, "PP")
    por_muro = {"M1": 0.0, "M2": 0.0}
    for v in g.vinculos:
        assert v.origem[0].motivo == "apoio_muro_grelha"
        por_muro[v.origem[0].elemento_id] += r.reacoes[v.no][2]
    assert por_muro == {"M1": pytest.approx(24.0, rel=1e-6), "M2": pytest.approx(24.0, rel=1e-6)}


def test_transferencia_leva_as_reacoes_ao_topo_dos_muros():
    from estructo.analitico import transferencia
    proj, ed = _duas_paredes()
    portico_ = cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))
    t = transferencia.transferir_edificio(proj, ed, portico_)
    assert not [d for d in t.diagnosticos if d.gravidade == "erro"]
    nodais = [c for c in t.portico.cargas_nodais if c.caso == "PP"]
    topo = {n.id for n in t.portico.nos if abs(n.z) < 1e-9}
    assert nodais and all(c.no in topo for c in nodais)
    por_muro = {"M1": 0.0, "M2": 0.0}
    for c in nodais:
        muro = "M1" if t.portico.no(c.no).y < 2.0 else "M2"
        por_muro[muro] += -c.forca[2]
    assert por_muro == {"M1": pytest.approx(24.0, rel=1e-6), "M2": pytest.approx(24.0, rel=1e-6)}
    (entrada, saida), = [v for (pav, k, n, caso), v in t.balanco.items() if caso == "PP"]
    assert saida == pytest.approx(entrada, rel=1e-9, abs=1e-9)
    # no pórtico, o engaste dos muros recebe a laje e o peso deles
    r = ss.resolver_snapshot(t.portico, "PP")
    assert _fz(t.portico, r) == pytest.approx(cargas.balanco(t.portico)["PP"][0], rel=1e-9)
    assert cargas.balanco(t.portico)["PP"][0] - cargas.balanco(portico_)["PP"][0] == pytest.approx(48.0, rel=1e-6)


def test_viga_sobre_o_muro_na_grelha_apoia_nos_nos_dela():
    """Com vigas sobre os dois muros, a laje apoia nas vigas e as vigas nos muros (apoio em Z em cada nó delas sobre o
    topo): todos os apoios da grelha são de muro e as reações deles fecham o equilíbrio vertical com as cargas do caso
    (a grelha sem os apoios de muro seria mecanismo)."""
    from estructo.analitico import grelha
    proj, ed = _duas_paredes(viga=True)
    g = cargas.carregar_grelha(proj, ed, grelha.gerar(proj, ed, "SUB", 1), "SUB")
    assert g.erros == []
    assert g.vinculos and all(v.origem[0].motivo == "apoio_muro_grelha" for v in g.vinculos)
    r = ss.resolver_snapshot(g, "PP")
    assert sum(r.reacoes[v.no][2] for v in g.vinculos) == pytest.approx(cargas.balanco(g)["PP"][0], rel=1e-9)
