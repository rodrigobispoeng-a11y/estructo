"""Rodada-sonda EST-NIVEIS-SONDA (VI.11j6, D-3917 e D-4081): vigas que se cruzam em planta com folga na altura, e a ponta da linha de empuxo.

1. A partir de que distância livre entre o fundo da viga de cima e o topo da de baixo o TQS deixa de ligar as duas no cruzamento? As obras
   lidas só têm 0,13 m (ligadas) e 0,90 m ou mais (soltas). Cada módulo tem duas vigas em cruz, cada uma nos seus dois pilares: a de cima no
   nível da planta e a de baixo com DFS = h + folga. Duas alturas de viga, para separar «folga» de «DFS».
2. Quem recebe a carga da linha de empuxo na ponta: na OBRA-9 a parte de um pilar Ø 40, com o centro 5 cm além do fim, foi somada ao vizinho.
   Cada grupo é uma linha de 8 m com pilares 20 × 20 em 0 e 4 e o terceiro como na tabela; pressão uniforme de 1 tf/m².

A 1ª rodada (26/12/2026) mostrou as vinte cruzes soltas, até com folga zero, e as seis linhas de empuxo com as larguras da regra da D-2274.
A 2ª (`--rodada 2`) mede as folgas negativas (vigas que se tocam), a viga que acaba na outra (T), a que recebe a ponta da outra (T invertido) e
o cruzamento com apoio declarado; no empuxo, o pilar além do FIM da linha (a 1ª rodada tinha o de além do começo) e o P10 da
`sonda_empuxo_tqs`, com pressão triangular e com pressão uniforme.

Valores de validação, não projeto. Uso: python -m tools.sonda_vigas_em_niveis_tqs <pasta> [--rodada 2] → original.estr e ida.json; no
notebook, `montar_no_tqs.py ida.json --tudo --limpos --nome EST-NIVEIS-SONDA`. Leitura das ligações: `--ler FOR0001.POR [--rodada 2]`."""
from __future__ import annotations

import math
import re
import sys
from pathlib import Path

from estructo.modelo import Edificio, Obra, Pavimento, Projeto
from estructo.modelo.elementos import CargaEmpuxo, Laje, Pilar, Viga, sincronizar_lances

TF = 9.80665
NOME = "Niveis Sonda"
PE_DIREITO = 4.0
# rodada → (tipo, altura das duas vigas, folgas livres), em m; uma fileira por linha
FILEIRAS = {1: (("cruz", 0.40, (0.0, 0.10, 0.20, 0.30, 0.40, 0.50, 0.60, 0.70, 0.80, 0.90)),
                ("cruz", 0.60, (0.10, 0.20, 0.30, 0.40, 0.50, 0.60, 0.70, 0.80, 0.90, 1.00))),
            2: (("cruz", 0.40, (-0.40, -0.35, -0.30, -0.20, -0.10, -0.05, -0.02, -0.01, -0.005)),
                ("cruz", 0.60, (-0.60, -0.50, -0.40, -0.30, -0.20, -0.10, -0.05, -0.01)),
                ("T", 0.40, (-0.20, -0.05, 0.0, 0.10, 0.20, 0.30, 0.50, 0.70, 0.90, 1.20)),
                ("T invertido", 0.40, (-0.20, -0.05, 0.0, 0.10, 0.20, 0.30, 0.50, 0.70, 0.90, 1.20)),
                ("apoio declarado", 0.40, (-0.05, 0.0, 0.10, 0.50, 0.90, 1.20)))}
PASSO_X, PASSO_Y = 10.0, 12.0
# terceiro pilar da linha de empuxo: (x do centro, forma, lado ou diâmetro)
PONTAS_1 = ((8.05, "Circular", 0.40), (8.05, "Retangular", 0.40), (8.0, "Circular", 0.40), (7.90, "Circular", 0.40), (8.15, "Retangular", 0.40),
          (8.0, "Retangular", 0.40))
Y_EMPUXO = -20.0


def grupos_de_empuxo(rodada: int) -> list:
    """(pilares [(x, y, forma, b, h)], fim, começo e afastamento da linha, pressão na base e no topo em tf/m²)."""
    if rodada == 1:
        return [([(0.0, 0.0, "Retangular", 0.20, 0.20), (4.0, 0.0, "Retangular", 0.20, 0.20), (x, 0.0, f, b, b)], 0.0, 8.0, 0.30, 1.0, 1.0)
                for x, f, b in PONTAS_1]
    meio, longe = (4.0, 0.0, "Retangular", 0.20, 0.20), (8.0, 0.0, "Retangular", 0.20, 0.20)
    p10, p8 = (4.5, 0.0, "Retangular", 0.20, 0.40), (0.0, 0.0, "Retangular", 0.20, 0.20)
    return [([(-0.053, 0.0, "Circular", 0.40, 0.40), meio, longe], 0.0, 8.0, 0.317, 1.0, 1.0),
            ([(-0.05, 0.0, "Retangular", 0.40, 0.40), meio, longe], 0.0, 8.0, 0.30, 1.0, 1.0),
            ([p10, p8], 0.0, 4.5, 0.10, 1.5, 0.0), ([p10, p8], 0.0, 4.5, 0.10, 1.0, 1.0),
            ([(4.5, 0.0, "Retangular", 0.20, 0.20), p8], 0.0, 4.5, 0.10, 1.0, 1.0),
            ([(4.5, 0.0, "Retangular", 0.20, 0.40), p8], 0.0, 4.5, 0.25, 1.0, 1.0)]


