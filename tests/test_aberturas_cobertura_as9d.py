"""AS.9d: aberturas na cobertura (D-3904): corte das terças, travessas, barrotes, cargas, vento e telha.

Oráculos à mão no galpão de 12 × 15 m de `test_macros_metalicas_met20e`: quatro pórticos a cada 5 m, duas águas de 10 % (0 a 6 m de planta) com quatro espaços de terça
por água, 1,50 m em planta e 1,50·√1,01 m na inclinação."""
import copy
import math
from collections import defaultdict
from types import SimpleNamespace

import numpy as np
import pytest

from estructo.aco import terca_do_edificio as te
from estructo.aco import verificacao_edificio as ve
from estructo.aco.secoes import secao
from estructo.analitico import vento_cobertura as vcb
from estructo.analitico import vento_paredes as vpa
from estructo.analitico.cargas import _Geometria
from estructo.aplicacoes import pilares_do_modelo as pdm
from estructo.cargas import somatorios as som
from estructo.modelo import aberturas_cobertura as ac
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import cargas_steel_deck as csd
from estructo.modelo import comandos as cm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import fechamentos as fc
from estructo.modelo.arquivo_provisorio import de_dicionario, para_dicionario
from estructo.processamento import assinaturas
from tests.test_laje_steel_deck_as9f import _portico_carregado
from tests.test_macros_metalicas_met20d import _das, _por
from tests.test_macros_metalicas_met20e import _de_aco_cheio, _vento

R = math.sqrt(1.01)


def _cantos(x0, x1, y0, y1, z=6.0):
    return [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)]


# no segundo vão entre pórticos (y de 5 a 10), água da esquerda: corta só a terça de x = 3
VAO = _cantos(2.0, 4.0, 6.5, 8.5)


def _com_vao(pontos=VAO, tercas=None, **valores):
    p, e, base, t = _de_aco_cheio()
    if tercas:
        t = copy.deepcopy(t)
        t.parametros.update(tercas)
        cm.aplicar(e, cj.lancar(e, t))
    c = _por(e, cj.ABRIR, pontos, normal=(0.0, 0.0, 1.0), **valores)
    return p, e, next(x for x in e.conjuntos_metalicos if x.id == t.id), c


def _linha(e, t, x):
    """Os trechos em y das terças da macro na posição x."""
    return sorted(tuple(sorted((round(b.inicio[1], 3), round(b.fim[1], 3)))) for b in _das(e, t).values() if abs(b.inicio[0] - x) < 0.01)


# --- geometria ------------------------------------------------------------------------------------------------------
def test_corta_a_terca_e_fecha_o_vao_com_travessas_e_barrotes():
    _p, e, t, c = _com_vao()
    assert _linha(e, t, 3.0) == [(0, 5), (5, 6.5), (8.5, 10), (10, 15)]
    assert _linha(e, t, 1.5) == _linha(e, t, 4.5) == [(0, 5), (5, 10), (10, 15)]
    b = _das(e, c)
    assert set(b) == {"T1", "T2", "B1", "B2"}
    for nome, x in (("T1", 2.0), ("T2", 4.0)):
        assert b[nome].funcao == "Terça" and sorted(q[1] for q in (b[nome].inicio, b[nome].fim)) == [6.5, 8.5]
        assert all(q[0] == pytest.approx(x) and q[2] == pytest.approx(6.0 + 0.1 * x) for q in (b[nome].inicio, b[nome].fim))
    for nome, y in (("B1", 6.5), ("B2", 8.5)):              # da terça de x = 1,50 à de x = 4,50
        assert b[nome].funcao == bm.BARROTE and b[nome].inicio == pytest.approx((1.5, y, 6.15)) and b[nome].fim == pytest.approx((4.5, y, 6.45))
    assert all(x.articulada_inicio and x.articulada_fim and x.perfil == "Ue 200 × 75 × 25 × 2,65" for x in b.values())


def test_a_travessa_abre_para_a_cumeeira_como_as_tercas():
    for pontos in (VAO, _cantos(8.0, 10.0, 6.5, 8.5)):
        _p, e, t, c = _com_vao(pontos, tercas={"cumeeira": cj.DUAS})
        dela, terca = _das(e, c)["T1"], next(b for b in _das(e, t).values() if abs(b.inicio[0] - pontos[0][0]) < 1.0)
        assert (dela.fim[1] - dela.inicio[1]) * (terca.fim[1] - terca.inicio[1]) > 0 and dela.angulo == pytest.approx(terca.angulo)


def test_borda_junto_da_terca_usa_a_propria_terca():
    _p, e, t, c = _com_vao(_cantos(1.45, 4.55, 6.5, 8.5))
    assert set(_das(e, c)) == {"B1", "B2"} and _linha(e, t, 1.5) == [(0, 5), (5, 10), (10, 15)] and len(_linha(e, t, 3.0)) == 4


