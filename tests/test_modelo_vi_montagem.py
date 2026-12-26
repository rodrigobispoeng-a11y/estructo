"""VI.2a (ADR-0016): barras de laje da grelha dentro do pórtico (Modelo VI do TQS).

Caso: o mesmo da IP.2 (`test_pilar_nasce_laje_ip2._caso`): quadrado 6 × 6 m com vigas de borda e a laje L1 no Piso 1,
P3 nascendo na laje em (3; 3) e indo à cobertura.

Oráculos independentes:
1. Equilíbrio (corpo livre do edifício, Beer e Johnston, *Estática*, 9.ª ed., 4.1): Σ reações = − Σ cargas, nas
   três direções, com a carga do P3 descendo só pela laje (sem a mola da IP.2).
2. Cinemática do elo rígido (MGZ, *Matrix Structural Analysis*, 2.ª ed., cap. 9): o nó de laje ligado à base do P3
   tem u = u_base + θ_base × d.
3. Divisão de barra de Euler-Bernoulli sem carga no vão é exata (as funções de Hermite representam a solução): o pórtico
   com a viga dividida dá os mesmos deslocamentos do pórtico sem dividir.
"""
from dataclasses import replace

import numpy as np
import pytest

from estructo.analitico import contrato as ct
from estructo.analitico import grelha, modelo_vi, portico
from estructo.analitico.solver import snapshot as ss
from estructo.modelo import Criterio
from test_pilar_nasce_laje_ip2 import _caso


def _com_cargas(snap, cargas):
    nod = tuple(ct.CargaNodal(f"C{k}", "T", no, f, (0.0, 0.0, 0.0), ()) for k, (no, f) in enumerate(cargas))
    return replace(snap, casos=(ct.CasoAnalise("T", "ELU_vertical"),), cargas_nodais=nod, cargas=(),
                   cargas_concentradas=())


def _no_em(s, x, y, z):
    return next(n.id for n in s.nos if abs(n.x - x) < 1e-6 and abs(n.y - y) < 1e-6 and abs(n.z - z) < 1e-6)


def _montado(no_plano: float = 1.0):
    proj, ed, piso, cob, p3 = _caso()
    if no_plano != 1.0:
        proj.criterios.append(Criterio("portico_vi_laje_inercia_no_plano", no_plano, "edifício", ed.id))
    s = portico.gerar(proj, ed)
    return proj, ed, piso, p3, s, modelo_vi.incorporar_lajes(proj, ed, s)


def test_lajes_entram_no_portico_e_a_ip2_sai():
    proj, ed, piso, p3, s, vi = _montado()
    g = grelha.gerar(proj, ed, piso.id)
    assert vi.erros == []
    assert sum(b.tipo == "grelha_laje" for b in vi.barras) == sum(b.tipo == "grelha_laje" for b in g.barras)
    assert not any(o.motivo == "faixa_laje_pilar_solto" for b in vi.barras for o in b.origem)
    assert not any(o.elemento_id == p3.id and o.motivo == "base_pilar" for v in vi.vinculos for o in v.origem)
    # as vigas do Piso 1 ficam divididas nos nós da laje
    ids = {v.id for v in piso.vigas}
    n_antes = sum(b.tipo == "portico" and b.origem[0].elemento_id in ids for b in s.barras)
    n_depois = sum(b.tipo == "portico" and b.origem[0].elemento_id in ids for b in vi.barras)
    assert n_depois > 2 * n_antes
    # todo nó com 6 GL; barras de laje com a redução da análise global nos conjuntos ELU
    assert all(n.gl_ativos == (True,) * 6 for n in vi.nos)
    laje = next(b for b in vi.barras if b.tipo == "grelha_laje")
    mods = dict(laje.modificadores)
    assert mods["ELU_vertical"][1] == pytest.approx(0.3 * mods["ELS"][1])


