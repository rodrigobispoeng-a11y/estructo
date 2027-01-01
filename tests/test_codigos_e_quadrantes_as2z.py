"""AS.2z (D-4586): a estrutura modelada no programa com a forma de detalhar aprovada na obra lida do arquivo: as ligações em quatro quadrantes, os códigos
pela função, PM.1 no conjunto e pm1 na peça simples, e as quatro perspectivas em 1:100.

Contas à mão com o galpão da MET.21b: a viga do mezanino W 310 × 38,7 chega na alma do pilar com chapa simples de 3 parafusos a 75 mm e a da cobertura W 360 ×
44,6 na mesa com chapa de topo de 2 × 3 parafusos a 125 mm e 100 mm entre as colunas."""
from __future__ import annotations

import copy

import pytest

from estructo.aco import fabricacao as fb
from estructo.aco import numeracao as nu
from estructo.aplicacoes import numerar_pecas as np_
from estructo.criterios.catalogo.metalicas import PREFIXOS, PREFIXOS_ANTIGOS
from estructo.desenho import documento as dd
from estructo.desenho import etapas_detalhamento as etapas
from estructo.desenho import gerar_folhas as gf
from estructo.desenho import verificacao as vf
from estructo.modelo import Criterio
from estructo.modelo import comandos as cm
from tests.test_macros_metalicas_met20d import _completo
from tools.bench.capturar_met21b import galpao


@pytest.fixture(scope="module")
def pronta():
    p, e = galpao()
    cm.aplicar(e, etapas.estrutura_metalica(p, e).diferenca)
    return p


@pytest.fixture(scope="module")
def antiga():
    """A mesma obra detalhada e com as folhas montadas quando os códigos eram PL1 e VG1."""
    p, e = galpao()
    with pytest.MonkeyPatch.context() as m:
        m.setattr(nu, "com_os_codigos_de_antes", lambda _e: True)
        cm.aplicar(e, etapas.estrutura_metalica(p, e).diferenca)
    g = gf.gerar(e, (gf.METALICAS,), None, p.criterios_pranchas)
    e.folhas += g.novas
    cm.aplicar(e, g.diferenca)
    return p


def _textos(d) -> list[str]:
    return [o.anotacao.texto for o in d.objetos if o.anotacao is not None and o.anotacao.texto]


def _marcas(e) -> set[str]:
    return {d.aplicacao["marca"] for d in e.documentos if d.aplicacao.get("marca")}


# --- os detalhes --------------------------------------------------------------------------------------------------------------
def test_o_titulo_fica_embaixo_a_esquerda_das_quatro_vistas(pronta):
    detalhes = [d for d in pronta.edificios[0].documentos if d.nome.startswith("Detalhe")]
    assert detalhes
    for d in detalhes:
        x0, y0, x1, y1 = dd.caixa(d)
        t = next(o.anotacao for o in d.objetos if o.anotacao is not None and o.anotacao.texto.startswith("DET. "))
        (x, y), = t.pontos
        assert x - x0 < 0.05 * (x1 - x0) and y - y0 < 0.25 * (y1 - y0) and not any("VISTA AO LONGO" in q for q in _textos(d))


def test_cada_viga_que_chega_tem_a_corrente_dela(pronta):
    """O nó com a viga de 3 parafusos a 75 mm na alma e a de 2 × 3 a 125 na mesa: as duas furações, sem a soma delas numa corrente só."""
    d = next(d for d in pronta.edificios[0].documentos if d.nome == "Detalhe 02")
    cotas = _textos(d)
    assert cotas.count("125") == 2 and cotas.count("75") == 2 and cotas.count("100") == 1 and "50" not in cotas


def test_as_quatro_perspectivas_em_1_100(pronta):
    ps = [d for d in pronta.edificios[0].documentos if d.nome.startswith("Perspectiva")]
    assert [d.nome for d in ps] == [f"Perspectiva {k}" for k in (1, 2, 3, 4)] and {d.escala for d in ps} == {100}


# --- os códigos ---------------------------------------------------------------------------------------------------------------
def test_o_conjunto_com_ponto_e_a_peca_simples_sem():
    assert set(PREFIXOS) >= set(PREFIXOS_ANTIGOS)
    p, e, *_ = _completo()
    f = fb.fabricacao(e, p.criterios)
    assert {m.marca[:3] for m in f.pilares} == {"PM."} and {m.marca[:3] for m in f.vigas} >= {"VM."}
    for m in f.perfis:
        prefixo = m.conjuntos[0].marca.split(".")[0].lower()
        assert m.marca.startswith(prefixo) and m.marca[len(prefixo):].isdigit()
    assert all(m == m.lower() and "." not in m for m in f.chapas.values())


