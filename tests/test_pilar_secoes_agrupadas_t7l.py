"""T.7l (Eng. Rodrigo, 01/01/2027): nas seções grandes, a opção de desenhar uma vez a seção igual de lances seguidos.

Oráculo: a tabela de ferros tem de ser a mesma com e sem a opção; as quantidades da chamada única são somadas à mão.
"""
from __future__ import annotations

import re

import pytest
from test_tqs_pilar_secao_poligonal_t7f import BARRAS_L, L, _dados, _peca, _relacao, _reto, ret

from estructo import criterios as cr
from estructo.aplicacoes import pilar_detalhe as pdt
from estructo.desenho import comandos_documento as cd
from estructo.desenho import ferramentas_ferro as ffe
from estructo.pilares import armacao as ap
from estructo.pilares import redesenhar_corte as rc
from estructo.tqs import armadura_pilares as tp
from estructo.tqs import so_tqs


def _l(camadas=(20, 20, 20), barras=(1, 1, 1), altura=3.0, **k):
    """Prumada de três lances com a L de 100 × 100; em cada lance: as camadas de estribo e o número da barra."""
    partes = [_dados([_reto(n, 12, 12.5, 330.0 + 10.0 * n), _peca(12, q, ret(15, 95), [(2.5, 2.5, 0.0)]),
                      _peca(13, q, ret(95, 15), [(2.5, 82.5, 0.0)]), _peca(14, q, [(0, 0), (15, 0)], [(2.5, 45.0, 0.0)])],
                     L, BARRAS_L, titulo=f"P5 Lance {j}", lance=j)
              for j, (q, n) in enumerate(zip(camadas, barras), 1)]
    d = tp.juntar_lances(partes, {j: 300.0 for j in (1, 2, 3)})
    la = [ap.LanceArmacao(f"N{j}", (j - 1) * altura, j * altura, 1.0, 1.0, 4, 12.5, 6.3, 0.15, arranjo=(2, 2)) for j in (1, 2, 3)]
    with so_tqs.coletando():
        la, arm, _a = tp.armacao_importada(la, ap.ArmacaoPilar(posicoes=(), traspasses_cm={}), d, ["F", "N1", "N2", "N3"])
        return la, pdt.documentos("P5", la, arm, nivel_base="F", cobrimento=0.025, altura_max_cm=1000.0, **k)