def test_equilibrio_com_a_carga_do_p3_pela_laje():
    # com a inércia reduzida também no plano, em que este caso foi escrito: com a inteira (D-3516) o arredondamento do solver
    # vai a 1,4e-6 kN; o equilíbrio com o padrão está em `test_vi_laje_inercia_no_plano_d3516`
    _proj, _ed, _piso, _p3, _s, vi = _montado(no_plano=0.0)
    topo = _no_em(vi, 3.0, 3.0, 6.0)
    canto = _no_em(vi, 0.0, 0.0, 3.0)
    snap = _com_cargas(vi, [(topo, (0.0, 0.0, -100.0)), (canto, (7.0, -3.0, 0.0))])
    r = ss.resolver_snapshot(snap, "T")
    soma = np.sum([v[:3] for v in r.reacoes.values()], axis=0)
    assert soma == pytest.approx([-7.0, 3.0, 100.0], abs=1e-6)
    assert r.deslocamentos[topo][2] < 0.0


def test_no_de_laje_segue_a_base_do_p3_como_corpo_rigido():
    _proj, _ed, _piso, p3, _s, vi = _montado()
    topo = _no_em(vi, 3.0, 3.0, 6.0)
    r = ss.resolver_snapshot(_com_cargas(vi, [(topo, (0.0, 0.0, -100.0))]), "T")
    elos = [b for b in vi.barras if b.tipo == "elo_rigido" and b.origem[0].motivo == "vi_base_nasce_laje"]
    assert elos
    base = _no_em(vi, 3.0, 3.0, 3.0)
    ub = np.array(r.deslocamentos[base])
    for b in elos:
        outro = b.no_j if b.no_i == base else b.no_i
        d = np.subtract(*[(vi.no(n).x, vi.no(n).y, vi.no(n).z) for n in (outro, base)])
        esperado = ub[:3] + np.cross(ub[3:], d)
        assert np.array(r.deslocamentos[outro][:3]) == pytest.approx(esperado, abs=1e-12)


def test_dividir_a_viga_nao_muda_o_portico():
    proj, ed, piso, _p3, s, _vi = _montado()
    m = modelo_vi._Montagem(s, 0.3)
    v1 = piso.vigas[0]
    b = next(b for b in s.barras if b.tipo == "portico" and b.origem[0].elemento_id == v1.id)
    pi_, pj = m.ponta(b.no_i, b.offset_i), m.ponta(b.no_j, b.offset_j)
    for k, t in enumerate((0.3, 0.7)):
        g = ct.NoAnalitico(f"G{k}", pi_[0] + t * (pj[0] - pi_[0]), pi_[1] + t * (pj[1] - pi_[1]), 3.0,
                           (True,) * 6, "1", piso.id, 1, ())
        assert m.no_na_viga(g, v1.id, "teste") is not None
    m.dividir_vigas()
    dividido = ct.com_hash(replace(s, nos=tuple(m.nos.values()), barras=tuple(m.barras),
                                   offsets=tuple(m.offsets.values())))
    assert len(dividido.barras) == len(s.barras) + 2
    canto = _no_em(s, 0.0, 0.0, 3.0)
    meio = _no_em(s, 6.0, 3.0, 3.0)
    cargas = [(canto, (5.0, 2.0, -40.0)), (meio, (0.0, 0.0, -25.0))]
    r0 = ss.resolver_snapshot(_com_cargas(s, cargas), "T")
    r1 = ss.resolver_snapshot(_com_cargas(dividido, cargas), "T")
    # tolerância: o contrato arredonda coordenadas e offsets a `ct.CASAS` casas (1e-9 m), o que basta para 1e-7 relativo
    for n in s.nos:
        assert r1.deslocamentos[n.id] == pytest.approx(r0.deslocamentos[n.id], rel=1e-6, abs=1e-12)


def _resolvido(modelo):
    from estructo.analitico import cargas, transferencia
    from estructo.analitico import combinacoes as cm
    proj, ed, piso, cob, p3 = _caso()
    ed.modelo_estrutural = modelo
    s = cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))
    t = transferencia.transferir_edificio(proj, ed, s, isolar=False).portico
    return ed, p3, s, t, cm.resolver_casos(t)


