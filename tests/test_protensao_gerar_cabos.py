"""«Gerar elevação e detalhamento dos cabos» por elemento (pedido do Eng. Rodrigo, 11/12/2026): os cabos de um
pavimento (lajes) e o detalhe de uma viga protendida regerados na hora, com a pergunta «Preservar as edições manuais
dos cabos?». Oráculo: as regras do pedido, conferidas à mão em cada caso (qual cabo é o do meio, o que fica e o que
volta ao padrão)."""
from __future__ import annotations

import copy

import pytest

from estructo.modelo import comandos as cm
from estructo.modelo import protensao_lajes as pl
from estructo.protensao import gerar_cabos as gc

from test_lajes_protendidas_cabos import _edificio_com_rpu, _rpu


def test_campos_da_viga_so_sem_preservar():
    v = type("V", (), {"protensao_ajustes": {"eixos_extras": [250.0]}, "cabo_edicoes": [["ponto", 5.0, 12.0]]})()
    assert gc.campos_da_viga(v, True) == {}
    assert gc.campos_da_viga(v, False) == {"protensao_ajustes": {}, "cabo_edicoes": []}
    limpa = type("V", (), {"protensao_ajustes": {}, "cabo_edicoes": []})()
    assert gc.campos_da_viga(limpa, False) == {}                 # nada a voltar: nenhum comando


def _antigos_editados(r):
    """4 cabos «Ativa à direita» (Passiva, Ativa); à mão: o 2º com o alinhamento mexido, o 3º invertido (Ativa,
    Passiva) com intermediária, o 4º com a elevação marcada; e um avulso."""
    antigos = pl.cabos_da_rpu(r, 4, 278.0, {"inicio": 0.0, "fim": 120.0})
    antigos[1].pontos, antigos[1].alinhamento_editado = [(0.0, 0.0), (10.0, 0.3), (20.0, 0.0)], True
    antigos[2].ancoragem_inicio, antigos[2].ancoragem_fim = "Ativa", "Passiva"
    antigos[2].intermediarias = [8.0]
    antigos[3].cotar_elevacao = True
    avulso = pl.CaboLaje(nome="Cabo 0", pontos=[(1.0, 1.0), (5.0, 1.0)])
    return antigos + [avulso]


def test_juntar_preservando_as_edicoes_manuais():
    r = _rpu()
    antigos = _antigos_editados(r)
    novos = pl.cabos_da_rpu(r, 4, 300.0, {"inicio": 0.0, "fim": 130.0})
    cabos, n = gc.juntar_cabos(novos, antigos, [r], preservar=True)
    assert [c.id for c in cabos] == [c.id for c in antigos]          # os mesmos cabos (ids) e o avulso no fim
    assert n == 2                                                    # alinhamento (2º) e ancoragem/intermediária (3º)
    assert cabos[1].pontos == antigos[1].pontos and cabos[1].alinhamento_editado
    assert cabos[0].pontos == novos[0].pontos and cabos[0].forca_p0 == 300.0       # o resto é o calculado
    # invertido: a ativa no início leva o alongamento calculado inteiro (130 mm), a passiva 0
    assert (cabos[2].ancoragem_inicio, cabos[2].ancoragem_fim) == ("Ativa", "Passiva")
    assert (cabos[2].alongamento_inicio, cabos[2].alongamento_fim) == (130.0, 0.0)
    assert cabos[2].intermediarias == [8.0] and cabos[3].cotar_elevacao
    assert cabos[4].pontos == [(1.0, 1.0), (5.0, 1.0)]


def test_juntar_sem_preservar_volta_ao_padrao():
    r = _rpu()
    antigos = _antigos_editados(r)
    novos = pl.cabos_da_rpu(r, 4, 300.0, {"inicio": 0.0, "fim": 130.0})
    cabos, n = gc.juntar_cabos(novos, antigos, [r], preservar=False)
    assert n == 0 and len(cabos) == 4                                # o avulso sai
    assert [c.id for c in cabos] == [c.id for c in antigos[:4]]
    assert [c.pontos for c in cabos] == [c.pontos for c in novos]
    assert all((c.ancoragem_inicio, c.ancoragem_fim) == ("Passiva", "Ativa") for c in cabos)
    assert not any(c.intermediarias or c.cotar_elevacao or c.alinhamento_editado for c in cabos)


