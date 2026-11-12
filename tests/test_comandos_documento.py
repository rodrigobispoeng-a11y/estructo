"""P.1d: comandos genéricos sobre o documento de desenho, com desfazer.

Oráculos calculados à mão em cada teste (geometria analítica: translação, rotação R(φ), reflexão pela reta e
homotetia), nunca com as funções do código."""
import copy
import math

import pytest

from estructo.desenho import comandos_documento as cd
from estructo.desenho import documento as dd
from estructo.desenho.detalhes_tipicos import Primitiva
from estructo.modelo.elementos import DesenhoPlanta

R = math.radians


def _perto(a, b, tol=1e-9):
    return all(abs(x - y) <= tol for x, y in zip(a, b)) and len(a) == len(b)


def _doc():
    doc = dd.DocumentoDesenho(niveis=[dd.NivelDesenho(0, "Geral"), dd.NivelDesenho(1, "Escondido", visivel=False),
                                      dd.NivelDesenho(2, "Travado", travado=True), dd.NivelDesenho(3, "Cotas")])
    doc.objetos = [
        dd.ObjetoDesenho(0, Primitiva("Linha", [(1.0, 0.0), (2.0, 0.0)]), id="L"),
        dd.ObjetoDesenho(0, Primitiva("Círculo", [(1.0, 1.0)], raio=0.5), id="C"),
        # arco de 0° a 90° de raio 1 em volta da origem: de (1, 0) a (0, 1)
        dd.ObjetoDesenho(0, Primitiva("Arco", [(0.0, 0.0)], raio=1.0, inicio=0.0, varredura=R(90)), id="A"),
        dd.ObjetoDesenho(0, Primitiva("Polilinha", [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0)]), id="P"),
        dd.ObjetoDesenho(3, anotacao=DesenhoPlanta(pontos=[(1.0, 0.0)], texto="N1", angulo=0.0), id="T"),
        dd.ObjetoDesenho(1, Primitiva("Linha", [(5.0, 5.0), (6.0, 5.0)]), id="ESC"),
        dd.ObjetoDesenho(2, Primitiva("Linha", [(7.0, 7.0), (8.0, 7.0)]), id="TRV"),
    ]
    assert dd.validar(doc) == []
    return doc


def _obj(doc, ident):
    return next(o for o in doc.objetos if o.id == ident)


def _executar_e_voltar(doc, dif):
    """Executa, confere o desfazer (volta ao dicionário original) e o refazer (volta ao estado depois)."""
    antes = dd.para_dict(doc)
    hist = cd.HistoricoDocumento(doc)
    assert hist.executar(dif)
    depois = dd.para_dict(doc)
    hist.desfazer()
    assert dd.para_dict(doc) == antes
    hist.refazer()
    assert dd.para_dict(doc) == depois
    return hist


def test_mover_soma_o_deslocamento_e_desfaz():
    doc = _doc()
    _executar_e_voltar(doc, cd.mover(doc, ["L", "C", "T"], 0.5, -2.0))
    assert _perto(sum(_obj(doc, "L").primitiva.pontos, ()), (1.5, -2.0, 2.5, -2.0))
    assert _perto(_obj(doc, "C").primitiva.pontos[0], (1.5, -1.0))
    assert _perto(_obj(doc, "T").anotacao.pontos[0], (1.5, -2.0))
    assert _perto(_obj(doc, "P").primitiva.pontos[1], (1.0, 0.0))      # fora da seleção, fica


def test_rodar_90_graus_em_volta_da_origem():
    # R(90°)(x, y) = (−y, x): (1, 0) → (0, 1), (2, 0) → (0, 2), centro (1, 1) → (−1, 1); o arco começa em 90°
    doc = _doc()
    _executar_e_voltar(doc, cd.rodar(doc, ["L", "C", "A", "T"], (0.0, 0.0), R(90)))
    assert _perto(sum(_obj(doc, "L").primitiva.pontos, ()), (0.0, 1.0, 0.0, 2.0))
    assert _perto(_obj(doc, "C").primitiva.pontos[0], (-1.0, 1.0))
    a = _obj(doc, "A").primitiva
    assert _perto((a.inicio, a.varredura), (R(90), R(90)))
    t = _obj(doc, "T").anotacao
    assert _perto(t.pontos[0], (0.0, 1.0)) and math.isclose(t.angulo, R(90))


