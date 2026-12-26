"""AS.9i4: a carga concentrada do steel deck nos pilares e nas vigas de concreto (D-4220, D-4221). Contas à mão: equilíbrio e viga biapoiada."""
import numpy as np
import pytest

from estructo.analitico import carga_concentrada_piso as ccp
from estructo.analitico import combinacoes as cm
from estructo.analitico.solver.casos import ResolvedorDeCasos
from estructo.aplicacoes import pilares_do_modelo as pdm
from estructo.fundacoes.blocos import cargas as cb
from estructo.modelo import Criterio
from estructo.vigas import processamento as pv
from tests.test_viga_mista_as9g import _piso

P = 40.0
GAMA = 1.4


def _obra(carga, soltas=False):
    """O piso de 12 × 5 m com pilares de 40 × 40, V1 a V4 de concreto e secundárias de aço; `soltas`: V3 e V4 articuladas nos pilares."""
    p, e, _a = _piso("W 310 × 28,3", viga_mista=False, carga_concentrada=carga)
    for q in e.pilares:
        for lance in q.lances:
            lance.perfil, lance.b, lance.h = "", 0.4, 0.4
    vigas = e.pavimentos[-1].vigas
    for v, (b, h) in zip(vigas[:4], ((0.2, 0.5), (0.2, 0.5), (0.25, 0.8), (0.25, 0.8))):
        v.perfil, v.b, v.h = "", b, h
    if soltas:
        for v in vigas[2:4]:
            v.articulacoes = [{"s": 0.0, "lado": "inicio", "flexao": 0.0}, {"s": 12.0, "lado": "fim", "flexao": 0.0}]
    return p, e


def _pilares(p, e):
    return pdm.esforcos_do_dimensionamento(p, e, pdm.portico_resolvido(p, e))[0]


def test_cada_pilar_recebe_o_pior_de_todas_as_posicoes():
    p, e = _obra(P)
    portico = pdm.portico_resolvido(p, e)
    snap, _r, combs, _av = portico
    esforcos = pdm.esforcos_do_dimensionamento(p, e, portico)[0]
    local, _nomes, _a = ccp.no_portico(e, snap)
    resolver, casos = ResolvedorDeCasos(minimo=0), [c.id for c in local.casos]
    da_forca = cm.esforcos_de_pilares(local, {c: resolver(local, c) for c in casos}, [cm.CombinacaoAnalise(c, cb.ELU, ((c, 1.0),)) for c in casos])
    f = ccp._fatores_por_nome(combs, ccp._tipos(snap), 1.4)                                                # noqa: SLF001
    antes = [x for x in esforcos if " com carga" not in x.combinacao]
    assert max(f.values()) == pytest.approx(GAMA) and antes and len(esforcos) > 3 * len(antes)
    for onde in {(x.pilar, x.estacao) for x in antes}:
        meus = [x for x in da_forca if (x.pilar, x.estacao) == onde]
        for s in (1.0, -1.0):
            for conta in (lambda x: x.N, lambda x: x.Mx, lambda x: x.My, lambda x: x.Vx, lambda x: x.Vy):
                deve = max(s * (conta(a) + f[ccp._sem_variante(a.combinacao)] * conta(b)) for a in antes if (a.pilar, a.estacao) == onde for b in meus)
                assert max(s * conta(x) for x in esforcos if (x.pilar, x.estacao) == onde) >= deve - f_tol(deve)


def f_tol(valor):
    """As posições que não passam de 0,05 (kN, kN·m) não se repetem."""
    return GAMA * ccp.DESPREZIVEL + 1e-6 * abs(valor)


def test_a_forca_em_cima_do_pilar_desce_por_ele():
    com, sem = (_pilares(*_obra(c)) for c in (P, 0.0))
    alvo = com[0].pilar
    n = {k: max(x.N for x in lista if x.estacao == "base" and x.lance == lista[0].lance and x.pilar == lista[0].pilar) for k, lista in (("com", com), ("sem", sem))}
    assert alvo and 0.93 * GAMA * P < n["com"] - n["sem"] < 1.02 * GAMA * P
    assert not any("concentrada" in x.combinacao for x in sem)


def test_todas_as_estacoes_do_lance_na_mesma_combinacao():
    """O motor do lance pede base e topo em cada combinação, sem repetição."""
    por = {}
    for x in _pilares(*_obra(P)):
        por.setdefault((x.pilar, x.lance, x.combinacao), []).append(x.estacao)
    assert all(sorted(v) == ["base", "topo"] for v in por.values())


def _viga(p, e, nome="V3"):
    portico = pdm.portico_resolvido(p, e)
    proc = pv.processar_pavimento(p, e, e.pavimentos[-1].id, portico=portico, servico=False)
    v = next(v for v in proc.vigas.values() if v.nome == nome)
    assert v.erro is None
    return v


def test_viga_articulada_a_mao():
    """V3 de 12 m articulada nos pilares, com a força em cima dela: γ·P·a·(L − a)/L em a, e o cortante salta γ·P ali."""
    v = _viga(*_obra(P, soltas=True))
    diagramas = {d.nome: d for d in v.esforco.diagramas}
    vistos, L = 0, 12.0
    for nome, d in diagramas.items():
        if " com carga concentrada em V3" not in nome:
            continue
        base = diagramas[nome.split(" com ")[0]]
        dm, dv = np.array(d.m) - np.array(base.m), np.array(d.v) - np.array(base.v)
        x = np.array(d.x)
        i = int(np.abs(np.diff(dv)).argmax())                                     # o salto do cortante, em cima da força
        a, forca = x[i], -np.diff(dv)[i]
        if not 1.0 < a < 11.0:
            continue
        vistos += 1
        assert forca == pytest.approx(GAMA * P, rel=0.02)                         # sem ponta em balanço que a aumente
        assert dm[i] == pytest.approx(forca * a * (L - a) / L, rel=0.03) and dm.max() == pytest.approx(dm[i], rel=1e-6)
    assert vistos >= 8