def _textos(docs):
    return [o.anotacao.texto for d in docs for o in d.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"]


def _secoes(docs):
    return sum(o.anotacao is not None and o.anotacao.tipo == "Hachura" for d in docs for o in d.objetos)


def test_criterio_com_a_repeticao_por_padrao():
    d = cr.POR_CHAVE["pilares_secoes_iguais"]
    assert d.padrao == pdt.SECOES_EM_TODOS and d.opcoes == (pdt.SECOES_EM_TODOS, pdt.SECOES_GRANDES, pdt.SECOES_AGRUPADAS)


def test_lances_iguais_mostram_a_secao_uma_vez_com_a_soma():
    """Lances 1 e 2 iguais (20 camadas cada → 40); o último, onde as barras morrem (símbolo cheio), fica à parte."""
    _la, antes = _l()
    _la, docs = _l(secoes_iguais=pdt.SECOES_AGRUPADAS)
    assert (_secoes(antes), _secoes(docs)) == (3, 2)
    assert _relacao(docs) == _relacao(antes)
    t = _textos(docs)
    assert "Lances 1 - 2" in t and "Lance 3" in t and t.count("40") == 3       # dois estribos e o grampo
    assert not pdt.sobreposicoes(docs[0])


@pytest.mark.parametrize("campos", [{"camadas": (18, 20, 20)}, {"barras": (1, 2, 3)}])
def test_armadura_diferente_nao_se_agrupa(campos):
    """Eng. Rodrigo, 01/01/2027: só se as armaduras forem iguais em todos os lances. Dois estribos a menos, ou a barra com outro
    comprimento (outro número), e cada lance fica com a seção dele, no desenho de sempre."""
    _la, antes = _l(**campos)
    _la, docs = _l(**campos, secoes_iguais=pdt.SECOES_AGRUPADAS)
    assert _secoes(docs) == 3 and _textos(docs) == _textos(antes)
    assert "secoes_agrupadas" not in docs[0].aplicacao


def test_ordem_das_pecas_no_desenho_e_decimo_de_milimetro_nao_separam_lances():
    """O TQS grava os grampos da mesma seção em outra ordem de um lance para o outro (OBRA-7 P13)."""
    from dataclasses import replace
    la = replace(_l()[0][0], grampos_xy=((4, 0.1, 0.2, 0.1, 0.4), (4, 0.3, 0.2, 0.3, 0.4)))
    outra = replace(la, grampos_xy=((4, 0.30004, 0.2, 0.3, 0.4), (4, 0.1, 0.2, 0.1, 0.4)), barras_xy=la.barras_xy[::-1])
    assert pdt._igual_sem_o_nivel(la) == pdt._igual_sem_o_nivel(outra)
    assert pdt._igual_sem_o_nivel(la) != pdt._igual_sem_o_nivel(replace(la, grampos_xy=((4, 0.1, 0.2, 0.1, 0.4), (4, 0.33, 0.2, 0.33, 0.4))))


@pytest.mark.parametrize("altura, secoes", [(1.0, 2), (4.0, 3)])
def test_so_as_grandes_agrupa_quando_a_secao_nao_cabe_no_lance(altura, secoes):
    """Seção de 100 cm em 1:25 com os croquis: não cabe no lance de 1 m em 1:35 (2,9 cm) e cabe no de 4 m (11,4 cm)."""
    _la, docs = _l(altura=altura, secoes_iguais=pdt.SECOES_GRANDES)
    assert _secoes(docs) == secoes
    assert any(t.startswith("Lances 1 - 2") for t in _textos(docs)) == (secoes == 2)


def test_retangular_calculado_pelo_estructo():
    """P 30 × 60 de quatro lances: a mesma tabela de ferros, menos seções e nenhum texto sobre outro."""
    ls = [ap.LanceArmacao(f"T{j}", 3.0 * j, 3.0 * j + 3.0, 0.30, 0.60, 8, 16.0, 5.0, 0.15, arranjo=(2, 4)) for j in range(4)]
    arm = ap.armar_pilar(ls, fck=30.0, cobrimento=0.025, prolongamento_topo=0.0, embutimento_arranque=0.6)
    k = dict(nivel_base="F", cobrimento=0.025, altura_max_cm=1000.0)
    antes, docs = pdt.documentos("P1", ls, arm, **k), pdt.documentos("P1", ls, arm, secoes_iguais=pdt.SECOES_AGRUPADAS, **k)
    assert _secoes(docs) < _secoes(antes) == 4
    assert _relacao(docs) == _relacao(antes)
    assert len(pdt.sobreposicoes(docs[0])) <= len(pdt.sobreposicoes(antes[0]))


def test_corte_de_varios_lances_nao_se_liga_a_um_so():
    """T.7g e T.7i: mudar a quantidade num lance não pode redesenhar nem acusar o corte que vale para os outros."""
    ls = [ap.LanceArmacao(f"T{j}", 3.0 * j, 3.0 * j + 3.0, 0.30, 0.60, 8, 16.0, 5.0, 0.15, arranjo=(2, 4)) for j in range(4)]
    arm = ap.armar_pilar(ls, fck=30.0, cobrimento=0.025, prolongamento_topo=0.0, embutimento_arranque=0.6)
    (doc,) = pdt.documentos("P1", ls, arm, secoes_iguais=pdt.SECOES_AGRUPADAS, nivel_base="F", cobrimento=0.025,
                            altura_max_cm=1000.0)
    ap_ = doc.aplicacao
    grupos = [t for t in _textos([doc]) if t.startswith("Lance")]
    sos = {v["lance"] for v in ap_["barras_secao"].values()}
    assert sos == set(ap_["barras_do_corte"]) and len(sos) == sum(t.startswith("Lance ") for t in grupos)


def test_secao_de_varios_lances_nao_passa_sobre_os_nomes_dos_niveis():
    """A seção comprida no meio do grupo atravessa as linhas dos níveis: a coluna dos nomes começa depois dela."""
    ls = [ap.LanceArmacao(f"PAVIMENTO TIPO {j}", 1.5 * j, 1.5 * j + 1.5, 1.20, 1.10, 20, 16.0, 5.0, 0.15, arranjo=(6, 6))
          for j in range(4)]
    arm = ap.armar_pilar(ls, fck=30.0, cobrimento=0.025, prolongamento_topo=0.0, embutimento_arranque=0.6)
    (doc,) = pdt.documentos("P1", ls, arm, secoes_iguais=pdt.SECOES_GRANDES, nivel_base="FUNDACAO", cobrimento=0.025, altura_max_cm=1000.0)
    nomes = {"FUNDACAO", *(la.nivel for la in ls)}
    assert _secoes([doc]) < 4 and not [x for x in pdt.sobreposicoes(doc) if any(n in x for n in nomes)]


# --- o editor sobre o detalhe agrupado --------------------------------------------------------------------------------
def _ret_agrupado():
    """P 30 × 60 de quatro lances de 3 m com arranque: a seção «Lances 2 - 3» vale para dois."""
    ls = [ap.LanceArmacao(f"T{j}", 3.0 * j, 3.0 * j + 3.0, 0.30, 0.60, 8, 16.0, 5.0, 0.15, arranjo=(2, 4)) for j in range(4)]
    arm = ap.armar_pilar(ls, fck=30.0, cobrimento=0.025, prolongamento_topo=0.0, embutimento_arranque=0.6)
    (doc,) = pdt.documentos("P1", ls, arm, secoes_iguais=pdt.SECOES_AGRUPADAS, nivel_base="F", cobrimento=0.025, altura_max_cm=1000.0)
    ((a, b),) = doc.aplicacao["secoes_agrupadas"]
    assert (a, b) == (1, 2)
    return doc, [[o for o in doc.objetos if o.id in ids and o.ferro is not None] for ids in doc.aplicacao["pecas_dos_lances"]]


def test_renumerar_acerta_os_textos_de_todos_os_lances_do_grupo():
    doc, _f = _ret_agrupado()
    antes = {o.id: o.ferro.marca for o in doc.objetos if o.ferro is not None}
    textos = {o.id: o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"}
    cd.HistoricoDocumento(doc).executar(cd.renumerar_ferros(doc))
    nova = {antes[o.id]: o.ferro.marca for o in doc.objetos if o.ferro is not None}
    assert any(k != v for k, v in nova.items())
    for o in doc.objetos:
        if o.id in textos and o.anotacao is not None:
            assert o.anotacao.texto == re.sub(r"N(\d+)", lambda m: f"N{nova[int(m.group(1))]}", textos[o.id])


@pytest.mark.parametrize("lance", [1, 2])
@pytest.mark.parametrize("campos", [{"quantidade": 10}, {"bitola": 25.0}])
def test_mudar_a_barra_de_um_lance_do_grupo_e_recusado(lance, campos):
    doc, ferros = _ret_agrupado()
    barra = next(o for o in ferros[lance] if o.ferro.uso != "estribo")
    with pytest.raises(cd.ComandoRecusado, match="vale para vários lances"):
        cd.editar_ferro(doc, barra.id, **campos)
    fora = next(o for o in ferros[3] if o.ferro.uso != "estribo")
    assert not cd.editar_ferro(doc, fora.id, **campos).vazia                # o lance de seção própria segue editável


def test_mudar_o_estribo_do_grupo_e_recusado():
    doc, ferros = _ret_agrupado()
    e = next(o for o in ferros[1] if o.ferro.tipo == "estribo")
    for campos in ({"marca": 77}, {"faixa": [e.ferro.faixa[0], e.ferro.faixa[1], 0.10]}):
        with pytest.raises(cd.ComandoRecusado, match="vale para vários lances"):
            cd.editar_ferro(doc, e.id, **campos)


def test_barra_apagada_num_lance_do_grupo_avisa():
    doc, ferros = _ret_agrupado()
    assert rc.secoes_que_nao_valem(doc) == []
    barra = next(o for o in ferros[2] if o.ferro.uso != "estribo")
    doc.objetos.remove(barra)
    ((a, b, ids),) = rc.secoes_que_nao_valem(doc)
    assert (a, b) == (1, 2) and ids


def test_barra_quebrada_num_lance_do_grupo_avisa():
    doc, ferros = _ret_agrupado()
    barra = next(o for o in ferros[2] if o.ferro.uso != "estribo")
    (x0, y0), (x1, y1) = barra.ferro.pontos[0], barra.ferro.pontos[-1]
    cd.HistoricoDocumento(doc).executar(ffe.quebrar_no_documento(doc, barra.id, ((x0 + x1) / 2, (y0 + y1) / 2)))
    assert [x[:2] for x in rc.secoes_que_nao_valem(doc)] == [(1, 2)]
