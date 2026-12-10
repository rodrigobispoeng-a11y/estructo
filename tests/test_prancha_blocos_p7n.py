"""P.7n: prancha de blocos no formato da 005 do escritório, pelo fluxo do programa.

Oráculos (prancha 005 do escritório, fora do repositório; tabela conferida no DXF):
- elementos iguais saem num detalhe só, com o título «B40=B41», e a tabela geral o lista como «B40=B41   (X2)»: a
  quantidade é a dos dois blocos (3 barras por bloco → 6) e o total é quantidade × comprimento (6 × 274 = 1644 cm);
- o resumo da prancha conta os dois blocos.
- Edifício-modelo (detalhamento padrão de 15/11/2026): B1 de 2 estacas, B2 de 6 e B3 de 1, todos diferentes. Com o
  B3 trocado por um bloco de 2 estacas igual ao B1 (pilares P4 e P12 de 20 × 40), a prancha leva «B1=B3» (×2) e
  «B2», em ordem crescente.
"""
from __future__ import annotations

import copy

import pytest

from estructo.desenho import documento as dd
from estructo.desenho import ferro_desenho as fdz
from estructo.desenho import relacao_prancha as rp
from estructo.desenho import tarja_igualado as tarja
from estructo.modelo import comandos as cmd
from estructo.modelo import emissao as em
from estructo.modelo import igualacao as ig


def _doc_com_ferro(nome, quantidade=3, comprimento=2.74, bitola=8.0):
    f = fdz.Ferro(pontos=[(0.0, 0.0), (comprimento, 0.0)], bitola=bitola, marca=1, quantidade=quantidade)
    return dd.DocumentoDesenho(tipo="armadura_fundacao", nome=nome, niveis=[dd.NivelDesenho(1, "Armaduras")],
                               objetos=[dd.ObjetoDesenho(1, ferro=f)])


def _edificio_com(docs, conteudo="Armação de fundações"):
    from estructo.desenho import folha as fl
    from estructo.desenho import arvore_detalhes as ad
    from estructo.modelo import Edificio, comandos as cm
    e = Edificio("T")
    for d in docs:
        cm.aplicar(e, fl.documento_no_projeto(e, d))
    folha = em.Folha("Blocos", conteudo, "A1")
    e.folhas.append(folha)
    cm.aplicar(e, ad.puxar(e, folha.id, [d.id for d in docs]).diferenca)
    return e, folha


def test_multiplicador_valida_e_volta_do_arquivo():
    d = _doc_com_ferro("B40=B41")
    d.multiplicador = 2
    assert dd.validar(d) == [] and dd.de_dict(dd.para_dict(d)).multiplicador == 2
    d.multiplicador = 0
    assert any("multiplicador" in x for x in dd.validar(d))


def test_tabela_geral_com_elementos_iguais():
    d = _doc_com_ferro("B40=B41")
    d.multiplicador = 2
    so = _doc_com_ferro("B46")
    e, folha = _edificio_com([d, so])
    blocos = {b.titulo: b.linhas for b in rp.relacao(e, folha.id)}
    assert set(blocos) == {"B40=B41   (X2)", "B46"}
    (linha,) = blocos["B40=B41   (X2)"]
    assert (linha.quantidade, linha.comprimento_unit_cm, linha.comprimento_total_cm) == (6, 274, 1644)
    (uma,) = blocos["B46"]
    assert (uma.quantidade, uma.comprimento_total_cm) == (3, 822)
    r = rp.resumo(e, folha.id)
    (l8,) = [x for x in r.linhas if x.bitola == "8"]
    assert l8.comprimento_m == pytest.approx((6 + 3) * 2.74)


def test_blocos_do_edificio_modelo():
    from estructo.aplicacoes import blocos_do_modelo as bm
    from tools.exemplo_3d import projeto_exemplo
    projeto = projeto_exemplo()
    e = projeto.edificios[0]
    pav = next(p for p in e.pavimentos if p.blocos)
    docs, avisos = bm.documentos(e, pav)
    assert avisos == []
    # detalhamento padrão (15/11/2026): B1 de duas estacas, B2 de seis (bloco maior) e B3 de uma estaca
    assert [(d.nome, d.multiplicador) for d in docs] == [("B1", 1), ("B2", 1), ("B3", 1)]
    assert [len(d.aplicacao["dados"]["estacas"]) for d in docs] == [2, 6, 1]
    titulos = {o.anotacao.texto for o in docs[0].objetos if o.anotacao is not None}
    assert {"B1", "(ESCALA 1:25)", "PLANTA", "CORTE  A - A", "CORTE  B - B"} <= titulos
    assert all(d.tipo == "armadura_fundacao" and d.pavimento_id == pav.id for d in docs)


