"""cruzamentos_e_inercias_gre.py <raiz> <obra.pkl> <FOR*M.GRE> <nome da planta>: cruzamentos da laje que só um lado liga, e a inércia das vigas.

Refaz a grelha da planta (segundos, sem o cálculo global) e a compara com o .GRE de texto do TQS V25/V26:
- cruzamento de uma linha x com uma linha y da laje sem nó comum, num lado e não no outro (achou a D-3899);
- por viga e pelas lajes dos dois lados, a inércia do TQS (sem o fator de não linearidade) sobre a do Estructo (achou a D-3910).
O pickle é a tupla cujos dois primeiros itens são (projeto, edifício), da importação da obra. Só lê a pasta do TQS."""
import math
import pickle
import sys
from collections import defaultdict

FOLGA = 2e-3                                    # m: precisão para igualar nós
PERTO = 4e-3                                    # m: distância entre o cruzamento de um lado e o do outro


def ler_gre(arquivo):
    """{barra: (tipo da seção, ponto i, ponto j, inércia, b, h)} e o par de nós de cada barra."""
    linhas = open(arquivo, encoding="latin-1").read().splitlines()

    def bloco(chave):
        i = next(k for k, linha in enumerate(linhas) if linha.startswith(chave))
        return [linha.split() for linha in linhas[i + 1:i + 1 + int(linhas[i].split()[1])]]
    nos = {int(a[0]): (float(a[1]), float(a[2])) for a in bloco("NOS")}
    secoes = {int(a[0]): a for a in bloco("SECOES")}
    return [(int(s[8]), nos[int(a[1])], nos[int(a[2])], float(s[2]), float(s[5]), float(s[6]))
            for a in bloco("BARRAS") if a[3] == "1" for s in (secoes[int(a[4])],)]


def soltos(barras):
    """Pontos em que uma barra x e uma y da laje se cruzam no meio das duas, sem nó comum."""
    deitadas = [(a, b) for a, b in barras if abs(a[1] - b[1]) < 1e-4]
    em_pe = sorted((a[0], *sorted((a[1], b[1]))) for a, b in barras if abs(a[0] - b[0]) < 1e-4)
    return [(x, a[1]) for a, b in deitadas for x, y0, y1 in em_pe
            if min(a[0], b[0]) + FOLGA < x < max(a[0], b[0]) - FOLGA and y0 + FOLGA < a[1] < y1 - FOLGA]


def main(raiz, obra, gre, planta):
    sys.path.insert(0, raiz)
    from estructo.analitico import grelha
    from estructo.geometria import poligonos as pg
    projeto, edificio = pickle.load(open(obra, "rb"))[:2]
    pav = next(p for p in edificio.pavimentos if p.nome == planta)
    s = grelha.gerar(projeto, edificio, pav.id)
    nos = {n.id: (n.x, n.y) for n in s.nos}
    do_tqs = ler_gre(gre)
    laje_tqs = [(a, b) for t, a, b, *_r in do_tqs if t in (2, 4)]
    laje = [(nos[b.no_i], nos[b.no_j]) for b in s.barras if b.tipo == "grelha_laje"]
    direcoes = defaultdict(set)
    for b in s.barras:
        if b.tipo in ("grelha_laje", "grelha_viga"):
            p, q = nos[b.no_i], nos[b.no_j]
            for n in (b.no_i, b.no_j):
                direcoes[n] |= {"x", "y"} if b.tipo == "grelha_viga" else {"x"} if abs(p[1] - q[1]) < 1e-4 else {"y"}
    ligados = [nos[n] for n, d in direcoes.items() if d == {"x", "y"}]
    pontos_tqs = {p for barra in laje_tqs for p in barra}
    # aqui a linha que passa solta tem nó próprio no cruzamento (D-3126): solto é também o ponto com nó de uma direção só
    nossos = soltos(laje) + [nos[n] for n, d in direcoes.items() if len(d) == 1 and any(
        m != n and e != d and math.dist(nos[m], nos[n]) < 1e-6 for m, e in direcoes.items())]

    def perto(p, lista):
        return any(math.dist(p, q) < PERTO for q in lista)
    dos_dois = soltos(laje_tqs)
    print("solto no TQS e ligado aqui:", sorted({(round(x, 3), round(y, 3)) for x, y in dos_dois if perto((x, y), ligados)}))
    print("ligado no TQS e solto aqui:", sorted({(round(x, 3), round(y, 3)) for x, y in nossos
                                                 if perto((x, y), pontos_tqs) and not perto((x, y), dos_dois)}))

    secoes, vigas = {q.id: q for q in s.secoes}, {v.id: v.nome for v in pav.vigas}

    def lado(q):
        return next((x.nome for x in pav.lajes if pg.ponto_no_poligono(q, x.contorno) != pg.FORA), "-")
    grupos = defaultdict(float)
    for b in s.barras:
        if b.tipo != "grelha_viga":
            continue
        p, q = nos[b.no_i], nos[b.no_j]
        # a maior delas: o TQS pode ter duas barras sobrepostas no mesmo trecho (V302 do Ático da OBRA-6)
        par = max((t for t in do_tqs if t[0] == 1 and min(math.dist(p, t[1]) + math.dist(q, t[2]),
                                                          math.dist(p, t[2]) + math.dist(q, t[1])) < 0.02),
                  key=lambda t: t[3], default=None)
        comp = math.dist(p, q)
        if par is None or comp < 1e-6:
            continue
        # fator 0,4 da não linearidade física das vigas; as de compatibilização vêm divididas por 100
        inercia, bruta = par[3] / 0.4, par[4] * par[5] ** 3 / 12
        inercia *= 100 if inercia < bruta / 10 else 1
        m, r = ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2), par[4] / 2 + 0.02
        n = (-(q[1] - p[1]) / comp * r, (q[0] - p[0]) / comp * r)
        grupos[vigas.get(b.origem[0].elemento_id, "?"), lado((m[0] + n[0], m[1] + n[1])), lado((m[0] - n[0], m[1] - n[1])),
               round(inercia / secoes[b.secao_id].iy, 2)] += comp
    print("viga, laje à esquerda, à direita, I do TQS / I daqui, comprimento (m); só as que diferem mais de 2 %")
    for chave, comp in sorted(grupos.items()):
        if abs(chave[3] - 1) > 0.02:
            print("  ", *chave, round(comp, 2))


if __name__ == "__main__":
    main(*sys.argv[1:5])
