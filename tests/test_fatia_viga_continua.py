"""Fatia 2 de vigas (18/11/2026, escolha do Eng. Rodrigo): viga contínua com balanço e apoio em viga, de ponta a ponta.

Caso: V1 20×50 de x = 0 a 10,5 m, sobre P1 (x = 0), V2 (x = 4,5, cruzamento escolhido como apoio, D-30) e P3
(x = 9,0), com balanço de 1,5 m; V2 25×80 de 6 m entre P4 e P5 recebe a V1. Carga q = 10 kN/m na V1 (parede), sem peso
próprio nos oráculos de esforço.

Oráculos independentes (estática, sem depender da rigidez da grelha):
- balanço isostático: no eixo de P3, M = −q·a²/2 e o cortante logo à direita do apoio = q·a (a = 1,5 m); na ponta livre
  M = V = 0;
- equilíbrio vertical: a soma das reações da V1 (salto do cortante em cada apoio) = q·L (L = 10,5 m);
- a reação da V1 no apoio V2 é a carga que a V2 recebe: a soma das reações da V2 nos pilares = essa reação + o peso que
  só a V2 tem (zero aqui).
"""
from __future__ import annotations

import pytest

from estructo.analitico import combinacoes as cm
from estructo.fundacoes.blocos import cargas as cb
from estructo.modelo import Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from estructo.vigas import armacao as am
from estructo.vigas import diagramas as dg
from estructo.vigas import processamento as pr

from test_grelha_pavimento import _pilar

Q, L, A, X_V2, X_P3 = 10.0, 10.5, 1.5, 4.5, 9.0