def test_rodar_em_volta_de_outro_centro():
    # c = (1, 0), φ = 180°: p' = 2c − p → (1, 0) fica, (2, 0) → (0, 0)
    doc = _doc()
    cd.aplicar(doc, cd.rodar(doc, ["L"], (1.0, 0.0), math.pi))
    assert _perto(sum(_obj(doc, "L").primitiva.pontos, ()), (1.0, 0.0, 0.0, 0.0))


def test_espelhar_pelo_eixo_y_move_os_originais():
    # reta x = 0 (θ = 90°): (x, y) → (−x, y). O arco de (1, 0) a (0, 1) vira o de (0, 1) a (−1, 0): início 90°,
    # varredura 90° (mesmo sentido anti-horário)
    doc = _doc()
    _executar_e_voltar(doc, cd.espelhar(doc, ["L", "A", "T"], (0.0, 0.0), (0.0, 1.0), apagar_originais=True))
    assert _perto(sum(_obj(doc, "L").primitiva.pontos, ()), (-1.0, 0.0, -2.0, 0.0))
    a = _obj(doc, "A").primitiva
    assert _perto((a.inicio, a.varredura), (R(90), R(90)))
    t = _obj(doc, "T").anotacao
    assert _perto(t.pontos[0], (-1.0, 0.0))
    assert t.angulo == 0.0                     # 2θ − 0 = 180°, de cabeça para baixo: volta a 0° (texto legível, D-46)


def test_espelhar_na_diagonal_leva_o_arco_ao_lugar_certo():
    # reta y = x (θ = 45°): (x, y) → (y, x). Arco de 0° a 30° (de (1, 0) a (cos30, sen30)) vira o de 60° a 90°
    doc = _doc()
    a = _obj(doc, "A").primitiva
    a.varredura = R(30)
    cd.aplicar(doc, cd.espelhar(doc, ["A"], (0.0, 0.0), (1.0, 1.0), apagar_originais=True))
    a = _obj(doc, "A").primitiva
    assert _perto((a.inicio, a.varredura), (R(60), R(30)))
    ponta_ini = (math.cos(a.inicio), math.sin(a.inicio))
    ponta_fim = (math.cos(a.inicio + a.varredura), math.sin(a.inicio + a.varredura))
    assert _perto(ponta_ini, (0.5, math.sqrt(3) / 2)) and _perto(ponta_fim, (0.0, 1.0))


def test_espelhar_sem_apagar_cria_copias_com_ids_novos():
    doc = _doc()
    n = len(doc.objetos)
    dif = cd.espelhar(doc, ["L"], (0.0, 0.0), (0.0, 1.0))
    assert len(dif.criados) == 1 and not dif.alterados
    _executar_e_voltar(doc, dif)
    assert len(doc.objetos) == n + 1
    nova = doc.objetos[-1]
    assert nova.id not in ("L",) and nova.nivel == 0
    assert _perto(sum(nova.primitiva.pontos, ()), (-1.0, 0.0, -2.0, 0.0))
    assert _perto(sum(_obj(doc, "L").primitiva.pontos, ()), (1.0, 0.0, 2.0, 0.0))


def test_espelhar_recusa_eixo_sem_comprimento():
    doc = _doc()
    with pytest.raises(cd.ComandoRecusado, match="dois pontos"):
        cd.espelhar(doc, ["L"], (1.0, 1.0), (1.0, 1.0))


def test_escalar_em_volta_do_centro():
    # c = (1, 1), f = 2: p' = c + 2(p − c). Círculo: centro fica, raio 0,5 → 1. Linha (1, 0) → (1, −1), (2, 0) → (3, −1)
    doc = _doc()
    altura = _obj(doc, "T").anotacao.altura_texto
    _executar_e_voltar(doc, cd.escalar(doc, ["C", "L", "T"], (1.0, 1.0), 2))
    c = _obj(doc, "C").primitiva
    assert _perto(c.pontos[0], (1.0, 1.0)) and math.isclose(c.raio, 1.0)
    assert _perto(sum(_obj(doc, "L").primitiva.pontos, ()), (1.0, -1.0, 3.0, -1.0))
    t = _obj(doc, "T").anotacao
    assert _perto(t.pontos[0], (1.0, -1.0)) and math.isclose(t.altura_texto, 2 * altura)


@pytest.mark.parametrize("fator", [0, -1, float("nan"), float("inf"), True])
def test_escalar_recusa_fator_invalido(fator):
    doc = _doc()
    with pytest.raises(cd.ComandoRecusado, match="fator"):
        cd.escalar(doc, ["C"], (0, 0), fator)