def test_lado_junto_do_portico_usa_a_viga_dele():
    _p, e, t, c = _com_vao(_cantos(2.0, 4.0, 5.1, 7.0))
    b = _das(e, c)
    assert set(b) == {"T1", "T2", "B2"} and sorted(q[1] for q in (b["T1"].inicio, b["T1"].fim)) == [5.0, 7.0]
    assert _linha(e, t, 3.0) == [(0, 5), (7, 10), (10, 15)]


def test_medidas_digitadas_e_repeticao_ao_longo_das_tercas():
    _p, e, t, c = _com_vao(_cantos(2.0, 4.0, 1.5, 3.5), largura=1.2, comprimento=1.0, andar=0.25, subir=0.5 * R, quantidade=3, afastamento=5.0)
    vaos = ac.do_edificio(e)
    assert [v.nome for v in vaos] == ["AC1.1", "AC1.2", "AC1.3"]
    for k, v in enumerate(vaos):
        assert v.largura == pytest.approx(1.2) and v.comprimento == pytest.approx(1.0)
        meio = v.ponto((v.t0 + v.t1) / 2, (v.s0 + v.s1) / 2)
        assert meio == pytest.approx((3.5, 2.75 + 5 * k, 6.35))
    assert len(_linha(e, t, 3.0)) == 3 and len(_das(e, c)) == 9           # de x = 3,00 a 4,00: a terça de x = 3 é a travessa de baixo


def test_terca_continua_vira_dois_pedacos_com_as_pontas_articuladas():
    _p, e, t, _c = _com_vao(tercas={"apoio": cj.CONTINUAS})
    pedacos = sorted((b for b in _das(e, t).values() if abs(b.inicio[0] - 3.0) < 0.01), key=lambda b: min(b.inicio[1], b.fim[1]))
    assert _linha(e, t, 3.0) == [(0, 6.5), (8.5, 15)]
    assert all(b.articulada_inicio and b.articulada_fim for b in pedacos)


def test_terca_com_transpasse_guarda_os_dos_dois_lados():
    _p, e, t, _c = _com_vao(tercas={"apoio": cj.COM_TRANSPASSE, "transpasse": 0.6})
    for b in _das(e, t).values():
        onde = sorted(round(b.inicio[1] + math.copysign(s, b.fim[1] - b.inicio[1]), 3) for s, *_l in b.transpasses)
        if abs(b.inicio[0] - 3.0) < 0.01:
            assert onde == ([5.0] if min(b.inicio[1], b.fim[1]) == 0 else [10.0])
        else:
            assert onde == [5.0, 10.0]


# --- recusas --------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("pontos, motivo", [
    (_cantos(2.0, 4.0, 4.0, 6.0), "pórtico passa"), (_cantos(5.0, 7.5, 6.5, 8.5), "água"), (_cantos(-0.5, 2.0, 6.5, 8.5), "borda"),
    (_cantos(2.0, 4.0, 14.0, 16.0), "borda"), (_cantos(20.0, 22.0, 6.5, 8.5), "sobre as terças"), (_cantos(2.0, 2.2, 6.5, 8.5), "30 cm")])
def test_recusa_o_vao_que_nao_cabe(pontos, motivo):
    with pytest.raises(cm.ComandoRecusado, match=motivo):
        _com_vao(pontos)


@pytest.mark.parametrize("y0, y1", [(0.05, 2.0), (13.0, 14.95), (-1.2, -0.4)])
@pytest.mark.parametrize("apoio", [cj.BIAPOIADAS, cj.CONTINUAS])
def test_recusa_o_vao_que_solta_o_balanco(y0, y1, apoio):
    with pytest.raises(cm.ComandoRecusado, match="balanço"):
        _com_vao(_cantos(2.0, 4.0, y0, y1), tercas={"balanco": 1.5, "apoio": apoio})
    p, e, *_ = _com_vao(_cantos(2.0, 4.0, 1.0, 3.0), tercas={"balanco": 1.5, "apoio": apoio})
    pdm.portico_resolvido(p, e)


def test_recusa_dois_vaos_encostados_e_o_que_corta_o_transpasse():
    _p, e, *_ = _com_vao()
    with pytest.raises(cm.ComandoRecusado, match="mesmas terças"):
        _por(e, cj.ABRIR, _cantos(2.0, 4.0, 8.55, 9.5))
    with pytest.raises(cm.ComandoRecusado, match="transpasse"):
        _com_vao(_cantos(2.0, 4.0, 5.4, 7.0), tercas={"apoio": cj.COM_TRANSPASSE, "transpasse": 0.6})


# --- cargas ---------------------------------------------------------------------------------------------------------
def test_cargas_da_travessa_a_mao():
    _p, e, _t, c = _com_vao(peso=0.30)
    b = _das(e, c)
    # telha até o meio do caminho da terça vizinha (0,50/2 em planta) e metade do vão de 2,00 m com o domo
    for nome in ("T1", "T2"):
        assert b[nome].carga_permanente == pytest.approx(0.10 * 0.25 * R + 0.30 * 1.0 * R, abs=1e-6)
        assert b[nome].carga_variavel == pytest.approx(0.25 * (0.25 + 1.0), abs=1e-6)
    assert b["B1"].carga_permanente == b["B1"].carga_variavel == 0.0


