"""O ferro é um conjunto (pedido do Eng. Rodrigo, 23/11/2026): o desenho do ferro na elevação, o croqui, o ferro em
corte, o texto e a faixa de distribuição. Apagar qualquer item do conjunto apaga todo o restante.

Regra (`comandos_documento.membros_do_conjunto`): saem os escolhidos, o ferro vinculado (vista na elevação ↔ cópia
cotada) e todo objeto cujas posições estão TODAS entre as dos escolhidos. A chamada de uma camada do corte com duas
posições («3 ø 16» = N3 + N4) só sai quando as duas saem; escolhida ela mesma, leva as duas.
"""
from __future__ import annotations

import pytest
from PySide6.QtCore import Qt

from estructo.desenho import comandos_documento as cd
from estructo.desenho import documento as dd
from estructo.desenho.detalhes_tipicos import Primitiva
from estructo.desenho.ferro_desenho import Ferro
from estructo.modelo.elementos import DesenhoPlanta


def _texto(texto, x, y, conjunto="", ident=None, nivel=9):
    return dd.ObjetoDesenho(nivel, anotacao=DesenhoPlanta(pontos=[(x, y)], texto=texto), conjunto=conjunto,
                            **({"id": ident} if ident else {}))


def _doc():
    """N1 na elevação (nível travado), croqui do N1 com a chamada, o N1 e o N4 cortados, a chamada da camada com os
    dois, o croqui do N4 e uma linha solta."""
    doc = dd.DocumentoDesenho(niveis=[dd.NivelDesenho(9, "Geral"), dd.NivelDesenho(2, "Elevação", travado=True)])
    doc.objetos = [
        dd.ObjetoDesenho(2, Primitiva("Polilinha", [(0.0, 0.0), (5.0, 0.0)]), id="ELEV1", conjunto="N1"),
        dd.ObjetoDesenho(9, ferro=Ferro(pontos=[(0.0, 2.0), (5.0, 2.0)], bitola=16.0, marca=1, quantidade=2),
                         id="CROQ1", conjunto="N1"),
        _texto("2", 2.0, 1.8, "N1", "Q1"),
        _texto("N1", 2.2, 1.8, "N1", "M1"),
        dd.ObjetoDesenho(9, Primitiva("Círculo", [(7.0, 0.1)], raio=0.01), id="CORTE1", conjunto="N1"),
        dd.ObjetoDesenho(9, Primitiva("Círculo", [(7.2, 0.1)], raio=0.01), id="CORTE4", conjunto="N4"),
        _texto("3", 7.5, 0.1, "N1|N4", "CAMADA"),
        dd.ObjetoDesenho(9, ferro=Ferro(pontos=[(0.0, 4.0), (3.0, 4.0)], bitola=16.0, marca=4), id="CROQ4",
                         conjunto="N4"),
        dd.ObjetoDesenho(9, Primitiva("Linha", [(0.0, -1.0), (5.0, -1.0)]), id="SOLTA"),
    ]
    return doc


def _ids(doc):
    return [o.id for o in doc.objetos]


@pytest.mark.parametrize("escolhido", ["CROQ1", "Q1", "M1", "CORTE1"])
def test_qualquer_item_leva_o_conjunto_inteiro(escolhido):
    doc = _doc()
    dif = cd.apagar_conjunto(doc, [escolhido])
    cd.aplicar(doc, dif)
    # sai o N1 inteiro, inclusive a elevação no nível travado; a chamada da camada fica (o N4 continua nela)
    assert _ids(doc) == ["CORTE4", "CAMADA", "CROQ4", "SOLTA"]
    assert "N1" in dif.descricao


def test_chamada_de_duas_posicoes_leva_as_duas():
    doc = _doc()
    cd.aplicar(doc, cd.apagar_conjunto(doc, ["CAMADA"]))
    assert _ids(doc) == ["SOLTA"]


def test_as_duas_posicoes_escolhidas_levam_a_chamada_comum():
    doc = _doc()
    cd.aplicar(doc, cd.apagar_conjunto(doc, ["M1", "CROQ4"]))
    assert _ids(doc) == ["SOLTA"]


