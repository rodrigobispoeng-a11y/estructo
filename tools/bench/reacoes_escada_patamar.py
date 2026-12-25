"""VI.10e11: as reações nas pontas de fora dos lances com patamar solto (D-3006), em tf característicos, e a flecha de cada conjunto.

python tools/bench/reacoes_escada_patamar.py <projeto.estr>"""
import math
import os
import sys

if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from estructo.analitico import cargas as cg
    from estructo.analitico import escadas as ae
    from estructo.aplicacoes import escada_com_patamar as ecp
    from estructo.aplicacoes import escada_especial_modelo as em
    from estructo.cargas.somatorios import escada_na_area_inclinada
    from estructo.modelo import arquivo
    from estructo.unidades import KN_POR_TF
    projeto = arquivo.abrir(sys.argv[1])
    for ed in projeto.edificios:
        nomes, somas = {p.id: p.nome for p in ed.pavimentos}, {}
        for p in ae.pontas(ed):
            if p.conjunto is None or p.ocorrencia != 1:
                continue
            acoes = cg._acoes_da_escada_na_ponta(projeto, ed, p, somas).values()
            f = [sum(a[0][i] for a in acoes) / KN_POR_TF for i in range(3)]
            print(f"{nomes[p.pavimento_id]} {p.nome} {p.ponta}: V {-f[2]:.2f} tf, empuxo {math.hypot(*f[:2]):.2f} tf")
        for c in ecp.conjuntos(ed)[0]:
            e, par, _a = ecp.dados(ed, c, escada_na_area_inclinada(projeto, ed))
            for x in em.dimensionar(e, par).flechas:
                print(f"{c.pavimento.nome} {c.nome}: flecha {100 * x.total:.2f} cm, limite {100 * x.limite:.2f} cm")
