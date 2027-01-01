"""AS.2w (D-4570): a marca própria do perfil principal dos conjuntos soldados e o desenho único dos iguais.

Contas à mão com o galpão da MET.20c: 6 pilares HP 250 × 62,0 iguais, todos com a placa de base típica, e 8 peças de viga W 310 × 38,7 com chapa de topo. Uma
chapa soldada num pilar, sem furo, muda o conjunto e não muda o perfil."""
from __future__ import annotations

import copy

import pytest
from test_pecas_soldadas_met25 import _chapa, obra  # noqa: F401

from estructo.aco import conjuntos_soldados as cs
from estructo.aco import fabricacao as fb
from estructo.aco import numeracao as nu
from estructo.aplicacoes import exportar_cnc as ec
from estructo.aplicacoes import metalica_desenho as md
from estructo.aplicacoes import metalica_escala as ms
from estructo.aplicacoes import numerar_pecas as np_
from estructo.desenho import etapas_detalhamento as etapas
from estructo.modelo import comandos as cm
from estructo.modelo import marcas_fixas as mf


@pytest.fixture
def com_chapa(obra):  # noqa: F811
    """P1 com uma chapa na face: 5 pilares PL1 e 1 PL2, com o mesmo perfil."""
    p, e, h, _v = obra
    _chapa(obra, (-0.1, 1.0), (0.1, 1.3), espessura=12.5)
    return p, e, h


def _texto(doc) -> str:
    return "\n".join(o.anotacao.texto for o in doc.objetos if o.anotacao is not None)


# --- a marca ------------------------------------------------------------------------------------------------------------
def test_o_perfil_igual_em_dois_conjuntos_tem_uma_marca_so(com_chapa):
    p, e, _h = com_chapa
    f = fb.fabricacao(e, p.criterios)
    assert sorted((m.quantidade, m.perfil) for m in f.pilares) == [(1, "PF1"), (5, "PF1")]
    assert [(q.marca, q.quantidade, len(q.conjuntos)) for q in f.perfis] == [("PF1", 6, 2), ("PF2", 8, 1)]


def test_as_marcas_das_pecas_e_das_chapas_nao_mudam(com_chapa):
    p, e, _h = com_chapa
    f = fb.fabricacao(e, p.criterios)
    assert {m.marca for m in f.marcas} == {"PL1", "PL2", "VG1"} and not any(x.startswith("PF") for x in f.chapas.values())


def test_a_peca_sem_nada_soldado_fica_so_com_a_marca_dela(obra):  # noqa: F811
    from estructo.modelo import Criterio
    p, e, _h, _v = obra
    f = fb.fabricacao(e, [Criterio("metalicas_detalhe_ligacao", fb.SIMPLES)])       # a chapa simples vai soldada no pilar: a viga sai só com os furos
    assert all(not m.peca.partes and not m.perfil for m in f.vigas) and all(m.perfil for m in f.pilares)


def _marca_do_perfil(c: fb.Conjunto) -> tuple:
    return cs.perfil_sozinho(c, cs.so_o_perfil(c)).chave


def _barra(perfil: str, *furos, **k) -> fb.Conjunto:
    return fb.Conjunto(fb.BARRA, "b", "B", perfil, "ASTM A36", 0.0, 1000.0, furos=tuple(fb.Furo(*x) for x in furos), **k)


def test_a_mesma_barra_lida_da_outra_ponta_e_a_mesma_e_a_espelhada_nao():
    """Furo de 18 a 100 mm da ponta e 40 acima do meio da alma do U: girado meia volta em torno da largura, vai a 1000 − 100 = 900 mm e −40."""
    u = 'U 10" × 22,77'
    assert _marca_do_perfil(_barra(u, ("u", 100.0, 0.0, 40.0, 18.0))) == _marca_do_perfil(_barra(u, ("u", 900.0, 0.0, -40.0, 18.0)))
    assert _marca_do_perfil(_barra(u, ("u", 100.0, 0.0, 40.0, 18.0))) != _marca_do_perfil(_barra(u, ("u", 900.0, 0.0, 40.0, 18.0)))


