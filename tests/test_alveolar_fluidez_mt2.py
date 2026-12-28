"""MT.2: a laje de painéis refeita só onde a planta mudou. Oráculo: a mesma conta com a memória vazia."""
from __future__ import annotations

import copy
import random

import pytest

from estructo.modelo import alveolares as al
from estructo.modelo import comandos as cm
from estructo.modelo.elementos import Abertura, Laje, NervuraLaje, PainelLaje, Viga


@pytest.fixture
def obra():
    """Quatro vãos de 7 × 5 m, com vigas de um vão só."""
    al._DISTRIBUIDOS.limpar()                    # outro teste pode ter guardado as mesmas lajes, e aqui se contam as distribuídas
    from tests.test_peca_pre_moldada_pre4 import portico
    projeto, e = portico(xs=(0.0, 7.0))
    pav = e.pavimentos[1]
    pav.vigas = [Viga(f"V{k + 1}", pontos=[(7.0 * k, 0), (7.0 * k, 5)], b=0.30, h=0.50) for k in range(5)] \
        + [Viga(f"V{6 + 2 * k + j}", pontos=[(7.0 * k, 5.0 * j), (7.0 * k + 7, 5.0 * j)], b=0.30, h=0.50) for k in range(4) for j in (0, 1)]
    pav.lajes = [Laje(f"L{k + 1}", contorno=[(7.0 * k, 0), (7.0 * k + 7, 0), (7.0 * k + 7, 5), (7.0 * k, 5)], espessura=0.12) for k in range(4)]
    h = cm.Historico(projeto)
    h.executar(al.distribuir_nas_lajes(e, [x.id for x in pav.lajes], al.secao_por_medidas("Teste 20", 1.20, 0.20, 6, 0.15, 0.14), 0.05))
    return e, pav, h


def _paineis(pav) -> list:
    return copy.deepcopy([(x.nervura.paineis, x.nervura.faixas_moldadas) for x in pav.lajes])


def _de_novo(e, pav) -> list:
    """Cada laje distribuída sem nada guardado."""
    saida = []
    for laje in pav.lajes:
        n = laje.nervura
        vigas, pilares, furos, abas, _elementos = al.obstaculos(e, pav.id, laje)
        saida.append(al.distribuir(laje.contorno, n.painel.largura, n.angulo, al.criterios_guardados(n), [*laje.furos, *furos], vigas, pilares, abas))
    return saida


def test_cada_comando_da_o_mesmo_que_refazer_tudo(obra):
    e, pav, h = obra
    antes = _paineis(pav)
    assert antes == _de_novo(e, pav)
    h.executar(cm.mover(e, [pav.vigas[1].id], 0.20, 0.0))
    assert _paineis(pav) == _de_novo(e, pav) != antes
    h.executar(cm.criar(e, Abertura("S1", laje_id=pav.lajes[2].id, contorno=[(17, 2), (18, 2), (18, 3), (17, 3)]), pav.id))
    assert _paineis(pav) == _de_novo(e, pav)
    h.desfazer()
    h.desfazer()
    assert _paineis(pav) == antes


def test_mover_uma_viga_so_refaz_as_lajes_que_ela_toca(obra, monkeypatch):
    e, pav, h = obra
    feitas, original = [], al.distribuir
    monkeypatch.setattr(al, "distribuir", lambda contorno, *a, **k: feitas.append(contorno[0][0]) or original(contorno, *a, **k))
    h.executar(cm.mover(e, [pav.vigas[1].id], 0.13, 0.0))                      # a do eixo x = 7, entre L1 e L2
    assert sorted(feitas) == [0.0, 7.0]


def test_mudar_o_painel_no_modelo_nao_muda_o_guardado(obra):
    e, pav, _h = obra
    antes = _paineis(pav)
    laje = copy.deepcopy(pav.lajes[0])
    laje.nervura.paineis[0].contorno.append((9.0, 9.0))
    laje.nervura.paineis.pop()
    al._refazer(laje, *al.obstaculos(e, pav.id, laje))
    assert (laje.nervura.paineis, laje.nervura.faixas_moldadas) == antes[0]


def _medidas(saida) -> list:
    """Painéis e faixas, com cada contorno a partir do menor ponto."""
    def anel(c):
        k = c.index(min(c))
        return c[k:] + c[:k]
    paineis, faixas = saida
    return [(anel(p.contorno), [anel(f) for f in p.furos], p.corte_0, p.corte_1) for p in paineis], sorted(anel(f) for f in faixas)


def test_painel_reto_igual_a_conta_geral(monkeypatch):
    """Lajes sorteadas com vigas, pilares nos cantos e aberturas: o atalho do retângulo dá as medidas da conta geral."""
    sorteio = random.Random(26)

    def caixa(x, y, w, h):
        return [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]
    casos = []
    for _ in range(120):
        x, y, w, h = sorteio.choice([0.0, 7.0, sorteio.uniform(-30, 60)]), sorteio.uniform(-30, 60), sorteio.uniform(3, 12), sorteio.choice([5.0, sorteio.uniform(3, 9)])
        vigas = [caixa(x - 0.15, y + d - 0.15, w + 0.3, 0.3) for d in (0, h)] + [caixa(x + d - 0.15, y - 0.15, 0.3, h + 0.3) for d in (0, w)]
        if sorteio.random() < 0.3:
            vigas.append(caixa(x + 0.4 * w, y, 0.2, h))
        pilares = [caixa(a - 0.2, b - 0.2, 0.4, 0.4) for a, b in caixa(x, y, w, h) if sorteio.random() < 0.4]
        furos = [caixa(x + 0.3 * w, y + 0.4 * h, 0.8, 0.5)] if sorteio.random() < 0.2 else []
        criterios = al.CriteriosPaineis(ate=sorteio.choice(al.APOIOS), lado=sorteio.choice(al.LADOS))
        casos.append((caixa(x, y, w, h), sorteio.choice([1.2, 1.25]), sorteio.choice([0.0, 90.0, 30.0]), criterios, furos, vigas, pilares))
    rapidos = [al.distribuir(*c) for c in casos]
    monkeypatch.setattr(al, "_retangulo", lambda _g: None)
    for c, rapido in zip(casos, rapidos):
        assert _medidas(rapido) == _medidas(al.distribuir(*c)), c


def test_copia_da_laje_de_paineis_igual_e_independente():
    secao = al.secao_por_medidas("Teste", 1.20, 0.20, 6, 0.15, 0.14)
    painel = PainelLaje([(0.0, 0.0), (5.0, 0.0), (5.0, 1.2)], [[(1.0, 0.2), (2.0, 0.2), (2.0, 0.5)]], 0.0, 1.2)
    nervura = NervuraLaje(painel=secao, paineis=[painel, painel], faixas_moldadas=[[(0.0, 0.0), (1.0, 0.0), (1.0, 1.0)]])
    copia = copy.deepcopy(nervura)
    assert copia == nervura and copia.paineis[0] is copia.paineis[1] is not painel
    copia.paineis[0].contorno.append((9.0, 9.0))
    copia.paineis[0].furos[0].pop()
    copia.painel.alveolos[0].clear()
    copia.faixas_moldadas[0].clear()
    assert len(painel.contorno) == 3 and len(painel.furos[0]) == 3 and secao.alveolos[0] and nervura.faixas_moldadas[0]
