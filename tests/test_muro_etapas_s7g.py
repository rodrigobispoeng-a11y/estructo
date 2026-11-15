"""S.7g: etapas construtivas do muro integrado, cada etapa anterior à obra pronta no seu modelo (`etapas_muro`).

Muro reto de (0; 0) a (4; 0), H = 3,0, h = 0,4, B = 2,0, a = 0,3, t = 0,2, base engastada (critério), malha de
0,125 m; aterro de Rankine γ = 18 kN/m³, φ' = 30° (Ka = 1/3, K0 = 1 − sen 30° = 0,5, Jaky). Oráculos à mão:

1. Etapa "Aterro parcial" sem laje: aterro 2,0 m acima do topo da base (y_s = 2,4 m do fundo), sem sobrecarga; o
   fuste em balanço vertical, na altura y do centro da casca (y < 2,4): M = Ka·γ·(2,4 − y)³/6 = (2,4 − y)³ kN·m/m,
   V = Ka·γ·(2,4 − y)²/2 = 3·(2,4 − y)² kN/m, e nada acima de 2,4 (média ao longo do muro, como no S.7e).
2. A mesma etapa com a laje já travando o topo (y = 3,0): viga engastada no topo da base (ξ = 0) e apoiada no topo
   (ξ = ℓ = 2,6 m), com carga triangular w(ξ) = K0·γ·(2,0 − ξ) = 9·(2,0 − ξ) kN/m² em 0 ≤ ξ ≤ 2,0. Pela
   compatibilidade da flecha no topo (balanço com carga P em a: P·a²·(3ℓ − a)/(6EI); com R no topo: R·ℓ³/(3EI)):
   R = ∫ w(a)·a²·(3ℓ − a)/(2ℓ³) da = 9/(2ℓ³)·∫₀² (2 − a)·a²·(3ℓ − a) da = 9/(2ℓ³)·(4ℓ − 1,6)
   = 9·8,8/(2·17,576) = 2,2531 kN/m; nos 4 m, 9,0123 kN. Empuxo total E = 0,5·18·2,0²/2·4 = 72 kN.
"""
from __future__ import annotations

import math

import pytest

from estructo.analitico import cargas, portico
from estructo.analitico import esforcos_muro as esm
from estructo.analitico import etapas_muro as et
from estructo.analitico.solver import snapshot as ss
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from estructo.modelo import muros as mu
from estructo.modelo.empuxo import Empuxo

H, L = 3.0, 4.0


def _projeto(travado_na_etapa=False, laje=False, integrado=True, drenagem_eficaz=True, x_laje=L):
    ed = Edificio("M", "Residencial", pavimentos=[Pavimento("Subsolo", 0.0, 3.0, "Subsolo")])
    ed.empuxo = Empuxo(metodo="Rankine", gama=18.0, gama_sat=20.0, phi=math.radians(30.0), coesao=0.0,
                       delta=math.radians(20.0), sobrecarga=10.0, nivel_agua=None)
    etapas = [mu.EtapaMuro("Aterro parcial", travado_pela_laje=travado_na_etapa, altura_aterro=2.0, sobrecarga=0.0),
              mu.EtapaMuro("Obra pronta", travado_pela_laje=True, altura_aterro=2.6, sobrecarga=10.0)]
    m = mu.Muro(nome="M1", pontos=[(0.0, 0.0), (L, 0.0)], altura=H, altura_base=0.4, largura_base=2.0, ponta=0.3,
                espessura_topo=0.2, espessura_base=0.2, integrado=integrado, drenagem_eficaz=True, tensao_admissivel=200.0,
                lado_aterro="Direito", etapas=etapas)
    pav = ed.pavimentos[0]
    pav.muros.append(m)
    if laje:
        pav.lajes.append(el.Laje("L1", contorno=[(0.0, 0.0), (x_laje, 0.0), (x_laje, 4.0), (0.0, 4.0)], espessura=0.12))
    proj = Projeto(edificios=[ed])
    proj.criterios.append(Criterio("muros_malha_tamanho", 0.125, "edifício", ed.id))
    proj.criterios.append(Criterio("muros_base_engastada", 1.0, "edifício", ed.id))
    return proj, ed, m


def _global(proj, ed):
    snap = cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))
    assert snap.erros == []
    return snap


def _por_fileira(lista, parte="fuste"):
    saida = {}
    for e in lista:
        if e.parte == parte:
            ds = e.s[1] - e.s[0]
            acc = saida.setdefault(e.intervalo, [0.0, 0.0])
            acc[0] += e.m * ds / L
            acc[1] += e.v * ds / L
    return saida


