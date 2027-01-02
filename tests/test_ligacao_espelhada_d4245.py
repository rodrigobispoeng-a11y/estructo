"""AUD (D-4245): a ligação refeita depois do espelho fica no reflexo: o lado da alma, a posição ao longo da peça e a inclinação da chapa.

Oráculo: cada canto de chapa e cada parafuso é, ponto a ponto, o de antes do espelho refletido à mão.
"""
from __future__ import annotations

import copy
import math

import numpy as np
import pytest

from estructo.aplicacoes import enrijecer_no_ponto as en
from estructo.geometria import ligacoes_metalicas as gl
from estructo.modelo import ajuste_de_pecas as aj
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cm
from estructo.modelo import elementos as el
from estructo.modelo import ligacoes_iguais as li
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import vistas_trabalho as vt
from tests.test_macros_de_ligacao_met28 import galpao

W, U, H = "W 200 × 15,0", "U 200 × 75 × 4,75", "HP 250 × 62,0"
EM_X = (((30.0, 0.0), (30.0, 1.0)), lambda p: (60.0 - p[0], p[1], p[2]))
EM_Y = (((0.0, 40.0), (1.0, 40.0)), lambda p: (p[0], 80.0 - p[1], p[2]))
NA_DIAGONAL = (((0.0, 0.0), (1.0, 1.0)), lambda p: (p[1], p[0], p[2]))
PLANOS = [EM_X, EM_Y, NA_DIAGONAL]


def _barra(nome, inicio, fim, perfil=W, angulo=0.0, **k):
    return bm.BarraMetalica(nome, inicio=inicio, fim=fim, perfil=perfil, angulo=angulo, **k)


def _viga(perfil=W, angulo=0.0, z1=3.0):
    return _barra("B1", (4.0, 20.0, 3.0), (4.0, 25.0, z1), perfil, angulo)


def _apoio():
    return _barra("B2", (1.0, 20.0, 3.0), (8.0, 20.0, 3.0), "W 310 × 38,7")


def _montante(angulo=0.0):
    return _barra("B3", (4.0, 20.0, 0.0), (4.0, 20.0, 6.0), H, angulo)


def _diagonal(angulo=0.0):
    return _barra("B4", (4.0, 20.0, 3.0), (6.0, 20.0, 5.0), 'L 2" × 1/4"', angulo)


def _ligada(tipo, pecas, **valores):
    """O galpão com a ligação nas peças: barras novas, ou o nome de uma do galpão."""
    g = galpao()
    pecas = [getattr(g, p) if isinstance(p, str) else copy.deepcopy(p) for p in pecas]
    g.e.barras_metalicas += [p for p in pecas if isinstance(p, bm.BarraMetalica) and p not in g.e.barras_metalicas]
    novas = gl.candidatas(g.e, tipo, [p.id for p in pecas], valores)
    assert len(novas) == 1
    g.h.executar(lgm.lancar(g.e, novas))
    g.tudo = [o.id for lista in (g.e.barras_metalicas, g.e.pilares, g.mez.vigas, g.e.ligacoes_metalicas) for o in lista]
    return g


def _pontos(e, x, como=lambda p: p) -> dict:
    """{chave: os cantos das duas faces da chapa ou os lugares dos parafusos}."""
    chapas, grupos = ({o.id: o for o in lista} for lista in (e.chapas_metalicas, e.parafusos_metalicos))
    saida = {}
    for k, i in x.criadas.items():
        if i in chapas:
            c = chapas[i]
            saida[k] = np.array([como(c.ponto(a, b, z)) for a, b in c.contorno for z in c.faixa], float)
        elif i in grupos:
            saida[k] = np.array([como(p) for p in grupos[i].lugares], float)
    assert saida
    return saida


def _iguais(a: dict, b: dict) -> None:
    assert a.keys() == b.keys()
    for k, alvo in a.items():
        assert len(alvo) == len(b[k]) and all(np.min(np.linalg.norm(b[k] - p, axis=1)) < 1e-4 for p in alvo), k


