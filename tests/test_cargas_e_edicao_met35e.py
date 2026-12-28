"""MET.35 com as ferramentas de edição, o perfil curvo e a terça com transpasse: as cargas ficam no lugar delas. Oráculos à mão, nos comentários."""
from __future__ import annotations

import math

import numpy as np
import pytest

from estructo.aco import barras as ba
from estructo.aco import perfil_curvo as pc
from estructo.aco import verificacao_edificio as ve
from estructo.aco.secoes import secao
from estructo.modelo import ajuste_de_pecas as aj
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import cargas_3d as c3
from estructo.modelo import comandos as cm
from estructo.modelo import edicao_especial as ee
from estructo.modelo import vistas_trabalho as vt
from tests.test_cargas_3d_met35 import _viga
from tests.test_nos_e_barras_met20g import _reacao, _resolver
from tests.test_verificacao_metalica_met21 import GR50, _peca

CARGAS = [dict(valor=5.0), dict(tipo=c3.CONCENTRADA, valor=12.0, inicio=2.0), dict(tipo=c3.TRIANGULAR, valor=6.0, pico=6.0, inicio=0.0)]


def _reacoes(p, e, xs):
    snap, casos = _resolver(p, e)
    return [_reacao(snap, casos, "Variável", (x, 0.0, 3.0))[2] for x in xs]


def test_dividir_e_unir_nao_mudam_as_reacoes():
    """5·6/2 = 15; 12·4/6 = 8 e 4; triangular de 18 kN com o pico no fim: 6 e 12. Ra = 29, Rb = 31. A emenda é contínua."""
    p, e, b = _viga(CARGAS)
    assert _reacoes(p, e, (0.0, 6.0)) == pytest.approx([29.0, 31.0], abs=1e-3)
    cm.aplicar(e, ee.dividir(e, [b.id], partes=3))
    assert len(e.barras_metalicas) == 3
    assert sorted(c.inicio for x in e.barras_metalicas for c in x.cargas_3d if c.tipo == c3.CONCENTRADA) == [2.0]              # uma só, no fim do 1º pedaço
    assert _reacoes(p, e, (0.0, 6.0)) == pytest.approx([29.0, 31.0], abs=1e-2)
    cm.aplicar(e, ee.unir(e, [x.id for x in e.barras_metalicas]))
    assert len(e.barras_metalicas) == 1
    assert _reacoes(p, e, (0.0, 6.0)) == pytest.approx([29.0, 31.0], abs=1e-2)


def test_unir_com_uma_barra_ao_contrario():
    """A segunda barra vai de 6 a 3 m: a carga a 1 m do começo dela está em x = 5. Unidas, Rb = 12·5/6 = 10."""
    p, e, b = _viga([], fim=(6.0, 0.0, 3.0))
    cm.aplicar(e, ee.dividir(e, [b.id], partes=2))
    um, outro = sorted(e.barras_metalicas, key=lambda x: x.inicio[0])
    outro.inicio, outro.fim = outro.fim, outro.inicio
    outro.articulada_inicio, outro.articulada_fim = outro.articulada_fim, outro.articulada_inicio
    outro.cargas_3d = [c3.CargaNaBarra(natureza="Variável", tipo=c3.CONCENTRADA, valor=12.0, inicio=1.0)]
    outro.flambagem, um.flambagem = {"kly": 1.5}, {"kly": 2.0}
    cm.aplicar(e, ee.unir(e, [um.id, outro.id]))
    x, = e.barras_metalicas
    assert [c.inicio for c in x.cargas_3d] == pytest.approx([5.0]) and x.flambagem == {"kly": 2.0}
    assert _reacoes(p, e, (0.0, 6.0)) == pytest.approx([2.0, 10.0], abs=1e-3)


@pytest.mark.parametrize("novo, onde", [(8.0, 4.0), (5.0, 1.0)])
def test_mudar_o_comprimento_pelo_inicio_deixa_a_carga_no_lugar(novo, onde):
    """A carga em x = 2 m: com o começo em −2, a 4 m dele; com o começo em 1, a 1 m."""
    _p, e, b = _viga([dict(tipo=c3.CONCENTRADA, valor=12.0, inicio=2.0)])
    cm.aplicar(e, ee.definir_comprimento(e, b.id, novo, do_inicio=True))
    assert e.barras_metalicas[0].cargas_3d[0].inicio == pytest.approx(onde)


def test_recortar_tira_o_que_fica_fora():
    """Triangular de 0 a 6 kN/m em 6 m; de 2 a 4 m ela vai de 2 a 4 kN/m."""
    c, = c3.recortar([c3.CargaNaBarra(tipo=c3.TRIANGULAR, valor=6.0, pico=6.0, inicio=0.0)], 2.0, 4.0, 6.0)
    assert (c.tipo, c.inicio, c.fim, c.valor, c.valor_fim) == (c3.TRAPEZOIDAL, 0.0, 2.0, pytest.approx(2.0), pytest.approx(4.0))