def test_etapa_sem_laje_em_balanco_com_aterro_parcial():
    proj, ed, m = _projeto()
    g = _global(proj, ed)
    assert "S7-MURO-ETAPAS" in {d.codigo for d in g.diagnosticos}
    assert et.etapas_anteriores(m) == [0]
    (mod,) = et.modelos_das_etapas(proj, ed, g)
    assert (mod.nome, mod.indice, mod.travadas, mod.situacao) == ("Aterro parcial", 0, (), "Permanente")
    assert mod.snap.erros == []
    es = et.esforcos_da_etapa(mod, m)
    assert "Sobrecarga no aterro" not in es                        # a etapa não tem sobrecarga
    fileiras = _por_fileira(es["Empuxo"])
    assert any(iv[1] == pytest.approx(2.4) for iv in fileiras)     # a malha corta no aterro da etapa
    for iv, (mm, v) in fileiras.items():
        z = max(0.0, 2.4 - sum(iv) / 2.0)
        assert mm == pytest.approx(z ** 3, rel=0.015, abs=0.02)
        assert v == pytest.approx(3.0 * z ** 2, rel=0.01, abs=0.02)
    # as fileiras do fuste e da base casam com as do pórtico global (malha com os cortes de todas as etapas)
    glob = esm.esforcos_do_muro(g, ss.resolver_snapshot(g, "Empuxo").cascas, m)
    assert {(e.parte, e.intervalo) for e in glob} == {(e.parte, e.intervalo) for e in es["Empuxo"]}
    # a envoltória da obra pronta com a etapa leva o momento da etapa em cada fileira
    env = {r.intervalo: r for r in esm.envoltoria([glob, es["Empuxo"]]) if r.parte == "fuste"}
    for e in es["Empuxo"]:
        if e.parte == "fuste":
            assert env[e.intervalo].m[1] >= e.m - 1e-12


def test_etapa_com_laje_trava_o_topo_e_usa_repouso():
    proj, ed, m = _projeto(travado_na_etapa=True, laje=True)
    g = _global(proj, ed)
    assert set(et.topos_travados(g, m.id)) == {1}
    (mod,) = et.modelos_das_etapas(proj, ed, g)
    assert mod.travadas == (1,)
    s = mod.snap
    assert s.erros == []
    assert not s.diafragmas and not [c for c in s.cascas if c.origem[0].elemento_id != m.id]   # só o muro
    topo = [v for v in s.vinculos if v.origem[0].motivo == et.MOTIVO_TOPO]
    assert topo and all(v.restricoes == (True, True, False, False, False, False) for v in topo)
    r = ss.resolver_snapshot(s, "Empuxo")
    base = [v for v in s.vinculos if v not in topo]
    r_topo = -sum(r.reacoes[v.no][1] for v in topo)
    r_base = -sum(r.reacoes[v.no][1] for v in base)
    assert r_topo + r_base == pytest.approx(0.5 * 18.0 * 2.0 ** 2 / 2.0 * L, rel=1e-6)   # K0: repouso (D-198)
    ell = 2.6
    assert r_topo == pytest.approx(9.0 / (2.0 * ell ** 3) * (4.0 * ell - 1.6) * L, rel=0.02)


def test_sem_etapas_ou_nao_integrado_nao_gera_modelo():
    proj, ed, m = _projeto(integrado=False)
    assert et.etapas_anteriores(m) == []
    m.integrado, m.etapas = True, m.etapas[-1:]
    assert et.etapas_anteriores(m) == []
    assert et.modelos_das_etapas(proj, ed, _global(proj, ed)) == []


def test_laje_parcial_prende_so_o_trecho_travado_no_global():
    """Laje só em 0 ≤ x ≤ 1,5: o pórtico global trava nó a nó (`portico.topos_travados`); a etapa prende os mesmos
    pontos, e o resto do topo fica em balanço."""
    proj, ed, m = _projeto(travado_na_etapa=True, laje=True, x_laje=1.5)
    g = _global(proj, ed)
    travados = et.topos_travados(g, m.id)[1]
    assert travados and max(x for x, _y in travados) <= 1.5 + 1e-6
    (mod,) = et.modelos_das_etapas(proj, ed, g)
    presos = {(round(mod.snap.no(v.no).x, 6), round(mod.snap.no(v.no).y, 6)) for v in mod.snap.vinculos
              if v.origem[0].motivo == et.MOTIVO_TOPO}
    assert presos == travados


def test_etapa_travada_sem_laje_no_global_fica_em_balanco_com_ativo():
    proj, ed, m = _projeto(travado_na_etapa=True, laje=False)
    (mod,) = et.modelos_das_etapas(proj, ed, _global(proj, ed))
    assert mod.travadas == ()
    assert not [v for v in mod.snap.vinculos if v.origem[0].motivo == et.MOTIVO_TOPO]
    for iv, (mm, _v) in _por_fileira(et.esforcos_da_etapa(mod, m, ["Empuxo"])["Empuxo"]).items():
        z = max(0.0, 2.4 - sum(iv) / 2.0)
        assert mm == pytest.approx(z ** 3, rel=0.015, abs=0.02)        # Ka, balanço (oráculo 1)
