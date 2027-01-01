"""AS.2z (D-4586): a estrutura modelada no programa com a forma de detalhar aprovada na obra lida do arquivo: as ligações em quatro quadrantes, os códigos
pela função, PM.1 no conjunto e pm1 na peça simples, e as quatro perspectivas em 1:100.

Contas à mão com o galpão da MET.21b: a viga do mezanino W 310 × 38,7 chega na alma do pilar com chapa simples de 3 parafusos a 75 mm e a da cobertura W 360 ×
44,6 na mesa com chapa de topo de 2 × 3 parafusos a 125 mm e 100 mm entre as colunas."""
from __future__ import annotations

import copy
import math
from types import SimpleNamespace

import numpy as np
import pytest

from estructo.aco import fabricacao as fb
from estructo.aco import numeracao as nu
from estructo.aplicacoes import metalica_desenho as md
from estructo.aplicacoes import metalica_ligacoes_lidas as ll
from estructo.aplicacoes import numerar_pecas as np_
from estructo.criterios.catalogo.metalicas import PREFIXOS, PREFIXOS_ANTIGOS
from estructo.desenho import documento as dd
from estructo.desenho import etapas_detalhamento as etapas
from estructo.desenho import folha as fl
from estructo.desenho import gerar_folhas as gf
from estructo.desenho import verificacao as vf
from estructo.desenho.fonte_romans import largura_do_texto
from estructo.modelo import Criterio
from estructo.modelo import comandos as cm
from estructo.modelo.elementos import DesenhoPlanta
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


def test_as_quatro_perspectivas_na_mesma_escala(pronta):
    """«teste também a escala 1/75 e adote a que obtiver o melhor aproveitamento da folha» (Eng. Rodrigo, 01/01/2027); antes, fixas em 1:100. O 1:100 segue
    valendo na obra maior: `test_folhas_por_assunto_as2z3.py`."""
    ps = [d for d in pronta.edificios[0].documentos if d.nome.startswith("Perspectiva")]
    assert [d.nome for d in ps] == [f"Perspectiva {k}" for k in (1, 2, 3, 4)] and {d.escala for d in ps} == {75}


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


@pytest.mark.parametrize("caso", ["numerada", "editada", "locação editada", "uma peça só", "atualizar folhas"])
def test_a_obra_fica_com_os_codigos_dela(antiga, caso):
    """A numerada sem «do zero» guarda os códigos que estão nas pranchas, e gerar de novo não tira nenhum desenho de peça da folha."""
    p = copy.deepcopy(antiga)
    e = p.edificios[0]
    eram, na_folha = _marcas(e), {d.id for d in e.documentos if d.aplicacao.get("marca")}
    if caso == "numerada":
        cm.Historico(p).executar(np_.numerar(e, p.criterios))
    if "editada" in caso:
        next(d for d in e.documentos if d.nome == ("VG1" if caso == "editada" else "Locação dos pilares")).verificacao = vf.EDITADA
    if caso == "atualizar folhas":
        r = etapas.estrutura_metalica_nas_folhas(p, e)
    elif caso == "uma peça só":
        r = etapas.estrutura_metalica(p, e, md.Escolha(desenhos=frozenset({"VG1"})))
    else:
        r = etapas.estrutura_metalica(p, e)
    cm.aplicar(e, r.diferenca)
    assert _marcas(e) == eram and na_folha <= {v.documento_id for v in e.vistas_folha}


def test_a_fabricacao_da_os_codigos_das_pranchas_ate_gerar_de_novo(antiga):
    """O arquivo de corte e as listas saem com os nomes dos desenhos que a obra tem."""
    p = copy.deepcopy(antiga)
    e = p.edificios[0]
    assert {m.marca for m in fb.fabricacao(e, p.criterios).marcas} <= _marcas(e)


def test_numerar_do_zero_passa_aos_codigos_novos_com_os_desenhos(antiga):
    """O desenho segue com a peça, também o editado, no lugar em que está na folha; desfazer volta."""
    p = copy.deepcopy(antiga)
    e = p.edificios[0]
    editado = next(d for d in e.documentos if d.nome == "VG1")
    editado.verificacao = vf.EDITADA
    ids, vistas = {d.id: d.nome for d in e.documentos}, {(v.documento_id, v.folha_id, v.posicao) for v in e.vistas_folha}
    h = cm.Historico(p)
    h.executar(np_.numerar(e, p.criterios, do_zero=True))
    assert {"PM.1", "VM.1"} <= {m.marca for m in fb.fabricacao(e, p.criterios).marcas}
    assert next(d for d in e.documentos if d.id == editado.id).nome == "VM.1"
    h.executar(etapas.estrutura_metalica(p, e).diferenca)
    assert {d.id for d in e.documentos if d.aplicacao.get("marca")} == {i for i in ids if i in {d.id for d in antiga.edificios[0].documentos if d.aplicacao.get("marca")}}
    assert {(v.documento_id, v.folha_id, v.posicao) for v in e.vistas_folha} == vistas
    h.desfazer()
    h.desfazer()
    assert {d.id: d.nome for d in e.documentos} == ids