def test_terca_no_papel_da_travessa_leva_ate_o_meio_do_vao():
    """O vão de 3,10 m encosta nas terças de x = 1,50 e 4,50, e a de 3,00 é cortada. Cada uma já leva 0,75 m de cada lado e, só nos 2,00 m do vão, mais 0,75 m, até o meio dele. Ali a
    telha acaba na borda, a 0,05 m do eixo, e o domo de 0,30 kN/m² pesa 1,55 m."""
    _p, e, t, _c = _com_vao(_cantos(1.45, 4.55, 6.5, 8.5), peso=0.30)
    for b in _das(e, t).values():
        if b.inicio[0] in (1.5, 4.5):
            assert (b.carga_permanente, b.carga_variavel) == pytest.approx((0.10 * 1.5 * R, 0.25 * 1.5), abs=1e-6)
    a_mais = csd.nas_barras(e)
    por_id = {b.id: b for b in e.barras_metalicas}
    assert sorted(por_id[a.apoio.id].inicio[0] for a in a_mais) == [1.5, 4.5]
    for a in a_mais:
        b = por_id[a.apoio.id]
        ys = sorted(b.inicio[1] + s * (b.fim[1] - b.inicio[1]) / b.comprimento for s in (a.x0, a.x1))
        assert ys == pytest.approx([6.5, 8.5]) and a.variavel == pytest.approx(0.25 * 0.75)
        assert a.permanente == pytest.approx((0.30 * 1.55 - 0.10 * 0.75) * R)


def _sobrecarga_nas_pecas(e):
    return sum(b.carga_variavel * b.comprimento for b in e.barras_metalicas if b.funcao == "Terça") + sum(a.variavel * (a.x1 - a.x0) for a in csd.nas_barras(e))


@pytest.mark.parametrize("pontos, tercas", [
    (VAO, None), (_cantos(1.45, 4.55, 6.5, 8.5), None), (_cantos(0.05, 5.95, 6.5, 8.5), None), (_cantos(1.45, 4.55, 5.2, 9.8), {"apoio": cj.CONTINUAS}),
    (_cantos(1.7, 2.8, 6.5, 8.5), None), (_cantos(1.45, 2.4, 6.5, 8.5), None), (_cantos(8.0, 10.0, 6.5, 8.5), None), (_cantos(2.0, 5.95, 1.0, 4.0), {"balanco": 1.0})])
def test_a_sobrecarga_que_chega_as_pecas_cobre_a_do_telhado(pontos, tercas):
    """Equilíbrio: 0,25 kN/m² em 12 m × o comprimento das terças, com o vão fechado pelo domo."""
    _p, e, *_ = _com_vao(pontos, tercas=tercas)
    cobre = 0.25 * 12.0 * (15.0 + 2 * (tercas or {}).get("balanco", 0.0))
    assert cobre - 1e-6 <= _sobrecarga_nas_pecas(e) < 1.02 * cobre


def test_dois_vaos_um_de_cada_lado_da_mesma_terca_somam():
    """Vãos de x = 0,05 a 2,95 e de 3,05 a 5,95: a terça de 3,00 leva 1,50 m de cada lado, 0,75 kN/m ao todo, e os 45 kN do telhado fecham exatos."""
    _p, e, t, _c = _com_vao(_cantos(0.05, 2.95, 5.2, 9.8))
    _por(e, cj.ABRIR, _cantos(3.05, 5.95, 5.2, 9.8), normal=(0.0, 0.0, 1.0))
    b = next(b for b in _das(e, t).values() if b.inicio[0] == 3.0 and min(b.inicio[1], b.fim[1]) == 5.0)
    dela = [a for a in csd.nas_barras(e) if a.apoio.id == b.id]
    assert len(dela) == 2 and b.carga_variavel + sum(a.variavel for a in dela) == pytest.approx(0.75)
    assert _sobrecarga_nas_pecas(e) == pytest.approx(45.0, abs=1e-4)


def test_a_carga_a_mais_chega_ao_portico_e_ao_somatorio():
    """No pórtico, a resultante das variáveis é a mesma das peças; e a terça contínua só recebe a mais nos 4,60 m do vão, não nos 15 m."""
    p, e, t, _c = _com_vao(_cantos(1.45, 4.55, 5.2, 9.8), tercas={"apoio": cj.CONTINUAS})
    a_mais = csd.nas_barras(e)
    assert all(b.carga_permanente == pytest.approx(0.15 * R, abs=1e-6) for b in _das(e, t).values() if b.inicio[0] in (1.5, 4.5))
    assert len(a_mais) == 2 and all(a.x1 - a.x0 == pytest.approx(4.6) for a in a_mais)
    snap = _portico_carregado(p, e)
    postas = -sum(c.forca[2] for c in snap.cargas_concentradas if c.caso == "Variável" and c.origem[0].elemento_id in {a.apoio.id for a in a_mais})
    assert postas == pytest.approx(2 * 0.25 * 0.75 * 4.6, rel=1e-4)
    do_vao = [x for q in e.pavimentos for x in som.somar(p, e, q.id).parcelas if x.parte.startswith("steel_deck")]
    assert sum(x.total for x in do_vao if x.caso == "Variável") == pytest.approx(2 * 0.25 * 0.75 * 4.6)
    antes = assinaturas(e)
    next(x for x in e.conjuntos_metalicos if x.tipo == cj.ABRIR).parametros["peso"] = 0.5
    assert assinaturas(e) != antes


