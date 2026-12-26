"""D-3992 (VI.11j5, 26/12/2026): a carga pontual no pé do pilar que nasce sobre outro vai ao pilar de baixo.

À mão (equilíbrio): P1 40 × 40 em (0; 0) até o Piso 1 e PA 20 × 20 nascendo sobre ele, no centro ou a 0,10 m; 40 kN no ponto do
PA, no Piso 1, dão 40 kN a mais na base do P1.
O PA de 50 × 20 em 0,25 m tem o centro fora do P1, com área comum (D-1420). Nenhum lance do PA chega ao Piso 1: quando era ele o escolhido, pela ordem dos
identificadores, a carga sumia do pórtico sem aviso."""
import pytest

from estructo.analitico import cargas, portico
from estructo.analitico.solver import snapshot as ss
from estructo.modelo import Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el


@pytest.mark.parametrize("dx, ponto, largura", [(0.0, 0.0, 0.2), (0.10, 0.10, 0.2), (0.10, 0.0, 0.2), (0.18, 0.25, 0.2),
                                                (0.25, 0.25, 0.5), (0.25, 0.10, 0.5)])
@pytest.mark.parametrize("ids", [("a", "z"), ("z", "a")])
def test_a_carga_chega_a_base_do_pilar_de_baixo(dx, ponto, largura, ids):
    pavs = [Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Piso 1", 3.0, 3.0, "Tipo"), Pavimento("Piso 2", 6.0, 3.0, "Cobertura")]
    ed = Edificio("D-3992", "Residencial", pavimentos=pavs)
    for nome, ident, x, lado, nasce, morre in (("P1", ids[0], 0.0, 0.4, 0, 1), ("PA", ids[1], dx, 0.2, 1, 2)):
        p = el.Pilar(nome, x=x, y=0.0, nasce_pavimento_id=pavs[nasce].id, morre_pavimento_id=pavs[morre].id)
        p.id = ident
        if nasce:
            p.nasce_em = el.APOIOS_PILAR[3]
        el.sincronizar_lances(ed, p)
        for lc in p.lances:
            lc.b, lc.h = (largura if nasce else lado), lado
        ed.pilares.append(p)
    pavs[1].cargas_pontuais.append(el.CargaPontual(pontos=[(ponto, 0.0)], permanente=[0.0, 0.0, 40.0, 0.0, 0.0],
                                                   variavel=[0.0] * 5, nome="C1"))
    proj = Projeto(edificios=[ed])
    s = cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))
    (c,) = [c for c in s.cargas_concentradas if c.origem and c.origem[0].motivo == "carga_pontual"]
    r = ss.resolver_snapshot(s, c.caso).reacoes.values()
    assert sum(v[2] for v in r) == pytest.approx(40.0)
    assert abs(sum(v[4] for v in r)) == pytest.approx(40.0 * ponto, abs=1e-6)       # o momento do afastamento ao eixo do P1


@pytest.mark.parametrize("ids", [("a", "z"), ("z", "a")])
def test_pilar_ao_lado_do_de_baixo_recebe_a_viga_de_transicao(ids):
    """D-3150: PA 50 × 20 em 0,25 m, fora do P1, sobre a viga de 4 m com «Transição: Sempre» e vértice sob ele: a carga vai à viga.
    À mão, a soma das reações é a carga, e o momento em torno do P1 é 40·0,25."""
    pavs = [Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Piso 1", 3.0, 3.0, "Tipo"), Pavimento("Piso 2", 6.0, 3.0, "Cobertura")]
    ed = Edificio("D-3992b", "Residencial", pavimentos=pavs)
    for nome, ident, x, b, h, nasce, morre in (("P1", ids[0], 0.0, 0.4, 0.4, 0, 1), ("PA", ids[1], 0.25, 0.5, 0.2, 1, 2),
                                               ("P2", "m", 4.0, 0.4, 0.4, 0, 1)):
        p = el.Pilar(nome, x=x, y=0.0, nasce_pavimento_id=pavs[nasce].id, morre_pavimento_id=pavs[morre].id)
        p.id = ident
        if nasce:
            p.nasce_em = el.APOIOS_PILAR[3]
        el.sincronizar_lances(ed, p)
        for lc in p.lances:
            lc.b, lc.h = b, h
        ed.pilares.append(p)
    v = el.Viga("V1", b=0.20, h=0.50, pontos=[(0.0, 0.0), (0.25, 0.0), (4.0, 0.0)])
    v.transicao = el.TRANSICAO_VIGA[1]
    pavs[1].vigas.append(v)
    pavs[1].cargas_pontuais.append(el.CargaPontual(pontos=[(0.25, 0.0)], permanente=[0.0, 0.0, 40.0, 0.0, 0.0],
                                                   variavel=[0.0] * 5, nome="C1"))
    assert cargas._quem_recebe(ed, pavs[1], (0.25, 0.0), 1) == ("Viga", v.id)
    proj = Projeto(edificios=[ed])
    s = cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))
    (c,) = [c for c in s.cargas_concentradas if c.origem and c.origem[0].motivo == "carga_pontual"]
    nos = {n.id: n for n in s.nos}
    r = ss.resolver_snapshot(s, c.caso).reacoes
    assert sum(q[2] for q in r.values()) == pytest.approx(40.0)
    assert sum(q[2] * nos[k].x - q[4] for k, q in r.items()) == pytest.approx(40.0 * 0.25, abs=1e-6)