def _refeita(g, x):
    """A ligação gerada de novo, com o edifício como está."""
    dif = lgm.lancar(g.e, [copy.deepcopy(x)])
    if dif.criados or dif.alterados or dif.apagados:
        g.h.executar(dif)
    x = next(y for y in g.e.ligacoes_metalicas if y.id == x.id)
    assert not x.problema
    return x


LADOS = [lgm.UM_LADO, lgm.OUTRO_LADO, lgm.DOIS_LADOS]
CASOS = [*((tipo, pecas, {"lado": lado}) for tipo in (lgm.SIMPLES, lgm.CANTONEIRAS) for lado in LADOS for pecas in (
             (_viga(), _apoio()), (_viga(), _montante()), (_viga(), _montante(math.pi / 2)), (_viga(z1=3.6), _apoio()), (_viga(angulo=math.pi), _apoio()),
             (_viga(U), _apoio()), ("v3", "v1"))),
         *((lgm.ENRIJECEDORES, (peca,), {"lado": lado, "posicao": 900.0, **inclina}) for lado in LADOS
           for peca in (_viga(), _viga(U), _montante(0.6), "v3", "p1") for inclina in ({}, {"inclina_largura": 0.3}, {"inclina_altura": 0.3})),
         (lgm.ENRIJECEDORES, ("v3",), {"posicao": 900.0, "quantidade": 3, "passo": 200.0}),
         (lgm.TALAS, (_barra("B1", (4.0, 20.0, 3.0), (4.0, 25.0, 3.0), "W 310 × 38,7"),), {"posicao": 900.0, "diametro": '1/2"'}),
         (lgm.TALAS, ("v1",), {"posicao": 900.0, "diametro": '1/2"'}),
         (lgm.EMENDA_TOPO, ("v3",), {"posicao": 900.0}),
         *((lgm.NO, (apoio, _diagonal(angulo)), {"lado": lado, "desvio": 20.0}) for apoio, angulo, lado in (
             (_apoio(), 0.0, lgm.ATRAS), (_apoio(), math.pi, lgm.FRENTE), (_montante(), 0.0, lgm.FRENTE), (_montante(), math.pi, lgm.ATRAS),
             (_apoio(), 0.0, lgm.AUTOMATICO))),
         # sobras diferentes em cima e embaixo, talas da mesa de cima e a placa de base fora do centro do perfil
         *((lgm.EMENDA_TOPO, (peca,), {"posicao": 900.0, "sobra_cima": 90.0, "sobra_baixo": 20.0}) for peca in (
             _barra("B1", (4.0, 20.0, 3.0), (4.0, 25.0, 3.0), U), "v3", "p1")),
         *((lgm.BASE, (peca,), {"desvio_x": 25.0, "desvio_y": 40.0, "largura": 450.0, "comprimento": 600.0}) for peca in (
             _montante(), _montante(0.6), _barra("B3", (4.0, 20.0, 0.0), (4.0, 20.0, 6.0), U), "p1")),
         # MET.38f: a tampa numa ponta só, que não pode passar para a outra, e as duas vigas, com o lado da alma e o recorte
         *((lgm.TAMPA, (peca,), {"ponta": ponta}) for ponta in (lgm.NO_INICIO, lgm.NO_FIM) for peca in (_viga(), _viga(U), _montante(0.6), "v3", "p1")),
         *((lgm.DUAS, (_viga(perfil), _apoio(), _barra("B5", (4.0, 20.0, 3.0), (4.0, 16.0, 3.0), perfil)), {"lado": lado, "recorte_cima": 40.0, "recorte_baixo": 0.0})
           for perfil in (W, U) for lado in LADOS[:2]),
         # MET.14l2h: numa face só, com a aba dobrada virada para um lado e a primeira peça longe de uma das pontas
         *((lgm.TRAVEJAMENTO, pecas, {"peca": peca, "face": face, "quantidade": 3, "recuo": 700.0})
           for pecas in ((_barra("B1", (4.0, 20.0, 3.0), (4.0, 25.0, 3.0), '2L 3" × 1/4" (6,3 mm)'),), (_barra("B1", (4.0, 20.0, 3.0), (4.0, 25.0, 3.6), '2L 2.1/2" × 1/4" em U (144 mm)'),),
                         (_barra("B1", (4.0, 20.0, 3.0), (4.0, 25.0, 3.0), U), _barra("B2", (4.25, 20.0, 3.0), (4.25, 25.0, 3.0), U)))
           for peca in (lgm.CHAPA_POR_FORA, lgm.CANTONEIRA_DOBRADA) for face in (lgm.AUTOMATICO, lgm.EMBAIXO) if not (len(pecas) == 1 and "em U" not in pecas[0].perfil and face == lgm.EMBAIXO))]


