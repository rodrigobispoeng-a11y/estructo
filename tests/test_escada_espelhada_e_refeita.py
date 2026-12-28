"""AUD (D-4243): a escada e o guarda-corpo feitos por macro, espelhados e depois refeitos, ficam no reflexo do que eram.

Oráculo: os cantos de cada perfil e de cada chapa são os de antes refletidos à mão.
"""
from __future__ import annotations

import copy

import numpy as np
import pytest

from estructo.geometria import pecas_de_aco as pa
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo.arquivo_provisorio import de_dicionario, para_dicionario
from tests.test_escada_metalica_as5 import VIGA, _com_viga, _escada
from tests.test_macros_metalicas_met20d import _das, _por

EIXOS = [((20.0, 0.0), (20.0, 1.0)), ((0.0, 20.0), (1.0, 20.0))]


def _reflexo(eixo):
    return (lambda q: (40.0 - q[0], q[1], q[2])) if eixo[0][0] else (lambda q: (q[0], 40.0 - q[1], q[2]))


def _cantos(e, c, como=lambda q: q) -> dict[str, list]:
    """Os cantos das pontas de cada barra e os de cada chapa da macro, em nuvem de pontos."""
    peca = lambda ps: np.array([como(tuple(q)) for q in ps])  # noqa: E731
    barras = [peca(np.vstack([np.vstack(x.faces[:2]) for x in pa.prismas(e, {i}, inteiras=True)])) for i in c.barras.values()]
    chapas = [peca([x.ponto(*q, z) for q in x.contorno for z in x.faixa]) for x in e.chapas_metalicas if x.id in c.criadas.values()]
    return {"barras": barras, "chapas": chapas}


def _iguais(alvo: dict, feito: dict) -> None:
    for tipo in alvo:
        assert len(alvo[tipo]) == len(feito[tipo])
        sobram = list(feito[tipo])
        for p in alvo[tipo]:
            k = next((k for k, q in enumerate(sobram) if len(p) == len(q) and np.linalg.norm(p[:, None] - q[None], axis=2).min(axis=1).max() < 2e-4), None)
            assert k is not None, (tipo, p.mean(axis=0).round(3))
            sobram.pop(k)


def _uma(e, c):
    return next(x for x in e.conjuntos_metalicos if x.id == c.id)


def _espelhar(e, eixo, copiar: bool, *macros) -> list:
    """As macros espelhadas, ou as cópias delas."""
    ja, ids = {x.id for x in e.conjuntos_metalicos}, [*(b.id for b in e.barras_metalicas), *(p.id for p in e.pilares), *(v.id for v in e.pavimentos[-1].vigas)]
    cm.aplicar(e, cm.espelhar(e, ids, *eixo, apagar_originais=not copiar))
    if not copiar:
        return [_uma(e, c) for c in macros]
    novas = [x for x in e.conjuntos_metalicos if x.id not in ja]
    return [next(x for x in novas if x.tipo == c.tipo) for c in macros]


def _refazer(e, c, **valores):
    y = copy.deepcopy(_uma(e, c))
    y.parametros.update(valores)
    cm.aplicar(e, cj.lancar(e, y))
    return _uma(e, c)


def _na_escada(e):
    c = _escada(e, linha=cj.NA_ESQUERDA)
    return _por(e, cj.GUARDA_CORPO, base=[c.barras["LE1"]], desvio=0.01), c


def _na_barra(e):
    b = bm.BarraMetalica("B1", inicio=(2.0, -5.0, 6.0), fim=(6.0, -5.0, 6.0), perfil=VIGA, funcao="Viga de cobertura")
    e.barras_metalicas.append(b)
    return _por(e, cj.GUARDA_CORPO, base=[b.id], lado="À direita", desvio=0.02), None


def _na_viga(e):
    return _por(e, cj.GUARDA_CORPO, base=[e.pavimentos[-1].vigas[-1].id], lado="À direita", desvio=0.02), None


def _na_escada_e_na_viga(e):
    """Do lance para a viga do pavimento: o lado do lance vem da escada, e o da viga, do parâmetro."""
    c = _escada(e, linha=cj.NA_ESQUERDA)
    return _por(e, cj.GUARDA_CORPO, base=[c.barras["LE1"], e.pavimentos[-1].vigas[-1].id], lado="À direita"), c


