"""MET.20h: portas e janelas no fechamento (D-3362).

Oráculos à mão. Parede lateral de 15 m, pilares a cada 5 m, topo a 6,00 m; longarinas a 1,20, 2,80 e 4,40 m. Janela de 2,00 × 1,00 m com peitoril a
1,60 m, de y = 1,50 a 3,50; portão de 4,00 × 4,00 m, de y = 5,50 a 9,50. Vento a 0° na parede x = 0 (barlavento): a pressão p é a de uma longarina
inteira dividida pela área dela, (Ce − cpi)·q."""
import copy
from collections import defaultdict
from dataclasses import replace

import numpy as np
import pytest

from estructo.aco import verificacao_edificio as ve
from estructo.analitico import vento_cobertura as vcb
from estructo.analitico import vento_paredes as vpa
from estructo.analitico.cargas import _Geometria
from estructo.aplicacoes import pilares_do_modelo as pdm
from estructo.cargas import vento_paredes as vp
from estructo.modelo import aberturas_metalicas as ma
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import validar
from estructo.modelo.arquivo_provisorio import de_dicionario, para_dicionario
from tests.test_macros_metalicas_met20d import H, _das, _galpao, _por
from tests.test_macros_metalicas_met20e import LATERAL, OITAO, _com_tercas, _vento


def _na_lateral(y0, y1, z0, z1):
    return dict(pontos=[(0.0, y0, z0), (0.0, y1, z0), (0.0, y1, z1), (0.0, y0, z1)], u=(0.0, 1.0, 0.0), normal=(1.0, 0.0, 0.0))


JANELA, PORTAO = _na_lateral(1.5, 3.5, 1.6, 2.6), _na_lateral(5.5, 9.5, 0.0, 4.0)


def _parede(janela=None, portao=None, linhas=0):
    p, e = _galpao()
    f = _por(e, cj.FECHAMENTO, **LATERAL, linhas=linhas)
    if janela is not None:
        _por(e, cj.ABERTURA, **JANELA, **janela)
    if portao is not None:
        _por(e, cj.ABERTURA, **PORTAO, **{"ombreiras": cj.INTEIRAS, **portao})
    return p, e, next(c for c in e.conjuntos_metalicos if c.id == f.id)


def _y(b):
    return tuple(round(v, 3) for v in sorted((b.inicio[1], b.fim[1])))


# --- geometria ------------------------------------------------------------------------------------------------------
def test_janela_com_verga_peitoril_e_ombreiras():
    _p, e, f = _parede(janela={}, linhas=1)
    a = _das(e, e.conjuntos_metalicos[-1])
    assert set(a) == {"V", "P", "O1", "O2"}
    assert (a["V"].inicio[2], a["P"].inicio[2], _y(a["V"]), _y(a["P"])) == (2.6, 1.6, (1.5, 3.5), (1.5, 3.5))
    # as ombreiras, da longarina de baixo à de cima
    assert [(o.inicio, o.fim, o.funcao) for o in (a["O1"], a["O2"])] == [((0.0, y, 1.2), (0.0, y, 2.8), bm.OMBREIRA) for y in (1.5, 3.5)]
    # telha: 0,06 × (2,80 − 2,60)/2 na verga; 0,06 × (1,60 − 1,20)/2 no peitoril, com a folha de 0,15 × 1,00
    assert (a["V"].carga_permanente, a["P"].carga_permanente) == pytest.approx((0.006, 0.162))
    b = _das(e, f)
    # a longarina de baixo leva 0 a 2,00 m sem o pedaço da janela: 2,00 − 2,00 × 0,40/5,00
    assert b["L1.1"].carga_permanente / 0.06 == pytest.approx(1.84)
    # a corrente do meio do vão passaria pela janela
    assert "C1.1.1" not in b and "E1.1.2" in b and "C2.1.1" in b


