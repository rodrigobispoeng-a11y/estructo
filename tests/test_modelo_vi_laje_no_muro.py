"""Laje apoiada em muro no Modelo VI (auditoria de 24/12/2026): a carga da laje chega ao muro, como no Modelo IV.

Dois muros iguais frente a frente (4 m, H = 3,0, topo de 0,20 m, base engastada) com a laje de 0,12 m entre eles.

Oráculos (equilíbrio, à mão):
- peso da laje 25 × 0,12 × 4 × 4 = 48 kN e o dos muros: tudo desce pelos engastes dos fustes, metade em cada muro (a
  geometria é simétrica; 1 % para a malha da laje, que não é). Antes, a laje ficava num apoio externo na cota dela;
- a ligação não restringe a rotação (D-193 item 2): momento nulo na ponta da laje;
- muro não integrado (S.7e2): a reação fica no apoio dele, também com um pilar a menos de 0,5 m da faixa do muro.
"""
import pytest

from estructo.analitico import cargas, grelha, portico, transferencia
from estructo.analitico.solver import snapshot as ss
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from estructo.modelo import muros as mu


@pytest.fixture(autouse=True)
def _sem_memoria(monkeypatch):
    monkeypatch.setenv("ESTRUCTO_MEMORIA_GLOBAL", "")


def _projeto(integrado=True, viga=False, pilares=()):
    ed = Edificio("M", "Residencial", pavimentos=[Pavimento("Fundação", -3.0, 3.0, "Fundação", id="FUN"),
                                                  Pavimento("Subsolo", 0.0, 3.0, "Subsolo", id="SUB")])
    ed.modelo_estrutural = "VI"
    sub = ed.pavimentos[1]
    for nome, pontos in (("M1", [(0.0, 0.0), (4.0, 0.0)]), ("M2", [(4.0, 4.0), (0.0, 4.0)])):
        sub.muros.append(mu.Muro(nome=nome, id=nome, pontos=pontos, altura=3.0, altura_base=0.4, largura_base=2.0,
                                 ponta=0.3, espessura_topo=0.2, espessura_base=0.2, integrado=integrado,
                                 drenagem_eficaz=True, tensao_admissivel=200.0))
    sub.lajes.append(el.Laje("L1", id="L1", contorno=[(0.0, 0.0), (4.0, 0.0), (4.0, 4.0), (0.0, 4.0)], espessura=0.12))
    if viga:
        sub.vigas.append(el.Viga("V1", id="V1", pontos=[(0.0, 0.0), (4.0, 0.0)], b=0.20, h=0.40))
    for nome, x, y in pilares:
        p = el.Pilar(nome, id=nome, x=x, y=y, nasce_pavimento_id="FUN", morre_pavimento_id="SUB")
        el.converter_pilar_antigo(ed, p)
        el.sincronizar_lances(ed, p)
        for lc in p.lances:
            lc.b = lc.h = 0.20
        ed.pilares.append(p)
    proj = Projeto(edificios=[ed])
    proj.criterios.append(Criterio("muros_base_engastada", 1.0, "edifício", ed.id))
    return proj, ed


def _resolvido(proj, ed):
    s = transferencia.transferir_edificio(proj, ed, cargas.carregar_portico(proj, ed, portico.gerar(proj, ed)))
    assert s.portico.erros == []
    return s.portico, ss.resolver_snapshot(s.portico, "PP")


def _base(s, r, muro):
    return sum(r.reacoes[v.no][2] for v in s.vinculos if v.origem[0].elemento_id == muro)


@pytest.mark.parametrize("viga", (False, True))
def test_a_carga_da_laje_desce_pelos_muros(viga):
    s, r = _resolvido(*_projeto(viga=viga))
    assert not [v for v in s.vinculos if v.origem[0].motivo == "apoio_muro_grelha"]
    total = cargas.balanco(s)["PP"][0]
    extra = 25.0 * (0.20 * 0.40 * 4.0 - 0.12 * 0.10 * 4.0) if viga else 0.0    # a laje vai até a face da viga (0,10 m)
    muros = 2 * 25.0 * 0.20 * 4.0 * 2.6
    assert total == pytest.approx(muros + 25.0 * 0.12 * 16.0 + extra, rel=1e-3)
    assert _base(s, r, "M1") + _base(s, r, "M2") == pytest.approx(total, rel=1e-6)
    if not viga:
        assert _base(s, r, "M1") == pytest.approx(total / 2, rel=0.01)


def test_o_muro_nao_engasta_a_laje():
    s, r = _resolvido(*_projeto())
    ligacoes = [b for b in s.barras if b.origem[0].motivo == "vi_laje_muro"]
    assert {b.origem[0].elemento_id for b in ligacoes} == {"M1", "M2"}
    for b in ligacoes:
        assert r.esforcos[b.id][9:11] == pytest.approx((0.0, 0.0), abs=1e-6)
        assert abs(r.deslocamentos[b.no_j][2]) < 1e-3          # a laje fica no topo do muro


def test_muro_nao_integrado_fica_com_a_reacao_mesmo_com_pilar_perto():
    pilares = [("P1", 1.0, 2.5), ("P2", 3.0, 2.5), ("P3", 2.0, 0.45)]
    proj, ed = _projeto(integrado=False, pilares=pilares)
    s, r = _resolvido(proj, ed)
    apoios = [v for v in s.vinculos if v.origem[0].motivo == "apoio_muro_isolado"]
    da_laje = grelha.gerar(proj, ed, "SUB", 1).vinculos        # todas as linhas da laje no muro, nenhuma levada ao P3
    assert len(apoios) == sum(v.origem[0].motivo == "apoio_muro_isolado" for v in da_laje) > 0
    assert _base(s, r, "M1") > 0.0