@pytest.mark.parametrize("reta, refletir", PLANOS, ids=["x", "y", "diagonal"])
@pytest.mark.parametrize("tipo, pecas, valores", CASOS)
def test_refeita_no_reflexo(tipo, pecas, valores, reta, refletir):
    g = _ligada(tipo, pecas, **valores)
    x = g.e.ligacoes_metalicas[0]
    alvo = _pontos(g.e, x, refletir)
    g.h.executar(cm.espelhar(g.e, g.tudo, *reta, apagar_originais=True))
    x = g.e.ligacoes_metalicas[0]
    _iguais(alvo, _pontos(g.e, x))
    _iguais(alvo, _pontos(g.e, _refeita(g, x)))


CASO = (lgm.SIMPLES, (_viga(), _apoio()), {"lado": lgm.UM_LADO})


def test_copia_espelhada_e_refeita():
    g = _ligada(CASO[0], CASO[1], **CASO[2])
    x = g.e.ligacoes_metalicas[0]
    alvo = _pontos(g.e, x, EM_X[1])
    g.h.executar(cm.espelhar(g.e, [*x.pecas, x.id], *EM_X[0]))
    original, copia = g.e.ligacoes_metalicas
    assert copia.trocadas == copia.pecas and not original.trocadas
    _iguais(alvo, _pontos(g.e, _refeita(g, copia)))


@pytest.mark.parametrize("v, refletir", [((0.0, 1.0, 0.0), lambda p: (p[0], p[1], 20.0 - p[2])), ((0.0, 0.0, 1.0), lambda p: (p[0], -p[1], p[2]))],
                         ids=["deitado", "de pé"])
def test_copia_espelhada_num_plano_e_refeita(v, refletir):
    """O espelho das vistas de trabalho, também no plano deitado."""
    g = _ligada(CASO[0], CASO[1], **CASO[2])
    x = g.e.ligacoes_metalicas[0]
    alvo = _pontos(g.e, x, refletir)
    g.h.executar(aj.espelhar(g.e, [*x.pecas, x.id], vt.VistaTrabalho("Plano", (0.0, 0.0, 10.0 * v[1]), (1.0, 0.0, 0.0), v)))
    _iguais(alvo, _pontos(g.e, _refeita(g, g.e.ligacoes_metalicas[1])))


def test_duas_vezes_volta_ao_lado_de_antes():
    g = _ligada(CASO[0], CASO[1], **CASO[2])
    alvo = _pontos(g.e, g.e.ligacoes_metalicas[0])
    for _ in range(2):
        g.h.executar(cm.espelhar(g.e, g.tudo, *EM_X[0], apagar_originais=True))
    x = g.e.ligacoes_metalicas[0]
    assert not x.trocadas and not x.viradas and not x.invertidas
    _iguais(alvo, _pontos(g.e, _refeita(g, x)))


