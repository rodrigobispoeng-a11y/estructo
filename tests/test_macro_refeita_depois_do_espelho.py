"""AUD (D-4242): a macro refeita depois de girar ou espelhar a planta deixa a seção das barras para o lado em que o giro ou o espelho a pôs.

Oráculo: o contorno de cada barra é, ponto a ponto, o de antes transformado à mão (reflexo ou giro da planta).
"""
from __future__ import annotations

import copy
import json
import math

import numpy as np
import pytest

from estructo.geometria import pecas_de_aco as pa
from estructo.modelo import comandos as cm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo.arquivo_provisorio import de_dicionario, para_dicionario
from tests.test_macros_metalicas_met20d import H, PASSO, VAO, _das, _galpao, _por, _superiores, _tesoura

U, UE, L = "U 200 × 75 × 4,75", "Ue 200 × 75 × 25 × 2,65", 'L 2" × 1/4"'
ESPELHO_X = (lambda q: (40.0 - q[0], q[1], *q[2:]), lambda e, ids: cm.espelhar(e, ids, (20.0, 0.0), (20.0, 1.0), apagar_originais=True))
ESPELHO_Y = (lambda q: (q[0], 40.0 - q[1], *q[2:]), lambda e, ids: cm.espelhar(e, ids, (0.0, 20.0), (1.0, 20.0), apagar_originais=True))
MEIA_VOLTA = (lambda q: (-q[0], -q[1], *q[2:]), lambda e, ids: cm.girar(e, ids, (0.0, 0.0), math.pi))
QUARTO = (lambda q: (q[1], -q[0], *q[2:]), lambda e, ids: cm.girar(e, ids, (0.0, 0.0), -math.pi / 2))


def _tudo(e) -> list[str]:
    return [*(b.id for b in e.barras_metalicas), *(p.id for p in e.pilares), *(v.id for v in e.pavimentos[1].vigas)]


def _macro(tipo):
    _p, e = _galpao()
    if tipo == cj.TESOURA:
        return e, _tesoura(e, montante=L, diagonal=L)
    if tipo == cj.PILAR:
        return e, _por(e, tipo, [(20.0, 0.0, 0.0), (20.0, 0.0, H)], banzo=U, trelicado=cj.TRAVESSAS)
    if tipo == cj.FECHAMENTO:
        return e, _por(e, tipo, [(0.0, 0.0, 0.0), (0.0, 3 * PASSO, 0.0), (0.0, 3 * PASSO, H), (0.0, 0.0, H)], u=(0.0, 1.0, 0.0),
                       normal=(-1.0, 0.0, 0.0), perfil=UE, perfil_montante=U, vao_maximo=3.0)
    t = _tesoura(e)
    if tipo == cj.CORRENTES:
        return e, _por(e, tipo, base=_por(e, cj.TERCAS, base=_superiores(t), perfil=U).barras.values(), perfil=L)
    return e, _por(e, tipo, base=_superiores(t), **({"perfil": U} if tipo == cj.TERCAS else {"perfil": L}))


def _contornos(e, c, como=lambda q: q) -> dict:
    """{lugar da barra: os cantos das duas faces de ponta}."""
    saida = {}
    for b in _das(e, c).values():
        cantos = np.vstack([np.vstack(x.faces[:2]) for x in pa.prismas(e, {b.id}, inteiras=True)])
        saida[frozenset(tuple(round(x, 2) + 0.0 for x in como(p)) for p in (b.inicio, b.fim))] = np.array([como(tuple(q)) for q in cantos])
    return saida


def _iguais(a: dict, b: dict) -> None:
    assert a.keys() == b.keys()
    for k, alvo in a.items():
        assert all(np.min(np.linalg.norm(b[k] - q, axis=1)) < 3e-5 for q in alvo), sorted(k)


def _refazer(e, c, **valores):
    y = copy.deepcopy(next(x for x in e.conjuntos_metalicos if x.id == c.id))
    y.parametros.update(valores)
    cm.aplicar(e, cj.lancar(e, y))
    return next(x for x in e.conjuntos_metalicos if x.id == c.id)


@pytest.mark.parametrize("como, comando", [ESPELHO_X, ESPELHO_Y, MEIA_VOLTA, QUARTO], ids=["espelho em X", "espelho em Y", "180°", "-90°"])
@pytest.mark.parametrize("tipo", [cj.TESOURA, cj.TERCAS, cj.COBERTURA, cj.PILAR, cj.CORRENTES, cj.FECHAMENTO])
def test_refazer_nao_vira_a_secao(tipo, como, comando):
    e, c = _macro(tipo)
    alvo = _contornos(e, c, como)
    cm.aplicar(e, comando(e, _tudo(e)))
    c = next(x for x in e.conjuntos_metalicos if x.id == c.id)
    _iguais(alvo, _contornos(e, c))
    _iguais(alvo, _contornos(e, _refazer(e, c)))