def caso(q=Q, peso_proprio=False):
    ed = Edificio("Fatia viga contínua", "Residencial",
                  pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Térreo", 3.0, 3.0, "Tipo")])
    proj = Projeto(edificios=[ed])
    fund, ter = ed.pavimentos
    for nome, x, y in (("P1", 0.0, 0.0), ("P3", X_P3, 0.0), ("P4", X_V2, -3.0), ("P5", X_V2, 3.0)):
        _pilar(ed, nome, x, y, fund, fund)
    v1 = el.Viga("V1", b=0.20, h=0.50, pontos=[(0.0, 0.0), (L, 0.0)], sem_peso_proprio=not peso_proprio)
    v1.cargas.append(el.CargaAplicada(valor=q, descricao="parede"))
    v2 = el.Viga("V2", b=0.25, h=0.80, pontos=[(X_V2, -3.0), (X_V2, 3.0)], sem_peso_proprio=not peso_proprio)
    v1.apoios = [v2.id]                       # cruzamento: a V1 apoia na V2 (escolha do usuário, D-30)
    ter.vigas += [v1, v2]
    return proj, ed, ter, v1, v2


def _g():
    return cm.CombinacaoAnalise("G", cb.ELU, (("Permanente", 1.0),), "teste")


def test_apoios_e_trechos_da_continua():
    proj, ed, ter, v1, v2 = caso()
    proc = pr.processar_pavimento(proj, ed, ter.id, servico=False)
    ent = proc.vigas[v1.id].entrada
    assert [(a.nome, a.tipo) for a in ent.apoios] == [("P1", "pilar"), ("V2", "viga"), ("P3", "pilar")]
    d = dg.montar(proc, v1.id)
    assert d.trechos() == [(0.0, pytest.approx(X_V2)), (pytest.approx(X_V2), pytest.approx(X_P3)),
                           (pytest.approx(X_P3), pytest.approx(L))]
    assert [v.balanco for v in ent.vaos] == [False, False, True]


def test_esforcos_contra_a_estatica():
    from estructo.vigas import leitura as lt
    proj, ed, ter, v1, v2 = caso()
    proc = pr.resolver_grelha(proj, ed, ter.id)
    d = lt.esforco_do_solver(proc.snapshot, proc.resultados, [_g()], v1.id, divisoes=10).diagramas[0]
    # balanço isostático
    assert d.valor("m", X_P3, "dir") == pytest.approx(-Q * A ** 2 / 2, rel=1e-6)
    assert d.valor("v", X_P3, "dir") == pytest.approx(Q * A, rel=1e-6)
    assert d.valor("m", L) == pytest.approx(0.0, abs=1e-6) and d.valor("v", L) == pytest.approx(0.0, abs=1e-6)
    # equilíbrio vertical: reações pelos saltos do cortante
    proc2 = pr.processar_pavimento(proj, ed, ter.id, servico=False)
    dados = dg.montar(proc2, v1.id)
    g = next(n for n, _ in dados.combinacoes if n.startswith("ELU1"))
    reac = {a.nome: mx.valor for a, mx, _ in dados.reacoes([g])}
    assert sum(reac.values()) == pytest.approx(1.4 * Q * L, rel=1e-6)
    # a V2 entrega aos pilares o que recebe da V1
    d2 = dg.montar(proc2, v2.id)
    r2 = sum(mx.valor for _a, mx, _ in d2.reacoes([g]))
    assert r2 == pytest.approx(reac["V2"], rel=1e-6)


def test_dimensiona_arma_e_verifica_flecha():
    """Negativo no apoio V2 e no P3 (balanço) armado em cima, cobertura da decalada sem trecho descoberto e flecha
    não linear que converge (D-404: ciclo fissurada/íntegra resolvido pela fissuração irreversível)."""
    proj, ed, ter, v1, v2 = caso(peso_proprio=True)
    proc = pr.processar_pavimento(proj, ed, ter.id)
    vp = proc.vigas[v1.id]
    assert vp.ok, vp.erro
    sup = [b for b in vp.armacao.barras if b.face == am.SUPERIOR]
    assert any(b.s0 < X_V2 < b.s1 for b in sup) and any(b.s0 < X_P3 < b.s1 for b in sup)
    assert am.cobertura(vp.armacao.barras, vp.dimensionamento) == []
    assert vp.flechas and len(vp.flechas) == 3 and vp.flechas[2].balanco
    assert not [a for a in vp.avisos if "flecha não calculada" in a]


def test_detalhe_e_emissao(tmp_path):
    from estructo.aplicacoes import detalhar as dt
    from estructo.desenho import arvore_detalhes as ad
    from estructo.desenho import emitir as emt
    from estructo.desenho import verificacao as vf
    from estructo.modelo import comandos as cmd
    from estructo.modelo import emissao as em
    proj, ed, ter, v1, v2 = caso(peso_proprio=True)
    hist = cmd.Historico(proj)
    res = dt.detalhar(proj, ed, ("vigas",))
    assert set(res.novos) == {"V1", "V2"}, res.resumo()
    hist.executar(res.diferenca)
    docs = [d for d in ed.documentos if d.tipo == "armadura_viga"]
    for doc in docs:
        hist.executar(vf.verificar(ed, doc.id))
    folha = em.Folha("Det. arm. vigas", "Armação de vigas", "A1", ter.id)
    ed.folhas.append(folha)
    r = ad.puxar_com_continuacao(ed, folha.id, [d.id for d in docs], max_folhas=2)
    assert not r.nao_couberam
    hist.executar(r.diferenca)
    em.salvar_folha(folha)
    saida = emt.emitir(proj, ed, [folha.id], tmp_path, "18/11/2026")
    assert not [a for a in saida.avisos if "vazia" in a], saida.avisos
    assert sorted(p[-3:].lower() for p in saida.arquivos) == ["dxf", "pdf"]


def test_els_nao_linear_com_ciclo_converge_pela_fissuracao_irreversivel():
    """D-404: com a V2 mais flexível (20×60, 8 m) a secante entrava num ciclo de período 2 (barras alternando entre
    fissurada e íntegra) e não convergia. Detectado o ciclo, a fissuração fica irreversível: converge, avisa e nenhum
    fator volta a 1 depois de cair."""
    from estructo.analitico import els_grelha as eg
    proj, ed, ter, v1, v2 = caso(peso_proprio=True)
    v2.b, v2.h, v2.pontos = 0.20, 0.60, [(X_V2, -4.0), (X_V2, 4.0)]
    for p in ed.pilares:
        if p.nome in ("P4", "P5"):
            p.x, p.y = X_V2, (-4.0 if p.nome == "P4" else 4.0)
    proc = pr.processar_pavimento(proj, ed, ter.id, servico=False)
    qp = next(c for c in proc.combinacoes if c.finalidade == cb.QUASE_PERMANENTE)
    r = eg.resolver(proc.snapshot, qp, proj, ed, {})
    assert any(a.startswith("S4C-CICLO") for a in r.avisos)
    assert all(0.0 < f <= 1.0 for f in r.fatores.values())