def test_janela_no_lugar_de_uma_longarina():
    _p, e, f = _parede()
    _por(e, cj.ABERTURA, **_na_lateral(1.5, 3.5, 2.0, 3.2))
    b, a = _das(e, f := next(c for c in e.conjuntos_metalicos if c.id == f.id)), _das(e, e.conjuntos_metalicos[-1])
    assert [_y(b[k]) for k in ("L2.1", "L2.1b")] == [(0.0, 1.5), (3.5, 5.0)] and _y(b["L1.1"]) == (0.0, 5.0)
    assert (a["O1"].inicio[2], a["O1"].fim[2]) == (1.2, 4.4)
    assert b["L2.1b"].nome == "FE1-L2.1b"


def test_portao_com_ombreiras_inteiras_faz_montante():
    _p, e, f = _parede(portao={})
    b, a = _das(e, f), _das(e, e.conjuntos_metalicos[-1])
    assert set(a) == {"V"} and _y(a["V"]) == (5.5, 9.5)
    assert [(b[k].inicio, b[k].fim, b[k].funcao, b[k].perfil) for k in ("O1", "O2")] == [
        ((0.0, y, 0.0), (0.0, y, 6.0), bm.MONTANTE, "W 200 × 35,9") for y in (5.5, 9.5)]
    assert {_y(x) for x in b.values() if x.inicio[2] == 1.2} == {(0.0, 5.0), (5.0, 5.5), (9.5, 10.0), (10.0, 15.0)}
    assert {_y(x) for x in b.values() if x.inicio[2] == 4.4} == {(0.0, 5.0), (5.0, 5.5), (5.5, 9.5), (9.5, 10.0), (10.0, 15.0)}


def test_porta_encostada_no_pilar_usa_o_pilar():
    _p, e, f = _parede()
    _por(e, cj.ABERTURA, **_na_lateral(5.1, 6.1, 0.0, 2.1))
    a = _das(e, e.conjuntos_metalicos[-1])
    assert set(a) == {"V", "O2"} and _y(a["V"]) == (5.0, 6.1) and (a["O2"].inicio[2], a["O2"].fim[2]) == (0.0, 2.8)


def test_medidas_do_painel_e_repeticao_nas_duas_paredes():
    _p, e = _galpao()
    _por(e, cj.FECHAMENTO, **LATERAL, quantidade=2, afastamento=12.0, linhas=0)
    _por(e, cj.ABERTURA, **JANELA, largura=1.0, altura=1.1, andar=0.5, subir=-0.2, quantidade=2, afastamento=12.0)
    a = _das(e, e.conjuntos_metalicos[-1])
    # centro de 2,50 para 3,00 m, 1,00 m de largura; de 1,40 a 2,50 m
    assert [(a[f"{r}|V"].inicio[0], _y(a[f"{r}|V"]), a[f"{r}|V"].inicio[2], a[f"{r}|P"].inicio[2]) for r in (1, 2)] == [
        (x, (2.5, 3.5), pytest.approx(2.5), pytest.approx(1.4)) for x in (0.0, 12.0)]


def test_apagar_a_abertura_fecha_a_parede_e_a_ida_e_volta():
    p, e = _galpao()
    f = _por(e, cj.FECHAMENTO, **LATERAL)
    antes = {b.id: copy.deepcopy(b) for b in e.barras_metalicas}
    a = _por(e, cj.ABERTURA, **_na_lateral(1.5, 3.5, 2.0, 3.2))
    volta = de_dicionario(para_dicionario(p))
    assert volta.edificios[0].conjuntos_metalicos == e.conjuntos_metalicos and volta.edificios[0].barras_metalicas == e.barras_metalicas
    assert not [q for q in validar(p) if q.severidade == "ERRO"]
    # a mesma abertura mais para a direita: o vão antigo se fecha e nada sobra
    cm.aplicar(e, cj.lancar(e, replace(a, parametros={**a.parametros, "andar": 5.0})))
    b = _das(e, next(c for c in e.conjuntos_metalicos if c.id == f.id))
    assert "L2.1b" not in b and _y(b["L2.2"]) == (5.0, 6.5) and _y(b["L2.2b"]) == (8.5, 10.0)
    cm.aplicar(e, cm.apagar(e, [*a.barras.values(), a.id]))
    assert [c.tipo for c in e.conjuntos_metalicos] == [cj.FECHAMENTO]
    assert {(b.nome, b.inicio, b.fim, b.carga_permanente) for b in e.barras_metalicas} == {(b.nome, b.inicio, b.fim, b.carga_permanente) for b in antes.values()}


