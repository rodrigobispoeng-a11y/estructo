"""VI.11j15 (D-4453): a armação das vigas das obras com o código de duas árvores: barras que mudam, massa, faltas e avisos.

Uso:
  python tools/bench/armacao_antes_depois.py medir <raiz do código> <obra.pkl> <saida.pkl>
      obra.pkl: (projeto, edifício, resultado do processamento global). Redimensiona e rearma cada viga com o código da raiz.
  python tools/bench/armacao_antes_depois.py comparar <antes.pkl> <depois.pkl> [...mais pares]
"""
from __future__ import annotations

import inspect
import pickle
import sys
from collections import Counter


def medir(raiz: str, obra: str, saida: str) -> None:
    sys.path.insert(0, raiz)
    sys.setrecursionlimit(100000)
    from estructo.vigas import armacao as am
    from estructo.vigas import dimensionamento as dm
    from estructo.vigas import processamento as pv
    with open(obra, "rb") as f:
        projeto, edificio, resultado = pickle.load(f)
    final = {"final": True} if "final" in inspect.signature(am.cobertura).parameters else {}
    dados = {}
    for pav in edificio.pavimentos:
        proc = resultado.vigas.get(pav.id)
        vigas = {v.id: v for v in pav.vigas}
        for vid, vp in (proc.vigas if proc is not None else {}).items():
            if vp.entrada is None or vp.dimensionamento is None or vp.erro or vp.erro_calculo or vp.protensao is not None:
                continue
            par = pv.parametros_armacao(projeto, edificio, vigas[vid])
            res = dm.dimensionar_viga(vp.entrada, vp.esforco, vp.dimensionamento.parametros)
            arm = am.armar_viga(res, par)
            dados[pav.nome, vp.entrada.nome] = {
                "barras": Counter((b.face, b.qtd, b.phi, round(b.s0, 3), round(b.s1, 3), b.gancho_e, b.gancho_d, b.papel) for b in arm.barras),
                "kg": am.massa_kg(arm), "falta": am.falta_no_apoio(arm.barras, res), "cobertura": am.cobertura(arm.barras, res, par, **final)}
    with open(saida, "wb") as f:
        pickle.dump(dados, f)


def comparar(*pares: str) -> None:
    tot = Counter()
    for antes, depois in zip(pares[::2], pares[1::2]):
        with open(antes, "rb") as f:
            a = pickle.load(f)
        with open(depois, "rb") as f:
            d = pickle.load(f)
        for chave in a:
            x, y = a[chave], d[chave]
            tot.update(vigas=1, kg_antes=x["kg"], kg_depois=y["kg"], faltas_antes=len(x["falta"]), faltas_depois=len(y["falta"]),
                       avisos_antes=len(x["cobertura"]), avisos_depois=len(y["cobertura"]))
            if x["barras"] != y["barras"] or x["falta"] != y["falta"] or len(x["cobertura"]) != len(y["cobertura"]):
                print(depois, *chave, f"{x['kg']:.1f} -> {y['kg']:.1f} kg", "faltas", x["falta"], "->", y["falta"], "avisos",
                      len(x["cobertura"]), "->", len(y["cobertura"]))
                for sinal, barras in (("-", x["barras"] - y["barras"]), ("+", y["barras"] - x["barras"])):
                    for b in barras:
                        print("   ", sinal, *b)
    print({k: round(v, 1) for k, v in tot.items()})


if __name__ == "__main__":
    {"medir": medir, "comparar": comparar}[sys.argv[1]](*sys.argv[2:])