def test_copia_que_segue_a_mestre():
    """A escrava tem os parâmetros da mestre; espelhada, fica no reflexo sem deixar de segui-la, também quando a mestre muda de lado."""
    g = _ligada(CASO[0], CASO[1], **CASO[2])
    x = g.e.ligacoes_metalicas[0]
    g.h.executar(cm.espelhar(g.e, [*x.pecas, x.id], *EM_X[0]))
    copia = copy.deepcopy(g.e.ligacoes_metalicas[1])
    copia.mestre = x.id
    g.h.executar(lgm.lancar(g.e, [copia]))
    x = copy.deepcopy(g.e.ligacoes_metalicas[0])
    x.parametros = {**x.parametros, "lado": lgm.OUTRO_LADO}
    g.h.executar(lgm.lancar(g.e, [x]))
    mestre, escrava = g.e.ligacoes_metalicas
    assert mestre.parametros["lado"] == escrava.parametros["lado"] == lgm.OUTRO_LADO
    _iguais(_pontos(g.e, mestre, EM_X[1]), _pontos(g.e, escrava))


def test_barra_curva_espelhada():
    curva = _barra("B1", (4.0, 20.0, 3.0), (4.0, 28.0, 3.0), flecha=0.4)
    g = _ligada(lgm.SIMPLES, (curva, _montante()), lado=lgm.UM_LADO)
    alvo = _pontos(g.e, g.e.ligacoes_metalicas[0], EM_X[1])
    g.h.executar(cm.espelhar(g.e, g.tudo, *EM_X[0], apagar_originais=True))
    _iguais(alvo, _pontos(g.e, _refeita(g, g.e.ligacoes_metalicas[0])))


def test_salvar_e_abrir_guarda_o_espelho(tmp_path):
    from estructo.modelo.arquivo_provisorio import abrir, salvar
    g = _ligada(CASO[0], CASO[1], **CASO[2])
    g.h.executar(cm.espelhar(g.e, g.tudo, *EM_X[0], apagar_originais=True))
    salvar(g.projeto, tmp_path / "a.estructo")
    lido = abrir(tmp_path / "a.estructo")
    e = getattr(lido, "projeto", lido).edificios[0]
    assert e.ligacoes_metalicas[0].trocadas == g.e.ligacoes_metalicas[0].pecas
    dif = lgm.lancar(e, [copy.deepcopy(e.ligacoes_metalicas[0])])
    assert not (dif.criados or dif.alterados or dif.apagados)


# --- a ligação espelhada, copiada, puxada pela alça ou relida ---------------------------------------------------------------
def _duas_vigas(**valores):
    """O enrijecedor da V3 e a V4 ao lado, sem nada, as duas espelhadas em y = 40: os 900 mm passam a contar da ponta em y = 80."""
    g = galpao()
    g.v4 = el.Viga(nome="V4", pontos=[(5.0, 0.0), (5.0, 5.0)], perfil=W)
    g.mez.vigas.append(g.v4)
    g.h.executar(lgm.lancar(g.e, gl.candidatas(g.e, lgm.ENRIJECEDORES, [g.v3.id], {"posicao": 900.0, "lado": lgm.UM_LADO, **valores})))
    g.h.executar(cm.espelhar(g.e, [g.v3.id, g.v4.id, g.e.ligacoes_metalicas[0].id], *EM_Y[0], apagar_originais=True))
    return g


def _ao_lado(g) -> None:
    """A cópia na V4 é a da V3 andada os 2 m entre as duas."""
    x, y = g.e.ligacoes_metalicas
    _iguais(_pontos(g.e, x, lambda p: (p[0] + 2.0, p[1], p[2])), _pontos(g.e, y))


@pytest.mark.parametrize("seguir", [False, True])
def test_copiar_a_espelhada_para_outra_viga(seguir):
    g = _duas_vigas()
    g.h.executar(li.copiar(g.e, g.e.ligacoes_metalicas[0], [g.v4.id], seguir=seguir))
    _ao_lado(g)
    assert bool(g.e.ligacoes_metalicas[1].mestre) == seguir


def test_copiar_o_lado_da_alma_para_outra_barra():
    g = _ligada(*CASO[:2], **CASO[2])
    x = g.e.ligacoes_metalicas[0]
    outra = _barra("B8", (6.0, 20.0, 3.0), (6.0, 25.0, 3.0))
    g.e.barras_metalicas.append(outra)
    g.h.executar(cm.espelhar(g.e, [*g.tudo, outra.id], *EM_X[0], apagar_originais=True))
    g.h.executar(li.copiar(g.e, g.e.ligacoes_metalicas[0], [outra.id, x.pecas[1]]))
    a, b = g.e.ligacoes_metalicas
    _iguais(_pontos(g.e, a, lambda p: (p[0] - 2.0, p[1], p[2])), _pontos(g.e, b))