def test_mudar_o_fechamento_leva_a_abertura():
    _p, e, f = _parede(janela={})
    cm.aplicar(e, cj.lancar(e, replace(f, parametros={**f.parametros, "primeira": 1.4, "espacamento": 1.6})))        # 1,40; 2,93; 4,47
    a = _das(e, e.conjuntos_metalicos[-1])
    assert (a["O1"].inicio[2], a["O1"].fim[2]) == pytest.approx((1.4, 1.4 + 4.6 / 3))


@pytest.mark.parametrize("onde, valores, texto", (
    (_na_lateral(4.0, 6.0, 0.0, 2.1), {}, "passa por um pilar"), (_na_lateral(-1.0, 1.0, 0.0, 2.1), {}, "passa da parede"),
    (_na_lateral(11.0, 13.0, 0.0, 4.4), {}, "não há longarina de lado a lado"), (_na_lateral(3.0, 4.5, 2.0, 2.5), {}, "ocupam o mesmo lugar"),
    (_na_lateral(1.0, 1.2, 0.0, 2.1), {}, "30 cm"), (_na_lateral(6.0, 7.0, -0.5, 2.1), {}, "abaixo do pé"),
    (dict(pontos=[(0.0, 0.0, 0.0), (2.0, 0.0, 0.0), (2.0, 0.0, 2.1), (0.0, 0.0, 2.1)]), {}, "lance antes o fechamento")))
def test_recusas(onde, valores, texto):
    _p, e, _f = _parede(janela={})
    antes = copy.deepcopy(e)
    with pytest.raises(cm.ComandoRecusado, match=texto):
        _por(e, cj.ABERTURA, **onde, **valores)
    assert e == antes


def test_montante_no_meio_do_portao_pede_ombreira_inteira():
    _p, e = _galpao()
    onde = {**LATERAL}
    _por(e, cj.FECHAMENTO, **onde, vao_maximo=3.0, linhas=0)                                  # montante em y = 7,50
    with pytest.raises(cm.ComandoRecusado, match="passa por um montante"):
        _por(e, cj.ABERTURA, **PORTAO)
    _por(e, cj.ABERTURA, **PORTAO, ombreiras=cj.INTEIRAS)
    f = _das(e, e.conjuntos_metalicos[0])
    assert {round(b.inicio[1], 2) for k, b in f.items() if k[0] in "MO"} == {2.5, 5.5, 9.5, 12.5}


def _lado(a, b, **k):
    return {**_na_lateral(*a), **k}, {**_na_lateral(*b), **k}


@pytest.mark.parametrize("vaos, macro", (
    (_lado((1.5, 2.5, 0.0, 2.1), (2.5, 3.5, 2.6, 3.4)), {}),                               # em diagonal, com a ombreira comum
    (_lado((1.5, 2.5, 0.0, 2.1), (2.5, 3.5, 1.6, 2.6)), {}),                               # lado a lado
    (_lado((1.5, 3.5, 1.6, 2.2), (1.5, 3.5, 2.4, 3.2)), {}),                               # uma sobre a outra
    (_lado((1.0, 3.5, 1.6, 2.2), (1.5, 3.0, 2.4, 3.2)), {}),
    (_lado((7.6, 8.6, 2.0, 3.2), (6.0, 7.4, 0.0, 2.1)), {"vao_maximo": 3.0}),              # dos dois lados do montante em 7,50
    (_lado((5.5, 9.5, 0.0, 4.0), (1.5, 2.5, 0.0, 2.1), ombreiras=cj.INTEIRAS), {}),
    (_lado((0.1, 1.1, 0.0, 2.1), (4.0, 4.9, 1.6, 2.7)), {"linhas": 2})))
def test_aberturas_vizinhas_ficam_de_pe(vaos, macro):
    """Toda peça com apoio: o pórtico resolve e a reação somada do vento é a do arrasto."""
    p, e = _galpao()
    _por(e, cj.FECHAMENTO, **LATERAL, **{"linhas": 0, **macro})
    for v in vaos:
        _por(e, cj.ABERTURA, **v, folha=cj.FOLHA_NOS_LADOS)
    _vento(e)
    por, reacao = _forca(p, e)
    assert all(np.isfinite(reacao)) and abs(reacao[0]) > 5.0
    base, _b, _f = _parede()
    _vento(_b)
    assert sum(por.values()) == pytest.approx(sum(_forca(base, _b)[0].values()), rel=0.01)