def test_o_contraventamento_da_cobertura_e_o_vertical_tem_codigos_proprios():
    """Um X entre pilares, com as diagonais a prumo, e um entre tesouras, deitado e atravessado em planta."""
    p, e, *_ = _completo()
    f = fb.fabricacao(e, p.criterios)
    por = {}
    for m in f.barras:
        if fb.funcao(m.peca) == "Contraventamento":
            d = abs(m.peca.origem[1][2])
            por.setdefault(m.marca.split(".")[0], []).append(d)
    assert set(por) == {"CV", "CC"} and min(por["CV"]) > 0.3 and max(por["CC"]) < 0.3


@pytest.mark.parametrize("autor, marca", [("cópia do padrão", "VM.1"), ("Rodrigo", "VG1")])
def test_a_copia_do_padrao_de_antes_nao_e_escolha(autor, marca):
    """O edifício criado antes guarda VG como cópia do padrão do programa; o VG escrito pelo usuário vale."""
    p, e, *_ = _completo()
    p.criterios = [c for c in p.criterios if c.chave != "metalicas_prefixo_viga"] + [Criterio("metalicas_prefixo_viga", "VG", "edifício", e.id, autor)]
    assert marca in {m.marca for m in fb.fabricacao(e, p.criterios).vigas}


# --- a obra que já tem desenhos ------------------------------------------------------------------------------------------------
def test_gerar_de_novo_troca_os_codigos_no_lugar(antiga):
    p = copy.deepcopy(antiga)
    e = p.edificios[0]
    ids, vistas = {d.id: d.nome for d in e.documentos}, {(v.documento_id, v.folha_id, v.posicao) for v in e.vistas_folha}
    assert {"PL1", "VG1", "B1"} <= _marcas(e)
    original = copy.deepcopy(e.documentos)
    h = cm.Historico(p)
    h.executar(etapas.estrutura_metalica(p, e).diferenca)
    agora = {d.id: d.nome for d in e.documentos}
    assert set(agora) == set(ids) and {(v.documento_id, v.folha_id, v.posicao) for v in e.vistas_folha} == vistas
    assert agora[next(i for i, n in ids.items() if n == "VG1")] == "VM.1" and agora[next(i for i, n in ids.items() if n == "Chapa B1")] == "Chapa b1"
    assert not any("VG" in t or "PL1" in t for d in e.documentos for t in _textos(d))
    h.desfazer()
    assert [d.nome for d in e.documentos] == [d.nome for d in original]


@pytest.mark.parametrize("caso", ["numerada", "editada", "uma peça só", "atualizar folhas"])
def test_a_obra_fica_com_os_codigos_dela(antiga, caso):
    p = copy.deepcopy(antiga)
    e = p.edificios[0]
    eram = _marcas(e)
    if caso == "numerada":
        with pytest.MonkeyPatch.context() as m:
            m.setattr(nu, "com_os_codigos_de_antes", lambda _e: True)
            cm.Historico(p).executar(np_.numerar(e, p.criterios))
    if caso == "editada":
        next(d for d in e.documentos if d.nome == "VG1").verificacao = vf.EDITADA
    if caso == "atualizar folhas":
        r = etapas.estrutura_metalica_nas_folhas(p, e)
    elif caso == "uma peça só":
        from estructo.aplicacoes import metalica_desenho as md
        r = etapas.estrutura_metalica(p, e, md.Escolha(desenhos=frozenset({"VG1"})))
    else:
        r = etapas.estrutura_metalica(p, e)
    cm.aplicar(e, r.diferenca)
    assert _marcas(e) == eram


def test_numerar_do_zero_passa_aos_codigos_novos(antiga):
    p = copy.deepcopy(antiga)
    e = p.edificios[0]
    next(d for d in e.documentos if d.nome == "VG1").verificacao = vf.EDITADA
    cm.Historico(p).executar(np_.numerar(e, p.criterios, do_zero=True))
    assert {"PM.1", "VM.1"} <= {m.marca for m in fb.fabricacao(e, p.criterios).marcas}
