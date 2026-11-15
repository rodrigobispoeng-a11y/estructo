"""S.7a: a vista analítica desenha o muro integrado (cascas e cargas de superfície) e o apoio do não integrado.

Muro de (0; 0) a (4; 0), H = 3,0, h = 0,4, t = 0,2, aterro à direita da linha (−Y), Rankine com γ = 18 kN/m³ e
φ' = 30° (Ka = 1/3), base engastada, malha de 0,5 m. Oráculo à mão: a pressão do empuxo no centro de uma casca do fuste
de altura y_c (do fundo) é Ka·γ·(3,0 − y_c) = 6·(3,0 − y_c) kPa, horizontal e para +Y (do aterro para o lado livre);
a seta da maior pressão mede o comprimento pedido e as outras na proporção.
"""
from __future__ import annotations

import math

import pytest

from estructo.analitico import cargas, portico
from estructo.analitico import vista as va
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from estructo.modelo import muros as mu
from estructo.modelo.empuxo import Empuxo


def _projeto(integrado=True):
    ed = Edificio("M", "Residencial", pavimentos=[Pavimento("Subsolo", 0.0, 3.0, "Subsolo", id="SUB")])
    ed.empuxo = Empuxo(metodo="Rankine", gama=18.0, gama_sat=20.0, phi=math.radians(30.0), coesao=0.0,
                       delta=math.radians(20.0), sobrecarga=0.0, nivel_agua=None)
    m = mu.Muro(nome="M1", id="M1", pontos=[(0.0, 0.0), (4.0, 0.0)], altura=3.0, altura_base=0.4, largura_base=2.0,
                ponta=0.3, espessura_topo=0.2, espessura_base=0.2, integrado=integrado, drenagem_eficaz=True, tensao_admissivel=200.0,
                lado_aterro="Direito")
    ed.pavimentos[0].muros.append(m)
    proj = Projeto(edificios=[ed])
    proj.criterios.append(Criterio("muros_base_engastada", 1.0, "edifício", ed.id))
    return proj, ed, m


def test_cascas_do_muro_e_seta_do_empuxo():
    proj, ed, _m = _projeto()
    s = cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))
    sem_caso = va.montar([s])
    assert len(sem_caso.paineis) == len(s.cascas) > 0 and sem_caso.contagem["cascas"] == len(s.cascas)
    assert {p.tipo for p in sem_caso.paineis} == {"muro_fuste"} and {p.elemento_id for p in sem_caso.paineis} == {"M1"}
    assert "Empuxo" in sem_caso.casos and sem_caso.setas == ()
    cena = va.montar([s], caso="Empuxo", comprimento_seta=1.0)
    centros = {p.casca_id: tuple(sum(v[k] for v in p.vertices) / 4.0 for k in range(3)) for p in cena.paineis}
    z_fundo = -3.0
    setas = [x for x in cena.setas if x.barra_id in centros]
    assert setas and len(setas) == len(cena.setas)
    pmax = max(6.0 * (3.0 - (centros[x.barra_id][2] - z_fundo)) for x in setas)
    for x in setas:
        assert x.ponta == pytest.approx(centros[x.barra_id])
        p = 6.0 * (3.0 - (x.ponta[2] - z_fundo))
        assert x.q == pytest.approx(p, rel=1e-6)
        d = tuple(a - b for a, b in zip(x.ponta, x.cauda))
        assert d == pytest.approx((0.0, p / pmax, 0.0), abs=1e-9)        # +Y, na escala da maior


def test_muro_nao_integrado_mostra_o_apoio_da_viga():
    proj, ed, _m = _projeto(integrado=False)
    sub = ed.pavimentos[0]
    sub.vigas.append(el.Viga("V1", id="V1", pontos=[(-0.5, 0.0), (4.5, 0.0)], b=0.20, h=0.40))
    for pid, x in (("P1", -0.5), ("P2", 4.5)):
        p = el.Pilar(pid, id=pid, x=x, y=0.0, nasce_pavimento_id="SUB", morre_pavimento_id="SUB")
        el.sincronizar_lances(ed, p)
        for lc in p.lances:
            lc.b = lc.h = 0.20
        ed.pilares.append(p)
    cena = va.montar([portico.gerar(proj, ed)])
    assert cena.paineis == ()
    assert sum(1 for a in cena.apoios if a.tipo == "apoio_muro") == 9 and \
        {a.elemento_id for a in cena.apoios if a.tipo == "apoio_muro"} == {"M1"}


def test_camada_das_cascas_na_tela():
    from estructo_ui.vista3d import analitico as ua
    proj, ed, _m = _projeto()
    cena = va.montar([cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))], caso="Empuxo")
    at = ua.atores(cena, ua.OpcoesVista())
    assert len(at["muros"]) == 2 and at["muros"][0].GetProperty().GetOpacity() == pytest.approx(ua.OPACIDADE_MURO)
    assert at["muros"][0].GetMapper().GetInput().GetNumberOfPolys() == len(cena.paineis)
    sem = ua.OpcoesVista()
    sem.camadas.discard("muros")
    assert "muros" not in ua.atores(cena, sem)
    oculto = ua.OpcoesVista(ocultos={"M1"})
    assert "muros" not in ua.atores(cena, oculto) and "cargas" not in ua.atores(cena, oculto)