def test_copiar_desloca_e_mantem_o_original():
    doc = _doc()
    _executar_e_voltar(doc, cd.copiar(doc, ["C", "T"], 3.0, 0.0))
    c2, t2 = doc.objetos[-2], doc.objetos[-1]
    assert _perto(c2.primitiva.pontos[0], (4.0, 1.0)) and math.isclose(c2.primitiva.raio, 0.5)
    assert _perto(t2.anotacao.pontos[0], (4.0, 0.0)) and t2.nivel == 3
    assert t2.anotacao.id != _obj(doc, "T").anotacao.id
    assert len({o.id for o in doc.objetos}) == len(doc.objetos)


def test_estender_anda_so_os_vertices_na_caixa():
    # caixa em volta de (1, 1): só o último vértice da polilinha anda (0, 1) → (1, 2); o círculo de centro (1, 1) anda
    # inteiro; a linha não tem vértice na caixa e fica
    doc = _doc()
    caixa = (0.9, 0.9, 1.1, 1.1)
    _executar_e_voltar(doc, cd.estender(doc, ["P", "C", "L"], caixa, 0.0, 1.0))
    assert _obj(doc, "P").primitiva.pontos == [(0.0, 0.0), (1.0, 0.0), (1.0, 2.0)]
    assert _perto(_obj(doc, "C").primitiva.pontos[0], (1.0, 2.0))
    assert _perto(sum(_obj(doc, "L").primitiva.pontos, ()), (1.0, 0.0, 2.0, 0.0))


def test_estender_recusa_trecho_sem_comprimento():
    doc = _doc()
    with pytest.raises(cd.ComandoRecusado, match="sem comprimento"):
        cd.estender(doc, ["L"], (1.9, -0.1, 2.1, 0.1), -1.0, 0.0)


def test_mover_vertice_e_recusas():
    doc = _doc()
    _executar_e_voltar(doc, cd.mover_vertice(doc, "P", 2, (2.0, 2.0)))
    assert _obj(doc, "P").primitiva.pontos[2] == (2.0, 2.0)
    with pytest.raises(cd.ComandoRecusado, match="vértice 5"):
        cd.mover_vertice(doc, "P", 5, (0, 0))
    with pytest.raises(cd.ComandoRecusado, match="sem comprimento"):
        cd.mover_vertice(doc, "L", 1, (1.0, 0.0))
    assert cd.mover_vertice(doc, "P", 2, (2.0, 2.0)).vazia


def test_criar_apagar_e_trocar_nivel_desfazem_na_ordem():
    doc = _doc()
    ordem = [o.id for o in doc.objetos]
    _executar_e_voltar(doc, cd.apagar(doc, ["C", "P"]))
    assert [o.id for o in doc.objetos] == [k for k in ordem if k not in ("C", "P")]
    hist = cd.HistoricoDocumento(doc)
    hist.executar(cd.criar(doc, [dd.ObjetoDesenho(3, Primitiva("Linha", [(0, 0), (0, 1)]), id="N")]))
    assert doc.objetos[-1].id == "N"
    hist.executar(cd.trocar_nivel(doc, ["N", "L"], 3))
    assert _obj(doc, "L").nivel == 3
    hist.desfazer()
    hist.desfazer()
    assert _obj(doc, "L").nivel == 0 and all(o.id != "N" for o in doc.objetos)
    with pytest.raises(cd.ComandoRecusado, match="nível 2"):
        cd.trocar_nivel(doc, ["L"], 2)
    with pytest.raises(cd.ComandoRecusado, match="nível 9"):
        cd.criar(doc, [dd.ObjetoDesenho(9, Primitiva("Linha", [(0, 0), (0, 1)]))])
    with pytest.raises(cd.ComandoRecusado, match="repetido"):
        cd.criar(doc, [dd.ObjetoDesenho(0, Primitiva("Linha", [(0, 0), (0, 1)]), id="L")])


@pytest.mark.parametrize("ident", ["ESC", "TRV"])
def test_nivel_escondido_ou_travado_recusa_o_comando_inteiro(ident):
    doc = _doc()
    for comando in (lambda: cd.mover(doc, ["L", ident], 1, 0), lambda: cd.apagar(doc, [ident]),
                    lambda: cd.rodar(doc, [ident], (0, 0), 1.0), lambda: cd.copiar(doc, [ident], 1, 0)):
        with pytest.raises(cd.ComandoRecusado, match="escondido ou travado"):
            comando()


def test_id_inexistente_e_selecao_vazia_recusam():
    doc = _doc()
    with pytest.raises(cd.ComandoRecusado, match="não existe"):
        cd.mover(doc, ["X"], 1, 0)
    with pytest.raises(cd.ComandoRecusado, match="nada selecionado"):
        cd.mover(doc, [], 1, 0)


