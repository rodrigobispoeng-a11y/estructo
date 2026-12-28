"""MET.22h: os suportes de terça e de longarina têm nome, tipo e detalhe próprios.

Contas à mão. Três vigas com uma linha de terças: um suporte em cada ponta, um o espelho do outro, e um no meio. Galpão das longarinas: 3 níveis; na
parede lateral os pilares em y = 0, 5, 10 e 15 m, no oitão os de x = 0 e 12 m e um montante no meio; dá 2 × 3 pontas e 2 × 3 meios na lateral, 2 × 3
pontas no oitão e 3 no montante. Na chapa: 10 de folga + 100 ± 40 = furos a 70 e a 150 da mesa, e 2 × 12,7 do último até o alto, de 5 em 5: 30."""
from __future__ import annotations

import copy

import pytest

from estructo.aco import fabricacao as fb
from estructo.aplicacoes import metalica_3d as m3
from estructo.aplicacoes import metalica_cena as mc
from estructo.aplicacoes import metalica_desenho as md
from estructo.aplicacoes import metalica_nos as mn
from estructo.desenho import etapas_detalhamento as etapas
from estructo.geometria import ligacoes_metalicas as gl
from estructo.geometria.solidos import solidos_do_edificio
from estructo.modelo import comandos as cm
from estructo.modelo import ligacoes_modelo as lgm
from tests import test_suporte_da_longarina_met9q as mq
from tests.test_suporte_da_terca_met9m import _nas_vigas, _por
from tools.bench import capturar_met9m
from tools.bench.capturar_met21b import galpao as galpao_da_agua


def _tipos(p, e) -> list[mn.Tipo]:
    cena = mc.montar(e, fb.fabricacao(e, p.criterios), fb.regras(e, p.criterios))
    return [t for t in mn.tipos(mc.nos(cena)) if t.nos[0].tipo == mc.DE_TERCA]


def _desenhos(p, e) -> dict:
    """{nome do detalhe: (textos, largura em m do desenho)}, dos suportes."""
    cm.aplicar(e, etapas.estrutura_metalica(p, e).diferenca)
    saida = {}
    for d in e.documentos:
        textos = [o.anotacao.texto for o in d.objetos if o.anotacao is not None and o.anotacao.texto]
        if any(t.startswith("VISTA AO LONGO DA") for t in textos):
            xs = [q[0] for o in d.objetos if o.anotacao is not None for q in o.anotacao.pontos]
            saida[d.nome] = textos, max(xs) - min(xs)
    return saida


@pytest.fixture(scope="module")
def continua():
    return capturar_met9m.montar(True)


@pytest.fixture(scope="module")
def longarinas():
    p, e = mq.galpao()
    mq._lancar(p, e)
    return p, e


def test_a_terca_continua_tem_a_ponta_o_espelho_dela_e_o_meio(continua):
    ponta, meio = _tipos(*continua)
    assert (ponta.quantidade, ponta.espelhados, meio.quantidade, meio.espelhados) == (2, 1, 1, 0)
    [n] = meio.nos
    assert n.funcao == "Terça" and len(n.vigas) == 2
    assert (len(n.parafusos), len(n.na_alma)) == (2, 4)                  # dois na chapa e dois em cada ponta do transpasse
    assert not ponta.nos[0].na_alma


def test_o_detalhe_da_terca_continua(continua):
    ds = _desenhos(*copy.deepcopy(continua))
    assert len(ds) == 2
    textos, largura = max(ds.values(), key=lambda v: v[1])
    assert {"TERÇA", "NO TRANSPASSE", "04x PARAFUSOS", "02x PARAFUSOS", "VIGA", "VISTA AO LONGO DA TERÇA"} <= {t for x in textos for t in x.split("\n")}
    assert {"70", "80", "30", "10", "200"} <= set(textos)
    assert largura < 3.5                                                 # o transpasse e as duas vistas, e não a terça inteira


def test_as_duas_aguas_tem_a_mesma_ligacao():
    """Biapoiadas nas mesmas três vigas: cada nome conta os nós das duas pontas."""
    p, e = _nas_vigas()
    _por(p, e)
    assert [(t.quantidade, t.espelhados, len(t.nos[0].vigas)) for t in _tipos(p, e)] == [(2, 1, 1), (1, 0, 2)]


def test_as_nervuras_sao_do_suporte():
    p, e = _nas_vigas()
    _por(p, e, nervura=lgm.COM_NERVURA)
    ponta, meio = (t.nos[0] for t in _tipos(p, e))
    assert (len(ponta.chapas), len(ponta.nervuras)) == (1, 2) and (len(meio.chapas), len(meio.nervuras)) == (1, 1)


def test_longarinas_no_pilar_no_canto_e_no_montante(longarinas):
    ts = _tipos(*longarinas)
    assert sorted((len(t.nos[0].vigas), t.quantidade, t.espelhados) for t in ts) == [(1, 6, 3), (1, 6, 3), (2, 3, 0), (2, 6, 0)]
    assert {n.funcao for t in ts for n in t.nos} == {"Longarina"}
    # no pilar de canto, um nó por parede, cada um só com a chapa dele
    canto = [n for t in ts for n in t.nos if abs(n.ponto[0]) < 1 and abs(n.ponto[1]) < 1 and abs(n.ponto[2] - 1200) < 1]
    assert len(canto) == 2 and all(len(n.vigas) == 1 and len(n.chapas) == 1 and not n.nervuras for n in canto)
    assert canto[0].chapas[0] is not canto[1].chapas[0]


def test_as_folhas_da_obra_com_longarinas_saem(longarinas):
    """Apoiadas em perfil a prumo, elas interrompiam o «Gerar detalhamento» com um erro de conta."""
    ds = _desenhos(*copy.deepcopy(longarinas))
    assert len(ds) == 4 and all("LONGARINA" in {t for x in textos for t in x.split("\n")} and largura < 2.0 for textos, largura in ds.values())


def test_o_nome_da_terca_no_3d(continua):
    p, e = continua
    d = m3.montar(md.montar(e, p.criterios), solidos_do_edificio(e))
    tercas = {b.id for b in e.barras_metalicas if b.funcao == "Terça"}
    deles = [r for r in d.rotulos if tercas & set(r.elementos)]
    assert sorted(r.texto for r in deles) == ["DET. 01", "DET. 01", "DET. 02"]
    assert all(len(set(r.elementos)) == len(r.elementos) for r in deles)


def test_na_chapa_inclinada_as_alturas_saem_em_verdadeira_grandeza():
    """Terça Ue 150 inclinada sobre viga em nível: 80 entre furos e 150 de altura, e não as projeções deles."""
    p, e = galpao_da_agua(contraventado=False)
    cm.Historico(p).executar(lgm.lancar(e, gl.candidatas(e, lgm.SUPORTE, [b.id for b in e.barras_metalicas if b.funcao == "Terça"], {}), puladas=[]))
    ds = _desenhos(p, e)
    assert ds and all({"80", "150"} <= set(textos) for textos, _l in ds.values())
