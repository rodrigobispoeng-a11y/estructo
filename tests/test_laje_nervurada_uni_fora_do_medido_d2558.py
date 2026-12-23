"""VI.11e3h, revisão (23/12/2026): a nervurada unidirecional com furo ou capitel em posições que o modelo do TQS não tem. O
pavimento sempre monta; o que não é caso lido é recusado só na laje, e o que é aceito não perde armadura nem invade o furo.
Oráculo: geometria do modelo-padrão (painéis de 5 m, vigas de 15 cm, nervura 12/60) e mínima da Tabela 19.1 à mão.
"""
import math

import pytest

import tools.obra_padrao_lajes_tqs as op
from estructo.lajes import dimensionamento as dm
from estructo.lajes import nervurada as nv
from estructo.lajes import processamento as pl
from estructo.modelo import elementos as el


def _caixa(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def _projeto(monkeypatch, furos=None, capiteis=None):
    monkeypatch.setattr(op, "FUROS_UNI", furos or {})
    monkeypatch.setattr(op, "CAPITEIS_UNI", capiteis or {})
    return op.projeto_lajes(uni_furo=True)


def _lajes(proj):
    ed = proj.edificios[0]
    return {lp.nome: lp for lp in pl.processar_pavimento(proj, ed, ed.pavimentos[1].id).lajes.values()}


@pytest.mark.parametrize("canto, capitel, nome", [((10.0, 0.0), (10.175, 3.8, 11.2, 5.0), "L3"),
                                                  ((10.0, 5.0), (10.0, 5.2, 11.2, 6.2), "L6")])
def test_capitel_afastado_da_viga_so_recusa_a_laje(monkeypatch, canto, capitel, nome):
    """A face da viga fica a 7,5 cm do eixo; o capitel começa a 17,5 e a 20 cm dele."""
    lajes = _lajes(_projeto(monkeypatch, capiteis={canto: _caixa(*capitel)}))
    assert "D-2557" in lajes[nome].erro
    assert all(not lp.erro for n, lp in lajes.items() if n != nome)


def test_furo_de_junta_a_junta_so_recusa_a_laje(monkeypatch):
    """L2, nervuras em y: furo de y 1,60 a 2,80, as juntas das peças; só saem as peças debaixo dele e não sobra faixa maciça antes
    nem depois."""
    proj = _projeto(monkeypatch)
    laje = next(q for q in proj.edificios[0].pavimentos[1].lajes if q.nome == "L2")
    juntas = sorted({round(v.centro[1] - 0.30, 4) for v in laje.nervura.vazios})
    y0, y1 = juntas[2], juntas[4]
    furo = _caixa(7.2, y0, 7.8, y1)
    laje.furos = [furo]
    laje.nervura.vazios = [v for v in laje.nervura.vazios
                           if not (y0 < v.centro[1] < y1 and v.centro[0] + 0.24 > 7.2 and v.centro[0] - 0.24 < 7.8)]
    lajes = _lajes(proj)
    assert "D-2556" in lajes["L2"].erro
    assert all(not lp.erro for n, lp in lajes.items() if n != "L2")


def test_capitel_junto_de_viga_de_borda_leva_a_minima(monkeypatch):
    """L1, capitel no canto das vigas de borda V1 e V3: negativo de borda no capitel nas duas direções. A seção cheia de 30 cm pede
    0,15 %·100·30 = 4,5 cm²/m vezes o fator da borda (Tabela 19.1), contando o negativo geral que passa em x."""
    lp = _lajes(_projeto(monkeypatch, capiteis={(0.0, 0.0): _caixa(0.0, 0.0, 1.2, 1.2)}))["L1"]
    assert not lp.erro
    minima = lp.dimensionamento.parametros.minima_borda * 4.5
    for d in ("x", "y"):
        k = "xy".index(d)
        total = 0.0
        for p in lp.armacao.posicoes:
            if p.face == dm.SUPERIOR and p.direcao == d and p.papel == dm.NEGATIVA_BORDA:
                for f in p.faixas:
                    t = sorted((f.inicio[1 - k], f.fim[1 - k]))
                    if min(q[k] for q in f.eixo) < 0.2 and t[0] < 0.7 < t[1]:
                        total += math.pi * (p.bitola / 10) ** 2 / 4 / p.espacamento
        assert total >= minima - 1e-6, (d, total, minima)


def test_estribo_da_nervura_cortada_nao_segue_o_da_inteira(monkeypatch):
    """Cargas da laje × 1,6: a L5 pede estribo na nervura cortada (y = 7,465) e nas vizinhas. Nenhum cai no furo (x 7 a 8)."""
    proj = _projeto(monkeypatch, furos={(5.0, 5.0): _caixa(7.0, 7.0, 8.0, 8.0)})
    for laje in proj.edificios[0].pavimentos[1].lajes:
        for c in laje.cargas:
            c.valor *= 1.6
    lp = _lajes(proj)["L5"]
    assert not lp.erro
    cortada = [f for f in lp.nervurada.faixas_estribos if f.direcao == "x" and any(7.0 < c < 8.0 for c in f.coords)]
    assert cortada
    for f in cortada:
        a, b = sorted((f.estribo.inicio, f.estribo.fim))
        assert b <= 7.0 or a >= 8.0


def test_barras_do_capitel_comecam_depois_da_faixa_da_ponta():
    """L3: a faixa da ponta vai de 10,075 a 10,40 m; as barras em y do capitel começam em 10,40 (FAP do TQS: faixa de 60 cm de 10,40
    a 11,00)."""
    lp = _lajes(op.projeto_lajes(uni_furo=True))["L3"]
    assert lp.nervurada.regioes[0].caixas_direcao["y"][0] == pytest.approx(10.40)
    for p in lp.armacao.posicoes:
        if p.papel == nv.PAPEL_MACICO and p.direcao == "y":
            assert min(f.inicio[0] for f in p.faixas) > 10.40


def test_abertura_sem_a_laje_gravada_corta_a_nervura(monkeypatch):
    """A malha acha a abertura pela área; o dimensionamento tem de achar a mesma."""
    com = _projeto(monkeypatch, furos={(5.0, 0.0): _caixa(7.2, 2.2, 7.8, 2.8)})
    pav = com.edificios[0].pavimentos[1]
    laje = next(q for q in pav.lajes if q.nome == "L2")
    furo, laje.furos = laje.furos[0], []
    pav.aberturas.append(el.Abertura("A1", contorno=furo, tipo="Furo em laje"))
    lp = _lajes(com)["L2"]
    assert not lp.erro
    pontas = [n.pontas for n in lp.nervurada.nervuras["y"] if abs(n.coord - 7.535) < 1e-3]
    assert sorted(q for p in pontas for q in p if q is not None) == pytest.approx([2.20 - 0.025, 2.80 + 0.025])
