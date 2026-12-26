"""S.7e2 (hipótese D-360): o muro não integrado apoia as peças que se apoiam nele, e as reações viram as cargas do
cálculo isolado do muro (`esforcos_muro.cargas_no_muro_isolado`, `Transferencia.cargas_muros`).

Muro M1 de (0; 0) a (4; 0), H = 3,0, h = 0,4, t = 0,2, não integrado, topo na cota 0 da planta Subsolo; malha de
0,5 m (9 pontos no topo). Oráculos à mão e por equilíbrio:
- viga V1 0,20 × 0,40 de (−0,5; 0) a (4,5; 0) entre os pilares P1 (−0,5; 0) e P2 (4,5; 0), 0,20 × 0,20: sobre o muro
  ela tem apoio em Z em cada ponto do topo; o peso dela é 25 × 0,08 × 5,0 = 10 kN, e o muro recebe entre o peso do
  trecho sobre ele, 25 × 0,08 × 4,0 = 8 kN, e o total, 10 kN (os balanços de 0,5 m até os pilares levam o resto a
  eles e ao muro); a soma do que vai ao muro e às bases dos pilares fecha o caso PP;
- pilar P3 0,20 × 0,20 em (2,0; −0,05), 5 cm fora da superfície média (y = −0,10), nascendo no topo e subindo 3 m: o muro recebe o peso dele, 25 × 0,04 × 3 = 3 kN;
- laje maciça 4 × 4, h = 0,12, entre M1 e M2 (y = 4), os dois não integrados: 25 × 0,12 × 16 / 2 = 24 kN em cada muro,
  pela simetria; nada dela chega ao pórtico (sem carga nodal) e o balanço da transferência fecha.
"""
import pytest

from estructo.analitico import cargas, esforcos_muro as esm, portico
from estructo.analitico.solver import snapshot as ss
from estructo.modelo import Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from estructo.modelo import muros as mu


def _muro(nome="M1", pts=((0.0, 0.0), (4.0, 0.0)), lado="Direito"):
    return mu.Muro(nome=nome, id=nome, pontos=list(pts), altura=3.0, altura_base=0.4, largura_base=2.0, ponta=0.3,
                   espessura_topo=0.2, espessura_base=0.2, integrado=False, tensao_admissivel=200.0, lado_aterro=lado)


def _pilar(ed, pid, x, y):
    p = el.Pilar(pid, id=pid, x=x, y=y, nasce_pavimento_id="SUB", morre_pavimento_id="SUB")
    el.converter_pilar_antigo(ed, p)   # D-590: montado na convenção antiga
    el.sincronizar_lances(ed, p)
    for lc in p.lances:
        lc.b = lc.h = 0.20
    ed.pilares.append(p)
    return p


def _edificio():
    return Edificio("M", "Residencial", pavimentos=[Pavimento("Subsolo", 0.0, 3.0, "Subsolo", id="SUB"),
                                                    Pavimento("Térreo", 3.0, 3.0, "Térreo", id="TER")])


def _por_caso(snap, casos=("PP",)):
    return {c: ss.resolver_snapshot(snap, c) for c in casos}


def test_viga_sobre_o_muro_nao_integrado():
    ed = _edificio()
    sub = ed.pavimentos[0]
    sub.muros.append(_muro())
    sub.vigas.append(el.Viga("V1", id="V1", pontos=[(-0.5, 0.0), (4.5, 0.0)], b=0.20, h=0.40))
    _pilar(ed, "P1", -0.5, 0.0)
    _pilar(ed, "P2", 4.5, 0.0)
    proj = Projeto(edificios=[ed])
    s = portico.gerar(proj, ed)
    assert s.erros == []
    assert not [c for c in s.cascas]                                   # o muro não entra no pórtico
    apoios = [v for v in s.vinculos if v.origem[0].motivo == "apoio_muro_isolado"]
    assert len(apoios) == 9
    assert all(v.restricoes == (False, False, True, False, False, False) for v in apoios)
    assert "S7-MURO-ISOLADO" in {d.codigo for d in s.diagnosticos}
    sc = cargas.carregar_portico(proj, ed, s)
    res = _por_caso(sc)
    no_muro = esm.cargas_no_muro_isolado(sc, res)
    assert {c.muro_id for c in no_muro} == {"M1"} and {c.origem for c in no_muro} == {"portico"}
    fz_muro = -sum(c.forca[2] for c in no_muro)
    assert 8.0 - 1e-6 <= fz_muro <= 10.0 + 1e-6
    bases = sum(res["PP"].reacoes[v.no][2] for v in sc.vinculos if v not in apoios
                and v.origem[0].motivo != "apoio_muro_isolado")
    assert fz_muro + bases == pytest.approx(cargas.balanco(sc)["PP"][0], rel=1e-9)