def test_viga_dimensionada_com_ela():
    com, sem = _viga(*_obra(P)), _viga(*_obra(0.0))
    a, b = com.dimensionamento.envoltoria, sem.dimensionamento.envoltoria
    assert max(a.m_max) > 1.2 * max(b.m_max) and min(a.m_min) < 1.1 * min(b.m_min) and max(a.v_max) > max(b.v_max) + 0.9 * GAMA * P
    assert com.esforco.problemas(12.0) == []                                       # nenhum nome repetido, x em ordem
    assert not any("concentrada" in d.nome for d in sem.esforco.diagramas)


def test_viga_com_o_pior_de_todas_as_posicoes():
    """A envoltória com as posições escolhidas é a de todas elas."""
    p, e = _obra(P)
    portico = pdm.portico_resolvido(p, e)
    v = next(v for v in e.pavimentos[-1].vigas if v.nome == "V3")
    esforco = pv.esforco_do_portico(e, e.pavimentos[-1].id, v.id, portico)
    guardada = ccp.nas_vigas(e, portico)
    assert guardada is ccp.nas_vigas(e, portico)
    from estructo.vigas import leitura as lt
    da_forca = lt.esforco_do_solver(guardada.snap, guardada.resultados, guardada.unitarias, v.id, tipo=lt.PORTICO, ocorrencia=1).diagramas
    antes = [d for d in esforco.diagramas if " com carga" not in d.nome]
    f = ccp._fatores_por_nome(portico[2], ccp._tipos(portico[0]), GAMA)                                    # noqa: SLF001
    for serie in "mvt":
        base, todas = np.array([getattr(d, serie) for d in esforco.diagramas]), np.array([getattr(d, serie) for d in da_forca])
        for d in antes:
            if f[ccp._sem_variante(d.nome)]:
                cada = np.array(getattr(d, serie)) + f[ccp._sem_variante(d.nome)] * todas
                assert (base.max(axis=0) >= cada.max(axis=0) - f_tol(0)).all() and (base.min(axis=0) <= cada.min(axis=0) + f_tol(0)).all()


def test_pavimento_repetido_e_vtn():
    """Dois pisos iguais e o VTN: cada diagrama a mais sai do mesmo piso, do pórtico dele, e nenhum nome se repete."""
    p, e = _obra(P)
    e.pavimentos[-1].repeticoes, e.pavimentos[-1].pe_direito = 2, 6.0
    v = _viga(p, e)
    assert v.esforco.problemas(12.0) == [] and {d.nome[-1] == ")" for d in v.esforco.diagramas} == {True}
    assert any("(VTN) com carga concentrada" in d.nome for d in v.esforco.diagramas) == any("(VTN)" in d.nome for d in v.esforco.diagramas)
    com = {(x.pilar, x.lance) for x in _pilares(p, e) if "concentrada" in x.combinacao}
    assert len(com) == 2 * len(e.pilares)


def test_incendio_ve_a_carga():
    """Sem o VTN, a normal do lance em incêndio (0,7 da de cálculo, D-2771) sobe com a força."""
    from estructo.incendio.verificacao import _na_situacao, combinacoes_sem_vento
    p, e = _obra(P)
    p.criterios = [Criterio("portico_vtn", 0)]
    portico = pdm.portico_resolvido(p, e)
    sem_vento = combinacoes_sem_vento(portico)
    esforcos = pdm.esforcos_do_dimensionamento(p, e, portico)[0]
    assert not any("VTN" in x.combinacao for x in esforcos)
    for x in esforcos:
        assert _na_situacao(x.combinacao, sem_vento) == (ccp.sem_a_posicao(x.combinacao) in sem_vento)
    n = {com: max(x.N for x in esforcos if _na_situacao(x.combinacao, sem_vento) and ("concentrada" in x.combinacao) == com) for com in (False, True)}
    assert n[True] > n[False] + 0.93 * GAMA * P


def test_transicao_enrijecida_soma_a_mesma_parcela():
    """Com outro pórtico no lugar do enrijecido, os diagramas dele também ganham a força, nas mesmas estações e sem nome repetido."""
    p, e = _obra(P)
    portico = pdm.portico_resolvido(p, e)
    assert portico.vtn is not None
    portico.enrijecido = portico.vtn
    v = next(v for v in e.pavimentos[-1].vigas if v.nome == "V3")
    esforco = pv.esforco_do_portico(e, e.pavimentos[-1].id, v.id, portico)
    assert esforco.problemas(12.0) == [] and any("(transição enrijecida) com carga concentrada" in d.nome for d in esforco.diagramas)
    assert any("(transição enrijecida) com carga" in x.combinacao for x in pdm.esforcos_do_dimensionamento(p, e, portico)[0])


def test_os_nomes_nao_quebram_a_lista_das_combinacoes():
    assert not any(", " in x.combinacao for x in _pilares(*_obra(P)))


def test_pela_grelha_o_aviso_cita_as_vigas():
    p, e = _obra(P)
    assert "na flecha e na fissuração das vigas de concreto" in ccp.quem_nao_recebe(p, e)[0][1]
    p.criterios = [Criterio("vigas_esforcos", pv.ESFORCOS_GRELHA)]
    assert "não entra nas vigas de concreto (" in ccp.quem_nao_recebe(p, e)[0][1]
