"""Edifício de casos extremos para as rodadas de validação contra o TQS V26 (pedido do Eng. Rodrigo, 29/11/2026 01h19:
«prever outros testes, para verificar casos extremos e de fronteira»). Segue o `edificio_fronteira_tqs` com o que ele
não cobre, só com o que a ponte (`estructo.tqs.ida` e `montar_no_tqs.py`) já leva:

- Transição dupla: P7 nasce na V5 do Piso 1, e a V5 apoia nas vigas V1 e V2 (no meio dos vãos, sem pilar embaixo).
- Pilar sobre balanço: a V2 do Piso 1 passa 2 m do P6 (x de 16 a 18) e o P8 nasce na ponta do balanço; acima, o
  trecho vira vão apoiado no P8.
- Com `--inclinada`, viga inclinada em planta: no Piso 2, V7 a 45° do P2 (retangular 20 × 50, inércia forte em y) ao P6 (circular Ø 40);
  na Cobertura, V7 a 30° do P2 até a V6 (termina em viga, apoio escolhido no Estructo). Lajes triangulares e
  trapezoidais ao lado (variante: o Estructo ainda recusa a flexibilização viga–pilar de viga inclinada em planta,
  S2-MOLA-LIGACAO; sem ela, o vão de x 8 a 16 fica com a laje L3 retangular em todos os pisos).
- Laje L1 do Piso 2 rebaixada 20 cm.
- Ca diferentes por direção (1,30 em y, 1,00 em x) e excentricidade de 7,5 % (D-367).
- Com `--l`, P1 vira pilar-parede em L de 100 × 100 com abas de 20, com V1 e V3 chegando nas duas abas (G7 do
  Estructo: pilar assimétrico ainda recusado sem a frente dos pilares L/U).

Fica fora (a ponte ainda não leva): laje em balanço com borda livre e carga na ponta, fundações (blocos e sapatas,
roteiro da D-247 à parte) e pilar em T. Edifício alto e esbelto: `tools/edificio_esbelto_tqs.py`.

Nada aqui é projeto: são dados de entrada de teste, com valores redondos em tf.

Uso: python -m tools.edificio_extremos_tqs [destino.estr] [--p-delta] [--l] [--inclinada]
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

from estructo.modelo import Criterio, Edificio, Obra, Pavimento, Projeto, arquivo
from estructo.modelo.elementos import (
    CargaAplicada, Laje, Pilar, Viga, definir_abas, definir_forma, sincronizar_lances,
)
from estructo.modelo.vento import CasoVento

DESTINO = Path(__file__).resolve().parents[1] / "exemplos" / ("Edificio-extremos-TQS" + arquivo.EXTENSAO)
NOME = "Teste Extremos"                         # no TQS: EST-TESTE-EXTREMOS
TF = 9.80665
G_LAJE, Q_LAJE = 0.20, 0.30                     # tf/m²
Y30 = round(8.0 * math.tan(math.radians(30.0)), 4)     # V7 da Cobertura: de (8; 0) a 30° até x = 16 → y = 4,6188


def _ret(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def _laje(nome, contorno, rebaixo=0.0) -> Laje:
    laje = Laje(nome, contorno=contorno, espessura=0.12)
    laje.rebaixo = rebaixo
    laje.cargas += [CargaAplicada("Permanente", G_LAJE * TF), CargaAplicada("Variável", Q_LAJE * TF)]
    return laje


def edificio_extremos(em_l: bool = False, inclinada: bool = False) -> Edificio:
    fund = Pavimento("Fundação", 0.0, 0.0, "Fundação")
    p1 = Pavimento("Piso 1", 3.0, 3.0, "Tipo")
    p2 = Pavimento("Piso 2", 6.0, 3.0, "Tipo")
    cob = Pavimento("Cobertura", 9.0, 3.0, "Cobertura")
    e = Edificio(NOME, "Residencial", pavimentos=[fund, p1, p2, cob])

    def pilar(nome, x, y, b, h, nasce=fund, nasce_em=None):
        kw = {"nasce_em": nasce_em} if nasce_em else {}
        p = Pilar(nome, x=x, y=y, nasce_pavimento_id=nasce.id, morre_pavimento_id=cob.id, **kw)
        sincronizar_lances(e, p)
        for lc in p.lances:
            lc.b, lc.h = b, h
        e.pilares.append(p)
        return p

    p_1 = pilar("P1", 0.0, 0.0, 0.30, 0.30)
    if em_l:
        # pilar-parede em L 100 × 100, abas de 20 ao longo de V1 e V3: caixa deslocada de 50 − 10 = 40 cm para dentro,
        # para o encontro das vigas em (0; 0) cair no concreto do canto (como o L do edifício de teste)
        p_1.x, p_1.y = 0.40, 0.40
        for lc in p_1.lances:
            lc.b, lc.h = 1.00, 1.00
        definir_forma(p_1, "Em L")
        for lc in p_1.lances:
            definir_abas(p_1, lc, [(1.00, 0.20), (1.00, 0.20)])
    pilar("P2", 8.0, 0.0, 0.20, 0.50)                                  # retangular, recebe a V7 inclinada
    pilar("P3", 16.0, 0.0, 0.30, 0.30)
    pilar("P4", 0.0, 8.0, 0.30, 0.30)
    pilar("P5", 8.0, 8.0, 0.30, 0.30)
    definir_forma(pilar("P6", 16.0, 8.0, 0.40, 0.40), "Circular")      # circular, recebe a V7 a 45°
    pilar("P7", 4.0, 4.0, 0.25, 0.25, nasce=p1, nasce_em="Viga")       # transição dupla: na V5, que apoia em V1 e V2
    pilar("P8", 18.0, 8.0, 0.25, 0.25, nasce=p1, nasce_em="Viga")      # na ponta do balanço da V2

    for pav in (p1, p2, cob):
        v1 = Viga("V1", b=0.20, h=0.60, pontos=[(0.0, 0.0), (16.0, 0.0)])
        v2 = Viga("V2", b=0.20, h=0.60, pontos=[(0.0, 8.0), (18.0, 8.0)])          # balanço de 2 m no Piso 1
        v6 = Viga("V6", b=0.20, h=0.60, pontos=[(16.0, 0.0), (16.0, 8.0)])
        v5 = Viga("V5", b=0.20, h=0.60, pontos=[(4.0, 0.0), (4.0, 8.0)])           # apoia em V1 e V2
        v5.apoios = [v1.id, v2.id]
        pav.vigas += [v1, v2, Viga("V3", b=0.20, h=0.60, pontos=[(0.0, 0.0), (0.0, 8.0)]),
                      Viga("V4", b=0.20, h=0.60, pontos=[(8.0, 0.0), (8.0, 8.0)]), v5, v6]
        lajes = [_laje("L1", _ret(0.0, 0.0, 4.0, 8.0), rebaixo=0.20 if pav is p2 else 0.0),
                 _laje("L2", _ret(4.0, 0.0, 8.0, 8.0))]
        if pav is p1 or not inclinada:
            lajes.append(_laje("L3", _ret(8.0, 0.0, 16.0, 8.0)))
        elif pav is p2:
            pav.vigas.append(Viga("V7", b=0.20, h=0.60, pontos=[(8.0, 0.0), (16.0, 8.0)]))        # 45°, P2 → P6
            lajes += [_laje("L3", [(8.0, 0.0), (16.0, 0.0), (16.0, 8.0)]),
                      _laje("L4", [(8.0, 0.0), (16.0, 8.0), (8.0, 8.0)])]
        else:
            v7 = Viga("V7", b=0.20, h=0.60, pontos=[(8.0, 0.0), (16.0, Y30)])               # 30°, P2 → V6
            v7.apoios = [v6.id]
            pav.vigas.append(v7)
            lajes += [_laje("L3", [(8.0, 0.0), (16.0, 0.0), (16.0, Y30)]),
                      _laje("L4", [(8.0, 0.0), (16.0, Y30), (16.0, 8.0), (8.0, 8.0)])]
        pav.lajes += lajes

    v = e.vento
    v.v0, v.origem_v0 = 30.0, "valor de teste (casos extremos)"
    v.s1, v.s3, v.categoria, v.classe = 1.0, 1.0, "IV", "A"
    v.excentricidade = 7.5                                              # 6.1.4, 7,5 % (D-367: 8 casos)
    v.casos = [CasoVento(math.radians(a), ca=1.30 if a in (90.0, 270.0) else 1.00) for a in (90.0, 270.0, 0.0, 180.0)]
    return e


def projeto_extremos(p_delta: str = "nunca", em_l: bool = False, inclinada: bool = False) -> Projeto:
    e = edificio_extremos(em_l, inclinada)
    proj = Projeto(obra=Obra("Rodadas de validação TQS: extremos"), edificios=[e])
    proj.criterios.append(Criterio("analise_acoes_horizontais", 1.0, "edifício", e.id))
    proj.criterios.append(Criterio("els_fator_modulo", 1.1, "edifício", e.id))          # como o TQS (D-2603)
    proj.criterios.append(Criterio("p_delta_aplicar", p_delta, "edifício", e.id))
    return proj


def main(argv: list[str]) -> int:
    args = [a for a in argv[1:] if not a.startswith("--")]
    destino = Path(args[0]) if args else DESTINO
    proj = projeto_extremos("sempre" if "--p-delta" in argv else "nunca", "--l" in argv, "--inclinada" in argv)
    destino.parent.mkdir(parents=True, exist_ok=True)
    if destino.exists():
        destino.unlink()
    print(f"Gravado: {arquivo.salvar(proj, destino)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