def projeto_com_blocos_iguais():
    """O edifício-modelo com o B3 (P12) trocado por um bloco de 2 estacas igual ao B1 (P4, mesmo pilar 20 × 40)."""
    from estructo.fundacoes.blocos import arranjos as ar
    from estructo.modelo.blocos import bloco_sob_pilares
    from tools.exemplo_3d import projeto_exemplo
    projeto = projeto_exemplo()
    e = projeto.edificios[0]
    pav = next(p for p in e.pavimentos if p.blocos)
    p12 = next(p for p in e.pilares if p.nome == "P12")
    pav.blocos[2] = bloco_sob_pilares(e, pav.id, [p12.id], ar.CATALOGO[2][0], 0.40, nome="B3")
    return projeto


def test_blocos_iguais_num_detalhe_so():
    """Oráculo da 005: blocos iguais num detalhe só, «B1=B3» com multiplicador 2, e «B1=B3   (X2)» na relação."""
    from estructo.aplicacoes import blocos_do_modelo as bm
    from tools.prancha_fundacoes import montar_blocos
    projeto = projeto_com_blocos_iguais()
    e = projeto.edificios[0]
    pav = next(p for p in e.pavimentos if p.blocos)
    # Eng. Rodrigo, 21/11/2026: por padrão os blocos NÃO são igualados; o botão «Igualar elementos similares» iguala
    docs, avisos = bm.documentos(e, pav)
    assert avisos == [] and [(d.nome, d.multiplicador) for d in docs] == [("B1", 1), ("B2", 1), ("B3", 1)]
    cmd.Historico(projeto).executar(ig.igualar(e, bm.chaves_de_igualacao(e, pav)))
    docs, avisos = bm.documentos(e, pav)
    assert avisos == [] and [(d.nome, d.multiplicador) for d in docs] == [("B1=B3", 2), ("B2", 1), ("B3", 1)]
    # o B3, igualado ao B1, fica com o detalhe próprio e a tarja «Elemento IGUALADO»
    assert [tarja.tem_tarja(d) for d in docs] == [False, False, True] and docs[2].aplicacao["igualado_em"] == "B1=B3"
    e, folhas, nomes, avisos = montar_blocos(projeto)
    # Q.9g2 (D-254): o detalhe das estacas (FundaCalc) entra na prancha dos blocos. Decisão do Eng. Rodrigo (10/12/2026
    # 03h47 UTC): o detalhe da estaca em 1:25 (era 1:50): com o dobro do tamanho, ele vai à folha de continuação
    assert nomes[:2] == ["B1=B3", "B2"] and nomes[2:] == ["Estacas Ø40"] and avisos == [] and len(folhas) == 2
    assert [b.titulo for b in rp.relacao(e, folhas[0].id)][:2] == ["B1=B3   (X2)", "B2"]


def test_folha_de_blocos_montada():
    from tools.exemplo_3d import projeto_exemplo
    from tools.prancha_fundacoes import montar_blocos
    projeto = projeto_exemplo()
    e, folhas, nomes, avisos = montar_blocos(projeto)
    # Q.9g2 (D-254): mais o detalhe das estacas do FundaCalc; em 1:25 (decisão do Eng. Rodrigo, 10/12/2026) ele vai à
    # folha de continuação
    assert nomes == ["B1", "B2", "B3", "Estacas Ø40"] and avisos == [] and len(folhas) == 2
    folha = folhas[0]
    assert folha.conteudo == "Armação de fundações" and folha.status == em.AGUARDANDO
    assert folha.titulo == "Det. armadura dos blocos"
    titulos = [b.titulo for f in folhas for b in rp.relacao(e, f.id)]
    assert titulos == ["B1", "B2", "B3", "ESTACAS Ø40"]       # a relação escreve o nome em maiúsculas


def test_criterio_do_bloco_maior_chega_ao_desenho():
    """Q.9f1 (D-253): o critério blocos_estacas_bloco_maior do projeto decide o arranjo. No edifício de exemplo os
    blocos de várias estacas são o B1 (2 estacas) e o B2 (6 estacas, detalhamento padrão de 15/11/2026): com o padrão
    (4) só o B2 mostra as barras em planta; com a sobrescrita de escritório em 1, todo bloco de mais de uma estaca."""
    from estructo.aplicacoes import bloco_desenho as bd
    from estructo.aplicacoes import blocos_do_modelo as bm
    from estructo.modelo import Criterio
    from tools.exemplo_3d import projeto_exemplo
    projeto = projeto_exemplo()
    e = projeto.edificios[0]
    pav = next(p for p in e.pavimentos if p.blocos)

    def com_barras(criterios):
        docs, _ = bm.documentos(e, pav, criterios)
        return {d.nome for d in docs if any(o.nivel == bd.N_BARRA_PLANTA for o in d.objetos)}
    docs, _ = bm.documentos(e, pav)
    # D-429 (21/11/2026): o bloco de 2 estacas sai no arranjo do BE25, com o anel da pele em planta
    duas = {d.nome for d in docs if d.aplicacao.get("arranjo") == "duas estacas"}
    assert com_barras(()) == {"B2"} | duas
    varias = {d.nome for d in docs if len(d.aplicacao["dados"]["estacas"]) > 1}
    assert varias and com_barras([Criterio("blocos_estacas_bloco_maior", 1.0, "escritório")]) == varias
