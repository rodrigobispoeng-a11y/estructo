"""Detalhamento e desempenho no processamento global (Eng. Rodrigo, 22/11/2026): «integrar o detalhamento e
dimensionamento ao processamento global» e «no processamento global, devemos garantir um processamento rápido
(pilares em paralelo, etc) utilizando todos os processadores disponíveis».

Oráculos: os próprios processamentos e aplicações já validados de cada frente (com os oráculos à mão nos testes delas).
- O passo de detalhamento do global gera os MESMOS documentos que o «Detalhar elementos» chamado sozinho com os mesmos
  processamentos (o global só não resolve as grelhas de novo).
- As flechas em paralelo (processos de trabalho) dão o MESMO resultado das flechas em série (as mesmas chamadas).
"""
from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor

import pytest
from test_fatia_pilar_2 import caso as caso_com_sapatas

from estructo import execucao_global as eg
from estructo.aplicacoes import detalhar as dt


def _caso():
    proj, ed = caso_com_sapatas()
    for s in ed.pavimentos[0].sapatas:
        s.profundidade = 0.60
        s.tensao_admissivel = 200.0
    return proj, ed


PLANO = ("formas", "grelhas", "portico", "lajes", "vigas", "pilares", "fundacoes", "escadas")


def test_passo_de_detalhamento_so_com_detalhar():
    _proj, ed = _caso()
    assert eg.DETALHAR not in eg.passos_do_plano(ed, PLANO)
    assert eg.passos_do_plano(ed, PLANO, detalhar=True)[-1] == eg.DETALHAR
    # o Dimensionar de cada aba não detalha; só o Processar do plano
    assert eg.DETALHAR not in eg.passos_do_plano(ed, eg.DIMENSIONAR["vigas"])
    # somente esforços: nenhum grupo com detalhe, nenhum passo de detalhamento
    assert eg.DETALHAR not in eg.passos_do_plano(ed, ("formas", "grelhas", "portico"), detalhar=True)


def test_tipos_na_ordem_do_rodrigo():
    # 17/11/2026: vigas, pilares, fundações, muro e, por último, lajes (punção junto); escadas no fim
    assert eg.tipos_a_detalhar(PLANO) == ("vigas", "pilares", "sapatas", "blocos", "tubuloes", "brocas", "radier", "muros",
                                          "cortinas", "piscinas", "lajes", "puncao", "diafragma", "consolos", "calices", "escadas")
    # P.6h3; PS.5b; LP.6 (planta de cabos); BR.1 (estacas broca, junto das fundações); P.12e1c2 (consolos, com as vigas)
    assert eg.tipos_a_detalhar(("pilares",)) == ("pilares",)
    # todo tipo do Detalhar elementos tem um grupo, menos os cabos das lajes: GD.2 (Eng. Rodrigo, 11/12/2026), saem no
    # «Gerar detalhamento», etapa Protensão, como as peças pré-moldadas (PRE.4), que só dependem da geometria
    assert set(eg.tipos_a_detalhar(PLANO)) == set(dt.TIPOS) - {"cabos_lajes", "pecas", "metalicas"}        # MET.22: a metálica também só depende da geometria


@pytest.fixture(scope="module")
def global_com_detalhes():
    proj, ed = _caso()
    andamentos = []
    r = eg.executar(proj, ed, PLANO, aviso=andamentos.append, detalhar=True)
    return proj, ed, r, andamentos


@pytest.mark.lento
def test_global_detalha_o_mesmo_que_o_detalhar_elementos(global_com_detalhes, monkeypatch):
    proj, ed, r, andamentos = global_com_detalhes
    assert r.ok, (r.erros, r.erros_vigas)
    assert r.passos[-1] == eg.DETALHAR and r.tipos_detalhados == eg.tipos_a_detalhar(PLANO)
    tipos = {d.aplicacao.get("tipo") for d in r.detalhes}
    assert {"viga", "pilar", "sapata"} <= tipos
    # o global não resolve as grelhas de novo para detalhar: as do passo de vigas servem
    from estructo.vigas import processamento as pv
    monkeypatch.setattr(pv, "resolver_grelha", lambda *a, **k: pytest.fail("grelha resolvida de novo"))
    monkeypatch.setattr(pv, "processar_pavimento", lambda *a, **k: pytest.fail("pavimento processado de novo"))
    de_novo, _ = dt.gerar(proj, ed, ("vigas",), grelhas=dict(r.vigas))
    assert len(de_novo) == sum(1 for d in r.detalhes if d.aplicacao.get("tipo") == "viga")
    monkeypatch.undo()
    # oráculo: o Detalhar elementos sozinho, com os mesmos processamentos de pilares e sapatas
    sozinho, _ = dt.gerar(proj, ed, r.tipos_detalhados, pilares=r.pilares, sapatas=r.sapatas, blocos=r.blocos)
    assert sorted(dt.chave(d) for d in sozinho) == sorted(dt.chave(d) for d in r.detalhes)
    por_chave = {dt.chave(d): d for d in sozinho}
    for d in r.detalhes:
        assert dt.mesmo_desenho(d, por_chave[dt.chave(d)]), d.nome
    assert [a.passo for a in andamentos if a.estado == "ok"] == list(r.passos)


