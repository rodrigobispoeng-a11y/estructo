"""D-2805: os U da ligação do degrau da espinha de peixe conferidos no 3D (cobrimento e barra fora do concreto) em 256 combinações de piso,
espelho, viga, placa e apoio (largura 1,20 m e cobrimento 2,5 cm) e em 72 com pouco lugar: piso 25, viga de chegada de 12 e 14 cm, larguras de
1,20 e 1,50 m e cobrimentos de 2,5 e 3 cm. Cerca de 1 min em quatro núcleos.

python tools/bench/varrer_d2805.py"""
import collections
import dataclasses
import itertools
import os
import sys
from multiprocessing import Pool

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [RAIZ, os.path.join(RAIZ, "tests")]


def casos() -> list:
    todos = itertools.product([(0.28, 0.18), (0.30, 0.175), (0.25, 0.19), (0.32, 0.15)], [(0.2, 0.4), (0.15, 0.3), (0.3, 0.6), (0.2, 0.5)],
                              [0.08, 0.12, 0.15], [(0.14, 0.4), (0.2, 0.5), (0.3, 0.6), (0.2, 0.3)],
                              ["viga", "patamar", "viga no degrau", "viga e laje"])
    # um em cada três, que ainda passa por todos os valores de cada medida
    apertados = itertools.product([(0.25, 0.19)], [(0.2, 0.4), (0.15, 0.3), (0.2, 0.5)], [0.08, 0.12, 0.15], [(0.12, 0.4), (0.14, 0.4)], ["viga"],
                                  [1.2, 1.5], [0.025, 0.03])
    return [(*x, 1.2, 0.025) for x in list(todos)[::3]] + list(apertados)


def montar(caso):
    import test_escada_plissada_d542 as tp

    from estructo.aplicacoes.escada_apoios import ApoioNoCorte
    (p, e), (bv, hv), placa, (ba, ha), apoio, larg, c = caso
    cs = {"p": p * 100, "e": e * 100, "b": larg * 100}
    if apoio in ("patamar", "viga no degrau"):
        k = 0 if apoio == "patamar" else 2
        cs |= {"ai": k, "as": k, "bwi": ba * 100, "bws": ba * 100, "hvi": ha * 100, "hvs": ha * 100}
    esc, ap, par, _c = tp._caso(cs)
    esc = dataclasses.replace(esc, tipo="Espinha de peixe", espessura=placa, viga_b=bv, viga_h=hv)
    if apoio in ("viga", "viga e laje"):
        vao, sub = 8 * p, 9 * e
        ap = [ApoioNoCorte("Viga", "V1", "Início", -ba / 2, ba / 2, 0.0, ha), ApoioNoCorte("Viga", "V2", "Fim", vao - ba / 2, vao + ba / 2, sub, ha)]
        if apoio == "viga e laje":
            ap.append(ApoioNoCorte("Laje", "L1", "Fim", vao, vao + 0.4, sub, 0.12))
    return esc, tuple(ap), par, c


def conferir(caso):
    from estructo.aplicacoes import escada_lisa as el
    from estructo.colisao import colocacao as cl
    from estructo.colisao import ocorrencias as oc
    esc, ap, par, c = montar(caso)
    arm = el.armar(esc, c, par, ap, 25.0)
    lig = arm.geo["ligacao"]
    if not lig["n_u"]:
        return caso, "sem U", []
    barras, hosp, cont = cl.barras_escada_viga(arm, ap)
    us = [b for b in barras if b.marca == arm.peca("degrau ligação").marca]
    return caso, "atende" if lig["atende"] else "não atende", [o.mensagem for o in oc.verificar(us, hosp, cont)]


if __name__ == "__main__":
    with Pool(min(4, os.cpu_count() or 1)) as pool:
        linhas = pool.map(conferir, casos(), 2)
    for caso, situacao, avisos in linhas:
        if avisos or situacao != "atende":
            print(caso, situacao, *avisos, sep="\n  ")
    print(collections.Counter((caso[-3], situacao, "com aviso" if avisos else "sem aviso") for caso, situacao, avisos in linhas))