def test_ombreiras_sobrepostas_dividem_o_vento_da_folha(fechada):
    p, e = _galpao()
    _por(e, cj.FECHAMENTO, **LATERAL, linhas=0)
    for y0, y1, z0, z1 in ((1.5, 2.5, 0.0, 2.1), (2.5, 3.5, 1.6, 2.6)):
        _por(e, cj.ABERTURA, **_na_lateral(y0, y1, z0, z1), folha=cj.FOLHA_NOS_LADOS)
    _vento(e)
    pr, por = fechada[0]["FE1-L2.1"] / 8.0, _forca(p, e)[0]
    # em y = 2,50: meia porta, 0,50 × 2,10, e meia janela, 0,50 × 1,00
    assert por["AB1-O2"] + por["AB2-O1"] == pytest.approx(pr * (0.5 * 2.1 + 0.5 * 1.0), rel=1e-6)


@pytest.mark.parametrize("fecha, vao, texto", (
    ({"vaos": cj.EXTREMOS}, dict(_na_lateral(6.0, 8.0, 0.0, 2.1), ombreiras=cj.INTEIRAS), "ponta sem apoio"),
    ({"pontos": [(0.0, 0.0, 1.5), (0.0, 15.0, 1.5), (0.0, 15.0, H), (0.0, 0.0, H)]}, _na_lateral(1.5, 2.5, 1.5, 3.6), "ponta sem apoio")))
def test_recusa_peca_no_ar(fecha, vao, texto):
    _p, e = _galpao()
    _por(e, cj.FECHAMENTO, **{**LATERAL, **fecha}, linhas=0)
    with pytest.raises(cm.ComandoRecusado, match=texto):
        _por(e, cj.ABERTURA, **vao)


def _pedacos(e, z=2.8):
    return sorted(_y(b) for b in e.barras_metalicas if b.nome.startswith("FE") and b.funcao == bm.LONGARINA and abs(b.inicio[2] - z) < 0.01)


def test_apagar_mover_e_copiar_so_a_abertura():
    inteiras = [(0.0, 5.0), (5.0, 10.0), (10.0, 15.0)]
    _p, e, _f = _parede()
    a = _por(e, cj.ABERTURA, **_na_lateral(1.5, 3.5, 2.0, 3.2))
    base = copy.deepcopy(e)
    cm.aplicar(e, cm.apagar(e, list(a.barras.values())))                                    # como o Delete na vista de trabalho
    assert _pedacos(e) == inteiras and len(e.conjuntos_metalicos) == 1
    e = copy.deepcopy(base)
    cm.aplicar(e, cm.mover(e, list(a.barras.values()), 0.0, 10.0))
    assert _pedacos(e) == [(0.0, 5.0), (5.0, 10.0), (10.0, 11.5), (13.5, 15.0)]
    e = copy.deepcopy(base)
    cm.aplicar(e, cm.copiar(e, list(a.barras.values()), 0.0, 5.0))
    assert _pedacos(e) == [(0.0, 1.5), (3.5, 5.0), (5.0, 6.5), (8.5, 10.0), (10.0, 15.0)]
    with pytest.raises(cm.ComandoRecusado, match="fora da parede"):
        cm.mover(e, list(a.barras.values()), 3.0, 0.0)
    e = copy.deepcopy(base)                                                                  # sem a parede, a abertura sai junto
    cm.aplicar(e, cm.apagar(e, list(e.conjuntos_metalicos[0].barras.values())))
    assert not e.barras_metalicas and not e.conjuntos_metalicos
    e = copy.deepcopy(base)                                                                  # as duas juntas: nada se refaz
    dif = cm.mover(e, [b.id for b in e.barras_metalicas], 12.0, 0.0)
    assert len(dif.alterados) == len(e.barras_metalicas) + 2 and not dif.criados and not dif.apagados


