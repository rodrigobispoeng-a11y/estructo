"""Rodada-sonda EST-NIVEIS-SONDA (VI.11j6, D-3917 e D-4081): vigas que se cruzam em planta com folga na altura, e a ponta da linha de empuxo.

1. A partir de que distância livre entre o fundo da viga de cima e o topo da de baixo o TQS deixa de ligar as duas no cruzamento? As obras
   lidas só têm 0,13 m (ligadas) e 0,90 m ou mais (soltas). Cada módulo tem duas vigas em cruz, cada uma nos seus dois pilares: a de cima no
   nível da planta e a de baixo com DFS = h + folga. Duas alturas de viga, para separar «folga» de «DFS».
2. Quem recebe a carga da linha de empuxo na ponta: na OBRA-9 a parte de um pilar Ø 40, com o centro 5 cm além do fim, foi somada ao vizinho.
   Cada grupo é uma linha de 8 m com pilares 20 × 20 em 0 e 4 e o terceiro como na tabela; pressão uniforme de 1 tf/m².

Valores de validação, não projeto. Uso: python -m tools.sonda_vigas_em_niveis_tqs <pasta> → original.estr e ida.json; no notebook,
`montar_no_tqs.py ida.json --tudo --limpos --nome EST-NIVEIS-SONDA`. Leitura: `python -m tools.sonda_vigas_em_niveis_tqs --ler FOR0001.POR`."""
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
# (altura das duas vigas, folgas livres), em m; uma fileira por altura
FILEIRAS = ((0.40, (0.0, 0.10, 0.20, 0.30, 0.40, 0.50, 0.60, 0.70, 0.80, 0.90)),
            (0.60, (0.10, 0.20, 0.30, 0.40, 0.50, 0.60, 0.70, 0.80, 0.90, 1.00)))
PASSO_X, PASSO_Y = 10.0, 12.0
# terceiro pilar da linha de empuxo: (x do centro, forma, lado ou diâmetro)
PONTAS = ((8.05, "Circular", 0.40), (8.05, "Retangular", 0.40), (8.0, "Circular", 0.40), (7.90, "Circular", 0.40), (8.15, "Retangular", 0.40),
          (8.0, "Retangular", 0.40))
Y_EMPUXO = -20.0


def modulos() -> list[tuple[float, float, float, float]]:
    """(x, y do cruzamento, altura das vigas, folga)."""
    return [(i * PASSO_X, 3.0 + k * PASSO_Y, h, f) for k, (h, folgas) in enumerate(FILEIRAS) for i, f in enumerate(folgas)]


def obra() -> Edificio:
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

    for x, y, h, folga in modulos():
        for q in ((x, y - 3.0), (x, y + 3.0), (x - 3.0, y), (x + 3.0, y)):
            pilar(*q)
        viga((x, y - 3.0), (x, y + 3.0), h)
        viga((x - 3.0, y), (x + 3.0, y), h, h + folga)
    # um quadro com laje, para o Modelo VI ter superelemento
    cantos = [(0.0, -10.0), (4.0, -10.0), (4.0, -6.0), (0.0, -6.0)]
    for i, q in enumerate(cantos):
        pilar(*q)
        viga(q, cantos[(i + 1) % 4], 0.40)
    cob.lajes.append(Laje("L1", contorno=cantos, espessura=0.10))
    for i, (xp, forma, lado) in enumerate(PONTAS):
        x0 = i * 15.0
        for x, f, b in ((0.0, "Retangular", 0.20), (4.0, "Retangular", 0.20), (xp, forma, lado)):
            pilar(x0 + x, Y_EMPUXO, b, b, f)
        viga((x0, Y_EMPUXO), (x0 + 4.0, Y_EMPUXO), 0.40)
        viga((x0 + 4.0, Y_EMPUXO), (x0 + xp, Y_EMPUXO), 0.40)
        y = Y_EMPUXO - 0.30                                 # aterro em y menor: a linha anda no sentido −x
        cob.cargas_empuxo.append(CargaEmpuxo([(x0 + 8.0, y), (x0, y)], fund.id, g_base=TF, g_topo=TF, nome=f"EMP{i + 1}"))
    return e


def projeto() -> Projeto:
    return Projeto(obra=Obra("Sonda de vigas em níveis (validação TQS)"), edificios=[obra()])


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


def ligacoes(nos: dict, barras: dict) -> list[tuple[float, float, bool]]:
    """(altura, folga, há nó no cruzamento em que chegam barras das duas direções)."""
    viz: dict[int, set] = {}
    for a, b in barras.values():
        d = [abs(nos[a][k] - nos[b][k]) for k in range(3)]
        if max(d[:2]) > d[2]:
            for n in (a, b):
                viz.setdefault(n, set()).add("x" if d[0] > d[1] else "y")
    return [(h, f, any(viz.get(n) == {"x", "y"} and math.dist(p[:2], (x, y)) < 0.02 for n, p in nos.items())) for x, y, h, f in modulos()]


def main(argv: list[str]) -> int:
    if len(argv) > 2 and argv[1] == "--ler":
        for h, f, ligada in ligacoes(*ler_por(Path(argv[2]))):
            print(f"h {h:.2f}  folga {f:.2f}  DFS {h + f:.2f}  {'LIGADAS' if ligada else 'soltas'}")
        return 0
    from tools.tqs_ponte.rodada_pb8 import _gravar_ida
    return _gravar_ida(projeto(), Path(argv[1]) if len(argv) > 1 else Path("sonda-niveis"))


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