@pytest.mark.lento
def test_detalhes_do_global_entram_pelo_comando_de_dominio(global_com_detalhes):
    proj, ed, r, _ = global_com_detalhes
    res = dt.detalhar(proj, ed, r.tipos_detalhados, docs=r.detalhes, avisos=r.avisos_detalhes)
    assert len(res.novos) == len(r.detalhes) and not res.diferenca.vazia


def test_flechas_em_paralelo_iguais_as_em_serie():
    from estructo.vigas import processamento as pv
    proj, ed = _caso()
    pav = next(p for p in ed.pavimentos if p.vigas)
    serie = pv.processar_pavimento(proj, ed, pav.id)
    sem_els = pv.processar_pavimento(proj, ed, pav.id, servico=False)
    assert all(not vp.flechas for vp in sem_els.vigas.values())
    with ProcessPoolExecutor(2, initializer=pv.iniciar_processo, initargs=(proj,)) as ex:
        vistos = []
        pv.flechas_em_paralelo({pav.id: sem_els}, ed, ex, lambda f, t, _x: vistos.append((f, t)))
    assert vistos[-1][0] == vistos[-1][1] == len(serie.vigas)
    for vid, vp in serie.vigas.items():
        assert vp.flechas and repr(sem_els.vigas[vid].flechas) == repr(vp.flechas)


@pytest.mark.lento
def test_global_em_paralelo_da_o_mesmo_que_em_serie(global_com_detalhes):
    proj, ed, r1, _ = global_com_detalhes
    r2 = eg.executar(proj, ed, eg.DIMENSIONAR["pilares"], processos=2)
    assert r2.ok
    for pid, proc in r1.vigas.items():
        for vid, vp in proc.vigas.items():
            assert repr(r2.vigas[pid].vigas[vid].flechas) == repr(vp.flechas)
    from estructo.pilares import processamento as pp
    for pid, p in r1.pilares.pilares.items():
        for a, b in zip(p.lances, r2.pilares.pilares[pid].lances, strict=True):
            assert pp.linha(p, a) == pp.linha(r2.pilares.pilares[pid], b)


def test_processadores_menos_um_e_memoria():
    # D-560 (travamento de 23/11/2026): processadores lógicos menos um, limitado pela memória livre
    import os
    from estructo import processos_trabalho as pt
    esperado = pt.numero_de_processos(os.cpu_count(), pt.memoria_livre_mb())
    assert eg.processos_disponiveis() == esperado
    assert 1 <= esperado <= max(1, (os.cpu_count() or 1) - 1)


@pytest.mark.lento
def test_processar_do_plano_aplica_os_detalhes(qtbot, monkeypatch):
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas import andamento as ja
    monkeypatch.setattr(ja.JanelaAndamento, "exec", ja.JanelaAndamento.executar_aqui)
    monkeypatch.setattr(eg, "processos_disponiveis", lambda fixo=0: 1)
    proj, ed = _caso()
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.definir_projeto(proj)
    r = j.processar_global(PLANO, "Processamento global", ed, detalhar=True)
    assert r is not None and r.passos[-1] == eg.DETALHAR
    tipos = {d.aplicacao.get("tipo") for d in ed.documentos if isinstance(d.aplicacao, dict)}
    assert {"viga", "pilar", "sapata"} <= tipos
    linhas = [j.lista_processamento.item(k).text() for k in range(j.lista_processamento.count())]
    assert any(t.startswith("Detalhamento:") and "novo(s)" in t for t in linhas)
