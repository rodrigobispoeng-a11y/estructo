"""d′ da armadura comprimida e tolerância das barras nas contas de armadura dupla das vigas do TQS (D-2607, VI.11d3c17).

Lê os passos «Dimensionamento - As= … Asl = …» do RELDTFNG.LST (negativo) e do RELDTFPS.LST (pontas do vão) e tira, de
cada passo com Asl ≥ 3 cm², o d′ da armadura comprimida que o TQS usou (NBR 6118 17.2.2 e 17.2.4.1, em tf e cm):
    Rc = (As − Asl)·fyd; x = Rc/(0,68·fcd·b); ΔM = 1,4·Mk − Rc·(d − 0,4·x); d″ = d − ΔM/(Asl·fyd)
com d = h − ycg do passo anterior. E, de cada escolha de barras, a falta (As − n·A1)/As da linha escolhida (aceita) e a da
linha antes dela na tabela (recusada): o limite da tolerância fica entre a maior aceita e a menor recusada.
Conta independente do código do Estructo.

Uso: python tools/bench/comprimida_reldtfps.py "C:/TQS/EST-*/*/VIGAS" [--cobrimento 3.0]
Imprime por arquivo e estribo (mm) o n.º de passos, a mediana e os extremos de d″ − cobrimento, e as faltas perto do limite.
Dados das obras: não colar no repositório.
"""
import argparse
import collections
import glob
import os
import re
import statistics

FYD = 5.0 / 1.15
AREA = {0.5: .19635, 0.6: .3117, 0.63: .3117, 0.8: .50265, 1.0: .7854, 1.2: 1.2272, 1.25: 1.2272, 1.6: 2.0106, 2.0: 3.1416,
        2.5: 4.9087, 5.0: 19.635}
TABELA = ((2, .8), (2, 1.), (3, 1.), (2, 1.25), (4, 1.), (3, 1.25), (2, 1.6), (4, 1.25), (3, 1.6), (2, 2.), (4, 1.6), (3, 2.),
          (5, 1.6), (4, 2.), (3, 2.5), (5, 2.), (4, 2.5), (5, 2.5), (6, 2.5), (7, 2.5), (8, 2.5))


def d_comprimida(mk: float, b: float, h: float, fck: float, as_: float, asl: float, ycg: float) -> float:
    d, fcd = h - ycg, fck / 1.4 / 1000.0
    rc = (as_ - asl) * FYD
    x = rc / (0.68 * fcd * b)
    return d - (1.4 * abs(mk) - rc * (d - 0.4 * x)) / (asl * FYD)


def passos(arquivo: str):
    """(rótulo, Mk tf·cm, b, h, fck kgf/cm², estribo mm, [(As, Asl)], [(φ cm, n, ycg anterior, ycg atual)])"""
    texto = open(arquivo, encoding="cp850", errors="replace").read()
    for bl in re.split(r"\n\s+VIGA =", texto)[1:]:
        m = re.match(r"\s*\d+ - (\S+)", bl)
        fck = re.search(r"fck=\s*([\d.]+)", bl)
        if not m or not fck:
            continue
        geo = {}
        for g in re.finditer(r"^\s+(\d+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+[\d.]+\s+[\d.]+\s+[\d.]+\s+[\d.]+",
                             bl[bl.find("Geometria dos v"):], re.M):
            geo.setdefault(int(g[1]), (float(g[3]), float(g[4])))
        for s in re.split(r"\n (?=ESQUERDA DO V|DIREITA DO V)", bl)[1:]:
            c = re.match(r"(\w+) DO V.O -\s*(\d+)", s)
            mk = re.search(r"M dimensiona/=\s*([-\d.]+)", s)
            if not c or not mk or int(c[2]) not in geo:
                continue
            asl = [(float(a), float(x)) for a, x in
                   re.findall(r"Dimensionamento - As=\s*([\d.]+) cm2\s+Asl =\s*([\d.]+)", s)]
            bar = [(float(f), int(n), float(y0), float(y1)) for f, n, y0, y1 in
                   re.findall(r"fi=\s*([\d.]+) cm - N.*?bar=\s*(\d+)\s*-\s*ycg,ant=\s*([\d.]+) cm\s*-\s*ycg,atual="
                              r"\s*([\d.]+)", s)]
            est = re.search(r"[Ee]stribo[^\d\n]*([\d.]+)", s) or re.search(r"[Ee]stribo[^\d\n]*([\d.]+)", bl)
            yield (f"{m[1]} {c[1][0]}{c[2]}", float(mk[1]), *geo[int(c[2])], float(fck[1]), est and float(est[1]), asl, bar)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("pastas")
    ap.add_argument("--cobrimento", type=float, default=3.0)
    a = ap.parse_args()
    dl, dl1, aceitas, recusadas = (collections.defaultdict(list) for _ in range(4))
    for nome in ("RELDTFNG.LST", "RELDTFPS.LST"):
        for arq in sorted(glob.glob(os.path.join(a.pastas, nome))):
            for rot, mk, b, h, fck, est, asl, bar in passos(arq):
                for i, ((as_, comp), (phi, n, y0, _y1)) in enumerate(zip(asl, bar)):
                    chave = (nome[:8], est)
                    if comp >= 3.0:
                        (dl if i else dl1)[chave].append(d_comprimida(mk, b, h, fck, as_, comp, y0) - a.cobrimento)
                    k = next((j for j, (m, p) in enumerate(TABELA) if m == n and abs(p - phi) < .051), None)
                    if k and as_ > 2.5:
                        onde = f"{arq.split(os.sep)[-4]} {arq.split(os.sep)[-3]} {rot}"
                        aceitas[nome[:8]].append((1 - n * AREA[TABELA[k][1]] / as_, onde, as_, comp))
                        if i == 0 or nome == "RELDTFPS.LST":
                            m, p = TABELA[k - 1]
                            recusadas[nome[:8]].append((1 - m * AREA[p] / as_, onde, as_, comp))
    for titulo, q in (("1.ª passada", dl1), ("demais passadas", dl)):
        for chave, v in sorted(q.items(), key=str):
            print(f"{titulo} {chave}: n {len(v)} d″ − c: mediana {statistics.median(v):.3f} mín {min(v):.3f} máx {max(v):.3f}")
    for nome in aceitas:
        print(nome, "maiores faltas aceitas:", *sorted(aceitas[nome], reverse=True)[:12], sep="\n  ")
        print(nome, "menores faltas recusadas:", *sorted(x for x in recusadas[nome] if x[0] > 0)[:12], sep="\n  ")


if __name__ == "__main__":
    main()