def test_objeto_solto_sai_sozinho_e_o_apagar_simples_nao_muda():
    doc = _doc()
    cd.aplicar(doc, cd.apagar_conjunto(doc, ["SOLTA"]))
    assert "SOLTA" not in _ids(doc) and len(doc.objetos) == 8
    doc = _doc()
    cd.aplicar(doc, cd.apagar(doc, ["M1"]))                    # o comando de baixo nível continua apagando um só
    assert len(doc.objetos) == 8


def test_um_desfazer_volta_o_conjunto():
    doc = _doc()
    antes = _ids(doc)
    h = cd.HistoricoDocumento(doc)
    h.executar(cd.apagar_conjunto(doc, ["Q1"]))
    assert len(doc.objetos) == 4
    h.desfazer()
    assert _ids(doc) == antes


def test_selecao_em_nivel_travado_continua_recusada():
    doc = _doc()
    with pytest.raises(cd.ComandoRecusado):
        cd.apagar_conjunto(doc, ["ELEV1"])


def test_copia_e_outro_conjunto():
    doc = _doc()
    dif = cd.copiar(doc, ["CROQ1", "Q1", "M1"], 0.0, 10.0)
    cd.aplicar(doc, dif)
    novos = [e.objeto for e in dif.criados]
    assert len({o.conjunto for o in novos}) == 1 and novos[0].conjunto != "N1"
    assert novos[0].conjunto.startswith("N1~")
    cd.aplicar(doc, cd.apagar_conjunto(doc, [novos[1].id]))   # a cópia sai sozinha com as dela; o original fica
    assert {"ELEV1", "CROQ1", "Q1", "M1", "CORTE1"} <= set(_ids(doc))
    assert not {o.id for o in novos} & set(_ids(doc))


def test_vista_e_copia_cotada_vinculadas_saem_juntas():
    doc = _doc()
    doc.objetos[-1:] = [
        dd.ObjetoDesenho(9, ferro=Ferro(pontos=[(0.0, 6.0), (5.0, 6.0)], marca=7), id="COPIA"),
        dd.ObjetoDesenho(9, ferro=Ferro(pontos=[(0.0, 0.5), (5.0, 0.5)], marca=7, vinculo="COPIA"), id="VISTA"),
    ]
    cd.aplicar(doc, cd.apagar_conjunto(doc, ["COPIA"]))
    assert "VISTA" not in _ids(doc) and "COPIA" not in _ids(doc)


def test_conjunto_grava_e_le():
    doc = _doc()
    lido = dd.de_dict(dd.para_dict(doc))
    assert [o.conjunto for o in lido.objetos] == [o.conjunto for o in doc.objetos]
    dados = dd.para_dict(doc)
    for o in dados["objetos"]:
        o.pop("conjunto")                                      # arquivo de antes do conjunto: tudo solto
    assert all(o.conjunto == "" for o in dd.de_dict(dados).objetos)


# --- viga V1 do editor de armaduras (o exemplo da captura do Eng. Rodrigo) ------------------------------------------
@pytest.fixture(scope="module")
def doc_viga():
    from test_juntar_ferros import _processado

    from estructo.aplicacoes import viga_desenho as vd
    vp = _processado()
    return vd.documento(vp.dimensionamento, vp.armacao)


def _nomes_niveis(doc):
    return {n.numero: n.nome for n in doc.niveis}


def test_viga_cada_posicao_tem_as_partes_do_conjunto(doc_viga):
    nomes = _nomes_niveis(doc_viga)
    por: dict = {}
    for o in doc_viga.objetos:
        for k in cd.chaves_do_conjunto(o):
            por.setdefault(k, set()).add(nomes[o.nivel])
    marcas = {f"N{p['marca']}" for p in doc_viga.aplicacao["posicoes"]}
    assert marcas == set(por)
    for k in marcas:
        assert "Armaduras" in por[k] and "Textos de armação" in por[k], k        # croqui e chamada
    for k in ("N1", "N2", "N3", "N4"):                                          # longitudinais
        assert "Barras na elevação (na seção longitudinal)" in por[k], k
    for k in ("N2", "N3", "N4"):                                                # cortadas no corte A
        assert "Barras cortadas no corte" in por[k], k
    assert "Estribo na seção" in por["N5"]                                      # estribo: corte, croqui e faixa


def _texto_de(doc, texto, conjunto):
    return next(o for o in doc.objetos if o.anotacao is not None and o.anotacao.texto == texto
                and o.conjunto == conjunto)


