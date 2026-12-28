"""Compara a inércia da ligação P1 viga-pilar dos superelementos do TQS (`<planta>/FOR*MSE.GRE`) com a do pórtico do Estructo (VI.11j7).

    python tools/bench/residuo_com_deslocamentos_tqs.py montar <pasta do edifício> <pórtico.pkl>
    python tools/bench/p1_dos_superelementos_tqs.py <pasta do edifício> <pórtico.pkl>

Sem superelementos na pasta (Modelo IV), lê as P1 do pórtico espacial (`ESPACIAL/FOR0001.POR`). Lista as P1 que diferem mais de 3 % (viga, pilar, lados e giro do pilar, inércia de cada um) e as do TQS sem par. Achou a D-4230. As ligações da laje
(com inércia no 3º campo) ficam de fora. Só lê a pasta do TQS."""
import math
import pickle
import re
import sys
from collections import Counter
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tools")]

from estructo.analitico import portico  # noqa: E402
from estructo.geometria import poligonos as pg  # noqa: E402

IGUAL = 0.03


def ligacoes_do_gre(arquivo):
    """[(ponto da viga, ponto do pilar, I em m⁴)] das barras do tipo 7 com 0,10 m de comprimento fictício."""
    bloco, nos, barras, tipos = "", {}, [], {}
    for linha in arquivo.read_text(encoding="cp850").splitlines():
        campos = linha.split()
        if re.match("[A-Z]{3,}", linha):
            bloco = campos[0]
            if bloco == "CASO":
                break
        elif bloco == "NOS" and campos and campos[0].isdigit():
            nos[campos[0]] = float(campos[1]), float(campos[2])
        elif bloco == "BARRAS" and len(campos) > 5 and campos[0].isdigit():
            barras.append((campos, linha.split("000000")[-1].split()))
        elif bloco == "SECOES" and len(campos) > 8:
            tipos[campos[0]] = campos[8]
    return [(nos[c[1]], nos[c[2]], float(fim[0])) for c, fim in barras
            if tipos.get(c[4]) == "7" and len(fim) >= 7 and abs(float(fim[6]) - 0.10) < 1e-6 and float(fim[2]) == 0.0]


def ligacoes_do_por(arquivo, ed):
    """{planta: [(ponto da viga, ponto do pilar, I em m⁴)]} das P1 do pórtico espacial do TQS (Modelo IV), pela cota."""
    linhas = arquivo.read_text(encoding="cp850").splitlines()

    def registros(nome):
        i = next(k for k, t in enumerate(linhas) if t.startswith(nome))
        return [t.split() for t in linhas[i + 1:i + 1 + int(linhas[i].split()[1])]]
    nos = {c[0]: tuple(map(float, c[1:4])) for c in registros("NOS")}
    nomes = {p.id: p.nome for p in ed.pavimentos}
    cotas = [(i.cota, nomes[i.pavimento_id]) for i in ed.instancias()]
    saida = {}
    for c in registros("BARRAS"):
        fim = c[c.index("000000", 8) + 1:] if "000000" in c[8:] else []
        a, b = nos[c[1]], nos[c[2]]
        if c[4] == "2" and len(fim) >= 7 and abs(float(fim[6]) - 0.10) < 1e-6 and float(fim[2]) == 0.0 and abs(a[2] - b[2]) < 0.01:
            saida.setdefault(min(cotas, key=lambda x: abs(x[0] - a[2]))[1], []).append((a[:2], b[:2], float(fim[0])))
    return saida


def ligacoes_do_estructo(proj, ed):
    """[(planta, viga, pilar, ponto do nó, I)] das molas P1 do pórtico, antes de as lajes entrarem."""
    snap = portico.gerar(proj, ed)
    nos = {n.id: n for n in snap.nos}
    vigas = {v.id: (q.nome, v) for q in ed.pavimentos for v in q.vigas}
    pilares = {p.id: p for p in ed.pilares}
    do_no = {no: pilares.get(b.origem[0].elemento_id) for b in snap.barras if b.origem and b.origem[0].motivo == "lance_pilar"
             for no in (b.no_i, b.no_j)}
    saida = {}
    for b in snap.barras:
        planta, viga = vigas.get(b.origem[0].elemento_id if b.origem else None, (None, None))
        for no, mola in ((b.no_i, b.mola_i), (b.no_j, b.mola_j)) if viga is not None else ():
            if mola is not None and mola.comprimento:
                saida.setdefault((viga.id, no), (planta, viga, do_no.get(no), (nos[no].x, nos[no].y), mola.inercia))
    return list(saida.values())


def main(pasta, pkl):
    with open(pkl, "rb") as f:
        proj, ed = pickle.load(f)[:2]
    nossas, conta = ligacoes_do_estructo(proj, ed), Counter()
    do_tqs = {a.parent.name: ligacoes_do_gre(a) for a in sorted(Path(pasta).glob("*/FOR0*MSE.GRE"))} or \
        ligacoes_do_por(Path(pasta) / "ESPACIAL" / "FOR0001.POR", ed)
    for planta, ligacoes in do_tqs.items():
        for na_viga, no_pilar, inercia in ligacoes:
            # no nó do pilar sob o eixo da viga, o TQS desenha a P1 num cotovelo fictício de 0,10 m, em qualquer direção: o pilar está numa
            # das pontas e a viga não se conhece
            cotovelo = abs(math.dist(na_viga, no_pilar) - 0.10) < 1e-3
            pares = [x for x in nossas if x[0] == planta and (
                min(math.dist(x[3], no_pilar), math.dist(x[3], na_viga)) < 0.02 if cotovelo else math.dist(x[3], no_pilar) < 0.02 and min(
                    pg.distancia_ponto_segmento(na_viga, a, b) for a, b in zip(x[1].pontos, x[1].pontos[1:])) < 0.03)]
            if not pares:
                conta["sem par"] += 1
                print(f"{planta}: sem par, viga em {na_viga}, pilar em {no_pilar}, TQS {inercia:.3e}")
                continue
            _planta, viga, pilar, _p, nossa = min(pares, key=lambda x: abs(math.log(x[4] / inercia)))
            conta["iguais" if abs(nossa / inercia - 1) < IGUAL else "diferentes"] += 1
            if abs(nossa / inercia - 1) >= IGUAL:
                secao = f"{pilar.lances[0].b:.2f} × {pilar.lances[0].h:.2f} a {math.degrees(pilar.angulo):.0f}°" if pilar and pilar.lances else ""
                print(f"{planta}: {viga.nome} no {pilar.nome if pilar else '?'} ({secao}): TQS {inercia:.3e}, Estructo {nossa:.3e}, "
                      f"razão {nossa / inercia:.3f}")
    print(dict(conta))


if __name__ == "__main__":
    main(*sys.argv[1:3])