def test_o_perfil_i_nao_muda_com_a_ponta_nem_com_o_lado():
    w = "W 310 × 38,7"
    chaves = {_marca_do_perfil(_barra(w, ("u", s, 0.0, v, 21.0))) for s in (100.0, 900.0) for v in (-60.0, 60.0)}
    assert len(chaves) == 1 and _marca_do_perfil(_barra(w, ("u", 110.0, 0.0, 60.0, 21.0))) not in chaves


def test_a_funcao_nao_separa_o_perfil_e_o_aco_sim():
    w = "W 310 × 38,7"
    viga, pilar = (fb.Conjunto(x, "b", "B", w, "ASTM A36", 0.0, 1000.0) for x in (fb.VIGA, fb.PILAR))
    assert _marca_do_perfil(viga) == _marca_do_perfil(pilar) != _marca_do_perfil(fb.Conjunto(fb.VIGA, "b", "B", w, "ASTM A572 Gr. 50", 0.0, 1000.0))


# --- o desenho ----------------------------------------------------------------------------------------------------------
def test_um_desenho_para_os_dois_conjuntos(com_chapa):
    p, e, _h = com_chapa
    pelos_dois = [md.peca_simples(e, p.criterios, m) for m in ("PL1", "PL2")]
    assert [d.nome for d in pelos_dois] == ["Perfil PF1"] * 2
    a = pelos_dois[0].aplicacao
    assert a["quantidade"] == 6 and set(a["elementos"]) == {x.id for x in e.pilares}
    f = {m.marca: m.quantidade for m in fb.fabricacao(e, p.criterios).pilares}
    assert f"SÓ O PERFIL DOS CONJUNTOS PL1 ({f['PL1']}×) E PL2 ({f['PL2']}×)" in _texto(pelos_dois[0]).replace("\n", " ")


def test_o_desenho_do_conjunto_diz_a_marca_do_perfil(com_chapa):
    p, e, _h = com_chapa
    docs = {d.nome: d for d in md.documentos(e, p.criterios)[0]}
    assert all("Perfil PF1 / Aço" in _texto(docs[x]) for x in ("PL1", "PL2")) and "Perfil PF2 / Aço" in _texto(docs["VG1"])
    assert not any(x.startswith("Perfil ") for x in docs)                     # o do perfil só sai a pedido


def test_os_desenhos_de_antes_viram_um(com_chapa):
    """«Perfil PL1» e «Perfil PL2», de uma versão anterior, saem do projeto e entra o «Perfil PF1»."""
    p, e, h = com_chapa
    h.executar(etapas.estrutura_metalica(p, e).diferenca)
    novo = md.peca_simples(e, p.criterios, "PL1")
    for m in fb.fabricacao(e, p.criterios).pilares:
        velho = copy.deepcopy(novo)
        velho.id, velho.nome = f"velho{m.marca}", f"Perfil {m.marca}"
        velho.aplicacao |= {"marca": m.marca, "elementos": m.elementos}
        h.executar(cm.criar(e, velho))
    h.executar(etapas.estrutura_metalica(p, e).diferenca)
    assert [d.nome for d in e.documentos if d.aplicacao.get("peca_simples")] == ["Perfil PF1"]


def test_o_desenho_segue_o_perfil_quando_o_numero_provisorio_muda(com_chapa):
    """Um pilar de outro perfil toma o PF2, que era o das vigas. Ele é mais alto, e as peças de viga que chegam nele ficam mais curtas: os dois perfis de viga saem
    desenhados, e o do pilar, que ninguém pediu, não."""
    p, e, h = com_chapa
    h.executar(cm.criar(e, md.peca_simples(e, p.criterios, "VG1")))
    vigas = {v.id for pav in e.pavimentos for v in pav.vigas}
    h.executar(cm.alterar(e, e.pilares[-1].id, lances=_com_outro_perfil(e.pilares[-1])))
    h.executar(etapas.estrutura_metalica(p, e).diferenca)
    docs = {d.nome: set(d.aplicacao["elementos"]) for d in e.documentos if d.aplicacao.get("peca_simples")}
    assert set(docs) == {"Perfil PF3", "Perfil PF4"} and set().union(*docs.values()) == vigas