@pytest.mark.parametrize("copiar", [False, True])
@pytest.mark.parametrize("eixo", EIXOS)
@pytest.mark.parametrize("fazer", [_na_escada, _na_barra, _na_viga, _na_escada_e_na_viga])
def test_guarda_corpo_espelhado_se_refaz_do_mesmo_lado(fazer, eixo, copiar):
    _p, e = _com_viga()
    g, _c = fazer(e)
    alvo = _cantos(e, g, _reflexo(eixo))
    g, = _espelhar(e, eixo, copiar, g)
    _iguais(alvo, _cantos(e, g))
    _iguais(alvo, _cantos(e, _refazer(e, g)))


@pytest.mark.parametrize("copiar", [False, True])
@pytest.mark.parametrize("eixo", EIXOS)
@pytest.mark.parametrize("v", [{}, {"degrau": cj.DE_GRADE, "patamares": "1"}, {"prender": cj.SOLDADO}])
def test_escada_espelhada_se_refaz_no_lugar_e_o_guarda_corpo_com_ela(v, eixo, copiar):
    """Com a linha marcada na esquerda, que no reflexo é a direita. Mudar a largura depois leva o guarda-corpo para o lado dele."""
    alvos = []
    for largura in (1.40, 1.00):
        _p, e = _com_viga()
        g, c = _na_escada(e)
        c = _refazer(e, c, largura=largura, **v)
        alvos.append([_cantos(e, _uma(e, x), _reflexo(eixo)) for x in (c, g)])
    c, g = _espelhar(e, eixo, copiar, c, g)
    for x, alvo in zip((c, g), alvos[1]):
        _iguais(alvo, _cantos(e, x))
    c = _refazer(e, c)
    for x, alvo in zip((c, g), alvos[1]):
        _iguais(alvo, _cantos(e, _uma(e, x)))
    c = _refazer(e, c, largura=1.40)
    for x, alvo in zip((c, g), alvos[0]):
        _iguais(alvo, _cantos(e, _uma(e, x)))


def test_a_esquerda_de_quem_sobe_e_sempre_a_longarina_le():
    p, e = _com_viga()
    _g, c = _na_escada(e)
    c, = _espelhar(e, EIXOS[0], False, c)
    das = _das(e, c)
    # no reflexo por x = 20 a escada continua subindo para +y: a esquerda é −x
    assert das["LE1"].inicio[0] < das["LD1"].inicio[0]
    placa = {k: next(x for x in e.chapas_metalicas if x.id == c.criadas[k]) for k in ("PBE", "PBD", "DG1E", "DG1D")}
    assert placa["PBE"].origem[0] < placa["PBD"].origem[0] and placa["DG1E"].origem[0] < placa["DG1D"].origem[0]
    lido = de_dicionario(para_dicionario(p))
    assert next(x for x in lido.edificios[0].conjuntos_metalicos if x.id == c.id) == c


@pytest.mark.parametrize("eixo", EIXOS)
@pytest.mark.parametrize("tipo, pontos, v", [(cj.HELICOIDAL, [(3.0, 3.0, 0.0), (4.0, 3.0, 0.0)], {"inicio": 0.4}),
                                             (cj.HELICOIDAL, [(3.0, 3.0, 3.6), (3.0, 3.0, 0.0)], {"sentido": cj.HORARIO}),
                                             (cj.MARINHEIRO, [(6.0, 0.0, 0.0), (6.0, 0.0, 6.0)], {"lado": cj.A_ESQUERDA, "gaiola": cj.SEM_GAIOLA})])
def test_helicoidal_e_marinheiro_espelhadas_se_refazem_no_lugar(tipo, pontos, v, eixo):
    _p, e = _com_viga()
    c = _por(e, tipo, pontos, **v)
    alvo = _cantos(e, c, _reflexo(eixo))
    c, = _espelhar(e, eixo, False, c)
    _iguais(alvo, _cantos(e, c))
    _iguais(alvo, _cantos(e, _refazer(e, c)))