@pytest.mark.parametrize("texto, marca", [("N2", "N2"), ("C=342", "N2"), ("C/16.5", "N5"), ("(480)", "N5")])
def test_viga_apagar_texto_apaga_o_ferro_inteiro(doc_viga, texto, marca):
    import copy
    doc = copy.deepcopy(doc_viga)
    alvo = _texto_de(doc, texto, marca)
    cd.aplicar(doc, cd.apagar_conjunto(doc, [alvo.id]))
    restam = {k for o in doc.objetos for k in cd.chaves_do_conjunto(o)}
    assert marca not in restam
    assert not any(o.ferro is not None and f"N{o.ferro.marca}" == marca for o in doc.objetos)
    assert {"N1", "N2", "N3", "N4", "N5"} - {marca} <= restam                 # as outras posições ficam
    assert any(o.anotacao is not None and o.anotacao.texto == "V1" for o in doc.objetos)


def test_viga_chamada_comum_da_camada_fica_com_a_outra_posicao(doc_viga):
    import copy
    doc = copy.deepcopy(doc_viga)
    n3 = next(o for o in doc.objetos if o.ferro is not None and o.ferro.marca == 3)
    cd.aplicar(doc, cd.apagar_conjunto(doc, [n3.id]))
    assert any(o.conjunto == "N3|N4" for o in doc.objetos)                     # «3 ø 16» fica com o N4
    n4 = next(o for o in doc.objetos if o.ferro is not None and o.ferro.marca == 4)
    cd.aplicar(doc, cd.apagar_conjunto(doc, [n4.id]))
    assert not any(cd.chaves_do_conjunto(o) & {"N3", "N4"} for o in doc.objetos)


def test_delete_no_editor_apaga_o_conjunto(doc_viga, qtbot):
    import copy

    from estructo_ui.desenho2d import documento_vista as dv
    doc = copy.deepcopy(doc_viga)
    v = dv.VistaDocumento(doc)
    qtbot.addWidget(v)
    v.show()
    qtbot.waitExposed(v)
    n = len(doc.objetos)
    alvo = _texto_de(doc, "C=342", "N2")
    v.selecionar([alvo.id])
    v.setFocus()
    do_n2 = {o.id for o in doc.objetos if "N2" in cd.chaves_do_conjunto(o)}
    qtbot.keyClick(v, Qt.Key.Key_Delete)
    # o conjunto do N2 sai inteiro; desde 28/11/2026 a numeração se fecha como no TQS (o N3 passa a N2)
    assert not do_n2 & {o.id for o in v.doc.objetos}
    v.desfazer()
    assert len(v.doc.objetos) == n


# --- elementos cujo gerador não grava o conjunto (sapata, bloco, pilar, muro, escada): deduzido pela marca ----------
def test_gerado_sem_conjunto_deduz_pela_marca_e_pelo_texto():
    doc = _doc()
    for o in doc.objetos:
        o.conjunto = ""
    doc.objetos += [_texto("2x26 N1 C/15", 1.0, 3.0, ident="T1"), _texto("4 N4", 1.0, 3.5, ident="T4")]
    doc.aplicacao = {"tipo": "sapata", "objetos": [o.id for o in doc.objetos]}
    novo = dd.ObjetoDesenho(9, ferro=Ferro(pontos=[(0.0, 8.0), (5.0, 8.0)], marca=1), id="NOVO")  # do usuário
    doc.objetos.append(novo)
    cd.aplicar(doc, cd.apagar_conjunto(doc, ["T1"]))
    # sai o croqui N1 e os textos com N1; ficam os N4, o texto «3» sem marca, as primitivas sem conjunto e o ferro do usuário
    assert _ids(doc) == ["ELEV1", "Q1", "CORTE1", "CORTE4", "CAMADA", "CROQ4", "SOLTA", "T4", "NOVO"]


def test_laje_nao_deduz_pela_marca():
    doc = _doc()
    for o in doc.objetos:
        o.conjunto = ""
    doc.aplicacao = {"tipo": "laje", "objetos": [o.id for o in doc.objetos]}
    cd.aplicar(doc, cd.apagar_conjunto(doc, ["CROQ1"]))
    assert "CROQ1" not in _ids(doc) and len(doc.objetos) == 8