def test_alternancia_de_vaos_tira_tambem_a_carga_do_trecho():
    """Dois vãos de 5 m, 1 kN/m só de 1,5 a 3,5 m do primeiro. Carga P em a, num dos vãos: M no apoio do meio = −P·a·(L² − a²)/(4·L²); no trecho, −∫x·(25 − x²)dx/100 = −0,8875 kN·m.
    Tirada a carga, o apoio ganha isso de volta."""
    c = te.Continua(10.0, (0.0, 5.0, 10.0), (), (), (0.0, 0.0, 1.0), (1.0, 0.0, 0.0), 0.0, ((1.5, 3.5, 1.0),))
    x = np.array([0.0, 5.0, 5.0, 10.0])
    achados = te.acrescimos(c, SimpleNamespace(linha=c.linha(), perfis=(secao("Ue 200 × 75 × 20 × 2,00"),) * 2), x)
    assert achados["Q(pares)"].mx[1] == pytest.approx(0.8875, rel=1e-3) and achados["Q(ímpares)"].mx[1] == pytest.approx(0.0, abs=1e-9)
    # no balanço de 2 m com 1 kN/m na metade de fora: 1 × 1,5 = q·2²/2
    assert te.Continua(12.0, (0.0, 5.0, 10.0), (), (), (0.0, 0.0, 1.0), (1.0, 0.0, 0.0), 0.0, ((11.0, 12.0, 1.0),)).dos_trechos() == pytest.approx({2: 0.75})


def test_a_carga_posta_a_mao_fica():
    p, e, _b, t = _de_aco_cheio()
    longe = next(b for b in _das(e, t).values() if abs(b.inicio[0] - 6.0) < 0.01 and min(b.inicio[1], b.fim[1]) == 0.0)
    cortada = next(b for b in _das(e, t).values() if abs(b.inicio[0] - 3.0) < 0.01 and min(b.inicio[1], b.fim[1]) == 5.0)
    longe.carga_permanente, cortada.carga_permanente = 9.0, cortada.carga_permanente + 2.0
    c = _por(e, cj.ABRIR, VAO, normal=(0.0, 0.0, 1.0))
    t1 = _das(e, c)["T1"]
    t1.carga_variavel += 3.0
    a_mao = t1.carga_variavel
    _por(e, cj.ABRIR, _cantos(8.0, 10.0, 6.5, 8.5), normal=(0.0, 0.0, 1.0))
    agora = {b.id: b for b in e.barras_metalicas}
    assert agora[longe.id].carga_permanente == 9.0 and agora[t1.id].carga_variavel == pytest.approx(a_mao)
    meia = [b.carga_permanente for b in e.barras_metalicas if b.funcao == "Terça" and abs(b.inicio[0] - 3.0) < 0.01 and 5.0 <= min(b.inicio[1], b.fim[1]) < 10.0]
    assert meia == pytest.approx([0.10 * 1.5 * R + 2.0] * 2, abs=1e-5)


@pytest.mark.parametrize("apagar", (False, True))
def test_mover_ou_apagar_o_vao_guarda_a_carga_posta_a_mao(apagar):
    """Movido 0,60 m ao longo das terças, os 3,0 kN/m da travessa, os 2,0 da terça cortada e os 9,0 da de longe ficam. Apagado, a terça volta inteira com os 2,0 dela."""
    _p, e, t, c = _com_vao()
    longe = next(b for b in _das(e, t).values() if abs(b.inicio[0] - 6.0) < 0.01 and min(b.inicio[1], b.fim[1]) == 0.0)
    pedaco = next(b for b in _das(e, t).values() if abs(b.inicio[0] - 3.0) < 0.01 and min(b.inicio[1], b.fim[1]) == 5.0)
    t1 = _das(e, c)["T1"]
    longe.carga_permanente, pedaco.carga_permanente, t1.carga_variavel = 9.0, pedaco.carga_permanente + 2.0, t1.carga_variavel + 3.0
    cm.aplicar(e, cm.apagar(e, [c.id, *c.barras.values()]) if apagar else cm.mover(e, [c.id, *c.barras.values()], 0.0, 0.6))
    agora = {b.id: b for b in e.barras_metalicas}
    assert agora[longe.id].carga_permanente == 9.0
    da_linha = [b.carga_permanente for b in agora.values() if b.funcao == "Terça" and abs(b.inicio[0] - 3.0) < 0.01 and 5.0 <= min(b.inicio[1], b.fim[1]) < 10.0]
    assert da_linha[0] == pytest.approx(0.15 * R + 2.0, abs=1e-5) and len(da_linha) == (1 if apagar else 2)
    if not apagar:
        x = next(x for x in e.conjuntos_metalicos if x.tipo == cj.ABRIR)
        assert _linha(e, next(x for x in e.conjuntos_metalicos if x.id == t.id), 3.0)[1:3] == [(5, 7.1), (9.1, 10)]
        assert _das(e, x)["T1"].carga_variavel == pytest.approx(0.25 * 1.25 + 3.0, abs=1e-5)