def test_copiar_por_cima_da_que_ja_esta_no_lugar():
    g = _duas_vigas()
    x = g.e.ligacoes_metalicas[0]
    [y] = li.copias(g.e, x, [g.v4.id])[0]
    y.parametros["espessura"] = 16.0
    g.h.executar(lgm.lancar(g.e, [y]))
    assert li.copias(g.e, x, [g.v4.id]) == ([], [f"{y.nome} já está nestas peças"])
    g.h.executar(li.copiar(g.e, x, [g.v4.id], trocar=True))
    _ao_lado(g)
    # à mesma distância da outra ponta, é outro lugar
    y = copy.deepcopy(g.e.ligacoes_metalicas[1])
    lgm.sem_o_espelho(y)
    g.h.executar(lgm.lancar(g.e, [y]))
    assert len(li.copias(g.e, x, [g.v4.id])[0]) == 1


@pytest.mark.parametrize("medir, y", [(aj.DO_INICIO, 79.1), (aj.DO_FIM, 80.1), (aj.DO_MEIO, 79.6)])
def test_copiar_com_ajuste_para_viga_mais_comprida(medir, y):
    """O enrijecedor está em y = 79,1 na V3, de 75 a 80; a V4 vai de 75 a 81: a 4,1 m do início, a 0,9 m do fim ou a 1,6 m do meio."""
    g = _duas_vigas()
    v4 = next(v for v in g.mez.vigas if v.id == g.v4.id)
    v4.pontos = [(5.0, 75.0), (5.0, 81.0)]
    g.h.executar(aj.copiar_com_ajuste(g.e, [g.e.ligacoes_metalicas[0].id], g.v3.id, [v4.id], medir=medir))
    canto = np.mean(_pontos(g.e, g.e.ligacoes_metalicas[1])["EN1A"], axis=0)
    assert canto[1] == pytest.approx(y, abs=1e-6)
    assert canto[0] == pytest.approx(np.mean(_pontos(g.e, g.e.ligacoes_metalicas[0])["EN1A"], axis=0)[0] + 2.0, abs=1e-6)


def test_por_no_grupo_guarda_o_lugar():
    g = _duas_vigas()
    x = g.e.ligacoes_metalicas[0]
    y = copy.deepcopy(li.copias(g.e, x, [g.v4.id])[0][0])
    y.parametros.update(posicao=1500.0, espessura=16.0)
    g.h.executar(lgm.lancar(g.e, [y]))
    g.h.executar(li.por_no_grupo(g.e, y.id, x.id))
    x, y = g.e.ligacoes_metalicas
    assert y.mestre == x.id and y.parametros["espessura"] == x.parametros["espessura"]
    _iguais(_pontos(g.e, x, lambda p: (p[0] + 2.0, p[1] - 0.6, p[2])), _pontos(g.e, y))


@pytest.mark.parametrize("quantidade", [1, 3])
def test_alca_da_posicao_prende_no_mesmo_lugar(quantidade):
    """A B7 passa pela V3 a 1,5 m do começo dela; espelhada, a 1,5 m do fim: a alça continua a prender em 1500 mm."""
    g = _ligada(lgm.ENRIJECEDORES, ("v3", ), posicao=900.0, quantidade=quantidade, passo=200.0)
    b7 = _barra("B7", (3.0, 1.5, 3.9), (4.5, 1.5, 3.9))
    g.e.barras_metalicas.append(b7)
    g.h.executar(cm.espelhar(g.e, [*g.tudo, b7.id], *EM_Y[0], apagar_originais=True))
    x = _refeita(g, g.e.ligacoes_metalicas[0])
    prende = en.prende_a_alca(g.e, x, np.mean(_pontos(g.e, x)["EN1A"], axis=0), 900.0)
    assert prende.falta == 0.0
    posicao, marca = prende.em(1495.0, 20.0)
    assert posicao == 1500.0 and "B7" in marca.nome and prende.em(3495.0, 20.0) is None