def _no_espaco(b):
    eixos = bm.eixos_locais(b.inicio, b.fim, b.angulo)
    return [tuple(c.valor * x for x in c3.vetor(c, eixos)) for c in b.cargas_3d]


def test_girar_e_espelhar_fora_da_planta():
    """No giro de 90° em volta de um eixo horizontal, a carga vertical continua para baixo e a dos eixos da barra vai com ela; no espelho, também."""
    _p, e, b = _viga([dict(valor=1.0, direcao=d) for d in (c3.VERTICAL, c3.NO_EIXO, c3.NA_ALTURA, c3.NA_LARGURA)])
    eixo = vt.VistaTrabalho(origem=(0.0, 0.0, 3.0), u=(0.0, 0.0, 1.0), v=(1.0, 0.0, 0.0))                                   # normal em Y
    antes = _no_espaco(b)
    cm.aplicar(e, aj.girar(e, [b.id], eixo, math.pi / 2))
    b = next(x for x in e.barras_metalicas if x.id == b.id)
    depois = _no_espaco(b)
    assert depois[0] == pytest.approx((0.0, 0.0, -1.0))
    for v, w in zip(antes[1:], depois[1:]):
        assert w == pytest.approx(aj.girado(vt.VistaTrabalho(origem=(0.0, 0.0, 0.0), u=eixo.u, v=eixo.v), v, math.pi / 2), abs=1e-9)
    _p, e, b = _viga([dict(valor=1.0, direcao=d) for d in (c3.VERTICAL, c3.NO_EIXO, c3.NA_ALTURA, c3.NA_LARGURA)], fim=(4.0, 0.0, 5.0))
    antes = _no_espaco(b)
    aj._refletir(b, lambda q: (q[0], q[1], -q[2]), lambda v: (v[0], v[1], -v[2]))                 # noqa: SLF001
    depois = _no_espaco(b)
    assert depois[0] == pytest.approx((0.0, 0.0, -1.0))
    assert [tuple(w) for w in depois[1:]] == [pytest.approx((v[0], v[1], -v[2]), abs=1e-9) for v in antes[1:]]


@pytest.mark.parametrize("tipo", [c3.UNIFORME, c3.CONCENTRADA])
def test_carga_na_barra_curva(tipo):
    """Arco de 6 m de corda e 1 m de flecha: R = (3² + 1²)/2 = 5 m, abertura 2·asen(3/5), desenvolvimento 6,435 m. A uniforme de 2 kN/m soma 12,87 kN,
    meio a meio; a concentrada no meio do arco também se divide por igual."""
    s = 10 * math.asin(0.6)
    carga = dict(valor=2.0) if tipo == c3.UNIFORME else dict(tipo=tipo, valor=12.0, inicio=s / 2)
    p, e, b = _viga([carga])
    b.flecha, b.curva_para = 1.0, bm.ACIMA
    assert bm.desenvolvimento(b) == pytest.approx(s) and c3.caminhos(e)[0].comprimento == pytest.approx(s)
    metade = (2.0 * s if tipo == c3.UNIFORME else 12.0) / 2
    assert _reacoes(p, e, (0.0, 6.0)) == pytest.approx([metade, metade], rel=2e-3)


def test_digitados_no_perfil_curvo_e_na_reta_que_segue_nele():
    """No curvo, o comprimento digitado não entra na conta: sem verificação, com o motivo. Na reta que segue num arco, o KLy digitado vale como está,
    e o automático continua ampliado pela curva."""
    p = _peca("W 200 × 46,1", 6.0, "Barra", flambagem={"kly": 2.0})
    p.usar_digitados()
    x, esf = np.linspace(0, 6.0, 9), np.zeros((1, 9, 6))
    esf[0, :, 0] = -300.0
    s = secao("W 200 × 46,1")

    def rd(q):
        return ve._verificar_peca(q, GR50, ["C1"], x, esf)[0]["Compressão"].resistente              # noqa: SLF001
    p.giro = 0.5
    assert rd(p) == pytest.approx(ba.compressao(s, GR50, 6.0, 2.0, 6.0).rd, rel=1e-3)
    livre = _peca("W 200 × 46,1", 6.0, "Barra")
    livre.usar_digitados()
    livre.giro = 0.5
    ly = pc.comprimento_de_flambagem(s, True, 6.0, 12.0)
    assert rd(livre) == pytest.approx(ba.compressao(s, GR50, 6.0, ly).rd, rel=1e-3)
    p.elemento.flecha = 0.5
    with pytest.raises(ba.NaoPrevisto, match="digitados não entram"):
        rd(p)