def test_perfil_trocado_a_mao_fica():
    _p, e, f = _parede()
    b = _das(e, f)
    b["L3.3"].perfil, b["L2.1"].perfil = "Ue 250 × 85 × 25 × 2,65", "Ue 250 × 85 × 25 × 2,65"
    _por(e, cj.ABERTURA, **_na_lateral(1.5, 3.5, 2.0, 3.2))
    b = _das(e, next(c for c in e.conjuntos_metalicos if c.id == f.id))
    assert [b[k].perfil[:6] for k in ("L3.3", "L2.1", "L2.1b", "L1.1")] == ["Ue 250", "Ue 250", "Ue 250", "Ue 200"]


def test_perfil_da_ombreira_inteira_segue_a_abertura():
    """Dois portões na mesma parede, cada um com o seu perfil; trocado no painel, só o dele muda."""
    outro = "W 310 × 38,7"
    p, e, f = _parede()
    _por(e, cj.ABERTURA, **_na_lateral(11.0, 14.0, 0.0, 4.0), ombreiras=cj.INTEIRAS)
    novo = _por(e, cj.ABERTURA, **PORTAO, ombreiras=cj.INTEIRAS, perfil_inteira=outro)

    def perfis():
        parede = next(c for c in e.conjuntos_metalicos if c.id == f.id)
        return {b.inicio[1]: b.perfil for k, b in _das(e, parede).items() if k.rpartition("|")[2].startswith("O")}
    assert perfis() == {5.5: outro, 9.5: outro, 11.0: "W 200 × 35,9", 14.0: "W 200 × 35,9"}
    novo = next(c for c in e.conjuntos_metalicos if c.id == novo.id)
    cm.aplicar(e, cj.lancar(e, replace(novo, parametros={**novo.parametros, "perfil_inteira": "W 200 × 35,9"})))
    assert set(perfis().values()) == {"W 200 × 35,9"}


@pytest.mark.parametrize("z", (2.8, 4.4))
def test_perfil_trocado_a_mao_fica_no_lugar_quando_a_parede_renumera(z):
    """Longarina do vão de 10 a 15 m trocada; o portão de 5,50 a 9,50 parte o vão do meio e muda a conta dos vãos."""
    p, e, f = _parede()
    b = next(b for b in _das(e, f).values() if _y(b) == (10.0, 15.0) and b.inicio[2] == z)
    trocado = b.perfil = "Ue 250 × 85 × 25 × 2,65"
    _por(e, cj.ABERTURA, **PORTAO, ombreiras=cj.INTEIRAS)
    assert [(_y(x), x.inicio[2]) for x in e.barras_metalicas if x.perfil == trocado] == [((10.0, 15.0), z)]


def test_grupo_de_perfis_fica_nas_mesmas_pecas_quando_a_parede_renumera():
    """MET.21h: as três longarinas do vão de 10 a 15 m num grupo, trocadas juntas; o portão do vão do meio não mexe nelas nem leva o grupo a outra."""
    from estructo.modelo import grupos_de_perfis as gp
    p, e, f = _parede()
    do_vao = [b for b in _das(e, f).values() if _y(b) == (10.0, 15.0)]
    cm.aplicar(e, gp.agrupar(e, [b.id for b in do_vao]))
    outro = "Ue 250 × 85 × 25 × 2,65"
    cm.aplicar(e, gp.espalhar(e, cm.alterar(e, do_vao[0].id, perfil=outro)))
    antes = {b.id: (_y(b), b.inicio[2]) for b in e.barras_metalicas if b.perfil == outro}
    assert len(antes) == 3
    portao = cj.ConjuntoMetalico("AB1", cj.ABERTURA, PORTAO["pontos"], PORTAO["u"], PORTAO["normal"], {"ombreiras": cj.INTEIRAS})
    cm.aplicar(e, gp.espalhar(e, cj.lancar(e, portao)))
    assert {b.id: (_y(b), b.inicio[2]) for b in e.barras_metalicas if b.perfil == outro} == antes
    assert {b.id for b in e.barras_metalicas if b.grupo_perfil} == set(antes)