@pytest.mark.parametrize("no_tekla, posicao, y", [({}, 4100.0, 79.1), ({"posicao": 1300.0}, 3700.0, 78.7)])
def test_relida_do_tekla_vale_nos_eixos_de_agora(no_tekla, posicao, y):
    """O Tekla mede a posição do começo que a viga tem depois do espelho: 5000 − 900 e 5000 − 1300."""
    from tests.test_tekla_componentes_tk5c import atualizar, com, do_tekla, em_dia, importado
    g = galpao()
    g.h.executar(lgm.lancar(g.e, gl.candidatas(g.e, lgm.ENRIJECEDORES, [g.v3.id], {"posicao": 900.0, "lado": lgm.UM_LADO})))
    novo, _ligacao = importado(g.e, g.e.ligacoes_metalicas[0])
    for e in (novo, g.e):
        ids = [o.id for o in (*e.pilares, *(v for p in e.pavimentos for v in p.vigas), *e.ligacoes_metalicas)]
        cm.aplicar(e, cm.espelhar(e, ids, *EM_Y[0], apagar_originais=True))
    la, x = com(g.e, g.e.ligacoes_metalicas[0], **no_tekla)
    lido = do_tekla(la, x)
    atualizar(novo, lido)
    [feita] = novo.ligacoes_metalicas
    assert feita.parametros["posicao"] == pytest.approx(posicao, abs=0.1) and not feita.invertidas and not feita.problema
    assert np.mean(_pontos(novo, feita)["EN1A"], axis=0)[1] == pytest.approx(y, abs=1e-4)
    em_dia(novo, lido)


@pytest.mark.parametrize("reta, refletir", PLANOS, ids=["x", "y", "diagonal"])
@pytest.mark.parametrize("no_meio", [True, False], ids=["a 900 mm", "na ponta"])
def test_montada_a_mao_espelhada_com_a_viga(no_meio, reta, refletir):
    from tests import test_ligacao_montada_as3b as m
    g, n = m.galpao(), m.galpao()
    if no_meio:                                              # chapa de pé na alma da V3
        chapa = m.ps.ChapaMetalica("C1", origem=(3.00215, 1.0, 3.9), u=(1.0, 0.0, 0.0), v=(0.0, 0.0, 1.0), contorno=m.ret(0.0, 0.04, -0.08, 0.08),
                                   espessura=8.0, posicao=m.ps.CENTRADA)
        g.e.chapas_metalicas.append(chapa)
        g.e.soldas_metalicas.append(m.ps.SoldaMetalica("S1", principal=g.v3.id, secundarias=[chapa.id], perna=5.0))
        m.repetir(n, m.guardada(g, chapa), n.v3, posicao=900.0)
    else:
        g, n = m.de_mesa(), m.de_mesa()
        m.repetir(n, m.guardada(g, m.montar(g.e)[0]), n.e.pilares[0], n.e.pavimentos[1].vigas[0])
    alvo = _pontos(n.e, n.e.ligacoes_metalicas[0], refletir)
    ids = [o.id for o in (*n.e.pilares, *(v for p in n.e.pavimentos for v in p.vigas), *n.e.ligacoes_metalicas)]
    n.h.executar(cm.espelhar(n.e, ids, *reta, apagar_originais=True))
    _iguais(alvo, _pontos(n.e, _refeita(n, n.e.ligacoes_metalicas[0])))