def test_marcar_elevacao_no_cabo_do_meio_de_cada_rpu():
    """4 cabos: o do meio é o de índice (4 − 1)//2 + 1 = 2; 3 cabos: o 2º; RPU que já tem um marcado fica."""
    a, b, c = _rpu(nome="RPU 1"), _rpu(nome="RPU 2"), _rpu(nome="RPU 3")
    ca, cb, cc = pl.cabos_da_rpu(a, 4), pl.cabos_da_rpu(b, 3), pl.cabos_da_rpu(c, 3)
    cc[0].cotar_elevacao = True
    assert gc.marcar_elevacao(ca + cb + cc) == 2
    assert [k.cotar_elevacao for k in ca] == [False, True, False, False]
    assert [k.cotar_elevacao for k in cb] == [False, True, False]
    assert [k.cotar_elevacao for k in cc] == [True, False, False]


def _docs_de_cabos(ed, pav):
    return [d for d in ed.documentos if isinstance(d.aplicacao, dict)
            and d.aplicacao.get("tipo") in ("cabos_laje", "elevacao_cabos_laje") and d.pavimento_id == pav.id]


def test_do_pavimento_gera_cabos_e_detalhe_num_comando():
    """Sem grelha os cabos saem pelo número dado da RPU (4); a diferença cria os cabos e a planta de cabos do
    pavimento; o desfazer volta ao pavimento sem cabos e sem detalhe."""
    proj, ed, pav, r = _edificio_com_rpu()
    res = gc.do_pavimento(proj, ed, pav, None, {}, preservar=True)
    assert pav.cabos_laje == [] and not _docs_de_cabos(ed, pav)      # nada muda antes de aplicar
    assert len(res.cabos) == 4 and res.por_rpu == {r.id: 4}
    assert [c.cotar_elevacao for c in res.cabos] == [False, True, False, False]
    h = cm.Historico(proj)
    h.executar(res.diferenca)
    assert len(pav.cabos_laje) == 4 and _docs_de_cabos(ed, pav)
    h.desfazer()
    assert pav.cabos_laje == [] and not _docs_de_cabos(ed, pav)


def test_do_pavimento_preserva_ou_nao_o_editado():
    proj, ed, pav, r = _edificio_com_rpu()
    h = cm.Historico(proj)
    h.executar(gc.do_pavimento(proj, ed, pav, None, {}).diferenca)
    mexido = pav.cabos_laje[0]
    linha = [(mexido.pontos[0][0], mexido.pontos[0][1]), (8.0, mexido.pontos[0][1] + 0.2), mexido.pontos[-1]]
    h.executar(cm.alterar(ed, mexido.id, pontos=linha, alinhamento_editado=True))
    h.executar(cm.alterar(ed, r.id, perfil=[(0.0, 10.0, 0.0), (100.0, 4.0, 0.0)]))
    res = gc.do_pavimento(proj, ed, pav, None, {}, preservar=True)
    assert res.preservados == 1 and res.cabos[0].pontos == linha and res.cabos[0].id == mexido.id
    assert not any(e.tipo == "RegiaoProtensaoUniforme" for e in res.diferenca.alterados)    # perfil da RPU fica
    res = gc.do_pavimento(proj, ed, pav, None, {}, preservar=False)
    assert res.cabos[0].pontos != linha and not res.cabos[0].alinhamento_editado
    rpu = next(e for e in res.diferenca.alterados if e.tipo == "RegiaoProtensaoUniforme")
    assert rpu.depois.perfil == [] and r.perfil                       # «Recalcular perfil» só na diferença
    h.executar(res.diferenca)
    assert r.perfil == [] and pav.cabos_laje[0].pontos != linha


def test_detalhar_so_do_pavimento_pedido():
    """`detalhar(..., pavimentos=)` gera e compara só os detalhes daquele pavimento: os de outro ficam fora."""
    from estructo.aplicacoes import detalhar as dtl
    proj, ed, pav, r = _edificio_com_rpu()
    cm.aplicar(ed, gc.do_pavimento(proj, ed, pav, None, {}).diferenca)
    outro = next(p for p in ed.pavimentos if p.id != pav.id)
    res = dtl.detalhar(proj, ed, ("cabos_lajes",), pavimentos=frozenset({outro.id}))
    assert res.diferenca.vazia and not res.sem_elemento


def test_campos_da_viga_liga_os_cabos_gerados():
    v = type("V", (), {"protensao_ajustes": {}, "cabo_edicoes": [], "cabos_gerados": False})()
    assert gc.campos_da_viga(v, True) == {"cabos_gerados": True}
    assert gc.campos_da_viga(v, False) == {"cabos_gerados": True}
