"""O ferro é um conjunto em TODOS os geradores (pedido do Eng. Rodrigo de 23/11/2026, «pode fazer» de 24/11/2026):
pilar, sapata e viga alavanca, blocos (1, 2, 3–5, maiores e poligonais), muro e escadas (lisa, plissada, espinha de
peixe e balanço) gravam `ObjetoDesenho.conjunto` («N1», ou «N3|N4» na chamada comum) no ferro, no croqui, nos círculos
das barras cortadas, nos textos e nas faixas, para o Delete de um ferro levar tudo o que é dele.

Oráculo (regra do pedido, independente do código dos geradores):
1. todo objeto num nível de ARMADURA (barras, círculos das barras cortadas, estribos na seção, textos de armação) é de
   algum conjunto, isto é, nada da armadura fica solto;
2. todo `Ferro` desenhado é do conjunto da própria posição (N<marca>);
3. apagar o ferro de uma posição tira do desenho todos os objetos dela, a barra no corte e os círculos inclusive, e
   mantém os ferros de todas as outras posições.
Forma, cotas gerais, estacas, lastro, títulos e tabela ficam fora de conjunto de propósito (não são de um ferro).
Estacas (FundaCalc, 24/11/2026, «prossiga»): o gerador grava a chave no XDATA de cada entidade e o detalhe a lê; no
nível «Textos de armação» da estaca também estão as notas e os níveis (não são de um ferro), por isso nela só as
«Armaduras» são conferidas.
"""
from __future__ import annotations

import copy

import pytest

from estructo.desenho import comandos_documento as cd

# níveis de armadura pelo nome (os nomes de cada gerador)
ARMADURA = {
    # pilar
    "Armaduras", "Barras cortadas", "Estribos e grampos na seção", "Textos de armação",
    # sapata e viga alavanca
    "Barras na planta e no corte", "Barras cortadas da sapata", "Barras cortadas no corte", "Ferros",
    "Barras superiores e arranques (ocultas)",
    # blocos
    "Barras em planta", "Círculos das barras cortadas do bloco", "Ferro do estribo no corte",
    "Armaduras: 2º U da pele",
    # muro
    "Barras na seção",
    # escadas
    "Círculos das barras",
}


@pytest.fixture(scope="module")
def docs_do_exemplo():
    from estructo.aplicacoes import detalhar as dt
    from tools.exemplo_3d import projeto_exemplo
    pr = projeto_exemplo()
    docs, _av = dt.gerar(pr, pr.edificios[0], tipos=("pilares", "sapatas", "blocos", "muros", "escadas"))
    return docs


def _escadas_avulsas():
    import dataclasses

    import test_escada_plissada_d542 as tp

    from estructo.aplicacoes import escada_aplicacao as ea
    docs = []
    esc, ap, par, c = tp._caso({})
    docs.append(ea.novo(ea.DadosEscada(esc, c, par, 1, ap, 25.0)))                     # plissada
    for tipo in ("Espinha de peixe", "Balanço"):
        e2, ap2, par2, c2 = tp._caso({"ai": 0, "as": 0})
        e2 = dataclasses.replace(e2, tipo=tipo, espessura=0.08)
        docs.append(ea.novo(ea.DadosEscada(e2, c2, par2, 1, ap2, 25.0)))
    return docs


def _bloco_uma_estaca():
    from test_blocos_uma_estaca_desenho import _doc
    return _doc()[2]


def _muro_avulso():
    # 07/12/2026 (ID.1): o M1 do exemplo não atende à estabilidade (MUR-01/02/03) e passou a sair como
    # «IMPOSSÍVEL DIMENSIONAR», sem armadura; o gerador de muros entra pelo caso avulso do P.6c3
    from estructo.aplicacoes import muro_desenho as md
    from tests.test_muro_p6c3 import _dados
    return md.documento(_dados())