def test_trocar_o_peso_da_telha_chega_as_travessas():
    _p, e, t, c = _com_vao(peso=0.30)
    telha = _por(e, cj.COBRIR, base=list(t.barras.values())[:1], carga=cj.TROCAR)
    peso = round(fc.paginar(e, telha).peso, 4)
    c = next(x for x in e.conjuntos_metalicos if x.id == c.id)
    assert _das(e, c)["T1"].carga_permanente == pytest.approx(peso * 0.25 * R + 0.30 * R, abs=1e-6)


# --- refazer --------------------------------------------------------------------------------------------------------
def test_mover_e_apagar_o_vao_refaz_as_tercas():
    _p, e, t, c = _com_vao()
    ids = {b.id for b in e.barras_metalicas if b.funcao == "Terça"} - set(c.barras.values())
    outra = copy.deepcopy(c)
    outra.parametros["andar"] = 5.0
    cm.aplicar(e, cj.lancar(e, outra))
    t = next(x for x in e.conjuntos_metalicos if x.id == t.id)
    assert _linha(e, t, 3.0) == [(0, 5), (5, 10), (10, 11.5), (13.5, 15)]
    c = next(x for x in e.conjuntos_metalicos if x.id == c.id)
    dif = cm.apagar(e, [c.id, *c.barras.values()])
    cm.aplicar(e, dif)
    t = next(x for x in e.conjuntos_metalicos if x.id == t.id)
    assert _linha(e, t, 3.0) == [(0, 5), (5, 10), (10, 15)] and not any(b.funcao == bm.BARROTE for b in e.barras_metalicas)
    assert len(ids & {b.id for b in e.barras_metalicas}) >= len(ids) - 2


def test_mudar_o_espacamento_das_tercas_refaz_o_requadro():
    _p, e, t, c = _com_vao()
    t = copy.deepcopy(t)
    t.parametros["espacamento"] = 1.05                      # seis espaços de 1,00 m em planta
    cm.aplicar(e, cj.lancar(e, t))
    c = next(x for x in e.conjuntos_metalicos if x.id == c.id)
    b = _das(e, c)
    assert set(b) == {"B1", "B2"} and b["B1"].inicio[0] == pytest.approx(2.0) and b["B1"].fim[0] == pytest.approx(4.0)


def test_apagar_as_tercas_leva_a_abertura():
    _p, e, t, c = _com_vao()
    cm.aplicar(e, cm.apagar(e, [t.id, *t.barras.values()]))
    assert not any(x.tipo in (cj.ABRIR, cj.TERCAS) for x in e.conjuntos_metalicos) and not any(b.funcao in ("Terça", bm.BARROTE) for b in e.barras_metalicas)


def test_perfil_trocado_a_mao_fica():
    _p, e, base, t = _de_aco_cheio()
    outro = next(b for b in _das(e, t).values() if abs(b.inicio[0] - 3.0) < 0.01 and min(b.inicio[1], b.fim[1]) == 5.0)
    outro.perfil = "Ue 200 × 75 × 25 × 3,00"
    _por(e, cj.ABRIR, VAO)
    t = next(x for x in e.conjuntos_metalicos if x.id == t.id)
    for b in _das(e, t).values():
        meu = abs(b.inicio[0] - 3.0) < 0.01 and 5.0 <= min(b.inicio[1], b.fim[1]) < 10.0
        assert b.perfil == ("Ue 200 × 75 × 25 × 3,00" if meu else "Ue 200 × 75 × 25 × 2,65")


def test_arquivo_guarda_a_abertura():
    p, e, *_ = _com_vao()
    q, _avisos = de_dicionario(para_dicionario(p)) if isinstance(de_dicionario(para_dicionario(p)), tuple) else (de_dicionario(para_dicionario(p)), ())
    outro = q.edificios[0]
    assert outro.conjuntos_metalicos == e.conjuntos_metalicos and ac.do_edificio(outro) == ac.do_edificio(e)


# --- as outras macros -----------------------------------------------------------------------------------------------
def test_correntes_nao_passam_pelo_vao():
    _p, e, base, t = _de_aco_cheio()
    lc = _por(e, cj.CORRENTES, base=[next(iter(t.barras.values()))])
    antes = {k: (b.inicio, b.fim) for k, b in _das(e, lc).items()}
    _por(e, cj.ABRIR, VAO)
    lc = next(x for x in e.conjuntos_metalicos if x.id == lc.id)
    depois = {k: (b.inicio, b.fim) for k, b in _das(e, lc).items()}
    # saem as duas do meio do vão entre pórticos, y = 7,50, de x = 1,50 a 3,00 e de 3,00 a 4,50; o resto não muda
    sairam = {k: v for k, v in antes.items() if k not in depois}
    assert sorted((round(min(a[0], b[0]), 2), a[1]) for a, b in sairam.values()) == [(1.5, 7.5), (3.0, 7.5)]
    assert all(antes[k] == v for k, v in depois.items())