@pytest.mark.parametrize("copia, vao", (
    (lambda e, ids: cm.espelhar(e, ids, (0.0, 7.5), (1.0, 7.5)), (11.5, 13.5)),
    (lambda e, ids: cm.matriz(e, ids, 0.0, 0, 5.0, 1), (6.5, 8.5)),
    (lambda e, ids: cm.girar(e, ids, (0.0, 7.5), np.pi, apagar_originais=False), (11.5, 13.5)),
    (lambda e, ids: cm.matriz_polar(e, ids, (0.0, 7.5), 2, np.pi), (11.5, 13.5)),
))
def test_copias_da_abertura_abrem_a_parede(copia, vao):
    """A longarina a 2,80 m, dentro da janela de 2,00 a 3,20 m, sai do vão da cópia e nenhum pedaço se repete."""
    p, e, f = _parede()
    a = _por(e, cj.ABERTURA, **_na_lateral(1.5, 3.5, 2.0, 3.2))
    antes = copy.deepcopy(e)
    cm.aplicar(e, copia(e, list(a.barras.values())))
    trechos = sorted(_y(b) for b in e.barras_metalicas if b.funcao == bm.LONGARINA and b.inicio[0] == b.fim[0] == 0.0 and b.inicio[2] == 2.8)
    assert not any(p < vao[1] - 1e-6 and q > vao[0] + 1e-6 for p, q in trechos)
    assert all(q <= r + 1e-6 for (_, q), (r, _) in zip(trechos, trechos[1:]))
    assert sum(q - p for p, q in trechos) == pytest.approx(15.0 - 4.0)
    assert len(e.conjuntos_metalicos) == len(antes.conjuntos_metalicos) + 1


def test_corrente_nao_acaba_na_longarina_que_saiu():
    _p, e, f = _parede(linhas=1)
    _por(e, cj.ABERTURA, **_na_lateral(1.5, 3.5, 2.0, 2.73))
    b = _das(e, next(c for c in e.conjuntos_metalicos if c.id == f.id))
    assert not [k for k in b if k[:2] in ("C1", "E1", "I1")] and "E2.1.2" in b


# --- vento ----------------------------------------------------------------------------------------------------------
def _forca(p, e, caso_="Vento 0°"):
    """{nome: força do caso na direção x, em kN} das peças da parede e a reação somada."""
    s, resultados = pdm.portico_resolvido(p, e)[:2]
    caso, geo = next(c.id for c in s.casos if c.id.startswith(caso_)), _Geometria(s)
    nomes, por = {b.id: b.nome for b in e.barras_metalicas} | {q.id: q.nome for q in e.pilares}, defaultdict(float)
    for c in s.cargas:
        if c.caso == caso and hasattr(c, "q") and c.origem and c.origem[0].elemento_id in nomes:
            a, b = c.trecho or (0.0, geo.trecho(c.barra_id)[2])
            por[nomes[c.origem[0].elemento_id]] += c.q[0] * (b - a)
    return por, sum(np.array(v[:2]) for v in resultados[caso].reacoes.values())


@pytest.fixture(scope="module")
def fechada():
    p, e, _f = _parede()
    _vento(e)
    return _forca(p, e)


def _com(folha):
    p, e, _f = _parede(janela={"folha": folha}, portao={"folha": folha})
    _vento(e)
    por, reacao = _forca(p, e)
    return p, e, por, reacao


def test_folha_apoiada_em_cima_e_embaixo(fechada):
    _p, _e, por, reacao = _com(cj.FOLHA_EM_PE)
    pr = fechada[0]["FE1-L2.1"] / (5.0 * 1.6)                                                 # kN/m² na parede fechada
    # verga da janela: do meio dela (2,10) ao meio da longarina de cima (2,70); peitoril: de 1,40 a 2,10; 2,00 m de largura
    assert (por["AB1-V"], por["AB1-P"]) == pytest.approx((pr * 2 * 0.6, pr * 2 * 0.7), rel=1e-6)
    # verga do portão: do meio dele, 2,00, a 4,20 m, em 4,00 m
    assert por["AB2-V"] == pytest.approx(pr * 4 * 2.2, rel=1e-6)
    # a longarina de baixo do vão da janela: 0,60 a 2,00 m, e só até 1,40 m embaixo da janela
    assert por["FE1-L1.1"] == pytest.approx(pr * (3 * 1.4 + 2 * 0.8), rel=1e-6)
    # a pressão na parede inteira não muda, nem o total do arrasto
    assert sum(por.values()) == pytest.approx(sum(fechada[0].values()), rel=0.005) and reacao == pytest.approx(fechada[1], abs=1e-3)


