"""VI.11j14 (D-4451): o detalhe de uma viga, com a armação do código de uma árvore, para comparar antes e depois.

Uso: python tools/bench/negativo_no_degrau_antes_depois.py <raiz do código> <obra.pkl> <armacao.pkl> <planta> <viga> <saida.pdf>
  obra.pkl: {planta: {viga: ProcessamentoViga}}; armacao.pkl: {planta: {viga: ParametrosArmacao}}."""
from __future__ import annotations

import pickle
import sys


def main(raiz: str, obra: str, armacao: str, planta: str, viga: str, saida: str) -> None:
    sys.path.insert(0, raiz)
    sys.setrecursionlimit(100000)
    from estructo.aplicacoes import viga_desenho as vd
    from estructo.desenho import saida_folha
    from estructo.vigas import armacao as am
    from estructo.vigas import dimensionamento as dm
    with open(obra, "rb") as f:
        vp = pickle.load(f)[planta][viga]
    with open(armacao, "rb") as f:
        par = pickle.load(f)[planta][viga]
    res = dm.dimensionar_viga(vp.entrada, vp.esforco, vp.dimensionamento.parametros)
    saida_folha.exportar_pdf_documento(vd.documento(res, am.armar_viga(res, par), viga), saida)


if __name__ == "__main__":
    main(*sys.argv[1:7])
