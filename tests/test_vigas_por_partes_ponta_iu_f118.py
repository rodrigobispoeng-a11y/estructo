"""IU.F118 (15/12/2026, cortar os tempos do modelador): grip na ponta de uma viga comprida refaz só as vigas perto do
pedaço mexido. Antes, a caixa da viga inteira (25–34 m no OBRA-7 LAZER) cruzava meia planta e a conta por partes
desistia (refazia as 45 vigas, 33–48 ms).

Oráculos: os pedaços mexidos de `planta._pedacos_mexidos` conferidos à mão (geometria de reta); e a conta inteira
(`planta._vigas_da_planta`) com o mesmo edifício depois de cada comando, como no M3."""
from __future__ import annotations

import pytest

from estructo import planta as pl
from test_planta_por_partes_m3 import _copias_lado_a_lado, obra  # noqa: F401  (fixture)
from test_planta_por_partes_ms2 import _pavimento_cheio


def _caixas(pedacos):
    return sorted(pl._caixa_crescida(p, 0.0) for p in pedacos)


def test_pedacos_esticar_e_encurtar_na_mesma_reta():
    # linha (0,0)-(10,0)-(10,5): a 1ª ponta vai para (-0,5; 0): ganhou só o pedaço de x = -0,5 a 0
    assert _caixas(pl._pedacos_mexidos([(0, 0), (10, 0), (10, 5)], [(-0.5, 0), (10, 0), (10, 5)], False)) == [
        (-0.5, 0.0, 0.0, 0.0)]
    # a última ponta encurta de y = 5 para y = 3: perdeu só o pedaço de y = 3 a 5
    assert _caixas(pl._pedacos_mexidos([(0, 0), (10, 0), (10, 5)], [(0, 0), (10, 0), (10, 3)], False)) == [
        (10.0, 3.0, 10.0, 5.0)]


def test_pedacos_fora_da_reta_levam_o_lado_inteiro():
    # a ponta (0,0) vai para (0; 0,2): o lado sai da reta, a caixa cobre o lado antigo e o novo (faixa varrida)
    assert _caixas(pl._pedacos_mexidos([(0, 0), (10, 0)], [(0, 0.2), (10, 0)], False)) == [(0.0, 0.0, 10.0, 0.2)]
    # sentido invertido (a ponta passou da outra): o lado inteiro
    assert _caixas(pl._pedacos_mexidos([(0, 0), (1, 0)], [(2, 0), (1, 0)], False)) == [(0.0, 0.0, 2.0, 0.0)]


def test_lado_que_muda_de_direcao_leva_os_vizinhos_inteiros():
    # IU.F118b (OBRA-7 TELHADO, V913 com a última ponta puxada de lado): a esquadria entre os trechos muda a faixa do
    # trecho vizinho inteiro (`faixas_da_polilinha`), mesmo com as pontas dele paradas. Linha (0,0)-(0,4)-(0,6): a última
    # ponta vai para (−0,3; 6): o 2º lado inteiro (faixa varrida) e o 1º lado inteiro (vizinho)
    assert _caixas(pl._pedacos_mexidos([(0, 0), (0, 4), (0, 6)], [(0, 0), (0, 4), (-0.3, 6)], False)) == [
        (-0.3, 4.0, 0.0, 6.0), (0.0, 0.0, 0.0, 4.0)]
    # esticar na mesma reta não muda a esquadria: só o pedaço ganho
    assert _caixas(pl._pedacos_mexidos([(0, 0), (0, 4), (0, 6)], [(0, 0), (0, 4), (0, 6.5)], False)) == [
        (0.0, 6.0, 0.0, 6.5)]
    # trecho sem comprimento: sem correspondência (a viga inteira)
    assert pl._pedacos_mexidos([(0, 0), (0, 0), (0, 6)], [(0, 0), (0, 0), (0, 6.5)], False) is None