def test_folha_apoiada_nos_lados(fechada):
    _p, _e, por, reacao = _com(cj.FOLHA_NOS_LADOS)
    pr = fechada[0]["FE1-L2.1"] / (5.0 * 1.6)
    assert [por[k] for k in ("FE1-O1", "FE1-O2", "AB1-O1", "AB1-O2")] == pytest.approx([pr * 2 * 4, pr * 2 * 4, pr * 1 * 1, pr * 1 * 1], rel=1e-6)
    assert por["AB2-V"] == pytest.approx(pr * 4 * 0.2, rel=1e-6)                                # só a telha até a longarina de cima
    assert sum(por.values()) == pytest.approx(sum(fechada[0].values()), rel=0.005) and reacao == pytest.approx(fechada[1], abs=1e-3)


def test_vao_sem_folha_nao_leva_pressao(fechada):
    _p, _e, por, reacao = _com(cj.SEM_FOLHA)
    pr = fechada[0]["FE1-L2.1"] / (5.0 * 1.6)
    assert not {"FE1-O1", "FE1-O2", "AB1-O1", "AB1-O2"} & set(por)
    assert sum(fechada[0].values()) - sum(por.values()) == pytest.approx(pr * (2 * 1 + 4 * 4), rel=0.01)
    assert reacao == pytest.approx(fechada[1], abs=1e-3)


def test_as_pecas_da_abertura_sao_verificadas():
    p, e, _por_peca, _r = _com(cj.FOLHA_NOS_LADOS)
    r = {q.nome: q for q in ve.verificar(p, e, pdm.portico_resolvido(p, e)).perfis}
    assert all(r[n].verificado and r[n].aproveitamento > 0 for n in ("AB1-V", "AB1-P", "AB1-O1", "AB1-O2", "AB2-V", "FE1-O1", "FE1-O2"))


def test_contraventamento_no_vao_da_porta_sai_em_aviso():
    p, e, _f = _parede(janela={})
    _por(e, cj.VERTICAL, [(0.0, 5.0, 0.0), (0.0, 10.0, 0.0), (0.0, 10.0, 6.0), (0.0, 5.0, 6.0)], u=(0.0, 1.0, 0.0), normal=(1.0, 0.0, 0.0))
    assert ma.atravessadas(e) == []
    _por(e, cj.ABERTURA, **_na_lateral(5.5, 6.4, 0.0, 2.1))                                   # a diagonal sobe de y = 5 e sai do vão em y = 6,4 a 1,68 m
    esperado = ["AB2: CV1-D1.1 passa pelo vão. Mude a abertura ou o contraventamento."]
    assert ma.atravessadas(e) == esperado and esperado[0] in ve.verificar(p, e, pdm.portico_resolvido(p, e)).avisos


# --- pressão interna ------------------------------------------------------------------------------------------------
def test_abertura_dominante_usa_o_ce_do_lugar_dela():
    """NBR 6123:2023, 6.3.2.1 c: com o portão aberto, cpi é o Ce da face em cada vento: o de barlavento, o de sotavento e, com o vento ao longo da
    parede, os dos trechos em que ele cai."""
    p, e, _f = _parede(portao={"aberta": True})
    _vento(e)
    maior, menor, nomes = vpa.cpi_das_aberturas(e)
    a, b, h = 15.0, 12.0, 6.0
    f = vpa.paredes(e)[0][0]
    assert (f.a, f.b, f.h) == pytest.approx((a, b, h), abs=0.3)
    frente, tras = vp.frontais(False, f.a, f.b, f.h)
    lados = [ce for _ate, ce in vp.laterais(True, f.a, f.b, f.h)]
    assert nomes == ["AB1"] and maior == pytest.approx(max(frente, tras)) and tras >= menor >= min(lados)
    aviso = [x for x in vpa.avisos_do_edificio(e) if x.startswith("Pressão interna")]
    assert len(aviso) == 1 and "AB1" in aviso[0]
    e.vento.cpi_max, e.vento.cpi_min = vpa.cpi_a_adotar(e)
    assert not vpa.da_abertura_dominante(e) and e.vento.cpi_max >= 0.6 and e.vento.cpi_min <= -0.5