def test_cota_amarrada_e_recusada():
    doc = _doc()
    _obj(doc, "T").anotacao.ancoras = ["pilar|0"]
    with pytest.raises(cd.ComandoRecusado, match="D-135"):
        cd.escalar(doc, ["T"], (0, 0), 2)


def test_historico_recusa_resultado_invalido_e_volta():
    doc = _doc()
    antes = dd.para_dict(doc)
    ruim = cd.DiferencaDocumento("x", doc.id, criados=(cd.EntradaDocumento(
        "Z", len(doc.objetos), dd.ObjetoDesenho(0, Primitiva("Círculo", [(0, 0)], raio=-1.0), id="Z")),))
    hist = cd.HistoricoDocumento(doc)
    with pytest.raises(cd.ComandoRecusado, match="raio"):
        hist.executar(ruim)
    assert dd.para_dict(doc) == antes and not hist.pode_desfazer


def test_planejador_nao_mexe_no_documento_e_alterado_nao_e_compartilhado():
    doc = _doc()
    antes = dd.para_dict(doc)
    dif = cd.mover(doc, ["L"], 1, 0)
    assert dd.para_dict(doc) == antes
    cd.aplicar(doc, dif)
    _obj(doc, "L").primitiva.pontos[0] = (99.0, 99.0)       # mexer no documento não estraga a diferença guardada
    assert dif.alterados[0].depois.primitiva.pontos[0] == (2.0, 0.0)


def test_diferenca_de_outro_documento_e_recusada():
    doc, outro = _doc(), _doc()
    with pytest.raises(cd.ComandoRecusado, match="outro desenho"):
        cd.aplicar(outro, cd.mover(doc, ["L"], 1, 0))


def test_historico_sem_acao_e_diferenca_vazia():
    doc = _doc()
    hist = cd.HistoricoDocumento(doc)
    assert hist.desfazer() is None and hist.refazer() is None
    assert not hist.executar(cd.mover(doc, ["L"], 0.0, 0.0))
    assert copy.deepcopy(doc) == doc


def test_historico_volta_quando_a_aplicacao_falha_no_meio():
    # apaga "L" e altera um objeto que não existe: o apagar já tinha acontecido quando o alterar falha
    doc = _doc()
    antes = dd.para_dict(doc)
    ruim = cd.DiferencaDocumento("x", doc.id, apagados=(cd.EntradaDocumento("L", 0, _obj(doc, "L")),),
                                 alterados=(cd.EntradaDocumento("ZZ", antes=None, depois=None),))
    hist = cd.HistoricoDocumento(doc)
    with pytest.raises(cd.ComandoRecusado, match="ZZ"):
        hist.executar(ruim)
    assert dd.para_dict(doc) == antes and not hist.pode_desfazer


def test_desfazer_ou_refazer_recusado_fica_na_pilha():
    doc = _doc()
    hist = cd.HistoricoDocumento(doc)
    hist.executar(cd.mover(doc, ["L"], 1, 0))
    guardados = list(doc.objetos)
    doc.objetos.clear()                                     # alguém mexeu por fora: o desfazer não acha "L"
    with pytest.raises(cd.ComandoRecusado):
        hist.desfazer()
    assert len(hist.desfazer_pilha) == 1 and not hist.refazer_pilha and doc.objetos == []
    doc.objetos[:] = guardados
    hist.desfazer()
    doc.objetos.clear()
    with pytest.raises(cd.ComandoRecusado):
        hist.refazer()
    assert len(hist.refazer_pilha) == 1 and not hist.desfazer_pilha


def test_criado_e_apagado_nao_compartilham_o_objeto_com_a_diferenca():
    doc = _doc()
    novo = dd.ObjetoDesenho(0, Primitiva("Linha", [(0.0, 0.0), (0.0, 1.0)]), id="N")
    hist = cd.HistoricoDocumento(doc)
    hist.executar(cd.criar(doc, [novo]))
    assert _obj(doc, "N") is not novo
    _obj(doc, "N").primitiva.pontos[0] = (9.0, 9.0)         # mexer na lista não muda o que o refazer devolve
    hist.desfazer()
    hist.refazer()
    assert _obj(doc, "N").primitiva.pontos[0] == (0.0, 0.0)
    hist.executar(cd.apagar(doc, ["C"]))
    hist.desfazer()
    _obj(doc, "C").primitiva.raio = 7.0
    hist.refazer()
    hist.desfazer()
    assert _obj(doc, "C").primitiva.raio == 0.5
