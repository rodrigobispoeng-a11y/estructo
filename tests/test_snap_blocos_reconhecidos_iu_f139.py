"""IU.F139 (19/12/2026): o bloco guardado das cubetas de uma laje reconhecido pelas figuras (sem ler o id de cada
cubeta) e somado numa passada, com a soma refeita quando o bloco tinha ponto já visto. Oráculo: a conta inteira de antes
do IU.F103 (`_referencias_de_snap_inteiras`) e as matrizes da conta preguiçosa (`test_matrizes_snap_iu_f111._iguais`),
com a laje que cresce, encolhe ou é partida depois de o bloco ficar guardado, e com pontos repetidos entre blocos."""
import random

from estructo import planta as pl
from tests.test_blocos_snap_iu_f116 import _cubeta
from tests.test_blocos_snap_iu_f116 import _outra
from tests.test_matrizes_snap_iu_f111 import _iguais


def _confere(figs):
    r = pl.referencias_de_snap(figs)
    assert r == pl._referencias_de_snap_inteiras(figs)
    _iguais(r)
    return r


def test_laje_que_cresce_encolhe_ou_parte_depois_do_bloco_guardado():
    rnd = random.Random(139)
    base = [_cubeta("LA", k, k * 0.5, 0.0, rnd) for k in range(5)]
    _confere(base)
    _confere(base + [_cubeta("LA", 5, 3.0, 0.0, rnd)])        # a sequência da laje passa do bloco guardado
    _confere(base[:3])                                         # acaba antes
    _confere(base[:2] + [_outra(1, rnd)] + base[2:])           # outra figura no meio
    _confere([_outra(2, rnd)] + base)                          # começa depois de outra figura
    _confere(base + base)                                      # a mesma laje duas vezes seguidas


def test_bloco_com_ponto_ja_visto_recomeca_e_fica_marcado():
    rnd = random.Random(5)
    a = [_cubeta("LA", k, k * 0.5, 0.0, rnd) for k in range(4)]
    b = [_cubeta("LB", k, 10.0 + k * 0.5, 0.0, rnd) for k in range(4)]
    _confere(a + b)                                            # sem repetidos: o caminho de uma passada
    assert not pl._MEMO_BLOCOS_SNAP["LB"][1].repete
    # a 1ª cubeta de LB passa a ter um canto de LA: o bloco novo repete ponto, a soma recomeça e o marca
    f = a[-1].contornos[0]
    b2 = [pl.Figura("LB#cubeta:0", "Cubeta", "C0", (f,), camada="ativo")] + b[1:]
    _confere(a + b2)
    assert pl._MEMO_BLOCOS_SNAP["LB"][1].repete
    _confere(a + b2)                                           # marcado: ponto a ponto nele, sem recomeçar


def test_plantas_ao_acaso_iguais_a_conta_inteira():
    rnd = random.Random(1139)
    for volta in range(80):
        figs = []
        for laje in range(rnd.randint(1, 5)):
            if rnd.random() < 0.4:
                figs.append(_outra(laje, rnd))
            passo = 0.5 if volta % 2 == 0 else 7.0
            for k in range(rnd.randint(1, 10)):
                figs.append(_cubeta(f"L{laje}", k, laje * passo + (k % 4) * 0.5, (k // 4) * 0.5, rnd))
        for _ in range(4):
            _confere(figs)
            op = rnd.randrange(3)
            k = rnd.randrange(len(figs))
            if op == 0:
                figs = figs[:k] + figs[k + 1:] or figs
            elif op == 1:
                figs = figs[:k] + [figs[k]] + figs[k:]
            else:
                figs = figs[:k] + [_outra(500 + volta, rnd)] + figs[k:]