def test_aviso_da_abertura_dominante_so_com_o_vento_do_telhado():
    _p, e, _f = _parede(portao={"aberta": True})
    _vento(e, paredes=False, cobertura=True)
    assert [x for x in vcb.avisos_do_edificio(e) if x.startswith("Pressão interna: com a abertura aberta (AB1)")]
    e.pilares[-1].x -= 6.0                                                                   # planta que não é retangular
    e.pavimentos[1].vigas.clear()
    assert vpa.cpi_das_aberturas(e) is None and [x for x in vcb.avisos_do_edificio(e) if "não foi calculado" in x and "AB1" in x]


def test_porta_fechada_no_vento_forte_nao_muda_o_cpi():
    _p, e, _f = _parede(janela={}, portao={})
    _vento(e)
    assert vpa.cpi_das_aberturas(e) is None and vpa.cpi_a_adotar(e) is None and not vpa.da_abertura_dominante(e)


def test_portao_no_oitao_entre_montantes():
    p, e, *_ = _com_tercas()
    _vento(e)
    _por(e, cj.FECHAMENTO, **OITAO)
    _por(e, cj.ABERTURA, [(4.0, 0.0, 0.0), (8.0, 0.0, 0.0), (8.0, 0.0, 4.5), (4.0, 0.0, 4.5)], ombreiras=cj.INTEIRAS)
    f = _das(e, e.conjuntos_metalicos[-2])
    # sem o montante do meio do vão, as ombreiras sobem até a cobertura: 6,50 m no beiral e 7,10 na cumeeira, a 6 m
    assert {k: round(b.fim[2], 3) for k, b in f.items() if k[0] in "MO"} == {"O1": 6.9, "O2": 6.9}
    r = ve.verificar(p, e, pdm.portico_resolvido(p, e))
    assert all(q.verificado for q in r.perfis if q.nome.startswith(("FE", "AB")))


# --- na tela --------------------------------------------------------------------------------------------------------
def test_pela_vista_de_trabalho_e_na_aba_vento(qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas.vento_cobertura import DIGITADO, PELAS_LANCADAS, GrupoVentoCobertura
    p, e, _f = _parede()
    _vento(e)
    janela = JanelaPrincipal()
    qtbot.addWidget(janela)
    janela.show()
    janela.definir_projeto(p)
    w = janela.abrir_macro_metalica(cj.ABERTURA)
    qtbot.waitExposed(w)
    lateral = next(v for v in w.vistas if abs(v.normal[0]) > 0.9 and abs(v.origem[0]) < 0.01)
    w.abrir_vista(lateral)
    w._pontos_marcados(w.quadro.ferramenta, [(0.0, 5.5, 0.0), (0.0, 7.5, 2.1)])
    assert w.macro.nome == "AB1" and w.macro.barras["V"] and w.painel.botao_soltar.isHidden() and not w.painel.botao_apagar.isHidden()
    w.painel.campos["aberta"].setChecked(True)
    assert w.aplicar_macro()
    grupo = GrupoVentoCobertura(e.vento)
    qtbot.addWidget(grupo)
    grupo.mostrar(e, e.vento)
    textos = [grupo.aberturas.itemText(k) for k in range(grupo.aberturas.count())]
    assert textos[-2:] == [PELAS_LANCADAS, DIGITADO] and "Pressão interna" in grupo.quadro.text()
    grupo.aberturas.setCurrentIndex(len(textos) - 2)
    assert grupo.valores()[1:3] == vpa.cpi_a_adotar(e) and grupo.aberturas.currentText() == PELAS_LANCADAS
    w.apagar_macro()
    assert [c.tipo for c in e.conjuntos_metalicos] == [cj.FECHAMENTO]
    grupo.mostrar(e, e.vento)
    assert grupo.aberturas.currentText() == DIGITADO and PELAS_LANCADAS not in [grupo.aberturas.itemText(k) for k in range(grupo.aberturas.count())]