def test_vi3_cargas_das_lajes_dentro_do_portico():
    """VI.3: no Modelo VI a laje leva as cargas dela dentro do pórtico (sem a transferência ANA-02). Oráculos (estática):
    - Σ reações verticais do caso = cargas do pórtico (vigas e pilares, `carregar_portico`) + peso da laje L1 entre as
      faces das vigas: 25 kN/m³ × 0,12 m × (6,00 − 0,20)² m² = 100,92 kN (NBR 6120, tabela 1);
    - corpo livre da cobertura no caso Permanente: N(P3) + N(P4 entre 3 e 6 m) = 10 kN/m × 3 m = 30 kN (a divisão
      entre os dois depende do recalque da laje sob o P3, que agora existe: o P3 leva menos de 15 kN)."""
    from estructo.analitico import combinacoes as cm
    _ed, p3, s, t6, r6 = _resolvido("VI")
    assert t6.erros == []
    assert any(d.codigo == "VI-LAJES-NO-PORTICO" for d in t6.diagnosticos)
    assert any(b.tipo == "grelha_laje" for b in t6.barras)
    r0 = cm.resolver_casos(s)                     # só as cargas do pórtico (apoio da IP.2 na base do P3)
    laje = {"PP": 25.0 * 0.12 * 5.8 ** 2}
    for caso in r6:
        z0 = sum(v[2] for v in r0[caso].reacoes.values())
        z6 = sum(v[2] for v in r6[caso].reacoes.values())
        assert z6 == pytest.approx(z0 + laje.get(caso, 0.0), rel=1e-6, abs=1e-6), caso
    p4 = next(p for p in _ed.pilares if p.nome == "P4")
    lance = next(b for b in t6.barras if b.tipo == "portico" and b.origem[0].elemento_id == p3.id)
    alto = next(b for b in t6.barras if b.tipo == "portico" and b.origem[0].elemento_id == p4.id
                and min(t6.no(b.no_i).z, t6.no(b.no_j).z) >= 3.0 - 1e-6)
    n3 = abs(r6["Permanente"].esforcos[lance.id][0])
    n4 = abs(r6["Permanente"].esforcos[alto.id][0])
    assert n3 + n4 == pytest.approx(30.0, rel=1e-6)
    assert n3 < 15.0 < n4


def test_vi3b_pilar_entre_as_linhas_da_laje_ganha_nos_na_secao():
    """VI.3b (D-1412): pilar que nasce na laje fora dos nós dela (P3 deslocado para (3,17; 3,17), entre as linhas da
    malha): as barras de laje que passam pela seção ganham nó no ponto mais perto do centro, ligado à base por elo (como
    os nós da laje na seção do pilar no .GRE do TQS), sem o anel de nós vizinhos (aviso VI-NASCE-LAJE). Oráculo: o peso
    da laje continua todo no pórtico (Σ reações do PP = pórtico + 25 × 0,12 × 5,8²) depois da divisão das barras."""
    from estructo.analitico import cargas, transferencia
    from estructo.analitico import combinacoes as cm
    from estructo.modelo import elementos as el
    proj, ed, piso, cob, p3 = _caso()
    ed.modelo_estrutural = "VI"
    p3.x, p3.y = 3.17, 3.17
    cob.vigas[0].pontos = [(3.17, 3.17), (6.0, 3.0)]
    el.sincronizar_lances(ed, p3)
    s = cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))
    t = transferencia.transferir_edificio(proj, ed, s, isolar=False).portico
    assert t.erros == []
    assert not any(d.codigo == "VI-NASCE-LAJE" for d in t.diagnosticos)
    elos = [b for b in t.barras if b.tipo == "elo_rigido" and b.origem[0].motivo == "vi_base_nasce_laje"]
    assert elos
    r0, r6 = cm.resolver_casos(s), cm.resolver_casos(t)
    z0 = sum(v[2] for v in r0["PP"].reacoes.values())
    z6 = sum(v[2] for v in r6["PP"].reacoes.values())
    assert z6 == pytest.approx(z0 + 25.0 * 0.12 * 5.8 ** 2, rel=1e-6)


