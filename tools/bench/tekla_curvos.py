"""AS.4m no Tekla de verdade: envia ao modelo de teste aberto (EST-...) perfis curvos em várias posições, lê de volta e compara a caixa, o centro, o
volume e os campos com os do Estructo; reenvia e, no fim, tira do modelo só o que pôs. Não salva o modelo.

    python tools/bench/tekla_curvos.py [--deixar]
"""
import math
import sys
import time
from pathlib import Path

import numpy as np

RAIZ = Path(__file__).parents[2]
sys.path[:0] = [str(RAIZ)]

from estructo.modelo import Edificio, Pavimento                          # noqa: E402
from estructo.modelo import barras_metalicas as bm                       # noqa: E402
from estructo.tekla import curvas                                        # noqa: E402
from estructo.tekla import ponte_windows as ponte                        # noqa: E402
from estructo.tekla.atualizar import planejar                            # noqa: E402
from estructo.tekla.casar import casar                                   # noqa: E402
from estructo.tekla.enviar import edificio_para_tekla                    # noqa: E402
from estructo.tekla.marca import iguais, marca                           # noqa: E402
from estructo.tekla.receber import tekla_para_edificio                   # noqa: E402

MEU = "CURVO-"
CASOS = (((0, 0, 0), (6, 0, 0), "W 310 × 38,7", 1.0, bm.ACIMA, 0), ((0, 0, 0), (6, 0, 0), "W 310 × 38,7", 0.5, bm.DIREITA, 0),
         ((0, 0, 0), (4, 3, 2), "W 310 × 38,7", 0.7, bm.ACIMA, 0), ((0, 0, 0), (4, 3, 2), "W 310 × 38,7", 0.7, bm.ESQUERDA, 1),
         ((0, 0, 0), (0, 0, 4), "W 200 × 35,9", 0.5, bm.DIREITA, 0), ((0, 0, 0), (5, 0, 0), 'U 6" × 12,20', 0.6, bm.ACIMA, 0),
         ((0, 0, 0), (5, 0, 0), 'U 6" × 12,20', 0.6, bm.DIREITA, 0), ((0, 0, 0), (5, 0, 0), 'U 6" × 12,20', 0.6, bm.ESQUERDA, 2),
         ((0, 0, 0), (4, 0, 0), 'L 2" × 1/4"', 0.5, bm.ACIMA, 0), ((0, 0, 0), (4, 0, 0), 'L 2" × 1/4"', 0.5, bm.DIREITA, 1),
         ((0, 0, 0), (6, 0, 0), "TR 100 × 50 × 3,00", 3.0, bm.ACIMA, 0), ((0, 0, 0), (12, 0, 0), "TC 60,30 × 2,00", 0.02, bm.ACIMA, 0))


def edificio(x0=80.0, y0=40.0, z0=4.0):
    e = Edificio(nome="OBRA-1", id=MEU + "OBRA", pavimentos=[Pavimento(n, id=MEU + n, cota=c, pe_direito=h, tipo=t) for n, c, h, t in (
        ("Fundação", 0.0, 0.0, "Fundação"), ("Cobertura", 4.0, 4.0, "Cobertura"))])
    e.barras_metalicas = [bm.BarraMetalica(f"B{k}", id=f"{MEU}B{k}", inicio=tuple(p + q for p, q in zip(a, (x0, y0 + 5 * k, z0))),
                                           fim=tuple(p + q for p, q in zip(b, (x0, y0 + 5 * k, z0))), perfil=perfil, flecha=f, curva_para=lado,
                                           angulo=g * math.pi / 2) for k, (a, b, perfil, f, lado, g) in enumerate(CASOS, start=1)]
    return e


def meus(lido):
    return {**lido, "pecas": [p for p in lido["pecas"] if p["id"].startswith(MEU)], "malhas": []}


def comparar(e, lido):
    for b in e.barras_metalicas:
        d = curvas.para_o_tekla(b)
        for p in (curvas.completar(p) for p in lido["pecas"] if p["id"].startswith(b.id + ":")):
            fora = np.abs(np.array([*p["bruto"], p["centro"]]) - [*d["caixa"], d["centro"]]).max(axis=1)
            print(f"{b.nome:4} {b.perfil:20} {p['classe']}  caixa {fora[0]:.1f} {fora[1]:.1f}  centro {fora[2]:.1f} mm  volume {p['volume'] / d['volume']:.4f}  "
                  f"pontos na linha {len(p['linha'])}  eixo_y {p['eixo_y']}  {'igual' if iguais(marca(p), p['base']) else 'MUDOU ' + str((marca(p), p['base']))}")


def campos(e):
    return [(b.nome, b.perfil, [[round(c, 3) + 0.0 for c in q] for q in curvas.pontos(bm.arco_montado(b))], curvas.quarto(b))
            for b in sorted(e.barras_metalicas, key=lambda b: b.nome) if b.flecha]


def enviar(e, catalogo, lido):
    envio, simples = edificio_para_tekla(e, catalogo), edificio_para_tekla(e)
    envio.pop("malha")                                                   # a do edifício que está no modelo fica
    t = time.perf_counter()
    feito = ponte.gravar(casar(envio, simples, lido))
    print(f"{time.perf_counter() - t:.1f} s", {k: feito[k] for k in ("criadas", "atualizadas", "avisos")})
    return ponte.ler()


def main():
    e = edificio()
    lido = ponte.ler()
    if not str(lido["tekla"].get("modelo", "")).startswith("EST-"):
        sys.exit("abra um modelo de teste (EST-...)")
    catalogo, antes = ponte.catalogo(), {p["guid"] for p in lido["pecas"]}
    try:
        for _vez in (1, 2):
            lido = enviar(e, catalogo, lido)
            comparar(e, lido)
        novo, avisos = tekla_para_edificio(meus(lido))
        for p, q in zip(campos(e), campos(novo), strict=True):
            print("igual" if p == q else f"diferente: {p} {q}")
        print(avisos)
        print("atualizar:", planejar(e, meus(lido), catalogo).linhas)
        e.barras_metalicas[0].flecha = 0.8                               # muda aqui e vai
        lido = enviar(e, catalogo, lido)
        comparar(e, lido)
    finally:
        if "--deixar" not in sys.argv:
            ficam = [q["id"] for q in lido["pecas"] if q["id"] and not q["id"].startswith(MEU)]
            r = ponte.gravar({"formato": "estructo-tekla", "versao": 1, "pecas": [], "manter": ficam, "apagar_sobras": True})
            depois = {q["guid"] for q in ponte.ler()["pecas"]}
            print("tiradas:", r["apagadas"], "o resto do modelo igual:", depois == antes)


if __name__ == "__main__":
    main()