@pytest.mark.parametrize("como, comando", [ESPELHO_X, ESPELHO_Y, MEIA_VOLTA, QUARTO], ids=["espelho em X", "espelho em Y", "180°", "-90°"])
@pytest.mark.parametrize("antes, depois", [({"quantidade": 2}, {"quantidade": 4}), ({}, {"inclinacao": 0.2}), ({}, {"trelicado": "Howe"}),
                                           ({}, {"alma": "Deitada"}), ({}, {"painel": 1.0, "beiral": 0.5}), ({}, {"montante": 'L 2.1/2" × 1/4"'})])
def test_mudar_a_tesoura_espelhada_e_o_mesmo_que_espelhar_a_mudada(antes, depois, como, comando):
    """As barras novas, e as que mudam de lugar, ficam para o lado das que já estavam: o resultado é o reflexo da macro lançada já com a mudança."""
    alvo = None
    for valores in ({**antes, **depois}, antes):
        _p, e = _galpao()
        t = _tesoura(e, **{"montante": L, "diagonal": L, **valores})
        c = _por(e, cj.TERCAS, base=_superiores(t), perfil=U)
        if alvo is None:
            alvo = _contornos(e, t, como), _contornos(e, c, como)
    cm.aplicar(e, comando(e, _tudo(e)))
    t = _refazer(e, t, **depois)
    _iguais(alvo[0], _contornos(e, t))
    _iguais(alvo[1], _contornos(e, next(x for x in e.conjuntos_metalicos if x.id == c.id)))


def test_barra_de_prumo_girada_a_mao_continua_girada():
    """O montante girado de um quarto de volta fica com o giro dele; os outros, e a repetição nova, com o da macro."""
    _p, e = _galpao()
    t = _tesoura(e, quantidade=2)
    b = _das(e, t)["1|M1"]
    cm.aplicar(e, cm.alterar(e, b.id, angulo=math.pi / 2))
    das = _das(e, _refazer(e, t, quantidade=3))
    assert das["1|M1"].id == b.id and das["1|M1"].angulo == pytest.approx(math.pi / 2)
    assert {x.angulo for k, x in das.items() if "|M" in k and k != "1|M1"} == {0.0}


@pytest.mark.parametrize("tipo, antes, depois", [
    (cj.TESOURA, {}, {"trelicado": "Fink"}), (cj.TESOURA, {}, {"trelicado": "Belga"}), (cj.TESOURA, {}, {"trelicado": "Polonceau"}),
    (cj.TESOURA, {}, {"alma": "Deitada"}), (cj.PILAR, {"linha": cj.BANZO_1}, {"linha": cj.BANZO_2}), (cj.FECHAMENTO, {}, {"vao_maximo": 1.5})])
def test_mudar_sem_girar_e_o_mesmo_que_lancar_ja_mudada(tipo, antes, depois):
    """O sentido que muda com os parâmetros é da macro: só o giro e o espelho da planta viram a seção."""
    e, c = _macro(tipo)
    c = _refazer(e, c, **antes)
    alvo = _contornos(e, c)
    voltar = {k: c.parametros[k] for k in depois}
    novo = _refazer(e, c, **depois)
    feitas = {k: (b.inicio, b.fim, b.angulo) for k, b in _das(e, novo).items()}
    zero = cj.gerar(novo, (), **cj.entorno(e))
    assert feitas == {k: (b.inicio, b.fim, b.angulo) for k, b in zero.items()}
    _iguais(alvo, _contornos(e, _refazer(e, novo, **voltar)))


OBLIQUO = (lambda q: (q[1], q[0], *q[2:]), lambda e, ids: cm.espelhar(e, ids, (0.0, 0.0), (1.0, 1.0), apagar_originais=True))
ANTI_HORARIO = (lambda q: (-q[1], q[0], *q[2:]), lambda e, ids: cm.girar(e, ids, (0.0, 0.0), math.pi / 2))
TRINTA = (lambda q: (q[0] * math.sqrt(3) / 2 - q[1] / 2, q[0] / 2 + q[1] * math.sqrt(3) / 2, *q[2:]), lambda e, ids: cm.girar(e, ids, (0.0, 0.0), math.pi / 6))


@pytest.mark.parametrize("como, comando", [ESPELHO_X, ESPELHO_Y, MEIA_VOLTA, QUARTO, OBLIQUO, ANTI_HORARIO, TRINTA],
                         ids=["espelho em X", "espelho em Y", "180°", "-90°", "espelho a 45°", "90°", "30°"])
@pytest.mark.parametrize("tipo, antes, depois", [
    (cj.COBERTURA, {"arranjo": cj.DIAGONAL}, {}), (cj.COBERTURA, {"vaos": cj.LISTA, "lista": "1"}, {}),
    (cj.COBERTURA, {"vaos": cj.LISTA, "lista": "1"}, {"lista": "2", "arranjo": cj.DIAGONAL}), (cj.COBERTURA, {}, {"escoras": True, "perfil_escora": U}),
    (cj.MAOS, {"lados": cj.UM_LADO}, {}), (cj.MAOS, {}, {"lados": cj.UM_LADO})])