def modulos(rodada: int = 1) -> list[tuple[float, float, str, float, float]]:
    """(x, y do cruzamento, tipo, altura das vigas, folga)."""
    return [(i * PASSO_X, 3.0 + k * PASSO_Y, t, h, f) for k, (t, h, folgas) in enumerate(FILEIRAS[rodada]) for i, f in enumerate(folgas)]


def obra(rodada: int = 1) -> Edificio:
    from estructo.modelo import sapatas as sp
    fund, cob = Pavimento("Fundação", 0.0, 0.0, "Fundação"), Pavimento("Cobertura", PE_DIREITO, PE_DIREITO, "Cobertura")
    e = Edificio(NOME, "Residencial", pavimentos=[fund, cob])
    e.modelo_estrutural = "VI"

    def pilar(x, y, b=0.20, h=0.20, forma="Retangular"):
        p = Pilar(f"P{len(e.pilares) + 1}", x=x, y=y, nasce_pavimento_id=fund.id, morre_pavimento_id=cob.id)
        p.nasce_em = "Pilar, sapata, bloco, tubulão ou cortina"
        p.forma = forma
        sincronizar_lances(e, p)
        for lc in p.lances:
            lc.b, lc.h = b, h
        e.pilares.append(p)
        fund.sapatas.append(sp.sapata_sob_pilares(e, fund.id, [p.id], "Isolada", aba=0.60, altura=0.60, nome=f"S{len(e.pilares)}"))

    def viga(a, z, h, dfs=0.0):
        v = Viga(f"V{len(cob.vigas) + 1}", b=0.20, h=h, pontos=[a, z])
        v.dfs = dfs
        cob.vigas.append(v)
        return v

    for x, y, tipo, h, folga in modulos(rodada):
        acaba = tipo in ("T", "T invertido")               # a viga ao longo de x acaba na outra
        for q in ((x, y - 3.0), (x, y + 3.0), (x - 3.0, y), *(() if acaba else ((x + 3.0, y),))):
            pilar(*q)
        por_cima = tipo == "T invertido"
        va = viga((x, y - 3.0), (x, y + 3.0), h, h + folga if por_cima else 0.0)
        vb = viga((x - 3.0, y), (x if acaba else x + 3.0, y), h, 0.0 if por_cima else h + folga)
        if tipo == "apoio declarado":
            vb.apoios = [va.id]
    # um quadro com laje, para o Modelo VI ter superelemento
    cantos = [(0.0, -10.0), (4.0, -10.0), (4.0, -6.0), (0.0, -6.0)]
    for i, q in enumerate(cantos):
        pilar(*q)
        viga(q, cantos[(i + 1) % 4], 0.40)
    cob.lajes.append(Laje("L1", contorno=cantos, espessura=0.10))
    for i, (pilares, fim, comeco, afastamento, base, topo) in enumerate(grupos_de_empuxo(rodada)):
        x0 = i * 15.0
        for x, y, forma, b, h in pilares:
            pilar(x0 + x, Y_EMPUXO + y, b, h, forma)
        xs = sorted(p[0] for p in pilares)
        for a, z in zip(xs, xs[1:]):
            viga((x0 + a, Y_EMPUXO), (x0 + z, Y_EMPUXO), 0.40)
        y = Y_EMPUXO - afastamento                          # aterro em y menor: a linha anda no sentido −x
        cob.cargas_empuxo.append(CargaEmpuxo([(x0 + comeco, y), (x0 + fim, y)], fund.id, g_base=base * TF, g_topo=topo * TF,
                                             nome=f"EMP{i + 1}"))
    return e


def projeto(rodada: int = 1) -> Projeto:
    return Projeto(obra=Obra("Sonda de vigas em níveis (validação TQS)"), edificios=[obra(rodada)])


def ler_por(caminho: Path) -> tuple[dict, dict]:
    """Nós (x, y, z) e barras (nó, nó) do FOR0001.POR."""
    nos, barras, bloco = {}, {}, None
    for linha in open(caminho, encoding="cp850"):
        f = linha.split()
        if re.match("[A-Z]{3,}", linha):
            bloco = f[0]
            if bloco == "CASO":
                break
        elif bloco == "NOS" and len(f) >= 4 and f[0].isdigit():
            nos[int(f[0])] = tuple(map(float, f[1:4]))
        elif bloco == "BARRAS" and len(f) > 4 and f[0].isdigit():
            barras[int(f[0])] = (int(f[1]), int(f[2]))
    return nos, barras


def ligacoes(nos: dict, barras: dict, rodada: int = 1) -> list[tuple[str, float, float, bool]]:
    """(tipo, altura, folga, há nó no cruzamento em que chegam barras das duas direções)."""
    viz: dict[int, set] = {}
    for a, b in barras.values():
        d = [abs(nos[a][k] - nos[b][k]) for k in range(3)]
        if max(d[:2]) > d[2]:
            for n in (a, b):
                viz.setdefault(n, set()).add("x" if d[0] > d[1] else "y")
    return [(t, h, f, any(viz.get(n) == {"x", "y"} and math.dist(p[:2], (x, y)) < 0.02 for n, p in nos.items()))
            for x, y, t, h, f in modulos(rodada)]


def main(argv: list[str]) -> int:
    rodada = int(argv[argv.index("--rodada") + 1]) if "--rodada" in argv else 1
    if "--ler" in argv:
        for t, h, f, ligada in ligacoes(*ler_por(Path(argv[argv.index("--ler") + 1])), rodada):
            print(f"{t:16s} h {h:.2f}  folga {f:6.3f}  DFS {h + f:.3f}  {'LIGADAS' if ligada else 'soltas'}")
        return 0
    from tools.tqs_ponte.rodada_pb8 import _gravar_ida
    return _gravar_ida(projeto(rodada), Path(argv[1]) if len(argv) > 1 else Path("sonda-niveis"))


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
