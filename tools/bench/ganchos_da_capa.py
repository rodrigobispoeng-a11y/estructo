"""PRE.13p (D-3882): em quantos estribos da viga pré-moldada o gancho entra mais de 1 mm numa barra da capa, sem e com o desvio.
`python tools/bench/ganchos_da_capa.py [caso]`; sem o número, os quatro casos."""
import copy
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]

CASOS = ({}, {"xs": (0.0, 7.0, 14.0), "q": 45.0, "capa_alma_h": 0.20}, {"xs": (0.0, 9.0, 11.0, 18.0), "q": 35.0}, {"xs": (0.0, 3.0, 9.0, 16.0), "q": 50.0})


def cruzados(doc, capa) -> set[str]:
    from estructo.colisao import colocacao as co
    from estructo.colisao import ocorrencias as oc
    barras = [b for b in co.do_documento(doc).barras if b.papel == "estribo"]
    estribos = {b.id: b.bitola for b in barras}
    da_capa = {b.id: b.bitola for b in capa}
    return {i for o in oc.interpenetracoes([*barras, *capa], ()) for i, j in (o.ids, o.ids[::-1])
            if i in estribos and j in da_capa and (estribos[i] + da_capa[j]) / 2000.0 - o.distancia > 0.001}


def medir(caso: dict) -> tuple[int, int, int]:
    """(estribos, com o gancho na capa sem o desvio, com ele), uma vez por desenho de peça."""
    from test_viga_capa_negativa_pre11b import _engastada

    from estructo.aplicacoes import detalhar
    from estructo.colisao import capa_3d
    total = sem = com = 0
    for doc in detalhar.gerar(*_engastada(**caso), ("vigas",))[0]:
        if (doc.aplicacao or {}).get("tipo") != "viga_peca":
            continue
        capa = capa_3d.sobre_a_peca(doc.aplicacao["modelo_3d"])
        cego = copy.deepcopy(doc)
        cego.aplicacao["modelo_3d"].pop("da_capa", None)
        total += sum(q for _s0, _s1, q, *_ in doc.aplicacao["modelo_3d"]["faixas"])
        sem, com = sem + len(cruzados(cego, capa)), com + len(cruzados(doc, capa))
    return total, sem, com


if __name__ == "__main__":
    for k in [int(sys.argv[1])] if len(sys.argv) > 1 else range(len(CASOS)):
        print(CASOS[k], "estribos dos trechos %d, na capa sem o desvio %d, com ele %d" % medir(CASOS[k]))