def test_detalhe_da_calculadora_refeito_no_lugar_espelhado():
    """A chapa de um lado da alma, importada, espelhada e de novo importada com outra espessura: a face que encosta na alma fica onde estava."""
    from tests import test_ligacoes_do_projeto_met29 as m
    g = m.galpao()
    b = _barra("B1", (0.0, 0.0, 4.5), (-3.0, 0.0, 4.5), "W 310 × 38,7", funcao="Viga de cobertura")
    g.e.barras_metalicas.append(b)
    [pecas] = [x.pecas for x in m.lp.lugares(g.e) if b.id in x.pecas]

    def com(espessura):
        p = m.entrada(m.lt.CHAPA_SIMPLES, t_chapa=espessura, altura_chapa=120.0, largura_chapa=100.0)
        p.furos = m.lt.Furacao(15.9, posicoes=[(50.0, z) for z in (-30.0, 30.0)])
        return p
    x = m.dimensionada(g, com(8.0), [pecas])
    assert not m.importar(g).fora
    ids = [o.id for o in (*g.e.pilares, *g.e.barras_metalicas, *(v for q in g.e.pavimentos for v in q.vigas), *g.e.ligacoes_metalicas)]
    g.h.executar(cm.espelhar(g.e, ids, *EM_X[0], apagar_originais=True))

    def faces():
        [y] = g.e.ligacoes_metalicas
        ys = _pontos(g.e, y)["CH"][:, 1]
        return min(abs(ys)), max(abs(ys)), np.sign(ys.mean())
    antes = faces()
    novo = copy.deepcopy(m.do_projeto(g, x.id))
    novo.entrada = m.gd.guardar(com(12.5))
    novo.resultado = {**novo.resultado, "assinatura": m.lgp.assinatura(novo.entrada)}
    g.h.executar(m.lgp.guardar(g.e, novo))
    r = m.importar(g)
    assert r.lugares == 1 and not r.fora
    depois = faces()
    assert depois[0] == pytest.approx(antes[0], abs=1e-6) and depois[1] - antes[1] == pytest.approx(0.0045, abs=1e-6) and depois[2] == antes[2]


EM_CIMA = [(lgm.SIMPLES, {"recorte_cima": 40.0, "recorte_baixo": 0.0, "lado": lgm.UM_LADO}), (lgm.SIMPLES, {"do_topo": 30.0, "altura": 100.0}),
           (lgm.EMENDA_TOPO, {"posicao": 900.0, "sobra_cima": 80.0, "sobra_baixo": 10.0})]