def test_maos_e_contraventamento_nao_veem_a_travessa():
    _p, e, base, t = _de_aco_cheio()
    mf, cc = _por(e, cj.MAOS, base=base), _por(e, cj.COBERTURA, base=base)
    antes = [{k: (b.inicio, b.fim) for k, b in _das(e, c).items()} for c in (mf, cc)]
    _por(e, cj.ABRIR, _cantos(2.0, 4.0, 5.1, 7.0))
    (da_cortada,) = [k for k, (p, q) in antes[0].items() if p == pytest.approx((3.0, 5.155, 6.3), abs=1e-3)]
    del antes[0][da_cortada]                                # a que prendia na terça que o vão tirou dali
    for tipo, a in zip((cj.MAOS, cj.COBERTURA), antes):
        c = next(x for x in e.conjuntos_metalicos if x.tipo == tipo)
        assert {k: (b.inicio, b.fim) for k, b in _das(e, c).items()} == a
        cm.aplicar(e, cj.lancar(e, c))
        assert {k: (b.inicio, b.fim) for k, b in _das(e, next(x for x in e.conjuntos_metalicos if x.id == c.id)).items()} == a


def test_avisa_do_contraventamento_que_cruza_o_vao():
    _p, e, base, _t = _de_aco_cheio()
    _por(e, cj.COBERTURA, base=base)
    assert ac.avisos(e) == []
    _por(e, cj.ABRIR, _cantos(2.0, 4.0, 1.5, 3.5))          # no primeiro vão, onde está o X
    (aviso,) = ac.avisos(e)
    assert aviso.startswith("AC1: CC1-D") and "contraventamento" in aviso


# --- telha ----------------------------------------------------------------------------------------------------------
def _coberto(pontos=VAO, telha=None, **valores):
    p, e, t, c = _com_vao(pontos, **valores)
    tl = _por(e, cj.COBRIR, base=[next(iter(t.barras.values()))], **(telha or {}))
    return p, e, tl


def test_a_telha_perde_so_a_area_do_vao():
    p, e, _b, t = _de_aco_cheio()
    tl = _por(e, cj.COBRIR, base=[next(iter(t.barras.values()))])
    cheia = fc.paginar(e, tl)
    _p, e, tl = _coberto()
    com = fc.paginar(e, tl)
    # 2,00 m ao longo das terças por 2,00·√1,01 m na inclinação, só na água da esquerda
    assert cheia.area - com.area == pytest.approx(2.0 * 2.0 * R, abs=1e-3) and len(com.faces) == len(cheia.faces) == 2
    (face,) = [f for f in com.faces if f.vaos]
    x0, x1, s0, s1, no_pe = face.vaos[0]
    cantos = face.no_espaco([x0, x1], [s0, s1], [0.0, 0.0])
    assert not no_pe and sorted(cantos[:, 1]) == pytest.approx([6.5, 8.5]) and sorted(cantos[:, 0]) == pytest.approx([2.0, 4.0], abs=0.02)
    assert face.arremates["Contorno das aberturas"] == pytest.approx(2 * (2.0 + 2.0 * R))
    assert [f.arremates.get("Laterais") for f in com.faces] == [f.arremates.get("Laterais") for f in cheia.faces]


def test_a_gola_sobe_e_a_aba_fica_em_cima_da_telha():
    _p, e, tl = _coberto(gola=0.25, aba=0.15)
    p = fc.paginar(e, tl)
    (peca,) = [x for x in p.pecas if x.tipo == "Contorno das aberturas"]
    a, b = 2.0, 2.0 * R
    assert peca.area == pytest.approx(2 * (a + b) * 0.25 + (a + 0.3) * (b + 0.3) - a * b, abs=1e-3) and peca.comprimento == pytest.approx(2 * (a + b))
    face = p.faces[peca.face]
    alto = max(q @ face._n[0] - face._p[0] @ face._n[0] for aba in peca.abas for q in map(np.array, aba))
    assert alto == pytest.approx(0.042 + 0.25, abs=1e-3)       # a onda de 40 mm, 2 mm de folga e a gola
    _p, e, tl = _coberto(gola=0.0)
    assert not any(x.tipo == "Contorno das aberturas" for x in fc.paginar(e, tl).pecas)