def test_a_tesoura_tambem_troca_de_nome_no_lugar():
    p, e, *_ = _completo()
    agora = fb.fabricacao(e, p.criterios)
    with pytest.MonkeyPatch.context() as m:
        m.setattr(nu, "com_os_codigos_de_antes", lambda _e: True)
        antes = fb.fabricacao(e, p.criterios)
    assert antes.trelicas and agora.trelicas
    d = dd.DocumentoDesenho(nome="TS1", tipo="estrutura_metalica", aplicacao={"marca": "TS1"})
    e.documentos.append(d)
    novo = md.com_as_marcas_trocadas(e, antes, agora)[d.id]
    assert (novo.nome, novo.aplicacao["marca"]) == ("TS.1", "TS.1")


def test_o_prefixo_escrito_para_os_contraventamentos_vale_na_cobertura_da_obra_antiga():
    p, e, *_ = _completo()
    p.criterios = [c for c in p.criterios if c.chave != "metalicas_prefixo_contraventamento"] + [Criterio("metalicas_prefixo_contraventamento", "XF", "edifício", e.id, "Rodrigo")]
    with pytest.MonkeyPatch.context() as m:
        m.setattr(nu, "com_os_codigos_de_antes", lambda _e: True)
        marcas = {x.marca for x in fb.fabricacao(e, p.criterios).barras if fb.funcao(x.peca) == "Contraventamento"}
    assert marcas and all(x.startswith("XF") for x in marcas)


@pytest.mark.parametrize("marcas, antiga_", [(("XP1", "CH1", "B1"), True), (("XP1", "ch1", "b1"), False), (("VG1", "ch1"), False), (("PM.1", "VG1", "CH1"), False)])
def test_a_numerada_com_prefixos_proprios_se_conhece_pelas_chapas(monkeypatch, marcas, antiga_):
    registro = SimpleNamespace(marcas=[SimpleNamespace(marca=m, classe=nu.PECA if m[0] in "XVP" else nu.CHAPA) for m in marcas])
    monkeypatch.setattr(nu.mf, "da", lambda _e: registro)
    assert nu.com_os_codigos_de_antes(SimpleNamespace(documentos=[])) is antiga_


def test_as_marcas_lidas_do_arquivo_nao_dizem_os_codigos_da_obra(antiga):
    """Uma peça do Tekla com a marca P.1 ao lado das modeladas: a obra continua a ser de antes, e gerar troca os nomes no lugar."""
    p = copy.deepcopy(antiga)
    e = p.edificios[0]
    e.documentos.append(dd.DocumentoDesenho(nome="P.1", tipo="estrutura_metalica", aplicacao={"marca": "P.1", "inteira": True}))
    lida = SimpleNamespace(marca="P.1", partes=[SimpleNamespace(marca="p1")])
    obra = SimpleNamespace(documentos=e.documentos, detalhamentos_metalicos=[SimpleNamespace(pecas=[lida])], modelo=None)
    with pytest.MonkeyPatch.context() as m:
        m.setattr(nu.mf, "da", lambda _e: None)
        assert nu.com_os_codigos_de_antes(obra)
        with nu.passar_aos_codigos_novos():
            assert not nu.com_os_codigos_de_antes(obra)
            next(d for d in e.documentos if d.nome == "VG1").verificacao = vf.EDITADA
            assert nu.com_os_codigos_de_antes(obra)


# --- o que as folhas mostraram ------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("direcao, canto", [((-0.5, -0.9, 0.0), (-1, -1)), ((0.5, 0.9, 0.0), (1, 1)), ((0.9, -0.5, 0.0), (1, -1))])
def test_a_perspectiva_do_contraventamento_olha_do_lado_em_que_ele_sai(monkeypatch, direcao, canto):
    """Do lado oposto, a alma do banzo esconde a chapa e a barra."""
    monkeypatch.setattr(ll.ml, "para_fora", lambda _n, v: np.array(v))
    az, _el = ll._de_onde((0.0, 0.0, 1.0), SimpleNamespace(do_modelo=SimpleNamespace(vigas=[direcao])))
    assert canto == (round(math.copysign(1, math.cos(math.radians(az)))), round(math.copysign(1, math.sin(math.radians(az)))))


@pytest.mark.parametrize("tipo, largura", [("estrutura_metalica", "tracos"), ("outro", "media")])
def test_a_nota_comprida_ocupa_na_folha_a_largura_desenhada(tipo, largura):
    """Só na metálica: 30 letras M de 2 mm passam da média de 0,8 da altura por letra; nos outros desenhos a conta não muda."""
    texto = "M" * 30
    doc = dd.DocumentoDesenho(nome="Nota", escala=10, objetos=[dd.ObjetoDesenho(nivel=1, anotacao=DesenhoPlanta(tipo="Texto", id="t", pontos=[(0.0, 0.0)], texto=texto, altura_texto=2.0))])
    doc.aplicacao = {"tipo": tipo}
    x0, _y0, x1, _y1 = fl.caixa_ocupada(doc)
    mm = (x1 - x0) * 1000.0 / 10
    assert largura_do_texto(texto, 2.0) > 30 * 0.8 * 2.0 + 1.0
    assert mm == pytest.approx(largura_do_texto(texto, 2.0) if largura == "tracos" else 48.0)