def _com_outro_perfil(pilar) -> list:
    lances = copy.deepcopy(pilar.lances)
    for x in lances:
        x.perfil = "HP 250 × 85,0"
    return lances


def test_a_escala_do_desenho_do_perfil_e_so_dele(com_chapa):
    p, e, h = com_chapa
    h.executar(etapas.estrutura_metalica(p, e).diferenca)
    h.executar(cm.criar(e, md.peca_simples(e, p.criterios, "PL2")))
    doc = next(d for d in e.documentos if d.nome == "Perfil PF1")
    n = 15 if doc.escala != 15 else 25
    h.executar(ms.trocar(e, p.criterios, doc.id, n))
    h.executar(etapas.estrutura_metalica(p, e).diferenca)
    assert next(d for d in e.documentos if d.nome == "Perfil PF1").escala == n


# --- numerar ------------------------------------------------------------------------------------------------------------
def test_numerar_guarda_a_marca_do_perfil(com_chapa):
    p, e, h = com_chapa
    h.executar(np_.numerar(e, p.criterios))
    linhas = {x.marca: x for x in np_.linhas(e, p.criterios)}
    assert (linhas["PF1"].classe, linhas["PF1"].situacao, linhas["PF1"].quantidade) == (mf.PERFIL, nu.FIXA, 6)
    assert linhas["PF1"].descricao.startswith("HP 250 × 62,0") and "chapa" not in linhas["PF1"].descricao
    assert np_.avisos_da_central(p, e) == []


def test_soldar_outra_chapa_muda_o_conjunto_e_nao_o_perfil(com_chapa, obra):  # noqa: F811
    p, e, h = com_chapa
    h.executar(np_.numerar(e, p.criterios))
    _chapa(obra, (-0.1, 3.0), (0.1, 3.2), espessura=9.5)
    f = fb.fabricacao(e, p.criterios)
    assert {q.marca: q.quantidade for q in f.perfis} == {"PF1": 6, "PF2": 8} and not any(x.classe == mf.PERFIL for x in f.numeracao.mudadas)


def test_trocar_a_marca_do_perfil_leva_o_desenho(com_chapa):
    p, e, h = com_chapa
    h.executar(np_.numerar(e, p.criterios))
    h.executar(etapas.estrutura_metalica(p, e).diferenca)
    h.executar(cm.criar(e, md.peca_simples(e, p.criterios, "PL1")))
    h.executar(np_.trocar_marca(e, mf.PERFIL, "PF1", "P-10", p.criterios))
    docs = {d.nome: d for d in e.documentos}
    assert "Perfil P-10" in docs and "Perfil PF1" not in docs and docs["PL1"].desatualizado and docs["PL2"].desatualizado and not docs["VG1"].desatualizado
    h.executar(etapas.estrutura_metalica(p, e).diferenca)
    assert "Perfil P-10 / Aço" in _texto(next(d for d in e.documentos if d.nome == "PL1"))


# --- o CNC --------------------------------------------------------------------------------------------------------------
def test_um_arquivo_para_o_perfil_dos_dois_conjuntos(com_chapa):
    p, e, _h = com_chapa
    linhas = {x.marca: x for x in ec.linhas(e, p.criterios)}
    x = linhas["PF1"]
    assert x.quantidade == 6 and sorted(x.conjuntos) == ["PL1", "PL2"] and sorted(d.conjuntos for d in x.lugares) == [1, 5] and not {"PL1", "PL2"} & linhas.keys()
    conjuntos, fora = ec.lista(list(linhas.values()), [x])
    assert {c.marca: c.principal.marca for c in conjuntos} == {"PL1": "PF1", "PL2": "PF1"} and not fora