def test_pilar_nascendo_no_topo_do_muro_nao_integrado():
    ed = _edificio()
    ed.pavimentos[0].muros.append(_muro())
    _pilar(ed, "P3", 2.0, -0.05)
    proj = Projeto(edificios=[ed])
    s = portico.gerar(proj, ed)
    assert s.erros == []
    (v,) = [v for v in s.vinculos if v.origem[0].motivo == "apoio_muro_isolado"]
    assert v.origem[1].elemento_id == "P3"                             # o vínculo da base fica, com o muro na origem
    sc = cargas.carregar_portico(proj, ed, s)
    (c,) = esm.cargas_no_muro_isolado(sc, _por_caso(sc))
    assert c.forca[2] == pytest.approx(-25.0 * 0.04 * 3.0, rel=1e-9)
    assert c.ponto[:2] == pytest.approx((2.0, -0.05))


def test_sem_muro_a_viga_so_nos_pilares_nao_gera_apoio():
    ed = _edificio()
    sub = ed.pavimentos[0]
    sub.vigas.append(el.Viga("V1", id="V1", pontos=[(-0.5, 0.0), (4.5, 0.0)], b=0.20, h=0.40))
    _pilar(ed, "P1", -0.5, 0.0)
    _pilar(ed, "P2", 4.5, 0.0)
    s = portico.gerar(Projeto(edificios=[ed]), ed)
    assert not [v for v in s.vinculos if v.origem[0].motivo == "apoio_muro_isolado"]
    assert "S7-MURO-ISOLADO" not in {d.codigo for d in s.diagnosticos}


@pytest.mark.usefixtures("carga_laje_tributaria_no_teste_d2324")   # D-2324: oráculo com a carga da D-59
def test_laje_entre_dois_muros_nao_integrados_vai_ao_calculo_isolado():
    from estructo.analitico import grelha, transferencia
    ed = Edificio("M", "Residencial", pavimentos=[Pavimento("Subsolo", 0.0, 3.0, "Subsolo", id="SUB")])
    sub = ed.pavimentos[0]
    sub.muros += [_muro("M1"), _muro("M2", ((4.0, 4.0), (0.0, 4.0)))]
    sub.lajes.append(el.Laje("L1", id="L1", contorno=[(0.0, 0.0), (4.0, 0.0), (4.0, 4.0), (0.0, 4.0)], espessura=0.12))
    proj = Projeto(edificios=[ed])
    g = cargas.carregar_grelha(proj, ed, grelha.gerar(proj, ed, "SUB", 1), "SUB")
    assert g.erros == []
    assert {v.origem[0].motivo for v in g.vinculos} == {"apoio_muro_isolado"}
    assert "S7-MURO-ISOLADO" in {d.codigo for d in g.diagnosticos}
    portico_ = cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))
    t = transferencia.transferir_edificio(proj, ed, portico_)
    assert not [d for d in t.diagnosticos if d.gravidade == "erro"]
    assert not t.portico.cargas_nodais
    por_muro = {"M1": 0.0, "M2": 0.0}
    for c in esm.cargas_no_muro_isolado(t.portico, {}, t.cargas_muros):
        assert c.origem == "grelha" and c.caso in {k.id for k in t.portico.casos}
        if c.caso == "PP":
            por_muro[c.muro_id] += -c.forca[2]
    assert por_muro == {"M1": pytest.approx(24.0, rel=1e-6), "M2": pytest.approx(24.0, rel=1e-6)}
    (entrada, saida), = [v for (pav, k, n, caso), v in t.balanco.items() if caso == "PP"]
    assert saida == pytest.approx(entrada, rel=1e-9, abs=1e-9)