@pytest.fixture(scope="module")
def todos(docs_do_exemplo):
    return docs_do_exemplo + _escadas_avulsas() + [_bloco_uma_estaca(), _muro_avulso()]


def _armadura(doc):
    return {"Armaduras"} if (doc.aplicacao or {}).get("tipo") == "estaca" else ARMADURA


def _nomes(doc):
    return {n.numero: n.nome for n in doc.niveis}


def test_o_exemplo_tem_todos_os_geradores(todos):
    tipos = {(d.aplicacao or {}).get("tipo") for d in todos}
    assert {"sapata", "alavanca", "bloco", "estaca", "muro", "escada"} <= tipos
    assert any(t and t.startswith("pilar") for t in tipos)
    assert "impossivel_dimensionar" in tipos      # o M1 do exemplo (ID.1)


def test_nada_da_armadura_fica_solto(todos):
    soltos = []
    for d in todos:
        nomes = _nomes(d)
        for o in d.objetos:
            if nomes.get(o.nivel) in _armadura(d) and not o.conjunto:
                soltos.append((d.nome, nomes[o.nivel]))
    assert soltos == []


def test_cada_ferro_e_do_conjunto_da_posicao(todos):
    errados = [(d.nome, o.ferro.marca, o.conjunto) for d in todos for o in d.objetos
               if o.ferro is not None and f"N{o.ferro.marca}" not in cd.chaves_do_conjunto(o)]
    assert errados == []


def _um_por_tipo(todos):
    vistos, saida = set(), []
    for d in todos:
        chave = ((d.aplicacao or {}).get("tipo"), (d.aplicacao or {}).get("formato"), d.nome[:1])
        if chave not in vistos and any(o.ferro is not None for o in d.objetos):
            vistos.add(chave)
            saida.append(d)
    return saida


def test_apagar_o_ferro_leva_a_barra_os_circulos_e_os_textos(todos):
    for d0 in _um_por_tipo(todos):
        nomes = _nomes(d0)
        marcas = {o.ferro.marca for o in d0.objetos if o.ferro is not None}
        for marca in sorted(marcas):
            doc = copy.deepcopy(d0)
            k = f"N{marca}"
            dela = [o for o in doc.objetos if nomes.get(o.nivel) in _armadura(d0) and cd.chaves_do_conjunto(o) == {k}]
            # o escolhido: um objeto visível da posição (na estaca, os ferros só da relação ficam num nível escondido)
            visiveis = {n.numero for n in doc.niveis if n.visivel and not n.travado}
            alvo = next((o for o in doc.objetos if o.nivel in visiveis and o.ferro is not None
                         and o.ferro.marca == marca), None) or next(
                o for o in doc.objetos if o.nivel in visiveis and cd.chaves_do_conjunto(o) == {k})
            outros = [o.id for o in doc.objetos if o.ferro is not None and o.ferro.marca == marca and o.id != alvo.id
                      and o.ferro.vinculo != alvo.id and alvo.ferro is not None and alvo.ferro.vinculo != o.id]
            cd.aplicar(doc, cd.apagar_conjunto(doc, [alvo.id]))
            ids = {o.id for o in doc.objetos}
            if not outros:
                assert not any(o.id in ids for o in dela), (d0.nome, k)
                assert not any(o.ferro is not None and o.ferro.marca == marca for o in doc.objetos), (d0.nome, k)
                # as outras posições continuam com os ferros delas
                assert {o.ferro.marca for o in doc.objetos if o.ferro is not None} == marcas - {marca}, (d0.nome, k)
            else:
                # a mesma posição em outro ferro (o estribo de outro lance, o N2 do outro lado; pedido do Eng.
                # Rodrigo, 24/11/2026: «quando apago um ferro, outros ferros estão sendo afetados»): só o escolhido sai
                assert alvo.id not in ids and set(outros) <= ids, (d0.nome, k)
                assert {o.ferro.marca for o in doc.objetos if o.ferro is not None} == marcas, (d0.nome, k)
