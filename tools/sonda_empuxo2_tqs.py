"""Rodada-sonda EST-EMPUXO-SONDA2 (VI.12 EMP.2b, D-2274): fecha a regra de repartição da carga de empuxo solta do TQS.

A 1ª sonda (`tools/sonda_empuxo_tqs.py`) mostrou larguras 11:20:11 em três pilares a 4 m (nem área de influência nem
viga contínua), o pilar cortado pela linha fora da repartição e o único pilar elegível levando a linha toda. Aqui cada
grupo isola uma pergunta, a 20 m um do outro (nenhum pilar de um grupo a menos de 1 m da linha de outro). Plantas
Fundação (0,00) e Térreo (3,00), um lance; todas as cargas no Térreo com base na Fundação e pressão UNIFORME 1,00 tf/m²
(o valor na barra, em tf/m, é a largura dada ao pilar). Pilares 20 × 20 salvo onde dito; aterro do lado de y < 0; a
linha a 0,20 m do eixo (0,10 da face). Valores de validação, não projeto.

- G1 (x0 = 0): pilares em 0, 3 e 8; linha 0 → 8 (vãos desiguais).
- G2 (x0 = 20): pilares em 0 e 4; linha 0 → 4 (dois pilares).
- G3 (x0 = 40): pilares em 0, 4 e 8; linha −1 → 9 (passa 1 m além dos pilares das pontas).
- G4 (x0 = 60): pilares em 0, 4 e 8; linha 0 → 8 (a 1ª sonda com pilares 20 × 20 em vez de 40 × 20).
- G5 (x0 = 80): pilares em 0, 5 e 10; linha 0 → 10 (outro comprimento: testa a discretização).
- G6 (x0 = 100): pilar 40 × 40 em 0 (a linha passa por dentro dele) e 20 × 20 em 4; linha 0 → 4.
- G7 (x0 = 120): linha em y = 0, de 0 a 8; pilares em (0; 0,90), (4; 1,10) e (8; 1,15) do lado oposto ao aterro
  (centro a 0,90/1,10/1,15 m, face a 0,80/1,00/1,05 m): a distância de 1 m vale ao centro ou à face?

Uso: python -m tools.sonda_empuxo2_tqs <pasta>  → original.estr e ida.json.
"""
from __future__ import annotations

import sys
from pathlib import Path

from estructo.modelo import Edificio, Obra, Pavimento, Projeto
from estructo.modelo.elementos import CargaEmpuxo, Pilar, Viga, sincronizar_lances

TF = 9.80665
NOME = "Empuxo Sonda2"                        # no TQS: EST-EMPUXO-SONDA2
Y_LINHA = -0.20
# grupo: (x0, pilares [(x, y, b, h)], linha (x_ini, x_fim, y))
GRUPOS = {
    "G1": (0.0, [(0.0, 0.0, .2, .2), (3.0, 0.0, .2, .2), (8.0, 0.0, .2, .2)], (0.0, 8.0, Y_LINHA)),
    "G2": (20.0, [(0.0, 0.0, .2, .2), (4.0, 0.0, .2, .2)], (0.0, 4.0, Y_LINHA)),
    "G3": (40.0, [(0.0, 0.0, .2, .2), (4.0, 0.0, .2, .2), (8.0, 0.0, .2, .2)], (-1.0, 9.0, Y_LINHA)),
    "G4": (60.0, [(0.0, 0.0, .2, .2), (4.0, 0.0, .2, .2), (8.0, 0.0, .2, .2)], (0.0, 8.0, Y_LINHA)),
    "G5": (80.0, [(0.0, 0.0, .2, .2), (5.0, 0.0, .2, .2), (10.0, 0.0, .2, .2)], (0.0, 10.0, Y_LINHA)),
    "G6": (100.0, [(0.0, 0.0, .4, .4), (4.0, 0.0, .2, .2)], (0.0, 4.0, -0.15)),
    "G7": (120.0, [(0.0, 0.90, .2, .2), (4.0, 1.10, .2, .2), (8.0, 1.15, .2, .2)], (0.0, 8.0, 0.0)),
}


def obra_sonda2() -> Edificio:
    from estructo.modelo import sapatas as sp
    fund = Pavimento("Fundação", 0.0, 0.0, "Fundação")
    ter = Pavimento("Térreo", 3.0, 3.0, "Térreo")
    e = Edificio(NOME, "Residencial", pavimentos=[fund, ter])
    n = nv = 0
    for g, (x0, pilares, (xa, xb, yl)) in GRUPOS.items():
        pts = []
        for x, y, b, h in pilares:
            n += 1
            p = Pilar(f"P{n}", x=x0 + x, y=y, nasce_pavimento_id=fund.id, morre_pavimento_id=ter.id)
            p.nasce_em = "Pilar, sapata, bloco, tubulão ou cortina"
            sincronizar_lances(e, p)
            for lc in p.lances:
                lc.b, lc.h = b, h
            e.pilares.append(p)
            fund.sapatas.append(sp.sapata_sob_pilares(e, fund.id, [p.id], "Isolada", aba=0.60, altura=0.60,
                                                      nome=f"S{n}"))
            pts.append((p.x, p.y))
        for a, z in zip(pts, pts[1:]):
            nv += 1
            ter.vigas.append(Viga(f"V{nv}", b=0.15, h=0.50, pontos=[a, z]))
        # aterro em y < 0: anda no sentido −x para o aterro ficar à esquerda
        ter.cargas_empuxo.append(CargaEmpuxo([(x0 + xb, yl), (x0 + xa, yl)], fund.id, g_base=TF, g_topo=TF,
                                             nome=f"EMP{g[1:]}"))
    return e


def projeto_sonda2() -> Projeto:
    return Projeto(obra=Obra("Sonda 2 de empuxo (validação TQS)"), edificios=[obra_sonda2()])


def main(argv: list[str]) -> int:
    from tools.tqs_ponte.rodada_pb8 import _gravar_ida
    destino = Path(argv[1]) if len(argv) > 1 else Path("sonda-empuxo2")
    return _gravar_ida(projeto_sonda2(), destino)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