def test_vao_nas_duas_aguas_e_na_continua():
    for pontos in (VAO, _cantos(8.0, 10.0, 6.5, 8.5)):
        for tercas in ({"apoio": cj.CONTINUAS}, {"cumeeira": cj.DUAS}):
            _p, e, tl = _coberto(pontos, tercas=tercas)
            p = fc.paginar(e, tl)
            assert [len(f.vaos) for f in p.faces].count(1) == 1 and len(p.faces) == 2
            (f,) = [f for f in p.faces if f.vaos]
            meio = f.no_espaco(sum(f.vaos[0][:2]) / 2, sum(f.vaos[0][2:4]) / 2, 0.0)
            assert meio[0] == pytest.approx(sum(q[0] for q in pontos) / 4, abs=0.02) and meio[1] == pytest.approx(7.5)


# --- análise --------------------------------------------------------------------------------------------------------
def _com_vento(p, e):
    _vento(e, cobertura=True, paredes=False)
    return pdm.portico_resolvido(p, e)


def test_o_barrote_leva_as_travessas_e_a_terca_cortada():
    p, e, _t, c = _com_vao(peso=0.30)
    snap, res, *_ = pdm.portico_resolvido(p, e)
    b1 = _das(e, c)["B1"].id
    meu = [b for b in snap.barras if b.origem[0].elemento_id == b1]
    # 1,50 m de barrote entre a terça de x = 1,50 e a cortada, x = 3,00, com a travessa em 2,00; simétrico. Em cada ponta: uma travessa de 2,00 m e meia terça de 1,50 m
    travessa, terca = (0.10 * 0.25 + 0.30) * R * 2.0 / 2, 0.10 * 1.5 * R * 1.5 / 2
    na_ponta = travessa + terca / 2
    assert len(meu) == 4 and max(abs(res["Permanente"].esforcos[b.id][2]) for b in meu) == pytest.approx(na_ponta / R, rel=1e-3)      # a parte perpendicular ao barrote
    maior = max(abs(res["Permanente"].esforcos[b.id][i]) for b in meu for i in (4, 10))
    assert maior == pytest.approx(na_ponta * 1.5 - travessa * 1.0, rel=1e-3)                    # em planta: ponta a 1,50 m do meio, travessa a 1,00 m


def test_o_vento_do_telhado_nao_muda_com_o_vao_e_chega_as_travessas():
    def sobe(p, e):
        """{nome: força perpendicular ao telhado, kN} no primeiro caso."""
        snap = _com_vento(p, e)[0]
        caso, geo = next(x.id for x in snap.casos if x.id.startswith("Vento 0°")), _Geometria(snap)
        nomes, por = {b.id: b.nome for b in e.barras_metalicas}, defaultdict(float)
        for x in snap.cargas:
            if x.caso == caso and hasattr(x, "q") and x.origem and x.origem[0].elemento_id in nomes:
                a, b = x.trecho or (0.0, geo.trecho(x.barra_id)[2])
                por[nomes[x.origem[0].elemento_id]] += x.q[2] * (b - a)
        return por
    p, e, *_ = _de_aco_cheio()
    antes = sobe(p, e)
    p, e, *_ = _com_vao()
    depois = sobe(p, e)
    assert sum(depois.values()) == pytest.approx(sum(antes.values()), rel=1e-6) and abs(sum(antes.values())) > 1
    pressao = antes["TR1-3.2"] / (5.0 * 1.5)                                                   # por m² em planta, a mesma na água toda
    for nome in ("AC1-T1", "AC1-T2"):                       # de meio caminho da terça vizinha ao meio do vão, em 2,00 m
        assert depois[nome] == pytest.approx(pressao * 2.0 * (0.25 + 1.0), rel=1e-6)


def test_as_pecas_sao_verificadas_e_o_barrote_nao_apoia_a_terca_em_que_se_apoia():
    p, e, *_ = _com_vao()
    v = ve.Verificador(p, e, _com_vento(p, e))
    vaos = {q.rotulo: q.L for q in v.pecas if q.rotulo.startswith(("TR1-2.2", "TR1-3.2", "AC1"))}
    assert vaos == pytest.approx({"TR1-2.2": 5.0, "TR1-3.2": 1.5, "TR1-3.2b": 1.5, "AC1-T1": 2.0, "AC1-T2": 2.0, "AC1-B1": 3 * R, "AC1-B2": 3 * R})
    r = {q.nome: q for q in ve.verificar(p, e, _com_vento(p, e)).perfis}
    assert all(r[n].verificado and r[n].aproveitamento > 0 for n in vaos)


def test_o_barrote_nao_trava_a_terca_em_que_se_apoia():
    from estructo.criterios.catalogo.metalicas import NAS_PECAS
    from tests.test_terca_continua_edificio_met9g import _criterio
    p, e, *_ = _com_vao()
    _criterio(p, "metalicas_travamento_lateral", NAS_PECAS)
    trechos = {q.rotulo: [x for par in q.trechos for x in par] for q in ve.Verificador(p, e, _com_vento(p, e)).pecas}
    assert trechos["TR1-2.2"] == pytest.approx([0.0, 5.0]) and trechos["TR1-4.2"] == pytest.approx([0.0, 5.0])