def test_os_vaos_e_os_lados_se_contam_do_mesmo_pilar(tipo, antes, depois, como, comando):
    """O contraventamento e a mão-francesa contam pelos eixos da planta, que giram e se espelham com a macro: o resultado é o reflexo da lançada já
    com a mudança."""
    alvo = None
    for valores in ({**antes, **depois}, antes):
        _p, e = _galpao()
        base = _superiores(_tesoura(e))
        _por(e, cj.TERCAS, base=base, perfil=U)
        c = _por(e, tipo, base=base, perfil=L, **valores)
        alvo = _contornos(e, c, como) if alvo is None else alvo
    cm.aplicar(e, comando(e, _tudo(e)))
    _iguais(alvo, _contornos(e, _refazer(e, c, **depois)))


def test_os_eixos_da_macro_se_guardam_e_voltam():
    p, e = _galpao()
    c = _por(e, cj.COBERTURA, base=_superiores(_tesoura(e)), arranjo=cj.DIAGONAL)
    assert c.eixos == ()
    cm.aplicar(e, ESPELHO_X[1](e, _tudo(e)))
    c = next(x for x in e.conjuntos_metalicos if x.id == c.id)
    assert c.eixos == ((-1.0, 0.0), (0.0, 1.0))
    assert next(x for x in de_dicionario(json.loads(json.dumps(para_dicionario(p)))).edificios[0].conjuntos_metalicos if x.id == c.id) == c
    cm.aplicar(e, ESPELHO_X[1](e, _tudo(e)))
    assert next(x for x in e.conjuntos_metalicos if x.id == c.id).eixos == ()


@pytest.mark.parametrize("angulo", [0.7, -1.2, 2.4, math.radians(37)])
@pytest.mark.parametrize("espelho", [False, True])
@pytest.mark.parametrize("tipo, valores", [(cj.TERCAS, {"perfil": U}), (cj.COBERTURA, {"arranjo": cj.DIAGONAL, "perfil": L}), (cj.MAOS, {"lados": cj.UM_LADO, "perfil": L})])
def test_porticos_ao_longo_de_y_em_angulo_qualquer(tipo, valores, espelho, angulo):
    """O pórtico em Y é o caso em que um resto de conta trocaria o sentido: a tesoura refeita vem arredondada a 1e-6 m."""
    _p, e = _galpao()
    t = _tesoura(e)
    cm.aplicar(e, ANTI_HORARIO[1](e, _tudo(e)))
    base = _superiores(next(x for x in e.conjuntos_metalicos if x.id == t.id))
    c = _por(e, cj.TERCAS, base=base, perfil=U)
    c = c if tipo == cj.TERCAS else _por(e, tipo, base=base, **valores)
    s, k = math.sin(angulo), math.cos(angulo)

    def como(q):
        x = -q[0] if espelho else q[0]
        return (x * k - q[1] * s, x * s + q[1] * k, *q[2:])
    alvo = _contornos(e, c, como)
    if espelho:
        cm.aplicar(e, cm.espelhar(e, _tudo(e), (0.0, 0.0), (0.0, 1.0), apagar_originais=True))
    cm.aplicar(e, cm.girar(e, _tudo(e), (0.0, 0.0), angulo))
    _refazer(e, t, inclinacao=t.parametros.get("inclinacao", cj.padroes(cj.TESOURA)["inclinacao"]))
    feito = _contornos(e, _refazer(e, c))
    assert len(alvo) == len(feito)
    for lugar, cantos in alvo.items():                       # o lugar pode mudar no último centímetro do arredondamento
        outro = min(feito, key=lambda x: np.linalg.norm(np.sum(sorted(x), axis=0) - np.sum(sorted(lugar), axis=0)))
        assert all(np.min(np.linalg.norm(feito[outro] - q, axis=1)) < 1e-4 for q in cantos), sorted(lugar)


@pytest.mark.parametrize("como, comando", [ESPELHO_X, ESPELHO_Y, MEIA_VOLTA, QUARTO], ids=["espelho em X", "espelho em Y", "180°", "-90°"])
def test_duas_naves_com_calha_se_refazem_no_reflexo(como, comando):
    """AS.9n e AS.9o: as terças abertas para a cumeeira, as da calha com a escora embaixo, as correntes e o contraventamento que lê a terça de cima."""
    from tests.test_calha_entre_aguas_as9o import naves
    e = naves(travada=True)[1]
    macros = [c for c in e.conjuntos_metalicos if c.tipo in (cj.TERCAS, cj.COBERTURA, cj.CORRENTES)]
    alvo = {c.id: _contornos(e, c, como) for c in macros}
    cm.aplicar(e, comando(e, _tudo(e)))
    for c in macros:
        _refazer(e, c)
    for c in e.conjuntos_metalicos:
        if c.id in alvo:
            _iguais(alvo[c.id], _contornos(e, c))
