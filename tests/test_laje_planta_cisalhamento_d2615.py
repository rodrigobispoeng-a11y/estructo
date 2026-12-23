"""D-2615 (pedido do Eng. Rodrigo, 23/12/2026): os estribos das lajes saem numa planta própria, separada das de flexão."""
from __future__ import annotations

import copy

import pytest

from estructo.aplicacoes import laje_desenho as ld
from estructo.lajes import dimensionamento as dm
from estructo.lajes import visualizar as vz
from tools.obra_padrao_lajes_tqs import projeto_lajes


@pytest.fixture(scope="module")
def caso():
    proj = projeto_lajes(uni_furo=True)
    ed = proj.edificios[0]
    with ld.textos_rapidos():
        docs, _avisos = ld.documentos(proj, ed, pavimentos={ed.pavimentos[1].id})
    return proj, ed, docs


def _da_face(docs, face):
    return next(d for d in docs if d.aplicacao.get("face") == face)


def _ferros(doc):
    return [o.ferro for o in doc.objetos if o.ferro is not None]


def test_cada_planta_so_com_a_armadura_dela(caso):
    _p, _e, docs = caso
    cis = _da_face(docs, ld.CISALHAMENTO)
    assert _ferros(cis) and all(f.tipo == "estribo" for f in _ferros(cis))
    for face in (dm.INFERIOR, dm.SUPERIOR):
        doc = _da_face(docs, face)
        assert _ferros(doc) and not any(f.tipo == "estribo" for f in _ferros(doc))
        assert not any("ESTRIBOS" in o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.texto)
    textos = [o.anotacao.texto for o in cis.objetos if o.anotacao is not None]
    assert "PAV. PISO 1 - Armadura de Cisalhamento" in textos and ld.TITULO_ESTRIBOS_AMBOS in textos
    assert {f"L{k}" for k in range(1, 7)} <= set(textos)             # a fôrma e o nome de todas as lajes
    assert min(f.marca for f in _ferros(cis)) == 1                   # numeração por planta


def test_todos_os_estribos_do_calculo_na_planta(caso):
    """A soma de estribos da planta = a do dimensionamento (nervuras × linhas × estribos de cada faixa)."""
    from estructo.lajes import processamento as lpr
    proj, ed, docs = caso
    res = lpr.processar_pavimento(proj, ed, ed.pavimentos[1].id)
    esperado = sum(fe.nervuras * fe.estribo.linhas * fe.estribo.quantidade for lp in res.lajes.values()
                   for fe in lp.nervurada.faixas_estribos)
    assert esperado > 0
    assert sum(f.grupos * f.faixa[3] for f in _ferros(_da_face(docs, ld.CISALHAMENTO))) == esperado


def test_nome_da_laje_fora_das_faixas(caso):
    _p, _e, docs = caso
    cis = _da_face(docs, ld.CISALHAMENTO)
    mm = cis.escala / 1000.0
    nomes = [ld._caixa_da_anotacao(o.anotacao, mm) for o in cis.objetos if o.nivel == ld.N_NOME]
    for f in _ferros(cis):
        assert not any(ld._segmento_corta_caixa(tuple(f.faixa[0]), tuple(f.faixa[1]), c) for c in nomes)


def test_titulo_do_pilar_sai_de_baixo_da_faixa():
    """Laje lisa nervurada: a faixa da nervura ao lado do P8 passava por cima do nome dele."""
    from tests.test_laje_lisa_nervurada import lisa
    proj, ed, cob = lisa()
    with ld.textos_rapidos():
        docs, _avisos = ld.documentos(proj, ed, pavimentos={cob.id})
    cis = _da_face(docs, ld.CISALHAMENTO)
    mm = cis.escala / 1000.0
    nomes = {p.nome for p in ed.pilares}
    titulos = {o.anotacao.texto: ld._caixa_da_anotacao(o.anotacao, mm) for o in cis.objetos
               if o.nivel == ld.N_ROTULO and o.anotacao is not None and o.anotacao.texto in nomes}
    assert set(titulos) == nomes
    for nome, c in titulos.items():
        assert not any(ld._segmento_corta_caixa(tuple(f.faixa[0]), tuple(f.faixa[1]), c) for f in _ferros(cis)), nome


def test_folha_propria_depois_da_negativa(caso):
    from estructo.desenho.gerar_folhas import _grupos_de_folha
    _p, _e, docs = caso
    grupos = _grupos_de_folha(docs)
    assert [s for s, _d in grupos] == [" - arm. positiva", " - arm. negativa", " - arm. de cisalhamento"]
    assert [d.aplicacao["face"] for d in grupos[2][1]] == [ld.CISALHAMENTO]


def test_gerar_as_tres_folhas(caso):
    from estructo.desenho import gerar_folhas as gf
    from estructo.modelo import comandos as cm
    from estructo.modelo.pranchas import CriteriosPranchas
    _p, ed0, docs = caso
    ed = copy.deepcopy(ed0)
    ed.documentos.extend(copy.deepcopy(docs))
    r = gf.gerar(ed, {"lajes"}, [ed.pavimentos[1].id], CriteriosPranchas(), escritorio=True)
    assert [f.titulo for f in r.novas] == [f"Det. armadura das lajes - arm. {x}"
                                           for x in ("positiva", "negativa", "de cisalhamento")]
    assert not r.nao_couberam
    ed.folhas.extend(r.novas)
    cm.aplicar(ed, r.diferenca)
    nomes = {d.id: d.nome for d in ed.documentos}
    assert [nomes[v.documento_id] for v in ed.vistas_folha if v.folha_id == r.novas[2].id
            and v.documento_id in nomes] == ["Piso 1 - Armadura de cisalhamento"]