@pytest.mark.parametrize("eixo", EIXOS)
def test_na_marinheiro_cada_peca_troca_de_chave_com_o_lado(eixo):
    """Refazer deixa cada peça onde o espelho a pôs, com o mesmo id: antes o montante da esquerda e o da direita trocavam de lugar."""
    _p, e = _com_viga()
    c, = _espelhar(e, eixo, False, _por(e, cj.MARINHEIRO, [(6.0, 0.0, 0.0), (6.0, 0.0, 6.0)]))
    da_gaiola = {i for k, i in c.criadas.items() if k.startswith("GV")}               # as barras verticais da gaiola se contam em volta, sem lado

    def lugares():
        chapas = {x.id: tuple(np.round(x.origem, 3) + 0.0) for x in e.chapas_metalicas if x.id not in da_gaiola}
        parafusos = {x.id: sorted(tuple(np.round(q, 3) + 0.0) for q in x.lugares) for x in e.parafusos_metalicos}
        return {i: frozenset(tuple(np.round(p, 3) + 0.0) for p in (b.inicio, b.fim)) for i, b in _das(e, c).items()} | chapas | parafusos
    antes = lugares()
    assert {"ME", "MD", "BE1", "BD1"} <= set(c.barras)
    c = _refazer(e, c)
    assert lugares() == antes


def _em_l_ou_u(forma, giro, **v):
    from tests.test_escada_com_giro_as11 import _escada as escada
    from tests.test_escada_com_giro_as11 import _mezanino
    _p, e = _mezanino()
    return e, escada(e, forma, giro, **v)


def _de_longarina_central():
    from tests.test_escada_central_as11d import _central
    _p, e, c = _central(linha=cj.NA_ESQUERDA)
    return e, c


@pytest.mark.parametrize("copiar", [False, True])
@pytest.mark.parametrize("eixo", EIXOS)
@pytest.mark.parametrize("qual", [lambda: _em_l_ou_u(cj.EM_U, cj.VIRA_A_ESQUERDA, linha=cj.NA_ESQUERDA), lambda: _em_l_ou_u(cj.EM_L, cj.VIRA_A_DIREITA),
                                  lambda: _em_l_ou_u(cj.EM_L, cj.VIRA_A_ESQUERDA, linha=cj.NA_DIREITA), _de_longarina_central],
                         ids=["em U", "em L à direita", "em L à esquerda", "central"])
def test_escada_com_giro_e_central_espelhadas_se_refazem_no_reflexo(qual, eixo, copiar):
    """As escadas da AS.11, que entraram na main depois da D-4243."""
    e, c = qual()
    alvo = _cantos(e, c, _reflexo(eixo))
    d, = _espelhar(e, eixo, copiar, c)
    d = _refazer(e, d)
    _iguais(alvo, _cantos(e, d))


@pytest.mark.parametrize("copiar", [False, True])
@pytest.mark.parametrize("eixo", EIXOS)
@pytest.mark.parametrize("apoios", [("V2",), ("1.LD1", "VD", "V2", "VE", "2.LD1")], ids=["só a de trás", "em volta"])
def test_guarda_corpo_no_patamar_se_refaz_do_lado_de_dentro(apoios, eixo, copiar):
    e, c = _em_l_ou_u(cj.EM_U, cj.VIRA_A_ESQUERDA)
    g = _por(e, cj.GUARDA_CORPO, base=[c.barras[k] for k in apoios])
    alvo = _cantos(e, g, _reflexo(eixo))
    _c, h = _espelhar(e, eixo, copiar, c, g)
    _iguais(alvo, _cantos(e, _refazer(e, h)))


def _lugares(e, *macros) -> dict[str, np.ndarray]:
    """Os pontos de cada peça das macros, pelo id."""
    ids = {i for c in macros for i in (*c.barras.values(), *c.criadas.values())}
    barras = {b.id: np.array([b.inicio, b.fim]) for b in e.barras_metalicas}
    chapas = {x.id: np.mean([x.ponto(*q, 0.0) for q in x.contorno], axis=0, keepdims=True) for x in e.chapas_metalicas}
    parafusos = {x.id: np.array(x.lugares) for x in e.parafusos_metalicos}
    return {i: p for i, p in (barras | chapas | parafusos).items() if i in ids}


def _no_lugar(antes: dict, depois: dict) -> None:
    """Cada id nos mesmos pontos, em qualquer ordem, com a folga de `_iguais`."""
    assert antes.keys() == depois.keys()
    for i, p in antes.items():
        longe = np.linalg.norm(p[:, None] - depois[i][None], axis=2)
        assert max(longe.min(axis=1).max(), longe.min(axis=0).max()) < 2e-4, (i, p, depois[i])


