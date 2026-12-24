"""K.9d7 (D-2804): os avisos de colisão das escadas com viga em 130 combinações de medidas (cerca de 2 min com 3 processos).

OPENBLAS_NUM_THREADS=1 python tools/bench/varrer_k9d7.py"""
import os
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from itertools import product

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

VIGAS = ((10, 0.15, 0.40), (16, 0.20, 0.45), (18, 0.30, 0.60))          # degraus, b e h da viga
CASOS = [(t, b, h, 0.28, 0.17, *v) for t, bs in (("Balanço", (1.0, 1.2, 1.5)), ("Viga central", (1.2, 1.5, 1.8)))
         for b, h, v in product(bs, (0.10, 0.12, 0.18), VIGAS)]
CASOS += [("Balanço", 1.2, 0.12, 0.30, 0.15, 16, 0.20, 0.45), ("Viga central", 1.2, 0.12, 0.30, 0.15, 16, 0.25, 0.40),
          ("Balanço", 1.2, 0.08, 0.25, 0.19, 12, 0.20, 0.50), ("Viga central", 1.4, 0.08, 0.25, 0.19, 12, 0.20, 0.50)]
CASOS += [(t, b, h, *p, *v) for t, b, h, p, v in product(("Balanço", "Viga central"), (0.9, 1.1, 1.4), (0.12, 0.15), ((0.28, 0.18), (0.32, 0.15)),
                                                        ((12, 0.20, 0.50), (17, 0.25, 0.60), (8, 0.20, 0.40)))]


def avisos(caso):
    """O número de avisos, ou a mensagem da recusa do cálculo ou do detalhe."""
    from estructo.aplicacoes import escada_especial_armacao as ea
    from estructo.aplicacoes import escada_especial_desenho as des
    from estructo.colisao import colocacao as co
    from estructo.colisao import ocorrencias as oc
    from estructo.escadas_especiais import analise as an
    from estructo.escadas_especiais import dimensionamento as di
    nomes = ("tipo", "largura", "espessura", "piso", "espelho", "degraus", "viga_b", "viga_h")
    try:
        arm = ea.armar(di.dimensionar(an.EscadaEspecial(**dict(zip(nomes, caso)))))
    except ValueError as erro:
        return str(erro)
    c = co.do_documento(des.documento(arm))
    return len(oc.verificar(c.barras, c.hospedeiros, c.contatos))


if __name__ == "__main__":
    with ProcessPoolExecutor(3) as p:
        saida = list(zip(CASOS, p.map(avisos, CASOS)))
    com_detalhe = [(c, n) for c, n in saida if isinstance(n, int)]
    print(len(saida), "combinações; com detalhe:", dict(Counter(c[0] for c, _n in com_detalhe)))
    print("com aviso:", [(c, n) for c, n in com_detalhe if n])
