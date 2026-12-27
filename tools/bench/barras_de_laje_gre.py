"""barras_de_laje_gre.py <raiz> <obra.pkl> <pasta da planta no TQS> <nome da planta>: barras de laje que só um dos dois tem.

Refaz a grelha da planta (segundos, sem o cálculo global) e a compara, barra a barra pela posição, com o FOR*M.GRE. Achou a D-2986.
O pickle é a tupla cujos dois primeiros itens são (projeto, edifício), da importação da obra. Só lê a pasta do TQS."""
import glob
import math
import pickle
import sys
from collections import defaultdict

CURTA = 0.03                                    # m: barra menor que isto não entra (nós quase juntos)
PERTO = 0.006                                   # m: distância do meio da barra à do outro lado


def ler_gre(arquivo):
    """[(ponto i, ponto j, rótulo)] do .GRE de texto do TQS."""
    linhas = open(arquivo, encoding="latin-1").read().splitlines()

    def bloco(chave):
        i = next(k for k, linha in enumerate(linhas) if linha.startswith(chave))
        return [linha.split() for linha in linhas[i + 1:i + 1 + int(linhas[i].split()[1])]]
    nos = {int(a[0]): (float(a[1]), float(a[2])) for a in bloco("NOS")}
    secoes = {int(a[0]): a for a in bloco("SECOES")}
    return [(nos[int(a[1])], nos[int(a[2])], "{} x {}".format(*secoes[int(a[5])][5:3:-1])) for a in bloco("BARRAS")]


def ler_estructo(projeto, edificio, planta):
    from estructo.analitico import grelha
    s = grelha.gerar(projeto, edificio, planta.id)
    nos = {n.id: (n.x, n.y) for n in s.nos}
    dims = {x.id: dict(x.dimensoes) for x in s.secoes}
    return [(nos[b.no_i], nos[b.no_j], "{} x {} {}".format(
        *(dims.get(b.secao_id, {}).get(k, "-") for k in ("b", "h")), b.origem[0].motivo if b.origem else b.tipo)) for b in s.barras]


def so_de_um(barras, outras):
    """As `barras` sem nenhuma das `outras` paralela a elas passando no meio delas."""
    saida = []
    for a, b, rotulo in barras:
        comp = math.dist(a, b)
        if comp < CURTA:
            continue
        u, m = ((b[0] - a[0]) / comp, (b[1] - a[1]) / comp), ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        for p, q, _r in outras:
            d = (q[0] - p[0], q[1] - p[1])
            c = math.hypot(*d)
            if c < 1e-9 or abs(d[0] * u[1] - d[1] * u[0]) > 0.02 * c:
                continue
            t = min(1.0, max(0.0, ((m[0] - p[0]) * d[0] + (m[1] - p[1]) * d[1]) / c ** 2))
            if math.dist((p[0] + t * d[0], p[1] + t * d[1]), m) < PERTO:
                break
        else:
            saida.append((a, b, rotulo))
    return saida


def mostrar(titulo, barras):
    linhas = defaultdict(list)
    for a, b, rotulo in barras:
        k = 1 if abs(a[1] - b[1]) < 2e-3 else 0 if abs(a[0] - b[0]) < 2e-3 else None
        chave = ("oblíqua", round(a[0], 2), rotulo) if k is None else ("xy"[k], round(a[k], 3), rotulo)
        eixo = 0 if k is None else 1 - k
        linhas[chave].append(tuple(sorted((round(a[eixo], 2), round(b[eixo], 2)))))
    print(titulo, len(barras))
    for chave in sorted(linhas, key=str):
        print("  ", *chave, sorted(linhas[chave])[:12])


def main(raiz, arquivo, pasta, nome):
    sys.path.insert(0, raiz)
    with open(arquivo, "rb") as f:
        projeto, edificio = pickle.load(f)[:2]
    planta = next(p for p in edificio.pavimentos if p.nome == nome)
    gre = next(g for g in sorted(glob.glob(pasta + "/FOR*M.GRE")))
    tqs, nosso = ler_gre(gre), ler_estructo(projeto, edificio, planta)
    mostrar("Só no TQS:", so_de_um(tqs, nosso))
    mostrar("Só no Estructo:", so_de_um(nosso, tqs))


if __name__ == "__main__":
    main(*sys.argv[1:5])