def test_editor_e_3d(caso):
    from estructo.colisao import colocacao as co
    from estructo.lajes import colisao_passiva as cp
    _p, ed0, docs = caso
    ed = copy.copy(ed0)
    ed.documentos = list(docs)
    cis = _da_face(docs, ld.CISALHAMENTO)
    rotulos = [r for r, _i in vz.plantas_do_pavimento(ed, cis)]
    assert rotulos[:3] == ["Armaduras positivas", "Armaduras negativas", "Armaduras de cisalhamento"]
    with pytest.raises(ValueError, match="cisalhamento"):
        co.barras_laje(cis)
    assert not cp.passiva_do_pavimento(ed, ed.pavimentos[1], [], [cis]).avisos


def test_sem_estribo_nao_ha_planta_nem_folha():
    proj = projeto_lajes(uni_furo=False)
    ed = proj.edificios[0]
    with ld.textos_rapidos():
        docs, _avisos = ld.documentos(proj, ed, pavimentos={ed.pavimentos[1].id})
    assert not any(d.aplicacao.get("face") == ld.CISALHAMENTO for d in docs)
    assert {d.aplicacao["folha_lajes"] for d in docs} == {"positiva", "negativa"}


# --- atualização pelo «Detalhar elementos» --------------------------------------------------------------------------------
@pytest.fixture()
def detalhado(caso):
    """O Piso 1 já detalhado: as plantas no edifício, geradas e com os textos otimizados."""
    proj, ed0, docs = caso
    ed = copy.copy(ed0)
    ed.documentos = copy.deepcopy(list(docs))
    for d in ed.documentos:
        d.aplicacao.pop(ld.TEXTOS_RAPIDOS, None)
    return proj, ed, copy.deepcopy(list(docs))


def _detalhar(proj, ed, docs):
    from estructo.aplicacoes import detalhar as dt
    return dt.detalhar(proj, ed, ("lajes",), docs=docs, avisos=[], pavimentos=frozenset({ed.pavimentos[1].id}))


def _com_outro_calculo(docs):
    """Como se a carga tivesse mudado: um estribo a mais na primeira faixa, no desenho e no resumo do cálculo."""
    cis = _da_face(docs, ld.CISALHAMENTO)
    f = _ferros(cis)[0]
    f.faixa = [*f.faixa[:3], f.faixa[3] + 1]
    cis.aplicacao["estribos"][0][11] += 1
    return cis.nome


def test_planta_otimizada_se_refaz_quando_os_estribos_mudam(detalhado):
    proj, ed, novos = detalhado
    nome = _da_face(novos, ld.CISALHAMENTO).nome
    assert nome in _detalhar(proj, ed, novos).iguais
    _com_outro_calculo(novos)
    assert nome in _detalhar(proj, ed, novos).refeitos


def test_planta_verificada_fica_desatualizada_quando_os_estribos_mudam(detalhado):
    from estructo.desenho import verificacao as vf
    proj, ed, novos = detalhado
    _da_face(ed.documentos, ld.CISALHAMENTO).verificacao = vf.VERIFICADA
    for d in novos:
        d.aplicacao.pop(ld.TEXTOS_RAPIDOS, None)
    nome = _da_face(novos, ld.CISALHAMENTO).nome
    assert nome not in _detalhar(proj, ed, novos).desatualizados
    _com_outro_calculo(novos)
    assert nome in _detalhar(proj, ed, novos).desatualizados


def test_resumo_muda_com_a_carga(caso):
    """O resumo vem do dimensionamento: cada campo que muda o desenho muda o resumo."""
    from estructo.lajes import processamento as lpr
    proj, ed, docs = caso
    res = lpr.processar_pavimento(proj, ed, ed.pavimentos[1].id)
    lajes = sorted(res.lajes.values(), key=lambda lp: lp.nome)
    antes = ld.resumo_dos_estribos(lajes)
    assert antes == _da_face(docs, ld.CISALHAMENTO).aplicacao["estribos"]
    e = next(fe.estribo for lp in lajes for fe in lp.nervurada.faixas_estribos if fe.estribo.quantidade > 0)
    for campo in ("s", "phi", "inicio"):
        valor = getattr(e, campo)
        setattr(e, campo, valor + 1)
        assert ld.resumo_dos_estribos(lajes) != antes, campo
        setattr(e, campo, valor)


@pytest.mark.parametrize("verificada", [False, True])
def test_projeto_antigo_com_os_estribos_na_positiva(detalhado, verificada):
    """A positiva antiga, mesmo otimizada, perde os estribos; a verificada fica como está, com aviso."""
    from estructo.desenho import verificacao as vf
    proj, ed, novos = detalhado
    cis, pos = _da_face(ed.documentos, ld.CISALHAMENTO), _da_face(ed.documentos, dm.INFERIOR)
    pos.objetos += [o for o in cis.objetos if o.ferro is not None]
    ed.documentos.remove(cis)
    if verificada:
        pos.verificacao = vf.VERIFICADA
    r = _detalhar(proj, ed, novos)
    assert r.novos == [cis.nome]
    assert (pos.nome in r.refeitos) is not verificada
    assert any("duas vezes" in a for a in r.avisos) is verificada


@pytest.mark.parametrize("verificada", [False, True])
def test_sem_estribo_a_planta_gerada_sai_do_projeto(detalhado, verificada):
    from estructo.desenho import verificacao as vf
    proj, ed, novos = detalhado
    cis = _da_face(ed.documentos, ld.CISALHAMENTO)
    if verificada:
        cis.verificacao = vf.VERIFICADA
    r = _detalhar(proj, ed, [d for d in novos if d.aplicacao.get("face") != ld.CISALHAMENTO])
    assert (cis.id in {e.id for e in r.diferenca.apagados}) is not verificada
    assert (cis.nome in r.sem_elemento) is verificada