@pytest.mark.parametrize("copiar", [False, True])
@pytest.mark.parametrize("eixo", EIXOS)
@pytest.mark.parametrize("lado", [cj.DOIS_LADOS, cj.NA_ESQUERDA, cj.NA_DIREITA])
@pytest.mark.parametrize("dela", [{}, {"degrau": cj.DE_GRADE}, {"degrau": cj.DE_MADEIRA}, {"concreto": True}], ids=["chapa", "grade", "madeira", "viga de concreto"])
def test_central_e_o_guarda_corpo_dela_se_refazem_no_reflexo_com_as_mesmas_pecas(dela, lado, eixo, copiar):
    """AS.11i. Refeitos um e outro, cada peça, pelo id, fica onde o espelho a pôs: sem trocar o lado e as chaves, o guarda-corpo de um lado só ia para o outro."""
    from tests.test_guarda_corpo_na_central_as11f import _com_guarda
    _p, e, c, g = _com_guarda(dela, na_central=lado)
    alvos = [_cantos(e, x, _reflexo(eixo)) for x in (c, g)]
    c, g = _espelhar(e, eixo, copiar, c, g)
    antes = _lugares(e, c, g)
    _refazer(e, c)
    _refazer(e, g)
    c, g = _uma(e, c), _uma(e, g)
    for x, alvo in zip((c, g), alvos):
        _iguais(alvo, _cantos(e, x))
    _no_lugar(antes, _lugares(e, c, g))


def test_na_central_espelhada_a_esquerda_continua_a_de_quem_sobe():
    """A escada sobe para +y com o eixo em x = 4,5, e a esquerda é −x. O reflexo por x = 20 põe o eixo em 35,5, ainda subindo para +y; o guarda-corpo da esquerda, de x < 4,5, vai para
    x > 35,5, que é a direita. Dois reflexos voltam ao que era."""
    from tests.test_guarda_corpo_na_central_as11f import _com_guarda, _postes
    p, e, c, g = _com_guarda(na_central=cj.NA_ESQUERDA)
    chaves = dict(c.criadas)
    assert all(b.inicio[0] < 4.5 for b in _postes(e, g))
    c, g = _espelhar(e, EIXOS[0], False, c, g)
    assert g.parametros["na_central"] == cj.NA_DIREITA and all(b.inicio[0] > 35.5 for b in _postes(e, g))
    chapas = {x.id: x.origem[0] for x in e.chapas_metalicas}
    assert chapas[c.criadas["DG1E"]] < chapas[c.criadas["DG1D"]]
    lido = de_dicionario(para_dicionario(p))
    assert next(x for x in lido.edificios[0].conjuntos_metalicos if x.id == g.id) == g
    c, g = _espelhar(e, EIXOS[0], False, c, g)
    assert g.parametros["na_central"] == cj.NA_ESQUERDA and c.criadas == chaves


@pytest.mark.parametrize("lado", [cj.DOIS_LADOS, cj.NA_ESQUERDA, cj.NA_DIREITA])
@pytest.mark.parametrize("ordem", ["escada e guarda-corpo", "guarda-corpo e escada", "só a escada"])
def test_o_lado_segue_a_central_espelhada_em_outro_comando(ordem, lado):
    """AS.11i: em dois comandos, em qualquer ordem, ou só a escada; ao se refazer, o guarda-corpo está no reflexo. Desfazer devolve o lado."""
    from tests.test_guarda_corpo_na_central_as11f import _com_guarda
    _p, e, c, g = _com_guarda(na_central=lado)
    alvo, antes = _cantos(e, g, _reflexo(EIXOS[0])), copy.deepcopy(e.conjuntos_metalicos)
    do_predio = [*(v.id for v in e.pavimentos[-1].vigas), *(x.id for x in e.pilares)]
    da_escada, do_guarda = [*c.barras.values(), *do_predio], list(g.barras.values())
    difs = []
    for ids in {"escada e guarda-corpo": (da_escada, do_guarda), "guarda-corpo e escada": (do_guarda, da_escada), "só a escada": (da_escada,)}[ordem]:
        difs.append(cm.espelhar(e, ids, *EIXOS[0], apagar_originais=True))
        cm.aplicar(e, difs[-1])
    no_espelho, refeito = _lugares(e, _uma(e, g)), copy.deepcopy(e)
    _refazer(refeito, _uma(refeito, c))
    _iguais(alvo, _cantos(refeito, _uma(refeito, g)))
    if ordem != "só a escada":
        _no_lugar(no_espelho, _lugares(refeito, _uma(refeito, g)))
    for d in reversed(difs):
        cm.aplicar(e, d.inversa())
    assert e.conjuntos_metalicos == antes
