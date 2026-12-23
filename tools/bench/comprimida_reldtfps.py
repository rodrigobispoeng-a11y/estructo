"""d′ da armadura comprimida e tolerância das barras nas contas de armadura dupla das vigas do TQS (D-2607, VI.11d3c18).

Lê os passos «Dimensionamento - As= … Asl = …» do RELDTFNG.LST (negativo) e do RELDTFPS.LST (pontas do vão) e tira, de
cada passo com Asl ≥ 3 cm², o d′ da armadura comprimida que o TQS usou (NBR 6118 17.2.2 e 17.2.4.1, em tf e cm):
    Rc = (As − Asl)·fyd; x = Rc/(0,68·fcd·b); ΔM = 1,4·Mk − Rc·(d − 0,4·x); d″ = d − ΔM/(Asl·fyd)
com d = h − ycg do passo anterior (a 1.ª passada não entra: o RELDTFPS não imprime o ycg inicial). E, de cada escolha de barras, a falta (As − n·A1)/As da linha escolhida (aceita) e a da
linha antes dela na tabela (recusada): o limite da tolerância fica entre a maior aceita e a menor recusada.
Conta independente do código do Estructo.

Uso: python tools/bench/comprimida_reldtfps.py "C:/TQS/EST-*/*/VIGAS"
Imprime por listagem e estribo (mm) o n.º de passos, a mediana e os extremos de d″ − cobrimento, e as faltas perto do limite.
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


def _cabecalho(bl: str):
    """(nome, fck em kgf/cm², cobrimento cm, {vão: (b, h)}, {vão: (φt da ponta esquerda, da direita) mm})"""
    m = re.match(r"\s*\d+ - (\S+)", bl)
    f = re.search(r"fck=\s*([\d.]+)\s*(MPa)?", bl)
    if not m or not f:
        return None
    cob = re.search(r"(?:\bc|Cobr\.)=\s*([\d.]+)", bl)
    geo = {}
    for g in re.finditer(r"^\s+(\d+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+[\d.]+\s+[\d.]+\s+[\d.]+\s+[\d.]+",
                         bl[max(bl.find("Geometria dos v"), 0):], re.M):
        geo.setdefault(int(g[1]), (float(g[3]), float(g[4])))
    est = {}
    for g in re.finditer(r"V.o (?:Fiest|fi,es)=\s*(\d+)((?:\s+[\d.]+)+)", bl):
        v = [10.0 * float(x) for x in g[2].split()]
        est[int(g[1])] = (v[0], v[-1])
    return m[1], float(f[1]) * (10.0 if f[2] else 1.0), float(cob[1]) if cob else 3.0, geo, est


def passos(arquivo: str):
    """(rótulo, Mk tf·cm, b, h, fck, cobrimento, φt mm, [(As, Asl)], [(φ cm, n, ycg do passo anterior ou None)])"""
    texto = open(arquivo, encoding="cp1252", errors="replace").read()
    ps = "RELDTFPS" in arquivo.upper()
    for bl in re.split(r"\n\s+VIGA =", texto)[1:]:
        cab = _cabecalho(bl)
        if cab is None:
            continue
        nome, fck, cob, geo, est = cab
        for s in re.split(r"\n\s*(?=ESQUERDA DO V|DIREITA DO V|MEIO DO V)", bl)[1:]:
            c = re.match(r"(ESQUERDA|DIREITA) DO V.O\s*[-=]\s*(\d+)", s)
            if not c:
                continue
            v, esq = int(c[2]), c[1][0] == "E"
            sec = re.search(r"\bb=\s*([\d.]+) cm\s+h=\s*([\d.]+) cm", s)
            b, h = (float(sec[1]), float(sec[2])) if sec else geo.get(v, (0.0, 0.0))
            mk = re.search(r"atuante a (?:esquerda|direita) do v.o=\s*([-\d.]+)" if ps else
                           r"M dimensiona/=\s*([-\d.]+)", s)
            if not mk or b <= 0.0:
                continue
            mmin = re.search(r"M,min=\s*([\d.]+)", s)
            m = max(abs(float(mk[1])), float(mmin[1]) if ps and mmin else 0.0)
            asl = [(float(a), float(x)) for a, x in
                   re.findall(r"Dimensionamento - As=\s*([\d.]+) cm2\s+Asl\s*=\s*([\d.]+)", s)]
            if ps:
                y0, bar = None, []
                for n, f, y in re.findall(r"N.\.bar=\s*(\d+)\s.*?fi=\s*([\d.]+)\s*cm.*?ycg=\s*([\d.]+)", s):
                    bar.append((float(f), int(n), y0))
                    y0 = float(y)
            else:
                bar = [(float(f), int(n), float(y)) for f, n, y in
                       re.findall(r"fi=\s*([\d.]+) cm - N.*?bar=\s*(\d+)\s*-\s*ycg,ant=\s*([\d.]+)", s)]
            yield (f"{nome} {c[1][0]}{v}", m, b, h, fck, cob, est.get(v, (None, None))[0 if esq else 1], asl, bar)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("pastas")
    a = ap.parse_args()
    dl, aceitas, recusadas = (collections.defaultdict(list) for _ in range(3))
    for nome in ("RELDTFNG.LST", "RELDTFPS.LST"):
        for arq in sorted(glob.glob(os.path.join(a.pastas, nome))):
            for rot, mk, b, h, fck, cob, est, asl, bar in passos(arq):
                for i, ((as_, comp), (phi, n, y0)) in enumerate(zip(asl, bar)):
                    if comp >= 3.0 and i and y0:
                        dl[(nome[:8], est)].append(d_comprimida(mk, b, h, fck, as_, comp, y0) - cob)
                    k = next((j for j, (m, p) in enumerate(TABELA) if m == n and abs(p - phi) < .051), None)
                    if k and as_ > 2.5:
                        onde = f"{os.path.basename(os.path.dirname(os.path.dirname(arq)))} {rot}"
                        aceitas[nome[:8]].append((1 - n * AREA[TABELA[k][1]] / as_, onde, as_, comp))
                        if i == 0 or nome == "RELDTFPS.LST":
                            m, p = TABELA[k - 1]
                            recusadas[nome[:8]].append((1 - m * AREA[p] / as_, onde, as_, comp))
    for chave, v in sorted(dl.items(), key=str):
        print(f"{chave}: n {len(v)} d″ − c: mediana {statistics.median(v):.3f} mín {min(v):.3f} máx {max(v):.3f}")
    for nome in aceitas:
        print(nome, "maiores faltas aceitas:", *sorted(aceitas[nome], reverse=True)[:12], sep="\n  ")
        print(nome, "menores faltas recusadas:", *sorted(x for x in recusadas[nome] if x[0] > 0)[:12], sep="\n  ")


if __name__ == "__main__":
    main()