def test_vi_viga_com_mesa_so_da_macica_d1415():
    """D-1415 (substitui a hipótese da D-1414): no Modelo VI a viga ao lado de laje MACIÇA fica em T como no IV (o TQS
    V26 põe bf no superelemento e no .POR do EST-VI5-MACICA-V); ao lado de treliçada fica retangular (OBRA-10 e OBRA-9:
    vigas ao lado de treliçada sem bf). Oráculo: com a maciça, as mesmas seções do IV; com a treliçada,
    I = b·h³/12 da própria viga."""
    from estructo.analitico import cargas
    from estructo.modelo import elementos as el
    from estructo.modelo.elementos import FormaNervura

    def secoes_das_vigas(ed, proj, piso):
        ids = {v.id: v for v in piso.vigas}
        s = cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))
        secoes = {x.id: x for x in s.secoes}
        barras = [b for b in s.barras if b.tipo == "portico" and b.origem[0].elemento_id in ids]
        return [(ids[b.origem[0].elemento_id], secoes[b.secao_id]) for b in barras]

    proj, ed, piso, cob, p3 = _caso()
    por_modelo = {}
    for modelo in ("IV", "VI"):
        ed.modelo_estrutural = modelo
        por_modelo[modelo] = sorted((x.forma, round(x.iy, 12), round(x.iz, 12)) for _v, x in
                                    secoes_das_vigas(ed, proj, piso))
    assert any(f == "T" for f, *_ in por_modelo["IV"])
    assert por_modelo["VI"] == por_modelo["IV"]

    forma = FormaNervura("TR12", "Teste", "unidirecional", 0.12, 0.42, 0.30, 0.33)
    for laje in piso.lajes:
        laje.tipo, laje.espessura = "Treliçada", 0.16
        laje.nervura = el.NervuraLaje(forma, 0.04, 0.0, 0.0)
    ed.modelo_estrutural = "VI"
    for v, x in secoes_das_vigas(ed, proj, piso):
        assert x.forma == "Retangular"
        assert x.iy == pytest.approx(v.b * v.h ** 3 / 12, rel=1e-9) or x.iz == pytest.approx(v.b * v.h ** 3 / 12,
                                                                                               rel=1e-9)


def _base_nasce_laje(mais_perto: bool):
    from estructo.analitico import cargas, transferencia
    from estructo.modelo import Criterio
    from estructo.modelo import elementos as el
    proj, ed, piso, cob, p3 = _caso()
    ed.modelo_estrutural = "VI"
    proj.criterios.append(Criterio("grelha_espacamento_macica", 0.5, "edifício", ed.id))
    proj.criterios.append(Criterio("portico_vi_nasce_laje_no_mais_perto", 1.0 if mais_perto else 0.0, "edifício",
                                   ed.id))
    p3.x, p3.y = 3.22, 3.20
    cob.vigas[0].pontos = [(3.22, 3.20), (6.0, 3.0)]
    el.sincronizar_lances(ed, p3)
    s = cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))
    t = transferencia.transferir_edificio(proj, ed, s, isolar=False).portico
    assert t.erros == []
    elos = [b for b in t.barras if b.tipo == "elo_rigido" and b.origem[0].motivo == "vi_base_nasce_laje"]
    base = _no_em(t, 3.22, 3.20, 3.0)
    return sorted((round(t.no(n).x, 6), round(t.no(n).y, 6)) for b in elos for n in (b.no_i, b.no_j) if n != base)


def test_d2407_pe_sem_malha_na_secao_vai_so_ao_no_de_laje_mais_perto():
    """D-2407 (VI.11d2d; FOR0006MSE.GRE + FOR0006MSEE2p01.RSX da Cobertura do EST-OP-TRANS-5, TQS V26): o P18 20 × 20
    do Ático em (11; 11), sem linha da malha pela seção, tem no superelemento UM RIGID só (5766, 0,2121 m) ao nó de laje
    mais perto (746, em (10,85; 10,85)); o N do pé no pórtico (4,157 tf) é o Fz dele. A D-1411 ligava os nós do anel
    até 5 cm além do mais perto. Caso: malha de 0,5 m, P3 20 × 20 em (3,22; 3,20) (seção 3,12–3,32 × 3,10–3,30, sem
    linha); à mão, nós a √(0,22² + 0,20²) = 0,297 m (3; 3), √(0,28² + 0,20²) = 0,344 m (3,5; 3) e 0,372 m (3; 3,5)."""
    assert _base_nasce_laje(True) == [(3.0, 3.0)]
    # com o critério desligado, o anel da D-1411 (0,297 + 0,05 = 0,347 ≥ 0,344)
    assert _base_nasce_laje(False) == [(3.0, 3.0), (3.5, 3.0)]
