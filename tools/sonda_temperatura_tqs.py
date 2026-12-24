"""Rodada-sonda EST-TEMP-SONDA (VI.12 TR.1, D-2741): como o TQS calcula o carregamento de temperatura e de retração.

Edifício pequeno e regular: Fundação (0,00), Tipo (3,00) e Cobertura (6,00); seis pilares 20 × 50 numa malha 2 × 6,00 m por
5,00 m, vigas 20 × 50 nos eixos e duas lajes maciças de 12 cm. Valores de validação, não projeto.

- Tipo: temperatura uniforme na planta, caso 1 = +20 °C (uniforme) e +10 °C (transversal), caso 2 = −15 °C e 0;
  retração uniforme na planta de 15 °C.
- Cobertura: só o caso 1 de temperatura, +30 °C, sem parcela transversal, e retração de 10 °C.

Uso, na nuvem: python -m tools.sonda_temperatura_tqs <pasta>  → original.estr e ida.json.
No notebook: python tools/tqs_ponte/montar_no_tqs.py <pasta>/ida.json --gravar --limpos --processar.
"""
from __future__ import annotations

import sys
from pathlib import Path

from estructo.modelo import Edificio, Obra, Pavimento, Projeto
from estructo.modelo.elementos import CargaAplicada, Laje, Pilar, Viga, sincronizar_lances

NOME = "Temp Sonda"                           # no TQS: EST-TEMP-SONDA
XS = (0.0, 6.0, 12.0)
YS = (0.0, 5.0)


def obra_sonda() -> Edificio:
    from estructo.modelo import sapatas as sp
    fund = Pavimento("Fundação", 0.0, 0.0, "Fundação")
    tipo = Pavimento("Tipo", 3.0, 3.0, "Tipo")
    cob = Pavimento("Cobertura", 6.0, 3.0, "Cobertura")
    e = Edificio(NOME, "Residencial", pavimentos=[fund, tipo, cob])
    n = 0
    for y in YS:
        for x in XS:
            n += 1
            p = Pilar(f"P{n}", x=x, y=y, nasce_pavimento_id=fund.id, morre_pavimento_id=cob.id)
            p.nasce_em = "Pilar, sapata, bloco, tubulão ou cortina"
            sincronizar_lances(e, p)
            for lc in p.lances:
                lc.b, lc.h = 0.20, 0.50
            e.pilares.append(p)
            fund.sapatas.append(sp.sapata_sob_pilares(e, fund.id, [p.id], "Isolada", aba=0.60, altura=0.60, nome=f"S{n}"))
    for pav in (tipo, cob):
        pav.vigas += [Viga("V1", b=0.20, h=0.50, pontos=[(XS[0], 0.0), (XS[-1], 0.0)]),
                      Viga("V2", b=0.20, h=0.50, pontos=[(XS[0], 5.0), (XS[-1], 5.0)])]
        pav.vigas += [Viga(f"V{3 + i}", b=0.20, h=0.50, pontos=[(x, 0.0), (x, 5.0)]) for i, x in enumerate(XS)]
        for i in range(2):
            x0, x1 = XS[i] + 0.10, XS[i + 1] - 0.10
            pav.lajes.append(Laje(f"L{i + 1}", espessura=0.12, contorno=[(x0, 0.10), (x1, 0.10), (x1, 4.90), (x0, 4.90)],
                                  cargas=[CargaAplicada("Permanente", 1.0), CargaAplicada("Variável", 1.5)]))
    tipo.temperatura, tipo.temperatura_2, tipo.retracao = (20.0, 10.0), (-15.0, 0.0), 15.0
    cob.temperatura, cob.retracao = (30.0, 0.0), 10.0
    return e


def projeto_sonda() -> Projeto:
    return Projeto(obra=Obra("Sonda de temperatura e retração (validação TQS)"), edificios=[obra_sonda()])


def main(argv: list[str]) -> int:
    from tools.tqs_ponte.rodada_pb8 import _gravar_ida
    return _gravar_ida(projeto_sonda(), Path(argv[1]) if len(argv) > 1 else Path("sonda-temperatura"))


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