@pytest.mark.parametrize("seguir", [False, True])
@pytest.mark.parametrize("da_espelhada", [True, False], ids=["para o de pé", "para o virado"])
@pytest.mark.parametrize("tipo, valores", EM_CIMA)
def test_copiar_entre_o_u_de_pe_e_o_virado(tipo, valores, da_espelhada, seguir):
    """O espelho em x = 30 deixa a cópia do U de cabeça para baixo. De um para o outro, o que fica em cima continua em cima."""
    g = _ligada(tipo, (_viga(U), _apoio()) if tipo == lgm.SIMPLES else (_viga(U),), **valores)
    x = g.e.ligacoes_metalicas[0]
    # outro U, de pé ou virado, 2 m ao lado do da ligação que se copia
    outro = _barra("B8", (6.0, 20.0, 3.0), (6.0, 25.0, 3.0), U)
    g.e.barras_metalicas.append(outro)
    if da_espelhada:                                         # a ligação vai para o virado; o que recebe é lançado depois, de pé
        g.h.executar(cm.espelhar(g.e, [*x.pecas, x.id], *EM_X[0], apagar_originais=True))
        alvo = outro.id
    else:                                                    # a ligação fica no de pé; o que recebe é a barra espelhada
        g.h.executar(cm.espelhar(g.e, [outro.id], *EM_X[0], apagar_originais=True))
        alvo = g.e.barras_metalicas[-1].id
    x = g.e.ligacoes_metalicas[0]
    if tipo == lgm.SIMPLES:
        apoio = _barra("B9", *(((3.0, 20.0, 3.0), (8.0, 20.0, 3.0)) if da_espelhada else ((50.0, 20.0, 3.0), (57.0, 20.0, 3.0))), "W 310 × 38,7")
        g.e.barras_metalicas.append(apoio)
        alvos = [alvo, apoio.id]
    else:
        alvos = [alvo]
    [y] = li.copias(g.e, x, alvos, seguir=seguir)[0]
    g.h.executar(lgm.lancar(g.e, [y]))
    x, y = g.e.ligacoes_metalicas
    zs = [sorted(np.round(p[:, 2], 6)) for q in (x, y) for k, p in sorted(_pontos(g.e, q).items()) if k.startswith("CH")]
    assert zs[:len(zs) // 2] == zs[len(zs) // 2:] and zs
    # o recorte guardado é nos eixos da peça: no U virado, o de cima dela é o de baixo dele
    de_cabeca = [bm.eixos_locais(b.inicio, b.fim, b.angulo)[2][2] < 0 for q in (x, y) for b in g.e.barras_metalicas if b.id == q.pecas[0]]
    assert de_cabeca == [da_espelhada, not da_espelhada]
    if "recorte_cima" in valores:
        em_cima = [all((v0 + v1 < 0) == virada for _i, _a, _b, v0, v1, *_r in q.recortes) and bool(q.recortes) for q, virada in zip((x, y), de_cabeca)]
        assert em_cima == [True, True]


@pytest.mark.parametrize("posicao, ocupada", [(4100.0, True), (900.0, False)])
def test_o_mesmo_lugar_contado_da_outra_ponta(posicao, ocupada):
    """Na viga de 5 m, 900 mm da ponta de antes são 4100 mm do começo de agora."""
    g = _duas_vigas()
    [x] = gl.candidatas(g.e, lgm.ENRIJECEDORES, [g.v4.id], {"posicao": posicao})
    g.h.executar(lgm.lancar(g.e, [x]))
    novas, fora = li.copias(g.e, g.e.ligacoes_metalicas[1], [g.v3.id])
    assert (len(novas), len(fora)) == ((0, 1) if ocupada else (1, 0))


NOVAS = {
    "mesas da viga": lambda m: (g := m.cena(), m.fazer(g, lgm.MESAS, g.C1, g.V1, **m.NAS_MESAS, largura_cima=130.0, largura_baixo=200.0))[0],
    "mesas da viga do pavimento": lambda m: (g := galpao(), setattr(g.p1, "angulo", math.pi / 2), m.fazer(g, lgm.MESAS, g.p1, g.v1))[0],
    "X com chapa": lambda m: (g := m.painel(), m.fazer(g, lgm.CRUZAMENTO, g.D1, g.D2, **m.NO_MEIO))[0],
    "X com um parafuso": lambda m: (g := m.painel(), m.fazer(g, lgm.CRUZAMENTO, g.D1, g.D2, como=lgm.UM_PARAFUSO, gabarito_primeira=45.0,
                                                             gabarito_segunda=45.0))[0],
    "em volta do pilar": lambda m: (g := m.vao(), m.fazer(g, lgm.EM_VOLTA, g.C[0], g.V[0], g.V[3], g.D[0], **m.NO_CANTO))[0]}


def _todos(pontos: dict) -> dict:
    return {"chapas": np.concatenate([p for k, p in pontos.items() if k[:2] != "PF"] or [np.empty((0, 3))]), "parafusos": np.concatenate([p for k, p in pontos.items() if k[:2] == "PF"])}


@pytest.mark.parametrize("reta, refletir", PLANOS, ids=["x", "y", "diagonal"])
@pytest.mark.parametrize("qual", NOVAS)
def test_as_da_calculadora_no_reflexo(qual, reta, refletir):
    """A figura toda, sem olhar o nome de cada grupo: no X, os dois lados da barra interrompida trocam de nome no espelho."""
    from tests import test_macros_da_calculadora_met38b as m
    g = NOVAS[qual](m)
    alvo = _todos(_pontos(g.e, g.e.ligacoes_metalicas[0], refletir))
    ids = [o.id for o in (*g.e.barras_metalicas, *g.e.pilares, *(v for p in g.e.pavimentos for v in p.vigas), *g.e.ligacoes_metalicas)]
    g.h.executar(cm.espelhar(g.e, ids, *reta, apagar_originais=True))
    _iguais(alvo, _todos(_pontos(g.e, _refeita(g, g.e.ligacoes_metalicas[0]))))