def test_pedacos_do_anel_fechado_e_sem_correspondencia():
    # retângulo 4×3 com o canto (4,0) puxado para (5,0): o lado de baixo cresce 1 m na reta (só o pedaço de 4 a 5) e o
    # da direita sai da reta (caixa de (4,0), (4,3), (5,0), (4,3))
    antigo = [(0, 0), (4, 0), (4, 3), (0, 3)]
    novo = [(0, 0), (5, 0), (4, 3), (0, 3)]
    assert _caixas(pl._pedacos_mexidos(antigo, novo, True)) == [(4.0, 0.0, 5.0, 0.0), (4.0, 0.0, 5.0, 3.0)]
    assert pl._pedacos_mexidos(antigo, antigo, True) == []
    assert pl._pedacos_mexidos(antigo, novo[:3], True) is None        # número de pontos mudou


def test_so_pontos_mudaram_na_assinatura():
    from estructo.modelo.assinaturas import assinatura
    from estructo.modelo.elementos import Viga
    v = Viga(pontos=[(0.0, 0.0), (10.0, 0.0)], b=0.2)
    a = assinatura(v)
    v.pontos = [(-0.5, 0.0), (10.0, 0.0)]
    caixas = pl._trechos_mexidos(a, assinatura(v))
    assert caixas == [(-0.5 - 0.2, -0.2, 0.0 + 0.2, 0.2)]             # crescida pela largura (excentricidade 0)
    b = assinatura(v)
    v.h = 0.6                                                          # outra coisa mudou: a viga inteira
    assert pl._trechos_mexidos(b, assinatura(v)) is None
    v2 = Viga(pontos=[(0.0, 0.0), (10.0, 0.0)], dfs_fim=0.1)          # rampa: o topo varia com o comprimento
    c = assinatura(v2)
    v2.pontos = [(-0.5, 0.0), (10.0, 0.0)]
    assert pl._trechos_mexidos(c, assinatura(v2)) is None


def test_grip_na_ponta_da_viga_comprida_refaz_so_a_vizinhanca(obra, monkeypatch):  # noqa: F811
    """Com 4 cópias lado a lado, a viga de baixo esticada até cruzar a planta toda; o grip de 5 cm na ponta dela dá
    a mesma planta da conta inteira, pela conta por partes (antes: a conta inteira, com as 41 vigas)."""
    import math
    from estructo.modelo import comandos as cm
    from estructo.modelo.contorno_lajes import ajustar_lajes
    monkeypatch.setenv("ESTRUCTO_CONFERIR_PLANTA", "0")
    ed = obra.edificios[0]
    pav = _pavimento_cheio(ed)
    h = cm.Historico(obra)
    _copias_lado_a_lado(h, ed, pav)
    from estructo.modelo.elementos import Viga
    xs = [q[0] for v in pav.vigas for q in v.pontos]
    ys = sorted({q[1] for v in pav.vigas for q in v.pontos})
    # uma viga nova atravessando as 4 cópias a meia altura (cruza em X as verticais de todas)
    y = (ys[0] + ys[-1]) / 2.0 + 0.37
    viga = Viga(nome="V900", pontos=[(min(xs) - 0.5, y), (max(xs) + 0.5, y)], b=0.14, h=0.4)
    h.executar(cm.criar(ed, viga, pav.id))
    i = 1
    pl._VIGAS_GUARDADAS.clear()
    original = pl._vigas_da_planta
    tamanhos = []

    def contar(pavimento, pilares, **kw):
        tamanhos.append(len(pavimento.vigas))
        return original(pavimento, pilares, **kw)
    monkeypatch.setattr(pl, "_vigas_da_planta", contar)
    pl.figuras_da_planta(ed, pav.id)
    for passo in (0.05, -0.05, 0.30):
        (x, y), (x1, y1) = viga.pontos[i], viga.pontos[1 - i]
        d = math.hypot(x - x1, y - y1)
        h.executar(ajustar_lajes(ed, cm.mover_vertice(ed, viga.id, i, (x + (x - x1) / d * passo, y), pav.id)))
        tamanhos.clear()
        figuras = [f for f in pl.figuras_da_planta(ed, pav.id) if f.camada == "ativo" and f.tipo == "Viga"]
        partes = list(tamanhos)
        assert figuras == original(pav, pl._figuras_pilares(ed, pav))
        assert partes and max(partes) < len(pav.vigas), (partes, len(pav.vigas))   # por partes, não inteira