def test_o_vao_que_perdeu_o_lugar_avisa():
    p, e, t, c = _com_vao()
    telha = _por(e, cj.COBRIR, base=list(t.barras.values())[:1])
    assert not ac.sem_lugar(e)
    for b in e.barras_metalicas:                            # o pórtico de y = 5 vai para y = 7, no meio do vão
        if b.funcao == "Viga de cobertura" and b.inicio[1] == b.fim[1] == 5.0:
            b.inicio, b.fim = ((q[0], 7.0, q[2]) for q in (b.inicio, b.fim))
    (aviso,) = ac.sem_lugar(e)
    assert aviso.startswith(f"{c.nome} não vale mais: o pórtico passa") and aviso in ac.avisos(e) and aviso in fc.paginar(e, telha).avisos


def test_vao_que_pode_ficar_aberto_entra_na_pressao_interna():
    _p, e, *_ = _com_vao(aberta=True)
    _vento(e, cobertura=True, paredes=False)
    maior, menor, nomes = vpa.cpi_das_aberturas(e)
    (c,), _avisos = vcb.coberturas(e)
    # NBR 6123:2023, 6.3.2.1 c: o Ce do telhado no lugar do vão, x = 3 na água da esquerda e y de 6,50 a 8,50, em cada vento do edifício
    ce = [v for k in e.vento.casos for a, b, v in c.ce(k.angulo).faixas(c.s_meio - 3.0 if c.v[0] > 0 else c.s_meio + 3.0) if min(b, 8.5) - max(a, 6.5) > 0.05]
    assert nomes == ["AC1"] and (maior, menor) == pytest.approx((max(ce), min(ce))) and maior < 0
    assert [x for x in vcb.avisos_do_edificio(e) if "abertura aberta (AC1)" in x]
    _p, e, *_ = _com_vao()
    _vento(e, cobertura=True, paredes=False)
    assert vpa.cpi_das_aberturas(e) is None and not [x for x in vcb.avisos_do_edificio(e) if "abertura aberta" in x]


def test_na_prancha_o_vao_vem_cotado_e_com_os_cortes_da_gola():
    from tests.test_prancha_telhamento_as9b import _docs, _textos
    p, e, base, t = _de_aco_cheio()
    _por(e, cj.COBRIR, base=list(t.barras.values())[:1])
    _por(e, cj.ABRIR, VAO, normal=(0.0, 0.0, 1.0))
    docs = _docs(p, e)
    textos = _textos(docs["Planta de telhamento - TL1"])
    # ao longo da telha, da ponta dela (0,10 m além da terça): 100 + 2.000·√1,01, o vão de 2.000·√1,01 e o que falta até a cumeeira; de través, 6,60 m de cada lado
    assert "VÃO 2000 × 2010" in textos and textos.count("2110") >= 1 and textos.count("6600") == 2
    detalhes = _textos(docs["Detalhes do telhamento - TL1"])
    assert {"CORTE D - ABERTURA, LADO DE BAIXO", "CORTE E - ABERTURA, LADO DE CIMA"} <= set(detalhes)


def test_pela_vista_de_trabalho(qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    p, e, _b, _t = _de_aco_cheio()
    janela = JanelaPrincipal()
    qtbot.addWidget(janela)
    janela.show()
    janela.definir_projeto(p)
    w = janela.abrir_macro_metalica(cj.ABRIR)
    qtbot.waitExposed(w)
    w.abrir_vista(next(v for v in w.vistas if v.nome == "Cobertura"))
    w._pontos_marcados(w.quadro.ferramenta, [(2.0, 6.5, 6.0), (4.0, 8.5, 6.0)])
    assert w.macro.nome == "AC1" and set(w.macro.barras) == {"T1", "T2", "B1", "B2"} and w.painel.botao_soltar.isHidden()
    w.painel.campos["largura"].definir_valor(3.0)
    assert w.aplicar_macro()
    (x,) = ac.do_edificio(e)
    assert x.largura == pytest.approx(3.0)
    w.apagar_macro()
    assert not ac.do_edificio(e) and len([b for b in e.barras_metalicas if b.funcao == bm.BARROTE]) == 0


@pytest.mark.parametrize("onde", ["B1", "T1"])
def test_guarda_corpo_na_peca_do_contorno_nao_derruba_a_verificacao(onde):
    """A força no corrimão triplica as combinações das peças que a recebem; as torções do contorno do vão acompanham."""
    from tests.test_ligacao_requadro_as9u import _verificador
    p, e, _t, c = _com_vao()
    sem = _verificador(p, e)
    peca = _das(e, c)[onde].id
    _por(e, cj.GUARDA_CORPO, base=[peca])
    v = _verificador(p, e)
    assert v._da_escada and v.resultado().perfis and len(v.resultado().perfis) >= len(sem.resultado().perfis)
    k = next(k for k, q in enumerate(v.pecas) if q.elemento.id == peca)
    assert [v.nomes_com_succao[q] for q in v.quais_da_succao(k)] == v._nomes_da(k) and len(v.esforcos_com_succao(k)) == len(v.nomes_com_succao)
    assert v.esforcos_com_succao(k)[v.quais_da_succao(k)] == pytest.approx(v._esforcos(k))
